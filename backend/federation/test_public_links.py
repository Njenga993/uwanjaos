from matches.models import Fixture

from .test_events_api import EventsCase


class PublicLinkTests(EventsCase):
    def play(self):
        self.add("goal", self.home(1), 12, related=self.home(2))
        self.add("yellow", self.away(1), 30)
        self.assertEqual(self.full_time().status_code, 200)

    def test_report_gives_ids_for_every_link(self):
        self.play()
        body = self.client.get(f"/api/fixtures/{self.match.id}/report/").json()
        fx = body["fixture"]
        self.assertEqual(fx["home_team_id"], self.match.home_team_id)
        self.assertEqual(fx["away_team_id"], self.match.away_team_id)
        goal = body["events"][0]
        self.assertEqual(goal["member_id"], self.home(1).id)
        self.assertEqual(goal["related_id"], self.home(2).id)
        self.assertIsNone(body["events"][1]["related_id"])

    def test_fixture_serializer_has_team_ids(self):
        fx = self.events()["fixture"]
        self.assertEqual((fx["home_team_id"], fx["away_team_id"]), (self.match.home_team_id, self.match.away_team_id))
        self.assertEqual(fx["competition_id"], self.competition.id)

    def test_public_team_page(self):
        self.play()
        team = self.match.home_team
        response = self.client.get(f"/api/teams/{team.id}/public/")
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["club"], team.club.name)
        self.assertEqual(body["competition"]["id"], self.competition.id)
        scorer = next(p for p in body["squad"] if p["member_id"] == self.home(1).id)
        self.assertEqual(scorer["goals"], 1)
        self.assertEqual(body["squad"][0]["member_id"], scorer["member_id"])  # top scorer first
        self.assertTrue(any(m["id"] == self.match.id and m["home_goals"] == 1 for m in body["matches"]))
        self.assertTrue(all(team.id in (m["home_team_id"], m["away_team_id"]) for m in body["matches"]))

    def test_public_team_page_hides_unapproved_and_missing_teams(self):
        self.assertEqual(self.client.get("/api/teams/999999/public/").status_code, 404)
        team = self.match.home_team
        team.status = "pending"
        team.save()
        self.assertEqual(self.client.get(f"/api/teams/{team.id}/public/").status_code, 404)

    def test_player_profile_links_to_team(self):
        body = self.client.get(f"/api/players/{self.home(1).id}/profile/").json()
        self.assertEqual(body["team_id"], self.match.home_team_id)
        self.assertEqual(body["teams"][0]["team_id"], self.match.home_team_id)
