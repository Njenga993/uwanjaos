from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from federation.models import Competition
from matches.models import Fixture
from organisations.models import Organisation


def demo(*args):
    call_command("seed_demo", "--allow-production", *args, stdout=StringIO())


class HomeApiTests(TestCase):
    def get(self):
        response = self.client.get("/api/home/", HTTP_HOST="localhost")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_an_empty_site_answers_with_nothing_to_show(self):
        body = self.get()
        self.assertEqual(body, {"competitions": [], "featured": None, "next_match": None})

    def test_a_running_league_fills_every_part(self):
        demo()
        body = self.get()
        featured = body["featured"]
        self.assertEqual(featured["competition"]["name"], "Demo Premier Division")
        self.assertEqual(featured["competition"]["state"], "live")
        self.assertEqual(len(featured["table"]), 6)
        self.assertEqual([r["position"] for r in featured["table"]], [1, 2, 3, 4, 5, 6])
        self.assertEqual(len(featured["results"]), 5)
        self.assertEqual(len(featured["upcoming"]), 5)
        self.assertTrue(1 <= len(featured["scorers"]) <= 5)
        # newest result first, soonest fixture first
        kicks = [r["kickoff"] for r in featured["results"]]
        self.assertEqual(kicks, sorted(kicks, reverse=True))
        ups = [r["kickoff"] for r in featured["upcoming"]]
        self.assertEqual(ups, sorted(ups))
        self.assertTrue(all(r["home_goals"] is not None for r in featured["results"]))
        self.assertTrue(all(r["home_goals"] is None for r in featured["upcoming"]))
        self.assertEqual(body["next_match"]["id"], featured["upcoming"][0]["id"])
        self.assertEqual(len(body["competitions"]), 1)

    def test_nothing_private_is_exposed(self):
        demo()
        text = self.client.get("/api/home/", HTTP_HOST="localhost").content.decode()
        for secret in ("DEMO", "id_number", "phone", "date_of_birth", "mpesa"):
            self.assertNotIn(secret, text)

    def test_a_league_not_started_still_shows_its_fixtures(self):
        demo("--played-rounds", "0")
        featured = self.get()["featured"]
        self.assertEqual(featured["competition"]["state"], "upcoming")
        self.assertEqual(featured["results"], [])
        self.assertEqual(featured["scorers"], [])
        self.assertEqual(len(featured["upcoming"]), 5)

    def test_a_running_competition_beats_a_newer_one_that_has_not_started(self):
        demo()
        org = Organisation.objects.get(slug="demo-league")
        Competition.objects.create(organisation=org, name="Brand new cup", format="cup",
                                   starts_on=timezone.localdate() + timedelta(days=90))
        body = self.get()
        self.assertEqual(body["featured"]["competition"]["name"], "Demo Premier Division")
        self.assertEqual(len(body["competitions"]), 2)

    def test_past_fixtures_are_not_next_and_inactive_organisations_are_hidden(self):
        demo()
        Fixture.objects.filter(status="scheduled").update(kickoff=timezone.now() - timedelta(days=1))
        self.assertIsNone(self.get()["next_match"])
        Fixture.objects.filter(status="scheduled").update(kickoff=timezone.now() + timedelta(days=1))
        self.assertIsNotNone(self.get()["next_match"])
        Organisation.objects.filter(slug="demo-league").update(is_active=False)
        self.assertEqual(self.get(), {"competitions": [], "featured": None, "next_match": None})
