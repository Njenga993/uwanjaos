from accounts.models import Membership
from clubs.models import Player, PlayerRegistration, SquadMember
from matches.models import Fixture, MatchEvent

from .test_knockout_api import CupCase

Role = Membership.Role


class EventsCase(CupCase):
    def setUp(self):
        self.competition = self.cup(4, "Events Cup")
        self.gen(self.competition)
        self.fixtures = list(self.competition.fixtures.order_by("id"))
        self.match = self.fixtures[0]
        for fixture in self.fixtures:
            for team in (fixture.home_team, fixture.away_team):
                for number in range(1, 6):
                    SquadMember.objects.get_or_create(
                        team=team, shirt_number=number, defaults={"name": f"{team.club.name} P{number}"}
                    )

    def member(self, team, number):
        return SquadMember.objects.get(team=team, shirt_number=number)

    def home(self, number=1, fixture=None):
        return self.member((fixture or self.match).home_team, number)

    def away(self, number=1, fixture=None):
        return self.member((fixture or self.match).away_team, number)

    def event_url(self, fixture=None):
        return f"/api/manage/fixtures/{(fixture or self.match).id}/events/"

    def add(self, kind, member, minute=10, related=None, fixture=None, user=None):
        body = {"kind": kind, "member": member.id, "minute": minute}
        if related is not None:
            body["related"] = related.id
        return self.call("post", self.event_url(fixture), user or self.owner(), body)

    def full_time(self, fixture=None, user=None, **pens):
        return self.call("post", f"/api/manage/fixtures/{(fixture or self.match).id}/full-time/",
                         user or self.owner(), pens or None)

    def events(self, fixture=None, user=None):
        return self.call("get", self.event_url(fixture), user or self.owner()).json()


class GoalTests(EventsCase):
    def test_goal_with_an_assist_updates_the_live_score(self):
        response = self.add("goal", self.home(1), 23, related=self.home(2))
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertEqual(body["live_score"], {"home": 1, "away": 0})
        event = body["events"][0]
        self.assertEqual((event["kind"], event["minute"], event["side"]), ("goal", 23, "home"))
        self.assertEqual(event["related"]["id"], self.home(2).id)
        self.assertEqual(self.match.__class__.objects.get(pk=self.match.pk).status, "scheduled")

    def test_own_goal_counts_for_the_other_side(self):
        body = self.add("own_goal", self.home(3), 40).json()
        self.assertEqual(body["live_score"], {"home": 0, "away": 1})
        self.assertEqual(body["events"][0]["side"], "home")  # the player is a home player

    def test_score_counts_every_goal(self):
        self.add("goal", self.home(1), 5)
        self.add("goal", self.home(2), 50)
        self.add("goal", self.away(1), 60)
        self.add("own_goal", self.away(2), 70)
        self.assertEqual(self.events()["live_score"], {"home": 3, "away": 1})

    def test_events_come_back_in_minute_order(self):
        self.add("goal", self.home(1), 80)
        self.add("yellow", self.away(1), 12)
        self.assertEqual([e["minute"] for e in self.events()["events"]], [12, 80])

    def test_goal_validation(self):
        for body in (
            {"kind": "banana", "member": self.home().id, "minute": 5},
            {"kind": "goal", "member": self.home().id, "minute": 0},
            {"kind": "goal", "member": self.home().id, "minute": 131},
            {"kind": "goal", "member": self.home().id, "minute": "abc"},
            {"kind": "goal", "member": self.home().id},
            {"kind": "goal", "member": 99999, "minute": 5},
            {"kind": "goal", "minute": 5},
            {"kind": "goal", "member": self.home().id, "minute": 5, "related": self.away().id},  # assist from the other team
            {"kind": "goal", "member": self.home().id, "minute": 5, "related": self.home().id},   # self-assist
            {"kind": "goal", "member": self.home().id, "minute": 5, "related": 99999},
            {"kind": "own_goal", "member": self.home().id, "minute": 5, "related": self.home(2).id},
        ):
            response = self.call("post", self.event_url(), self.owner(), body)
            self.assertEqual(response.status_code, 400, body)
        self.assertFalse(MatchEvent.objects.exists())

    def test_player_from_another_match_is_refused(self):
        outsider = self.member(self.fixtures[1].home_team, 1)
        self.assertEqual(self.add("goal", outsider).status_code, 400)

    def test_minute_may_be_sent_as_text(self):
        response = self.call("post", self.event_url(), self.owner(),
                             {"kind": "goal", "member": str(self.home().id), "minute": "17"})
        self.assertEqual(response.status_code, 201)

    def test_delete_a_goal(self):
        self.add("goal", self.home(1), 5)
        event = MatchEvent.objects.get()
        self.assertEqual(self.call("delete", f"/api/manage/events/{event.id}/", self.owner()).status_code, 204)
        self.assertEqual(self.events()["live_score"], {"home": 0, "away": 0})


