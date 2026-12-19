from datetime import datetime, timezone

from matches.models import Fixture
from matches.team_analytics import compute_team_analytics

from .test_fairplay_form import StatsCase


class TeamAnalyticsTests(StatsCase):
    def setUp(self):
        super().setUp()
        self.competition.fixtures.all().delete()
        teams = list(self.competition.teams.order_by("id"))
        self.t, self.o, self.x = teams[0], teams[1], teams[2]
        self.day = 0

    def play(self, home, away, hg, ag, status="played"):
        self.day += 1
        return Fixture.objects.create(
            competition=self.competition, round_number=self.day, home_team=home, away_team=away,
            kickoff=datetime(2026, 3, self.day, 13, 0, tzinfo=timezone.utc), status=status,
            home_goals=hg if status == "played" else None, away_goals=ag if status == "played" else None,
        )

    def analytics(self, team=None):
        team = team or self.t
        fixtures = Fixture.objects.filter(competition=self.competition).select_related("home_team__club", "away_team__club")
        return compute_team_analytics(team.id, list(fixtures))

    def test_home_away_overall_splits(self):
        self.play(self.t, self.o, 3, 0)   # home win, clean sheet
        self.play(self.o, self.t, 1, 1)   # away draw
        self.play(self.x, self.t, 2, 0)   # away loss, failed to score
        a = self.analytics()
        self.assertEqual((a["overall"]["played"], a["overall"]["won"], a["overall"]["drawn"], a["overall"]["lost"]), (3, 1, 1, 1))
        self.assertEqual((a["home"]["played"], a["home"]["points"], a["home"]["goals_for"]), (1, 3, 3))
        self.assertEqual((a["away"]["played"], a["away"]["points"], a["away"]["goals_against"]), (2, 1, 3))
        self.assertEqual(a["overall"]["points"], a["home"]["points"] + a["away"]["points"])
        self.assertEqual(a["overall"]["goal_difference"], 4 - 3)
        self.assertEqual((a["overall"]["avg_for"], a["overall"]["avg_against"], a["overall"]["points_per_game"]), (1.33, 1.0, 1.33))

    def test_clean_sheets_and_failed_to_score(self):
        self.play(self.t, self.o, 1, 0)
        self.play(self.o, self.t, 0, 0)   # clean sheet AND failed to score
        self.play(self.t, self.x, 0, 2)
        self.play(self.t, self.o, 3, 1)   # conceded one: not a clean sheet
        a = self.analytics()
        self.assertEqual(a["overall"]["clean_sheets"], 2)
        self.assertEqual(a["overall"]["failed_to_score"], 2)
        self.assertEqual(a["home"]["clean_sheets"], 1)
        self.assertEqual(a["away"]["clean_sheets"], 1)

    def test_unplayed_matches_are_ignored(self):
        self.play(self.t, self.o, 1, 0)
        self.play(self.t, self.x, None, None, status="scheduled")
        self.assertEqual(self.analytics()["overall"]["played"], 1)

    def test_no_matches_gives_zeros_and_no_streak(self):
        a = self.analytics()
        self.assertEqual(a["overall"]["played"], 0)
        self.assertEqual(a["overall"]["avg_for"], 0)
        self.assertIsNone(a["streaks"]["current"])
        self.assertIsNone(a["biggest_win"])
        self.assertIsNone(a["biggest_defeat"])

    def test_streaks_follow_kickoff_order(self):
        for hg, ag in [(1, 0), (2, 0), (1, 1), (0, 1), (0, 2), (0, 3)]:   # W W D L L L
            self.play(self.t, self.o, hg, ag)
        s = self.analytics()["streaks"]
        self.assertEqual(s["current"], {"result": "L", "length": 3})
        self.assertEqual(s["longest_win"], 2)
        self.assertEqual(s["longest_unbeaten"], 3)
        self.assertEqual(s["longest_winless"], 4)   # D L L L

    def test_biggest_win_and_defeat_name_the_opponent(self):
        self.play(self.t, self.o, 2, 1)
        self.play(self.x, self.t, 0, 4)    # away win by 4
        self.play(self.o, self.t, 3, 0)    # away defeat by 3
        a = self.analytics()
        self.assertEqual((a["biggest_win"]["scored"], a["biggest_win"]["conceded"], a["biggest_win"]["venue"]), (4, 0, "away"))
        self.assertEqual(a["biggest_win"]["opponent_id"], self.x.id)
        self.assertEqual((a["biggest_defeat"]["scored"], a["biggest_defeat"]["conceded"]), (0, 3))
        self.assertEqual(a["biggest_defeat"]["opponent"], self.o.club.name)

    def test_totals_agree_with_the_league_table(self):
        from matches.standings import compute_standings

        self.play(self.t, self.o, 2, 2)
        self.play(self.x, self.t, 1, 3)
        self.play(self.t, self.x, 0, 1)
        row = next(r for r in compute_standings(self.competition) if r["team_id"] == self.t.id)
        a = self.analytics()["overall"]
        for key in ("played", "won", "drawn", "lost", "goals_for", "goals_against", "points"):
            self.assertEqual(a[key], row[key], key)

    def test_public_team_endpoint_includes_analytics(self):
        self.play(self.t, self.o, 1, 0)
        body = self.client.get(f"/api/teams/{self.t.id}/public/").json()
        self.assertEqual(body["analytics"]["overall"]["clean_sheets"], 1)
        self.assertEqual(body["analytics"]["streaks"]["current"], {"result": "W", "length": 1})
