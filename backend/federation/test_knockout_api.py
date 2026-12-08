import random
from datetime import date

from django.db import IntegrityError, transaction
from django.test import SimpleTestCase

from accounts.models import Membership
from clubs.models import Team
from matches.knockout import generate_knockout, plan_first_round, stage_name
from matches.models import Fixture

from .models import Competition
from .test_organiser_api import OrganiserApiCase

Role = Membership.Role


class RoundPlanTests(SimpleTestCase):
    def test_first_round_plan(self):
        expected = {2: (1, 0), 3: (1, 1), 4: (2, 0), 5: (1, 3), 6: (2, 2),
                    7: (3, 1), 8: (4, 0), 9: (1, 7), 12: (4, 4), 16: (8, 0)}
        for teams, plan in expected.items():
            self.assertEqual(plan_first_round(teams), plan, teams)

    def test_plan_always_leaves_a_power_of_two(self):
        for n in range(2, 70):
            matches, byes = plan_first_round(n)
            left = n - matches  # winners plus clubs that had a bye
            self.assertEqual(left & (left - 1), 0, n)
            self.assertEqual(2 * matches + byes, n)

    def test_one_club_cannot_make_a_draw(self):
        with self.assertRaises(ValueError):
            plan_first_round(1)

    def test_stage_names(self):
        self.assertEqual(stage_name(2), "Final")
        self.assertEqual(stage_name(4), "Semi-final")
        self.assertEqual(stage_name(8), "Quarter-final")
        self.assertEqual(stage_name(16), "Round of 16")
        self.assertEqual(stage_name(4, has_byes=True), "Preliminary round")


class CupCase(OrganiserApiCase):
    def cup(self, teams=8, name="Cup X", **extra):
        competition = self.league_comp(name, teams=teams)
        competition.format = Competition.Format.CUP
        competition.save()
        return competition

    def gen(self, competition, user=None):
        return self.call("post", f"/api/manage/competitions/{competition.id}/generate-fixtures/",
                         user or self.owner())

    def draw(self, competition, user=None):
        return self.call("post", f"/api/manage/competitions/{competition.id}/draw-next-round/",
                         user or self.owner())

    def undo(self, competition, user=None):
        return self.call("delete", f"/api/manage/competitions/{competition.id}/rounds/last/",
                         user or self.owner())

    def score(self, fixture, home, away, user=None, **pens):
        body = {"home_goals": home, "away_goals": away, **pens}
        return self.call("patch", f"/api/manage/fixtures/{fixture.id}/result/", user or self.owner(), body)

    def last_round(self, competition):
        latest = competition.fixtures.order_by("-round_number").first().round_number
        return list(competition.fixtures.filter(round_number=latest).order_by("id"))

    def play_round(self, competition):
        """Home side wins every match of the newest round."""
        for fixture in self.last_round(competition):
            self.assertEqual(self.score(fixture, 2, 1).status_code, 200)

    def detail(self, competition, user=None):
        return self.call("get", f"/api/manage/competitions/{competition.id}/", user or self.owner()).json()


class GenerateCupTests(CupCase):
    def test_eight_clubs_make_four_quarter_finals(self):
        competition = self.cup(8)
        response = self.gen(competition)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["created"], 4)
        fixtures = list(competition.fixtures.all())
        self.assertEqual({f.stage for f in fixtures}, {"Quarter-final"})
        self.assertEqual({f.round_number for f in fixtures}, {1})
        teams = [t for f in fixtures for t in (f.home_team_id, f.away_team_id)]
        self.assertEqual(len(set(teams)), 8)  # everyone plays exactly once
        self.assertEqual(fixtures[0].kickoff.astimezone().weekday(), 5)  # Saturday
        self.assertTrue(all(f.venue for f in fixtures))

    def test_six_clubs_play_a_preliminary_round_with_two_byes(self):
        competition = self.cup(6)
        self.assertEqual(self.gen(competition).json()["created"], 2)
        fixtures = list(competition.fixtures.all())
        self.assertEqual({f.stage for f in fixtures}, {"Preliminary round"})
        playing = {t for f in fixtures for t in (f.home_team_id, f.away_team_id)}
        self.assertEqual(len(playing), 4)

    def test_two_clubs_play_the_final(self):
        competition = self.cup(2)
        self.assertEqual(self.gen(competition).json()["created"], 1)
        self.assertEqual(competition.fixtures.get().stage, "Final")

    def test_a_cup_needs_two_approved_clubs(self):
        competition = self.cup(1)
        self.assertEqual(self.gen(competition).status_code, 400)
        self.assertFalse(competition.fixtures.exists())

    def test_cannot_generate_twice(self):
        competition = self.cup(4)
        self.gen(competition)
        self.assertEqual(self.gen(competition).status_code, 409)
        self.assertEqual(competition.fixtures.count(), 2)

    def test_pending_clubs_are_left_out_of_the_draw(self):
        competition = self.cup(4)
        extra = Team.objects.create(
            club=self.club_a.__class__.objects.create(name="Late FC", county="Nakuru"),
            competition=competition,
        )  # pending
        self.gen(competition)
        ids = {t for f in competition.fixtures.all() for t in (f.home_team_id, f.away_team_id)}
        self.assertNotIn(extra.id, ids)

    def test_the_same_seed_gives_the_same_draw(self):
        first, second = self.cup(8, "Seed A"), self.cup(8, "Seed B")
        generate_knockout(first, date(2027, 1, 9), rng=random.Random(7))
        generate_knockout(second, date(2027, 1, 9), rng=random.Random(7))
        names = lambda c: [(f.home_team.club.name.split(" Club ")[1], f.away_team.club.name.split(" Club ")[1])
                           for f in c.fixtures.order_by("id")]
        self.assertEqual(names(first), names(second))