class CardTests(EventsCase):
    def test_two_yellows_then_no_more(self):
        player = self.home()
        self.assertEqual(self.add("yellow", player, 10).status_code, 201)
        self.assertEqual(self.add("yellow", player, 50).status_code, 201)
        self.assertEqual(self.add("yellow", player, 60).status_code, 400)
        self.assertEqual(self.add("red", player, 70).status_code, 400)

    def test_red_card_is_final(self):
        player = self.home()
        self.assertEqual(self.add("red", player, 30).status_code, 201)
        self.assertEqual(self.add("red", player, 31).status_code, 400)
        self.assertEqual(self.add("yellow", player, 32).status_code, 400)

    def test_card_cannot_have_a_second_player(self):
        self.assertEqual(self.add("yellow", self.home(1), 5, related=self.home(2)).status_code, 400)

    def test_cards_do_not_change_the_score(self):
        self.add("red", self.home(), 5)
        self.assertEqual(self.events()["live_score"], {"home": 0, "away": 0})


class SubstitutionTests(EventsCase):
    def test_valid_substitution(self):
        response = self.add("sub", self.home(1), 60, related=self.home(5))
        self.assertEqual(response.status_code, 201, response.content)
        event = response.json()["events"][0]
        self.assertEqual((event["member"]["id"], event["related"]["id"]), (self.home(1).id, self.home(5).id))

    def test_needs_the_player_coming_on(self):
        self.assertEqual(self.add("sub", self.home(1), 60).status_code, 400)

    def test_same_team_and_different_players(self):
        self.assertEqual(self.add("sub", self.home(1), 60, related=self.away(1)).status_code, 400)
        self.assertEqual(self.add("sub", self.home(1), 60, related=self.home(1)).status_code, 400)

    def test_sent_off_players_cannot_be_substituted(self):
        self.add("red", self.home(1), 30)
        self.assertEqual(self.add("sub", self.home(1), 60, related=self.home(5)).status_code, 400)
        self.assertEqual(self.add("sub", self.home(2), 60, related=self.home(1)).status_code, 400)

    def test_nobody_goes_off_or_comes_on_twice(self):
        self.add("sub", self.home(1), 60, related=self.home(5))
        self.assertEqual(self.add("sub", self.home(1), 70, related=self.home(4)).status_code, 400)   # off twice
        self.assertEqual(self.add("sub", self.home(2), 70, related=self.home(5)).status_code, 400)   # on twice
        self.assertEqual(self.add("sub", self.home(5), 80, related=self.home(4)).status_code, 400)   # the sub goes off
        self.assertEqual(self.add("sub", self.home(2), 70, related=self.home(1)).status_code, 400)   # comes back on

    def test_substitutions_do_not_change_the_score(self):
        self.add("sub", self.home(1), 60, related=self.home(5))
        self.assertEqual(self.events()["live_score"], {"home": 0, "away": 0})


