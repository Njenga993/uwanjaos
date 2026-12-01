from accounts.models import Membership
from accounts.test_permissions import PermissionTestCase

Role = Membership.Role


class OrganisationWorkspaceApiTests(PermissionTestCase):
    url = "/api/organisations/fkf-kenya/"

    def test_anonymous_users_are_turned_away(self):
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_member_sees_workspace_with_their_actions_and_scope(self):
        user = self.grant("county@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.nakuru)
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["slug"], "fkf-kenya")
        self.assertIn("entry.review", body["actions"])
        self.assertEqual(body["scopes"][0]["role"], "county_admin")
        self.assertEqual(body["scopes"][0]["admin_unit"]["name"], "Nakuru County")

    def test_referee_only_gets_result_entry(self):
        user = self.grant("ref@x.test", Role.REFEREE, organisation=self.fkf)
        self.client.force_login(user)
        self.assertEqual(self.client.get(self.url).json()["actions"], ["result.enter"])

    def test_non_member_gets_404_not_403(self):
        user = self.grant("other@x.test", Role.ORG_OWNER, organisation=self.sponsor)
        self.client.force_login(user)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_club_admin_is_not_a_member_of_the_organisation(self):
        user = self.grant("club@x.test", Role.CLUB_ADMIN, club=self.club_a)
        self.client.force_login(user)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_unknown_and_inactive_organisations_are_404(self):
        user = self.grant("o@x.test", Role.ORG_OWNER, organisation=self.sponsor)
        self.client.force_login(user)
        self.assertEqual(self.client.get("/api/organisations/nope/").status_code, 404)
        self.sponsor.is_active = False
        self.sponsor.save()
        self.assertEqual(self.client.get("/api/organisations/demo-sponsor/").status_code, 404)