class RunACupTests(CupCase):
    def test_full_tournament_with_byes_ends_in_a_champion(self):
        competition = self.cup(6)
        self.gen(competition)
        self.assertEqual(self.detail(competition)["knockout"]["can_draw_next"], False)

        self.play_round(competition)                      # preliminary: 2 matches
        self.assertTrue(self.detail(competition)["knockout"]["can_draw_next"])
        self.assertEqual(self.draw(competition).json()["created"], 2)      # 4 left: semi-finals
        semi = self.last_round(competition)
        self.assertEqual({f.stage for f in semi}, {"Semi-final"})
        survivors = {t for f in semi for t in (f.home_team_id, f.away_team_id)}
        self.assertEqual(len(survivors), 4)
        beaten = {f.away_team_id for f in competition.fixtures.filter(round_number=1)}
        self.assertFalse(survivors & beaten)              # losers are out
        for f in competition.fixtures.filter(round_number=1):
            self.assertIn(f.home_team_id, survivors)      # winners are in

        self.play_round(competition)
        self.assertEqual(self.draw(competition).json()["created"], 1)
        final = self.last_round(competition)[0]
        self.assertEqual(final.stage, "Final")
        self.assertEqual(competition.fixtures.count(), 5)

        self.play_round(competition)
        knockout = self.detail(competition)["knockout"]
        self.assertEqual(knockout["champion"]["id"], final.home_team_id)
        self.assertFalse(knockout["can_draw_next"])
        self.assertEqual(self.draw(competition).status_code, 409)         # nothing left to draw
        self.assertEqual(competition.fixtures.count(), 5)

    def test_each_round_is_a_week_after_the_last(self):
        competition = self.cup(4)
        self.gen(competition)
        self.play_round(competition)
        self.draw(competition)
        r1 = competition.fixtures.get(round_number=2).kickoff
        first = competition.fixtures.filter(round_number=1).first().kickoff
        self.assertEqual((r1 - first).days, 7)

    def test_cannot_draw_before_every_match_has_a_winner(self):
        competition = self.cup(4)
        self.gen(competition)
        one = self.last_round(competition)[0]
        self.score(one, 1, 0)
        self.assertEqual(self.draw(competition).status_code, 409)
        self.assertEqual(competition.fixtures.count(), 2)

    def test_cannot_draw_before_first_round_exists(self):
        self.assertEqual(self.draw(self.cup(4)).status_code, 409)

    def test_league_competitions_have_nothing_to_draw(self):
        league = self.league_comp("A League")
        self.assertEqual(self.draw(league).status_code, 400)
        self.assertEqual(self.undo(league).status_code, 400)
        self.assertIsNone(self.detail(league)["knockout"])

    def test_cup_summary_is_empty_before_the_draw(self):
        self.assertIsNone(self.detail(self.cup(4))["knockout"])