class FullTimeTests(EventsCase):
    def test_full_time_takes_the_score_from_the_goals(self):
        self.add("goal", self.home(1), 5)
        self.add("goal", self.home(2), 50)
        self.add("goal", self.away(1), 60)
        response = self.full_time()
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual((body["home_goals"], body["away_goals"], body["status"]), (2, 1, "played"))
        fixture = Fixture.objects.get(pk=self.match.pk)
        self.assertEqual((fixture.home_goals, fixture.away_goals, fixture.status), (2, 1, "played"))

    def test_second_full_time_is_refused(self):
        self.add("goal", self.home(1), 5)
        self.full_time()
        self.assertEqual(self.full_time().status_code, 409)

    def test_knockout_match_cannot_finish_level(self):
        self.assertEqual(self.full_time().status_code, 400)          # 0-0 in a cup
        self.assertEqual(Fixture.objects.get(pk=self.match.pk).status, "scheduled")
        self.add("goal", self.home(1), 5)
        self.add("goal", self.away(1), 6)
        self.assertEqual(self.full_time().status_code, 400)          # 1-1 and no shoot-out

    def test_knockout_shootout_with_full_time(self):
        self.add("goal", self.home(1), 5)
        self.add("goal", self.away(1), 6)
        response = self.full_time(home_pens=3, away_pens=4)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual((response.json()["home_pens"], response.json()["away_pens"]), (3, 4))

    def test_shootout_only_when_level_or_valid(self):
        self.add("goal", self.home(1), 5)
        self.assertEqual(self.full_time(home_pens=3, away_pens=4).status_code, 400)   # not level
        self.add("goal", self.away(1), 6)
        self.assertEqual(self.full_time(home_pens=3, away_pens=3).status_code, 400)   # no winner
        self.assertEqual(self.full_time(home_pens=3).status_code, 400)                # one side only
        self.assertEqual(self.full_time(home_pens="x", away_pens=3).status_code, 400)

    def test_league_match_can_end_goalless(self):
        league = self.league_comp("Events League", teams=4)
        self.gen(league)
        fixture = league.fixtures.first()
        response = self.full_time(fixture)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual((response.json()["home_goals"], response.json()["away_goals"]), (0, 0))

    def test_group_stage_match_full_time(self):
        groups = self.groups_competition()
        fixture = groups.fixtures.first()
        self.assertEqual(self.full_time(fixture).status_code, 200)

    def groups_competition(self):
        from federation.models import Competition

        competition = self.league_comp("Events Groups", teams=6)
        competition.format = Competition.Format.GROUPS_KNOCKOUT
        competition.save()
        self.gen(competition)
        return competition


class FreezeAndReopenTests(EventsCase):
    def finished(self):
        self.add("goal", self.home(1), 5)
        self.full_time()

    def test_goals_are_locked_after_full_time(self):
        self.finished()
        self.assertEqual(self.add("goal", self.home(2), 9).status_code, 409)
        self.assertEqual(self.add("own_goal", self.home(2), 9).status_code, 409)
        event = MatchEvent.objects.get(kind="goal")
        self.assertEqual(self.call("delete", f"/api/manage/events/{event.id}/", self.owner()).status_code, 409)
        self.assertFalse(self.events()["goals_open"])

    def test_cards_and_substitutions_are_allowed_after_full_time(self):
        self.finished()
        self.assertEqual(self.add("yellow", self.away(1), 88).status_code, 201)
        self.assertEqual(self.add("sub", self.home(1), 89, related=self.home(5)).status_code, 201)

    def test_reopen_then_correct_then_full_time_again(self):
        self.finished()
        reopened = self.score(self.match, None, None)
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(reopened.json()["status"], "scheduled")
        self.assertEqual(self.add("goal", self.home(2), 70).status_code, 201)
        response = self.full_time()
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual((response.json()["home_goals"], response.json()["away_goals"]), (2, 0))

    def test_cannot_reopen_after_the_next_round_is_drawn(self):
        for fixture in self.fixtures:
            self.add("goal", self.home(1, fixture), 5, fixture=fixture)
            self.assertEqual(self.full_time(fixture).status_code, 200)
        self.assertEqual(self.draw(self.competition).status_code, 201)
        self.assertEqual(self.score(self.match, None, None).status_code, 409)
        self.assertEqual(self.add("goal", self.home(2), 9).status_code, 409)


class TypedScoreConsistencyTests(EventsCase):
    def test_typed_score_must_match_the_goals_listed(self):
        self.add("goal", self.home(1), 5)
        mismatch = self.score(self.match, 3, 0)
        self.assertEqual(mismatch.status_code, 400)
        self.assertIn("1-0", mismatch.json()["detail"])
        self.assertEqual(self.score(self.match, 1, 0).status_code, 200)

    def test_typed_score_still_works_without_events(self):
        self.assertEqual(self.score(self.match, 2, 1).status_code, 200)

    def test_clearing_a_result_is_always_allowed(self):
        self.add("goal", self.home(1), 5)
        self.score(self.match, 1, 0)
        self.assertEqual(self.score(self.match, None, None).status_code, 200)

    def test_cards_alone_do_not_constrain_the_typed_score(self):
        self.add("yellow", self.home(1), 5)
        self.assertEqual(self.score(self.match, 4, 4, home_pens=5, away_pens=4).status_code, 200)


