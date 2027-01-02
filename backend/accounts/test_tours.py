from django.test import TestCase

from accounts.models import User


def post_json(client, url, data):
    return client.post(url, data, content_type="application/json")


class TourSeenTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="p@example.com", password="a-long-test-password-1")

    def test_me_reports_no_tours_seen_at_first(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/api/me/").json()["tours_seen"], {})

    def test_finishing_a_tour_is_saved_on_the_account(self):
        self.client.force_login(self.user)
        r = post_json(self.client, "/api/me/tours/", {"tour": "team", "outcome": "done"})
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.tours_seen, {"team": "done"})
        self.assertEqual(self.client.get("/api/me/").json()["tours_seen"], {"team": "done"})

    def test_tours_are_kept_apart_and_can_be_updated(self):
        self.client.force_login(self.user)
        post_json(self.client, "/api/me/tours/", {"tour": "team", "outcome": "skipped"})
        post_json(self.client, "/api/me/tours/", {"tour": "organiser", "outcome": "done"})
        post_json(self.client, "/api/me/tours/", {"tour": "team", "outcome": "done"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.tours_seen, {"team": "done", "organiser": "done"})

    def test_other_accounts_are_not_affected(self):
        other = User.objects.create_user(email="q@example.com", password="a-long-test-password-1")
        self.client.force_login(self.user)
        post_json(self.client, "/api/me/tours/", {"tour": "team", "outcome": "done"})
        other.refresh_from_db()
        self.assertEqual(other.tours_seen, {})

    def test_rejects_unknown_tour_or_outcome(self):
        self.client.force_login(self.user)
        for body in ({"tour": "nope", "outcome": "done"}, {"tour": "team", "outcome": "maybe"}, {}):
            self.assertEqual(post_json(self.client, "/api/me/tours/", body).status_code, 400)

    def test_requires_login(self):
        r = post_json(self.client, "/api/me/tours/", {"tour": "team", "outcome": "done"})
        self.assertIn(r.status_code, (401, 403))