class ShootoutTests(CupCase):
    def started(self):
        competition = self.cup(2)
        self.gen(competition)
        return competition, competition.fixtures.get()

    def test_level_score_needs_a_shootout(self):
        _, fixture = self.started()
        response = self.score(fixture, 1, 1)
        self.assertEqual(response.status_code, 400)
        fixture.refresh_from_db()
        self.assertIsNone(fixture.home_goals)

    def test_shootout_decides_the_winner(self):
        competition, fixture = self.started()
        response = self.score(fixture, 1, 1, home_pens=3, away_pens=4)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual((body["home_pens"], body["away_pens"], body["status"]), (3, 4, "played"))
        champion = self.detail(competition)["knockout"]["champion"]
        self.assertEqual(champion["id"], fixture.away_team_id)

    def test_bad_shootouts_are_refused(self):
        _, fixture = self.started()
        for goals, pens in (((1, 1), (3, 3)),            # a shoot-out cannot end level
                            ((2, 1), (4, 3)),            # no shoot-out unless the match was level
                            ((1, 1), (3, None)),         # needs both numbers
                            ((None, None), (3, 2))):     # no score at all
            payload = {"home_goals": goals[0], "away_goals": goals[1],
                       "home_pens": pens[0], "away_pens": pens[1]}
            response = self.call("patch", f"/api/manage/fixtures/{fixture.id}/result/", self.owner(), payload)
            self.assertEqual(response.status_code, 400, payload)
        fixture.refresh_from_db()
        self.assertIsNone(fixture.home_goals)

    def test_shootouts_do_not_exist_in_leagues(self):
        response = self.call("patch", f"/api/manage/fixtures/{self.fixture.id}/result/", self.referee(),
                             {"home_goals": 1, "away_goals": 1, "home_pens": 3, "away_pens": 2})
        self.assertEqual(response.status_code, 400)
        draw = self.score(self.fixture, 1, 1, user=self.referee())
        self.assertEqual(draw.status_code, 200)   # a level league match is fine

    def test_changing_the_score_clears_the_shootout(self):
        _, fixture = self.started()
        self.score(fixture, 0, 0, home_pens=5, away_pens=4)
        response = self.score(fixture, 1, 0)
        self.assertEqual(response.status_code, 200)
        fixture.refresh_from_db()
        self.assertIsNone(fixture.home_pens)
        cleared = self.score(fixture, None, None)
        self.assertEqual(cleared.json()["status"], "scheduled")

    def test_database_refuses_an_impossible_shootout(self):
        _, fixture = self.started()
        for bad in ({"home_goals": 2, "away_goals": 1, "home_pens": 4, "away_pens": 3},   # not level
                    {"home_goals": 1, "away_goals": 1, "home_pens": 3, "away_pens": 3}):  # no winner
            Fixture.objects.filter(pk=fixture.pk).update(status="scheduled", home_goals=None, away_goals=None)
            with self.assertRaises(IntegrityError), transaction.atomic():
                Fixture.objects.filter(pk=fixture.pk).update(status="played", **bad)


class RoundLockAndUndoTests(CupCase):
    def drawn_two_rounds(self):
        competition = self.cup(4)
        self.gen(competition)
        self.play_round(competition)
        self.draw(competition)
        return competition

    def test_results_of_a_finished_round_are_frozen_once_the_next_is_drawn(self):
        competition = self.drawn_two_rounds()
        old = competition.fixtures.filter(round_number=1).first()
        self.assertEqual(self.score(old, 0, 5).status_code, 409)
        self.assertEqual(self.score(old, None, None).status_code, 409)
        old.refresh_from_db()
        self.assertEqual((old.home_goals, old.away_goals), (2, 1))
        # the newest round can still be edited
        newest = competition.fixtures.get(round_number=2)
        self.assertEqual(self.score(newest, 3, 0).status_code, 200)

    def test_undo_removes_the_latest_draw_and_unfreezes_results(self):
        competition = self.drawn_two_rounds()
        self.assertTrue(self.detail(competition)["knockout"]["can_undo"])
        self.assertEqual(self.undo(competition).status_code, 204)
        self.assertEqual(competition.fixtures.count(), 2)
        old = competition.fixtures.filter(round_number=1).first()
        self.assertEqual(self.score(old, 0, 1).status_code, 200)   # fixable again
        self.assertEqual(self.draw(competition).status_code, 201)  # and redrawable

    def test_cannot_undo_a_round_with_results_or_round_one(self):
        competition = self.drawn_two_rounds()
        final = competition.fixtures.get(round_number=2)
        self.score(final, 1, 0)
        self.assertFalse(self.detail(competition)["knockout"]["can_undo"])
        self.assertEqual(self.undo(competition).status_code, 409)
        self.assertEqual(competition.fixtures.count(), 3)

        fresh = self.cup(4, "Fresh")
        self.gen(fresh)
        self.assertEqual(self.undo(fresh).status_code, 409)
        self.assertEqual(fresh.fixtures.count(), 2)


class CupPermissionTests(CupCase):
    def test_referee_enters_results_but_cannot_draw_or_undo(self):
        competition = self.cup(4)
        self.gen(competition)
        ref = self.referee()
        fixture = self.last_round(competition)[0]
        self.assertEqual(self.score(fixture, 1, 0, user=ref).status_code, 200)
        self.play_round(competition)
        self.assertEqual(self.draw(competition, ref).status_code, 403)
        self.assertEqual(self.undo(competition, ref).status_code, 403)
        self.assertEqual(competition.fixtures.count(), 2)

    def test_county_admin_runs_a_cup_inside_their_county_only(self):
        county = self.county()
        competition = self.cup(4)
        self.assertEqual(self.gen(competition, county).status_code, 201)
        coast = self.grant("coast@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.mombasa)
        self.play_round(competition)
        self.assertEqual(self.draw(competition, coast).status_code, 404)
        self.assertEqual(self.undo(competition, coast).status_code, 404)
        self.assertEqual(self.draw(competition, county).status_code, 201)

    def test_anonymous_and_club_users_are_turned_away(self):
        competition = self.cup(4)
        self.gen(competition)
        self.play_round(competition)
        club = self.grant("club@x.test", Role.CLUB_ADMIN, club=self.club_a)
        self.assertEqual(self.draw(competition, club).status_code, 404)
        self.client.logout()
        url = f"/api/manage/competitions/{competition.id}/draw-next-round/"
        self.assertIn(self.client.post(url).status_code, (401, 403))
        self.assertEqual(competition.fixtures.count(), 2)