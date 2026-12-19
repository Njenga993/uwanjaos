from matches.standings import compute_standings
from matches.team_analytics import compute_team_analytics
from matches.models import Fixture

from .test_match_preview import PreviewCase


class MovementTests(PreviewCase):
    def play_round(self, number, home, away, hg, ag):
        f = self.play(home, away, hg, ag)
        f.round_number = number
        f.save()
        return f

    def moves(self, **kw):
        return {r["team_id"]: r["movement"] for r in compute_standings(self.competition, with_movement=True, **kw)}

    def test_no_movement_until_there_are_two_rounds(self):
        self.play_round(1, self.t1, self.t2, 1, 0)
        self.assertTrue(all(m is None for m in self.moves().values()))

    def test_no_movement_key_unless_asked_for(self):
        self.play_round(1, self.t1, self.t2, 1, 0)
        self.assertNotIn("movement", compute_standings(self.competition)[0])

    def test_places_gained_and_lost_since_the_latest_round(self):
        self.play_round(1, self.t1, self.t2, 1, 0)   # t1 3pts, t2 0, t3 0
        self.play_round(2, self.t2, self.t3, 5, 0)   # t2 now 3pts, GD +4  -> top; t1 3pts GD+1 -> 2nd
        move = self.moves()
        table = {r["team_id"]: r["position"] for r in compute_standings(self.competition)}
        self.assertEqual(table[self.t2.id], 1)
        # Before round 2: t1 first on 3 pts, then the 0-pointers by goal difference (t2 lost 0-1, so last of 4).
        self.assertEqual(move[self.t2.id], 3)     # 4th -> 1st
        self.assertEqual(move[self.t1.id], -1)    # 1st -> 2nd
        self.assertEqual(table[self.t3.id], 4)    # lost 0-5: bottom
        self.assertLess(move[self.t3.id], 0)
        self.assertEqual(sum(move.values()), 0)

    def test_a_team_that_did_not_play_can_still_move(self):
        self.play_round(1, self.t1, self.t2, 1, 0)
        self.play_round(2, self.t2, self.t3, 1, 0)
        move = self.moves()
        self.assertNotEqual(move[self.t1.id], None)
        self.assertEqual(sum(v for v in move.values()), 0)   # places gained = places lost

    def test_before_round_ignores_later_rounds(self):
        self.play_round(1, self.t1, self.t2, 1, 0)
        self.play_round(2, self.t2, self.t1, 3, 0)
        rows = compute_standings(self.competition, before_round=2)
        self.assertEqual(next(r for r in rows if r["team_id"] == self.t1.id)["points"], 3)
        self.assertEqual(next(r for r in rows if r["team_id"] == self.t2.id)["played"], 1)

    def test_the_standings_api_includes_movement(self):
        self.play_round(1, self.t1, self.t2, 1, 0)
        self.play_round(2, self.t2, self.t3, 5, 0)
        rows = self.client.get(f"/api/competitions/{self.competition.id}/standings/").json()["standings"]
        self.assertTrue(all("movement" in r for r in rows))
        home_rows = self.client.get(f"/api/competitions/{self.competition.id}/standings/?view=home").json()["standings"]
        self.assertTrue(all("movement" in r for r in home_rows))


class ProgressTests(PreviewCase):
    def analytics(self, team):
        fixtures = Fixture.objects.filter(competition=self.competition).select_related("home_team__club", "away_team__club")
        return compute_team_analytics(team.id, list(fixtures))

    def test_points_build_up_match_by_match_in_kickoff_order(self):
        self.play(self.t1, self.t2, 2, 0)   # W 3
        self.play(self.t3, self.t1, 1, 1)   # D 4
        self.play(self.t2, self.t1, 3, 1)   # L 4
        self.play(self.t1, self.t3, 0, 0, played=False)
        p = self.analytics(self.t1)["progress"]
        self.assertEqual([(x["n"], x["result"], x["points"]) for x in p], [(1, "W", 3), (2, "D", 4), (3, "L", 4)])
        self.assertEqual((p[1]["venue"], p[1]["opponent"], p[1]["scored"], p[1]["conceded"]), ("away", self.t3.club.name, 1, 1))

    def test_no_matches_means_no_progress(self):
        self.assertEqual(self.analytics(self.t1)["progress"], [])

    def test_last_progress_point_matches_the_table(self):
        self.play(self.t1, self.t2, 2, 0)
        self.play(self.t3, self.t1, 4, 1)
        self.play(self.t1, self.t3, 1, 1)
        row = next(r for r in compute_standings(self.competition) if r["team_id"] == self.t1.id)
        self.assertEqual(self.analytics(self.t1)["progress"][-1]["points"], row["points"])


class TableContextTests(PreviewCase):
    def context(self, team):
        return self.client.get(f"/api/teams/{team.id}/public/").json()["table_context"]

    def test_a_window_of_rows_around_the_team_with_the_team_in_it(self):
        self.play(self.t1, self.t2, 1, 0)
        ctx = self.context(self.t2)
        self.assertIn(self.t2.id, [r["team_id"] for r in ctx])
        self.assertEqual([r["position"] for r in ctx], sorted(r["position"] for r in ctx))
        self.assertLessEqual(len(ctx), 5)
        row = ctx[0]
        for key in ("position", "team", "crest", "played", "goal_difference", "points"):
            self.assertIn(key, row)

    def test_window_slides_at_the_edges_and_never_exceeds_five(self):
        # six more approved teams so the table is longer than the window
        from clubs.models import Club, Team

        for i in range(6):
            club = Club.objects.create(name=f"Extra {i}", county="Nakuru")
            Team.objects.create(club=club, competition=self.competition, status="approved")
        for team in (self.t1, self.t3):
            ctx = self.context(team)
            self.assertEqual(len(ctx), 5)
            self.assertIn(team.id, [r["team_id"] for r in ctx])
        middle = next(r for r in compute_standings(self.competition) if r["position"] == 5)["team_id"]
        ctx = self.client.get(f"/api/teams/{middle}/public/").json()["table_context"]
        self.assertEqual([r["position"] for r in ctx], [3, 4, 5, 6, 7])   # two above, two below
        top = next(r for r in compute_standings(self.competition) if r["position"] == 1)["team_id"]
        ctx = self.client.get(f"/api/teams/{top}/public/").json()["table_context"]
        self.assertEqual([r["position"] for r in ctx], [1, 2, 3, 4, 5])
        last = compute_standings(self.competition)[-1]
        ctx = self.client.get(f"/api/teams/{last['team_id']}/public/").json()["table_context"]
        self.assertEqual(ctx[-1]["position"], last["position"])
        self.assertEqual(len(ctx), 5)