class LeagueSquadTests(EventsCase):
    def setUp(self):
        super().setUp()
        self.league = self.league_comp("Reg League", teams=4)
        self.gen(self.league)
        self.lmatch = self.league.fixtures.first()

    def register(self, team, name, id_number, approved=True):
        player = Player.objects.create(
            club=team.club, first_name=name, last_name="Test", date_of_birth="2000-01-01",
            id_type="national_id", id_number=id_number, photo="players/x.png",
        )
        PlayerRegistration.objects.create(
            player=player, team=team,
            status="approved" if approved else "pending",
            card_number="UOS-1" if approved else "",
        )
        return player

    def test_approved_registrations_are_the_squad(self):
        self.register(self.lmatch.home_team, "Alice", "11111111")
        self.register(self.lmatch.home_team, "Pending", "22222222", approved=False)
        squads = self.events(self.lmatch)["squads"]
        self.assertEqual([m["name"] for m in squads["home"]], ["Alice Test"])
        self.assertEqual(squads["away"], [])

    def test_league_goal_by_a_registered_player(self):
        player = self.register(self.lmatch.home_team, "Alice", "11111111")
        self.events(self.lmatch)                        # opening the match builds the squad
        member = SquadMember.objects.get(player=player)
        response = self.add("goal", member, 33, fixture=self.lmatch)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["events"][0]["member"]["player_id"], player.id)
        self.assertEqual(self.full_time(self.lmatch).json()["home_goals"], 1)

    def test_withdrawn_player_leaves_the_squad_but_keeps_their_goals(self):
        player = self.register(self.lmatch.home_team, "Alice", "11111111")
        self.events(self.lmatch)                        # syncs the squad
        member = SquadMember.objects.get(player=player)
        self.add("goal", member, 33, fixture=self.lmatch)
        PlayerRegistration.objects.filter(player=player).update(status="withdrawn")
        squads = self.events(self.lmatch)["squads"]
        self.assertEqual(squads["home"], [])
        self.assertEqual(len(self.events(self.lmatch)["events"]), 1)     # the goal stays
        self.assertEqual(self.add("yellow", member, 50, fixture=self.lmatch).status_code, 400)
        member.refresh_from_db()
        self.assertFalse(member.active)

    def test_a_re_registered_player_comes_back(self):
        player = self.register(self.lmatch.home_team, "Alice", "11111111")
        self.events(self.lmatch)
        PlayerRegistration.objects.filter(player=player).update(status="withdrawn")
        self.events(self.lmatch)
        PlayerRegistration.objects.filter(player=player).update(status="approved", card_number="UOS-2")
        self.assertEqual(len(self.events(self.lmatch)["squads"]["home"]), 1)
        self.assertEqual(SquadMember.objects.filter(player=player).count(), 1)


class TournamentSquadProtectionTests(EventsCase):
    def test_a_squad_member_with_events_cannot_be_removed_from_the_list(self):
        team = self.match.home_team
        scorer = self.home(1)
        self.add("goal", scorer, 5)
        club_admin = self.grant("sq@x.test", Role.CLUB_ADMIN, club=team.club)
        self.client.force_login(club_admin)
        url = f"/api/clubs/{team.club_id}/entries/{team.id}/squad/"
        keep_others = {"players": [{"shirt_number": n, "name": f"P{n}"} for n in (2, 3)]}
        self.assertEqual(self.client.put(url, data=keep_others, content_type="application/json").status_code, 409)
        self.assertTrue(SquadMember.objects.filter(pk=scorer.pk).exists())
        with_scorer = {"players": [{"shirt_number": n, "name": f"P{n}"} for n in (1, 2)]}
        self.assertEqual(self.client.put(url, data=with_scorer, content_type="application/json").status_code, 200)


