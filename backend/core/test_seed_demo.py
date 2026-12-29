from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from clubs.models import Club, Player
from content.models import NewsPost
from federation.models import Competition
from matches.events import score_from_events
from matches.models import Fixture
from organisations.models import Organisation
from payments.models import Payment


def run(*args, allow=True):
    """The test runner turns DEBUG off, so tests pass --allow-production like a live site would."""
    out = StringIO()
    call_command("seed_demo", *(["--allow-production"] if allow else []), *args, stdout=out)
    return out.getvalue()


class SeedDemoTests(TestCase):
    def test_creates_a_consistent_league(self):
        run()
        competition = Competition.objects.get(name="Demo Premier Division")
        self.assertEqual(competition.teams.count(), 8)
        self.assertEqual(competition.fixtures.count(), 56)
        played = Fixture.objects.filter(competition=competition, status="played")
        self.assertEqual(played.count(), 32)
        self.assertEqual(Fixture.objects.filter(competition=competition, status="scheduled").count(), 24)
        # every score is exactly what its goal events add up to
        for fixture in played:
            self.assertEqual(score_from_events(fixture), (fixture.home_goals, fixture.away_goals))
        self.assertEqual(Player.objects.count(), 8 * 16)
        self.assertEqual(Payment.objects.filter(status="paid").count(), 8)
        self.assertEqual(NewsPost.live().count(), 3)

    def test_running_twice_is_refused_and_reset_rebuilds(self):
        run()
        with self.assertRaises(CommandError):
            run()
        run("--reset")
        self.assertEqual(Club.objects.filter(county="Demo County").count(), 8)

    def test_played_rounds_option(self):
        run("--played-rounds", "0")
        self.assertEqual(Fixture.objects.filter(status="played").count(), 0)
        with self.assertRaises(CommandError):
            run("--reset", "--played-rounds", "15")

    def test_remove_deletes_only_demo_data(self):
        call_command("seed", stdout=StringIO())
        before = (Club.objects.count(), Organisation.objects.count())
        run()
        run("--remove")
        self.assertEqual((Club.objects.count(), Organisation.objects.count()), before)
        self.assertFalse(Organisation.objects.filter(slug="demo-league").exists())
        self.assertEqual(Player.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(NewsPost.objects.count(), 0)
        self.assertEqual(Fixture.objects.count(), 0)

    def test_remove_with_nothing_to_remove_is_harmless(self):
        self.assertIn("removed", run("--remove"))

    @override_settings(DEBUG=False)
    def test_refuses_on_a_live_site_unless_allowed(self):
        with self.assertRaises(CommandError):
            run(allow=False)
        self.assertFalse(Organisation.objects.filter(slug="demo-league").exists())
        run()
        self.assertTrue(Organisation.objects.filter(slug="demo-league").exists())
