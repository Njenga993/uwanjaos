from clubs.models import Team

from .test_events_api import EventsCase


class SearchTests(EventsCase):
    def search(self, q, **extra):
        return self.client.get("/api/search/", {"q": q, **extra})

    def test_finds_teams_players_and_competitions(self):
        club = self.match.home_team.club.name
        body = self.search(club[:5]).json()
        self.assertTrue(any(t["id"] == self.match.home_team_id for t in body["teams"]))
        body = self.search("Events Cup").json()
        self.assertEqual(body["competitions"][0]["id"], self.competition.id)
        member = self.home(3)
        body = self.search(member.name).json()
        hit = next(p for p in body["players"] if p["member_id"] == member.id)
        self.assertEqual(hit["team_id"], self.match.home_team_id)
        self.assertEqual(hit["shirt_number"], 3)

    def test_search_is_case_insensitive_and_trims(self):
        body = self.search("  events   CUP ").json()
        self.assertEqual(body["query"], "events CUP")
        self.assertEqual(len(body["competitions"]), 1)

    def test_too_short_or_empty_returns_nothing(self):
        for q in ("", "a", " x "):
            body = self.search(q).json()
            self.assertEqual((body["teams"], body["players"], body["competitions"]), ([], [], []))

    def test_unapproved_teams_and_their_players_are_hidden(self):
        team = self.match.home_team
        name = team.club.name
        player = self.home(2)
        team.status = Team.Status.PENDING
        team.save()
        body = self.search(name).json()
        self.assertFalse(any(t["id"] == team.id for t in body["teams"]))
        self.assertFalse(any(p["member_id"] == player.id for p in self.search(player.name).json()["players"]))

    def test_inactive_players_are_hidden(self):
        member = self.home(4)
        member.active = False
        member.save()
        self.assertFalse(any(p["member_id"] == member.id for p in self.search(member.name).json()["players"]))

    def test_limit_is_respected_and_capped(self):
        body = self.search("P", limit=3).json()  # too short, still empty
        self.assertEqual(body["players"], [])
        body = self.search("Events", limit=1).json()
        self.assertLessEqual(len(body["competitions"]), 1)
        self.assertEqual(self.search("Events", limit="abc").status_code, 200)
        self.assertEqual(self.search("Events", limit=9999).status_code, 200)

    def test_no_private_fields_leak(self):
        text = self.search(self.home(1).name).content.decode().lower()
        for secret in ("id_number", "phone", "date_of_birth", "email"):
            self.assertNotIn(secret, text)

    def test_wildcard_characters_are_literal(self):
        body = self.search("%%").json()
        self.assertEqual((body["teams"], body["players"], body["competitions"]), ([], [], []))
