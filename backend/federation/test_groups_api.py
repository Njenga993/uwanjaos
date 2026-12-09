import random
from datetime import date

from django.test import SimpleTestCase

from clubs.models import Club, Team
from matches.groups import (
    generate_group_stage, group_tables, pair_seeds, plan_groups, qualifiers,
)
from matches.models import Fixture

from .models import Competition
from .test_knockout_api import CupCase


class PlanGroupsTests(SimpleTestCase):
    def test_group_counts(self):
        expected = {6: 2, 7: 2, 8: 2, 9: 2, 10: 3, 11: 3, 12: 3, 13: 3, 14: 4, 16: 4, 18: 5}
        for clubs, groups in expected.items():
            self.assertEqual(plan_groups(clubs), groups, clubs)

    def test_groups_hold_three_to_five_clubs(self):
        for n in range(6, 100):
            groups = plan_groups(n)
            low, high = n // groups, -(-n // groups)
            self.assertGreaterEqual(low, 3, n)
            self.assertLessEqual(high, 5, n)

    def test_too_few_clubs(self):
        for n in (0, 1, 4, 5):
            with self.assertRaises(ValueError):
                plan_groups(n)

    def test_pairing_avoids_the_same_group_when_it_can(self):
        seeds = [
            {"team_id": 1, "group": "Group A"}, {"team_id": 2, "group": "Group B"},
            {"team_id": 3, "group": "Group A"}, {"team_id": 4, "group": "Group B"},
        ]  # winners A, B then runners-up A, B (3 is A's runner-up, 4 is B's)
        pairs = [(a["team_id"], b["team_id"]) for a, b in pair_seeds(seeds)]
        self.assertEqual(pairs, [(1, 4), (2, 3)])  # A1 v B2, B1 v A2

    def test_pairing_falls_back_when_only_the_same_group_is_left(self):
        seeds = [{"team_id": 1, "group": "Group A"}, {"team_id": 2, "group": "Group A"}]
        pairs = [(a["team_id"], b["team_id"]) for a, b in pair_seeds(seeds)]
        self.assertEqual(pairs, [(1, 2)])


class GroupsCase(CupCase):
    def groups_comp(self, teams=8, name="Groups X"):
        competition = self.league_comp(name, teams=teams)
        competition.format = Competition.Format.GROUPS_KNOCKOUT
        competition.save()
        return competition

    def group_fixtures(self, competition):
        return list(competition.fixtures.exclude(group="").order_by("round_number", "id"))

    def knockout_fixtures(self, competition):
        return list(competition.fixtures.exclude(stage="").order_by("round_number", "id"))

    def play_groups(self, competition):
        """Every group match: the home side wins 1-0."""
        for fixture in self.group_fixtures(competition):
            self.assertEqual(self.score(fixture, 1, 0).status_code, 200)

    def set_score(self, competition, one, two, goals_one, goals_two):
        """Record a result between two clubs (by club name), whoever is at home."""
        for f in competition.fixtures.exclude(group=""):
            names = {f.home_team.club.name, f.away_team.club.name}
            if names == {one, two}:
                if f.home_team.club.name == one:
                    f.home_goals, f.away_goals = goals_one, goals_two
                else:
                    f.home_goals, f.away_goals = goals_two, goals_one
                f.save()
                return
        raise AssertionError("no such group match")


