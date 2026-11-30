from datetime import date

from django.test import TestCase

from clubs.models import Club, Team
from federation.models import AdminUnit, Competition, League, Season
from organisations.models import Organisation

from .models import Fixture
from .standings import compute_standings


class StandingsTests(TestCase):
    def setUp(self):
        org = Organisation.objects.create(
            name="Test Org", slug="test-org", kind=Organisation.Kind.FEDERATION
        )
        unit = AdminUnit.objects.create(
            organisation=org, name="Test Sub-County", level=AdminUnit.Level.SUB_COUNTY
        )
        league = League.objects.create(
            organisation=org, name="Test League", admin_unit=unit
        )
        season = Season.objects.create(
            league=league,
            name="2026",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 1),
        )
        self.competition = Competition.objects.create(
            organisation=org, season=season, name="Test Division"
        )

        self.teams = {}
        for name in "ABC":
            club = Club.objects.create(name=f"Club {name}")
            self.teams[name] = Team.objects.create(
                club=club,
                competition=self.competition,
                status=Team.Status.APPROVED,
            )

    def play(self, round_number, home, away, home_goals, away_goals):
        return Fixture.objects.create(
            competition=self.competition,
            round_number=round_number,
            home_team=self.teams[home],
            away_team=self.teams[away],
            home_goals=home_goals,
            away_goals=away_goals,
        )

    def load_results(self):
        self.play(1, "A", "B", 2, 0)
        self.play(2, "B", "C", 1, 1)
        self.play(3, "A", "C", 3, 0)

    def test_overall_table(self):
        self.load_results()
        rows = compute_standings(self.competition)

        self.assertEqual([r["team"] for r in rows], ["Club A", "Club B", "Club C"])

        a, b, c = rows
        self.assertEqual(
            (a["played"], a["won"], a["goals_for"], a["goals_against"], a["points"]),
            (2, 2, 5, 0, 6),
        )
        self.assertEqual(
            (b["played"], b["drawn"], b["lost"], b["goal_difference"], b["points"]),
            (2, 1, 1, -2, 1),
        )
        self.assertEqual((c["goal_difference"], c["points"]), (-3, 1))
        self.assertEqual([r["position"] for r in rows], [1, 2, 3])

    def test_home_view_only_counts_home_matches(self):
        self.load_results()
        rows = {r["team"]: r for r in compute_standings(self.competition, "home")}

        self.assertEqual(rows["Club A"]["played"], 2)
        self.assertEqual(rows["Club A"]["points"], 6)
        self.assertEqual(rows["Club B"]["played"], 1)
        self.assertEqual(rows["Club B"]["points"], 1)
        self.assertEqual(rows["Club C"]["played"], 0)

    def test_unplayed_fixtures_are_ignored(self):
        self.load_results()
        Fixture.objects.create(
            competition=self.competition,
            round_number=4,
            home_team=self.teams["C"],
            away_team=self.teams["A"],
        )
        rows = {r["team"]: r for r in compute_standings(self.competition)}
        self.assertEqual(rows["Club A"]["played"], 2)
        self.assertEqual(rows["Club C"]["played"], 2)

    def test_teams_with_no_matches_still_appear(self):
        rows = compute_standings(self.competition)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r["played"] == 0 and r["points"] == 0 for r in rows))

    def test_form_shows_most_recent_last(self):
        self.load_results()
        rows = {r["team"]: r for r in compute_standings(self.competition)}
        self.assertEqual(rows["Club C"]["form"], ["D", "L"])