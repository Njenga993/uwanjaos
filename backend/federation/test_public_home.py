from .test_events_api import EventsCase


class PublicCompetitionTests(EventsCase):
    def test_public_list_and_header(self):
        self.client.logout()
        listing = self.client.get("/api/competitions/public/").json()["competitions"]
        card = next(c for c in listing if c["id"] == self.competition.id)
        self.assertEqual((card["name"], card["state"], card["matches_played"]), ("Events Cup", "upcoming", 0))
        self.add("goal", self.home(1), 5)
        self.full_time()
        self.client.logout()
        header = self.client.get(f"/api/competitions/{self.competition.id}/").json()
        self.assertEqual((header["state"], header["matches_played"]), ("live", 1))
        self.assertEqual(self.client.get("/api/competitions/99999/").status_code, 404)

    def test_inactive_organisation_is_hidden(self):
        self.competition.organisation.is_active = False
        self.competition.organisation.save()
        self.client.logout()
        ids = [c["id"] for c in self.client.get("/api/competitions/public/").json()["competitions"]]
        self.assertNotIn(self.competition.id, ids)
        self.assertEqual(self.client.get(f"/api/competitions/{self.competition.id}/").status_code, 404)