class GenerateGroupStageTests(GroupsCase):
    def test_eight_clubs_make_two_groups_of_four(self):
        competition = self.groups_comp(8)
        response = self.gen(competition)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["created"], 12)  # 6 matches in each group
        fixtures = self.group_fixtures(competition)
        self.assertEqual({f.group for f in fixtures}, {"Group A", "Group B"})
        self.assertEqual({f.stage for f in fixtures}, {""})
        self.assertEqual({f.round_number for f in fixtures}, {1, 2, 3})
        for name in ("Group A", "Group B"):
            members = {t for f in fixtures if f.group == name for t in (f.home_team_id, f.away_team_id)}
            self.assertEqual(len(members), 4)
        everyone = {t for f in fixtures for t in (f.home_team_id, f.away_team_id)}
        self.assertEqual(len(everyone), 8)
        # every pair inside a group meets exactly once
        seen = {frozenset((f.home_team_id, f.away_team_id)) for f in fixtures}
        self.assertEqual(len(seen), 12)
        self.assertEqual(fixtures[0].kickoff.astimezone().weekday(), 5)  # Saturday

    def test_ten_clubs_make_groups_of_four_three_three(self):
        competition = self.groups_comp(10)
        self.assertEqual(self.gen(competition).json()["created"], 12)  # 6 + 3 + 3
        fixtures = self.group_fixtures(competition)
        sizes = sorted(
            len({t for f in fixtures if f.group == g for t in (f.home_team_id, f.away_team_id)})
            for g in ("Group A", "Group B", "Group C")
        )
        self.assertEqual(sizes, [3, 3, 4])

    def test_needs_six_approved_clubs(self):
        competition = self.groups_comp(5)
        self.assertEqual(self.gen(competition).status_code, 400)
        self.assertFalse(competition.fixtures.exists())

    def test_cannot_generate_twice(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        self.assertEqual(self.gen(competition).status_code, 409)
        self.assertEqual(competition.fixtures.count(), 12)

    def test_the_same_seed_gives_the_same_draw(self):
        first, second = self.groups_comp(8, "Seed A"), self.groups_comp(8, "Seed B")
        generate_group_stage(first, date(2027, 1, 9), rng=random.Random(3))
        generate_group_stage(second, date(2027, 1, 9), rng=random.Random(3))
        layout = lambda c: [(f.group, f.home_team.club.name.split(" Club ")[1])
                            for f in c.fixtures.order_by("id")]
        self.assertEqual(layout(first), layout(second))


class GroupTableTests(GroupsCase):
    def started(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        return competition

    def group_of(self, competition, club_suffix):
        name = f"{competition.name} Club {club_suffix}"
        return next(f.group for f in competition.fixtures.exclude(group="")
                    if name in (f.home_team.club.name, f.away_team.club.name))

    def test_points_goal_difference_and_positions(self):
        competition = self.started()
        group = self.group_of(competition, 0)
        members = sorted({
            club for f in competition.fixtures.filter(group=group)
            for club in (f.home_team.club.name, f.away_team.club.name)
        })
        a, b, c, d = members
        for one, two, x, y in ((a, b, 2, 0), (a, c, 1, 0), (a, d, 3, 0),
                               (b, c, 1, 0), (b, d, 1, 0), (c, d, 0, 0)):
            self.set_score(competition, one, two, x, y)
        table = next(g for g in group_tables(competition)["groups"] if g["name"] == group)
        self.assertTrue(table["complete"])
        self.assertEqual([r["club"] for r in table["rows"]], [a, b, c, d])
        top = table["rows"][0]
        self.assertEqual((top["points"], top["won"], top["goals_for"], top["goal_difference"]), (9, 3, 6, 6))
        self.assertEqual([r["points"] for r in table["rows"]], [9, 6, 1, 1])
        self.assertEqual([r["goal_difference"] for r in table["rows"]], [6, 0, -2, -4])  # c above d on goal difference
        self.assertEqual([r["advances"] for r in table["rows"]], [True, True, False, False])
        self.assertFalse(table["cut_tie"])

    def test_head_to_head_breaks_a_tie_before_entry_order(self):
        competition = self.started()
        group = self.group_of(competition, 0)
        a, b, c, d = sorted({
            club for f in competition.fixtures.filter(group=group)
            for club in (f.home_team.club.name, f.away_team.club.name)
        })
        # b and c finish level on points, goal difference and goals scored: 4, 0, 1.
        # c beat b, so c is second even though b was entered first.
        for one, two, x, y in ((a, b, 0, 0), (a, c, 0, 0), (a, d, 1, 0),
                               (b, c, 0, 1), (b, d, 1, 0), (c, d, 0, 1)):
            self.set_score(competition, one, two, x, y)
        table = next(g for g in group_tables(competition)["groups"] if g["name"] == group)
        self.assertEqual([r["club"] for r in table["rows"]], [a, c, b, d])
        self.assertEqual(table["rows"][1]["points"], table["rows"][2]["points"])
        self.assertEqual(table["rows"][1]["goal_difference"], table["rows"][2]["goal_difference"])
        self.assertFalse(table["cut_tie"])  # head-to-head settled it

    def test_unbreakable_tie_on_the_qualification_line_is_flagged(self):
        competition = self.groups_comp(6)
        self.gen(competition)
        group = "Group A"
        x, y, z = sorted({
            club for f in competition.fixtures.filter(group=group)
            for club in (f.home_team.club.name, f.away_team.club.name)
        })
        # a three-way circle: x beats y, y beats z, z beats x, all 1-0
        self.set_score(competition, x, y, 1, 0)
        self.set_score(competition, y, z, 1, 0)
        self.set_score(competition, z, x, 1, 0)
        table = next(g for g in group_tables(competition)["groups"] if g["name"] == group)
        self.assertTrue(table["cut_tie"])
        self.assertEqual([r["club"] for r in table["rows"]], [x, y, z])  # entry order decided it

    def test_incomplete_groups_are_not_complete_and_have_no_flag(self):
        competition = self.started()
        tables = group_tables(competition)
        self.assertFalse(tables["complete"])
        self.assertFalse(any(g["cut_tie"] for g in tables["groups"]))

    def test_winners_are_seeded_above_runners_up(self):
        competition = self.started()
        self.play_groups(competition)
        seeds = qualifiers(competition)
        self.assertEqual(len(seeds), 4)
        self.assertEqual([s["position"] for s in seeds], [1, 1, 2, 2])


class RunGroupsKnockoutTests(GroupsCase):
    def test_summary_before_and_after_the_groups(self):
        competition = self.groups_comp(8)
        self.assertIsNone(self.detail(competition)["knockout"])
        self.assertEqual(self.detail(competition)["groups"], [])
        self.gen(competition)
        body = self.detail(competition)
        self.assertEqual(body["knockout"]["phase"], "groups")
        self.assertFalse(body["knockout"]["can_draw_next"])
        self.assertEqual(len(body["groups"]), 2)
        self.play_groups(competition)
        body = self.detail(competition)
        self.assertTrue(body["knockout"]["can_draw_next"])
        self.assertTrue(body["knockout"]["groups_complete"])
        self.assertFalse(body["knockout"]["can_undo"])

    def test_cannot_draw_the_knockout_before_every_group_match_is_played(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        self.score(self.group_fixtures(competition)[0], 1, 0)
        self.assertEqual(self.draw(competition).status_code, 409)
        self.assertFalse(self.knockout_fixtures(competition))

    def test_cannot_draw_before_the_group_stage_exists(self):
        self.assertEqual(self.draw(self.groups_comp(8)).status_code, 409)

    def test_full_tournament_eight_clubs(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        self.play_groups(competition)

        winners_and_runners = {s["team_id"]: s for s in qualifiers(competition)}
        self.assertEqual(self.draw(competition).json()["created"], 2)
        semis = self.knockout_fixtures(competition)
        self.assertEqual({f.stage for f in semis}, {"Semi-final"})
        self.assertEqual({f.round_number for f in semis}, {4})          # after the 3 group rounds
        self.assertTrue(all(f.group == "" for f in semis))
        in_semis = {t for f in semis for t in (f.home_team_id, f.away_team_id)}
        self.assertEqual(in_semis, set(winners_and_runners))
        for f in semis:  # a group winner meets a runner-up from the other group
            home, away = winners_and_runners[f.home_team_id], winners_and_runners[f.away_team_id]
            self.assertNotEqual(home["group"], away["group"])
            self.assertEqual({home["position"], away["position"]}, {1, 2})
        self.assertEqual(self.detail(competition)["knockout"]["phase"], "knockout")

        self.play_round(competition)
        self.assertEqual(self.draw(competition).json()["created"], 1)
        final = self.knockout_fixtures(competition)[-1]
        self.assertEqual((final.stage, final.round_number), ("Final", 5))
        self.play_round(competition)
        body = self.detail(competition)["knockout"]
        self.assertEqual(body["champion"]["id"], final.home_team_id)
        self.assertEqual(self.draw(competition).status_code, 409)
        self.assertEqual(competition.fixtures.count(), 15)

    def test_six_clubs_go_straight_to_semi_finals(self):
        competition = self.groups_comp(6)
        self.gen(competition)
        self.assertEqual(competition.fixtures.count(), 6)  # two groups of three
        self.play_groups(competition)
        self.draw(competition)
        self.assertEqual({f.stage for f in self.knockout_fixtures(competition)}, {"Semi-final"})

    def test_ten_clubs_give_the_best_two_group_winners_a_bye(self):
        competition = self.groups_comp(10)
        self.gen(competition)
        self.play_groups(competition)
        seeds = qualifiers(competition)
        self.assertEqual(len(seeds), 6)
        self.assertEqual(self.draw(competition).json()["created"], 2)
        first = self.knockout_fixtures(competition)
        self.assertEqual({f.stage for f in first}, {"Preliminary round"})
        playing = {t for f in first for t in (f.home_team_id, f.away_team_id)}
        byes = {s["team_id"] for s in seeds} - playing
        self.assertEqual(byes, {seeds[0]["team_id"], seeds[1]["team_id"]})   # the two best seeds
        # next round: 2 winners + 2 byes = semi-finals
        self.play_round(competition)
        self.assertEqual(self.draw(competition).json()["created"], 2)
        self.assertEqual({f.stage for f in self.knockout_fixtures(competition)[2:]}, {"Semi-final"})


class GroupFreezeAndUndoTests(GroupsCase):
    def knockout_drawn(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        self.play_groups(competition)
        self.draw(competition)
        return competition

    def test_group_results_freeze_once_the_knockout_is_drawn(self):
        competition = self.knockout_drawn()
        fixture = self.group_fixtures(competition)[0]
        self.assertEqual(self.score(fixture, 0, 9).status_code, 409)
        self.assertEqual(self.score(fixture, None, None).status_code, 409)
        fixture.refresh_from_db()
        self.assertEqual((fixture.home_goals, fixture.away_goals), (1, 0))

    def test_undoing_the_knockout_returns_to_the_group_stage(self):
        competition = self.knockout_drawn()
        self.assertTrue(self.detail(competition)["knockout"]["can_undo"])
        self.assertEqual(self.undo(competition).status_code, 204)
        self.assertFalse(self.knockout_fixtures(competition))
        self.assertEqual(self.detail(competition)["knockout"]["phase"], "groups")
        fixture = self.group_fixtures(competition)[0]
        self.assertEqual(self.score(fixture, 3, 3).status_code, 200)   # editable again
        self.assertEqual(self.draw(competition).status_code, 201)      # and redrawable

    def test_cannot_undo_once_a_knockout_result_is_in(self):
        competition = self.knockout_drawn()
        self.score(self.knockout_fixtures(competition)[0], 1, 0)
        self.assertEqual(self.undo(competition).status_code, 409)
        self.assertEqual(len(self.knockout_fixtures(competition)), 2)

    def test_nothing_to_undo_during_the_group_stage(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        self.assertEqual(self.undo(competition).status_code, 409)
        self.assertEqual(competition.fixtures.count(), 12)

    def test_the_second_knockout_round_is_frozen_like_a_cup(self):
        competition = self.knockout_drawn()
        self.play_round(competition)
        self.draw(competition)
        semi = self.knockout_fixtures(competition)[0]
        self.assertEqual(self.score(semi, 0, 4).status_code, 409)


class GroupResultRuleTests(GroupsCase):
    def test_group_matches_can_end_level_but_have_no_shootouts(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        fixture = self.group_fixtures(competition)[0]
        self.assertEqual(self.score(fixture, 2, 2).status_code, 200)
        refused = self.score(fixture, 1, 1, home_pens=4, away_pens=3)
        self.assertEqual(refused.status_code, 400)

    def test_knockout_matches_still_need_a_winner(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        self.play_groups(competition)
        self.draw(competition)
        semi = self.knockout_fixtures(competition)[0]
        self.assertEqual(self.score(semi, 1, 1).status_code, 400)
        ok = self.score(semi, 1, 1, home_pens=5, away_pens=4)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["group"], "")

    def test_the_fixture_list_shows_which_group_a_match_belongs_to(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        body = self.score(self.group_fixtures(competition)[0], 1, 0).json()
        self.assertIn(body["group"], ("Group A", "Group B"))
        self.assertEqual(body["stage"], "")


class GroupPermissionTests(GroupsCase):
    def test_referee_enters_results_but_cannot_draw_or_undo(self):
        competition = self.groups_comp(8)
        self.gen(competition)
        ref = self.referee()
        fixture = self.group_fixtures(competition)[0]
        self.assertEqual(self.score(fixture, 1, 0, user=ref).status_code, 200)
        self.play_groups(competition)
        self.assertEqual(self.draw(competition, ref).status_code, 403)
        self.assertEqual(self.undo(competition, ref).status_code, 403)
        self.assertFalse(self.knockout_fixtures(competition))

    def test_leagues_still_have_no_groups_or_knockout_summary(self):
        league = self.league_comp("Plain League")
        body = self.detail(league)
        self.assertIsNone(body["knockout"])
        self.assertIsNone(body["groups"])