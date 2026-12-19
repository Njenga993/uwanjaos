from clubs.models import Team
from matches.models import Fixture

from .test_events_api import EventsCase


class StatsCase(EventsCase):
    def finish(self, fixture, home_goals=0, away_goals=0, cards=()):
        """Record goals/cards through the API, then full time."""
        for i in range(home_goals):
            self.add("goal", self.home(1, fixture), 10 + i, fixture=fixture)
        for i in range(away_goals):
            self.add("goal", self.away(1, fixture), 50 + i, fixture=fixture)
        for kind, side, number, minute in cards:
            member = self.home(number, fixture) if side == "home" else self.away(number, fixture)
            self.assertEqual(self.add(kind, member, minute, fixture=fixture).status_code, 201)
        pens = {"home_pens": 4, "away_pens": 3} if (home_goals == away_goals and fixture.stage) else {}
        self.assertEqual(self.full_time(fixture, **pens).status_code, 200)

    def get(self, name, **params):
        return self.client.get(f"/api/competitions/{self.competition.id}/{name}/", params)


class FairplayTests(StatsCase):
    def test_cards_are_counted_per_team_and_player(self):
        self.finish(self.match, 1, 0, cards=[("yellow", "home", 2, 20), ("yellow", "away", 3, 30), ("red", "away", 3, 70)])
        body = self.get("fairplay").json()
        by_team = {t["team_id"]: t for t in body["teams"]}
        home, away = by_team[self.match.home_team_id], by_team[self.match.away_team_id]
        self.assertEqual((home["yellow"], home["red"], home["points"]), (1, 0, 1))
        self.assertEqual((away["yellow"], away["red"], away["points"]), (1, 1, 4))
        self.assertEqual(body["rule"], {"yellow": 1, "red": 3})
        top = body["players"][0]
        self.assertEqual(top["member_id"], self.away(3, self.match).id)
        self.assertEqual((top["yellow"], top["red"], top["points"]), (1, 1, 4))

    def test_cleanest_team_is_listed_first_and_every_team_appears(self):
        self.finish(self.match, 1, 0, cards=[("red", "home", 1, 80)])
        body = self.get("fairplay").json()
        self.assertEqual(len(body["teams"]), 4)
        self.assertEqual(body["teams"][-1]["team_id"], self.match.home_team_id)
        self.assertEqual(body["teams"][0]["points"], 0)
        self.assertEqual(body["teams"][0]["rank"], 1)

    def test_cards_in_unfinished_matches_do_not_count(self):
        self.add("red", self.home(1), 30)  # match not at full time
        body = self.get("fairplay").json()
        self.assertTrue(all(t["points"] == 0 for t in body["teams"]))
        self.assertEqual(body["players"], [])

    def test_unknown_competition_is_404(self):
        self.assertEqual(self.client.get("/api/competitions/999999/fairplay/").status_code, 404)


class RecentFormTests(StatsCase):
    def setUp(self):
        super().setUp()
        self.fx = sorted(self.competition.fixtures.all(), key=lambda f: f.id)

    def row(self, body, team_id):
        return next(r for r in body["rows"] if r["team_id"] == team_id)

    def test_form_counts_wins_draws_and_losses(self):
        m = self.fx[0]
        self.finish(m, 2, 1)
        body = self.get("recent-form", n=5).json()
        home, away = self.row(body, m.home_team_id), self.row(body, m.away_team_id)
        self.assertEqual((home["played"], home["won"], home["points"], home["form"]), (1, 1, 3, ["W"]))
        self.assertEqual((away["lost"], away["goals_for"], away["goals_against"], away["points"]), (1, 1, 2, 0))
        self.assertEqual(home["position"], 1)
        self.assertEqual(body["window"], 5)

    def extra(self, home, away, home_goals, away_goals, day):
        from datetime import datetime, timezone

        return Fixture.objects.create(
            competition=self.competition, round_number=9, home_team=home, away_team=away,
            kickoff=datetime(2026, 3, day, 13, 0, tzinfo=timezone.utc), status="played",
            home_goals=home_goals, away_goals=away_goals,
        )

    def test_untouched_teams_have_zeros_and_come_last(self):
        a, b = self.fx[0].home_team, self.fx[0].away_team
        self.extra(a, b, 1, 0, 1)
        body = self.get("recent-form").json()
        self.assertEqual(len(body["rows"]), 4)
        self.assertEqual(body["rows"][0]["team_id"], a.id)
        self.assertEqual(body["rows"][-1]["team_id"], b.id)  # lost, so below the teams on 0 played
        untouched = [r for r in body["rows"] if r["played"] == 0]
        self.assertEqual(len(untouched), 2)

    def test_window_only_looks_at_the_last_matches(self):
        t, o = self.fx[0].home_team, self.fx[0].away_team
        self.extra(t, o, 0, 1, 1)   # L
        self.extra(o, t, 0, 2, 2)   # W (away)
        self.extra(t, o, 1, 1, 3)   # D
        self.extra(t, o, 3, 0, 4)   # W
        self.assertEqual(self.row(self.get("recent-form", n=7).json(), t.id)["form"], ["L", "W", "D", "W"])
        short = self.row(self.get("recent-form", n=3).json(), t.id)
        self.assertEqual(short["form"], ["W", "D", "W"])
        self.assertEqual((short["played"], short["points"], short["goals_for"], short["goals_against"]), (3, 7, 6, 1))
        self.assertEqual(short["goal_difference"], 5)

    def test_matches_are_ordered_by_kickoff_not_by_when_they_were_entered(self):
        t, o = self.fx[0].home_team, self.fx[0].away_team
        self.extra(t, o, 2, 0, 20)  # newest, entered first: W
        self.extra(t, o, 0, 2, 10)  # older, entered later: L
        self.assertEqual(self.row(self.get("recent-form", n=5).json(), t.id)["form"], ["L", "W"])

    def test_bad_window_falls_back_to_default(self):
        for bad in ("2", "abc", "99"):
            self.assertEqual(self.get("recent-form", n=bad).json()["window"], 5)
        self.assertEqual(self.get("recent-form", n=3).json()["window"], 3)

    def test_unapproved_teams_are_left_out(self):
        team = self.fx[0].home_team
        team.status = Team.Status.PENDING
        team.save()
        body = self.get("recent-form").json()
        self.assertFalse(any(r["team_id"] == team.id for r in body["rows"]))