class EventPermissionTests(EventsCase):
    def test_referee_can_add_events_and_full_time(self):
        ref = self.referee()
        self.assertEqual(self.add("goal", self.home(1), 5, user=ref).status_code, 201)
        self.assertEqual(self.full_time(user=ref).status_code, 200)
        event = MatchEvent.objects.create(fixture=self.fixtures[1], kind="yellow", minute=3,
                                          member=self.home(1, self.fixtures[1]))
        self.assertEqual(self.call("delete", f"/api/manage/events/{event.id}/", ref).status_code, 204)

    def test_users_outside_the_unit_get_404(self):
        mombasa = self.grant("mom@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.mombasa)
        self.assertEqual(self.call("get", self.event_url(), mombasa).status_code, 404)
        self.assertEqual(self.add("goal", self.home(1), 5, user=mombasa).status_code, 404)
        self.assertEqual(self.full_time(user=mombasa).status_code, 404)

    def test_club_managers_cannot_enter_events(self):
        manager = self.grant("cm@x.test", Role.CLUB_ADMIN, club=self.match.home_team.club)
        self.assertEqual(self.add("goal", self.home(1), 5, user=manager).status_code, 404)
        self.assertEqual(self.full_time(user=manager).status_code, 404)

    def test_anonymous_is_refused(self):
        self.client.logout()
        self.assertIn(self.client.get(self.event_url()).status_code, (401, 403))
        self.assertIn(self.client.post(self.event_url(), {}).status_code, (401, 403))

    def test_unknown_fixture_and_event(self):
        self.assertEqual(self.call("get", "/api/manage/fixtures/99999/events/", self.owner()).status_code, 404)
        self.assertEqual(self.call("delete", "/api/manage/events/99999/", self.owner()).status_code, 404)


class WalkoverTests(EventsCase):
    def walkover(self, winner, fixture=None, user=None):
        return self.call("post", f"/api/manage/fixtures/{(fixture or self.match).id}/walkover/",
                         user or self.owner(), {"winner": winner})

    def test_home_walkover_is_a_2_0_win(self):
        response = self.walkover("home")
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual((body["home_goals"], body["away_goals"], body["status"], body["walkover"]),
                         (2, 0, "played", "home"))

    def test_away_walkover(self):
        body = self.walkover("away").json()
        self.assertEqual((body["home_goals"], body["away_goals"], body["walkover"]), (0, 2, "away"))

    def test_winner_must_be_chosen(self):
        self.assertEqual(self.walkover("both").status_code, 400)
        self.assertEqual(self.call("post", f"/api/manage/fixtures/{self.match.id}/walkover/",
                                   self.owner(), {}).status_code, 400)

    def test_cannot_overwrite_a_played_match(self):
        self.walkover("home")
        self.assertEqual(self.walkover("away").status_code, 409)

    def test_refused_when_events_exist(self):
        self.add("yellow", self.home(1), 5)
        self.assertEqual(self.walkover("home").status_code, 409)

    def test_walkover_advances_the_winner_in_a_cup(self):
        for fixture in self.fixtures:
            self.assertEqual(self.walkover("away", fixture).status_code, 200)
        self.assertEqual(self.draw(self.competition).status_code, 201)

    def test_reopen_clears_the_walkover(self):
        self.walkover("home")
        body = self.score(self.match, None, None).json()
        self.assertEqual((body["status"], body["walkover"]), ("scheduled", ""))
        self.assertEqual(Fixture.objects.get(pk=self.match.pk).walkover, "")

    def test_typed_score_replaces_the_walkover(self):
        self.walkover("home")
        body = self.score(self.match, 3, 1).json()
        self.assertEqual((body["home_goals"], body["walkover"]), (3, ""))

    def test_goals_are_locked_on_a_walkover(self):
        self.walkover("home")
        self.assertEqual(self.add("goal", self.home(1), 5).status_code, 409)

    def test_walkover_counts_as_a_win_in_the_group_table(self):
        from matches.groups import group_tables

        competition = self.league_comp("WO Groups", teams=6)
        from federation.models import Competition
        competition.format = Competition.Format.GROUPS_KNOCKOUT
        competition.save()
        self.gen(competition)
        fixture = competition.fixtures.first()
        self.assertEqual(self.walkover("home", fixture).status_code, 200)
        rows = [r for g in group_tables(competition)["groups"] for r in g["rows"]]
        winner = next(r for r in rows if r["team_id"] == fixture.home_team_id)
        loser = next(r for r in rows if r["team_id"] == fixture.away_team_id)
        self.assertEqual((winner["points"], winner["goals_for"], winner["won"]), (3, 2, 1))
        self.assertEqual((loser["points"], loser["goals_against"], loser["lost"]), (0, 2, 1))

    def test_permissions(self):
        mombasa = self.grant("wo@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.mombasa)
        self.assertEqual(self.walkover("home", user=mombasa).status_code, 404)
        manager = self.grant("wom@x.test", Role.CLUB_ADMIN, club=self.match.home_team.club)
        self.assertEqual(self.walkover("home", user=manager).status_code, 404)
        self.assertEqual(self.walkover("home", user=self.referee()).status_code, 200)


class MatchReportTests(EventsCase):
    def report(self, fixture=None):
        self.client.logout()
        return self.client.get(f"/api/fixtures/{(fixture or self.match).id}/report/")

    def test_report_is_public_once_played(self):
        self.add("goal", self.home(1), 12, related=self.home(2))
        self.add("yellow", self.away(1), 30)
        self.full_time()
        response = self.report()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual((body["fixture"]["home_goals"], body["fixture"]["away_goals"]), (1, 0))
        self.assertEqual([e["kind"] for e in body["events"]], ["goal", "yellow"])
        self.assertEqual(body["events"][0]["related"], self.home(2).name)
        self.assertEqual(body["events"][0]["side"], "home")

    def test_no_report_before_the_match_is_played(self):
        self.assertEqual(self.report().status_code, 404)
        self.assertEqual(self.client.get("/api/fixtures/99999/report/").status_code, 404)

    def test_walkover_report_has_no_events(self):
        self.call("post", f"/api/manage/fixtures/{self.match.id}/walkover/", self.owner(), {"winner": "home"})
        body = self.report().json()
        self.assertEqual(body["events"], [])
        self.assertEqual(body["fixture"]["walkover"], "home")


class PublicStatsTests(EventsCase):
    def scorers(self):
        self.client.logout()
        return self.client.get(f"/api/competitions/{self.competition.id}/top-scorers/")

    def test_top_scorers_ranked_and_public(self):
        self.add("goal", self.home(1), 5, related=self.home(2))
        self.add("goal", self.home(1), 50)
        self.add("goal", self.away(1), 60)
        self.add("own_goal", self.away(2), 70)          # own goals never credit the player
        self.add("yellow", self.home(1), 80)
        self.full_time()
        response = self.scorers()
        self.assertEqual(response.status_code, 200)
        rows = response.json()["scorers"]
        self.assertEqual([(r["name"], r["goals"], r["rank"]) for r in rows],
                         [(self.home(1).name, 2, 1), (self.away(1).name, 1, 2)])
        self.assertEqual(rows[0]["yellow"], 1)
        assisted = self.client.get(f"/api/players/{self.home(2).id}/profile/").json()
        self.assertEqual(assisted["totals"]["assists"], 1)

    def test_ties_share_a_rank(self):
        self.add("goal", self.home(1), 5)
        self.add("goal", self.away(1), 6)
        self.full_time(home_pens=3, away_pens=1)
        ranks = [r["rank"] for r in self.scorers().json()["scorers"]]
        self.assertEqual(ranks, [1, 1])

    def test_only_played_matches_count(self):
        self.add("goal", self.home(1), 5)               # match not at full time yet
        self.assertEqual(self.scorers().json()["scorers"], [])

    def test_profile_totals_and_privacy(self):
        player = Player.objects.create(
            club=self.match.home_team.club, first_name="Kid", last_name="Junior",
            date_of_birth="2015-01-01", id_type="birth_certificate", id_number="BC1",
            photo="players/x.png", position="FW",
        )
        member = SquadMember.objects.create(team=self.match.home_team, name="Kid Junior", player=player)
        self.add("goal", member, 9)
        self.full_time()
        self.client.logout()
        body = self.client.get(f"/api/players/{member.id}/profile/").json()
        self.assertEqual(body["totals"]["goals"], 1)
        self.assertIsNone(body["photo"])               # under 18: no photo
        self.assertIsNone(body["age"])
        self.assertNotIn("id_number", body)
        self.assertEqual(body["recent"][0]["kind"], "goal")

    def test_adult_profile_shows_photo_and_age(self):
        player = Player.objects.create(
            club=self.match.home_team.club, first_name="Adult", last_name="Player",
            date_of_birth="1995-01-01", id_type="national_id", id_number="N1",
            photo="players/y.png", position="MF",
        )
        member = SquadMember.objects.create(team=self.match.home_team, name="Adult Player", player=player)
        self.client.logout()
        body = self.client.get(f"/api/players/{member.id}/profile/").json()
        self.assertTrue(body["photo"].endswith("players/y.png"))
        self.assertGreaterEqual(body["age"], 30)
        self.assertEqual(body["position"], "Midfielder")

    def test_unknown_ids_are_404(self):
        self.assertEqual(self.client.get("/api/players/99999/profile/").status_code, 404)
        self.assertEqual(self.client.get("/api/competitions/99999/top-scorers/").status_code, 404)
