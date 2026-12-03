from datetime import date

from accounts.models import Membership
from accounts.permissions import ENTRY_APPLY, Authority
from accounts.test_permissions import PermissionTestCase, make_user
from federation.models import Competition
from matches.models import Fixture

from .kenya import COUNTIES
from .models import Club, Team

Role = Membership.Role


class ClubApiCase(PermissionTestCase):
    def call(self, method, url, user=None, data=None):
        if user is not None:
            self.client.force_login(user)
        kwargs = {"content_type": "application/json"} if data is not None else {}
        return getattr(self.client, method)(url, data=data, **kwargs)

    def new_user(self, email="manager@x.test"):
        return make_user(email)

    def open_competition(self, name="Open Cup", fee=50000, **extra):
        return Competition.objects.create(
            organisation=self.fkf, season=self.gilgil_cup.season, name=name,
            entry_fee_cents=fee, entries_open=True, starts_on=date(2027, 1, 9), **extra,
        )


class CountiesTests(ClubApiCase):
    def test_all_47_counties_are_listed_publicly(self):
        response = self.client.get("/api/clubs/counties/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 47)
        self.assertEqual(len(set(COUNTIES)), 47)
        self.assertIn("Nakuru", response.json())


class RegisterClubTests(ClubApiCase):
    url = "/api/clubs/"

    def test_anonymous_cannot_register(self):
        self.assertIn(self.client.post(self.url, {"name": "X"}).status_code, (401, 403))

    def test_registering_makes_you_club_admin_of_an_unverified_club(self):
        user = self.new_user()
        response = self.call("post", self.url, user, {
            "name": "Elburgon Stars", "county": "Nakuru", "home_venue": "Elburgon Grounds",
        })
        self.assertEqual(response.status_code, 201, response.content)
        club = Club.objects.get(name="Elburgon Stars")
        self.assertFalse(club.is_verified)
        membership = Membership.objects.get(user=user, club=club)
        self.assertEqual(membership.role, Role.CLUB_ADMIN)
        self.assertTrue(Authority(user).can_for_club(ENTRY_APPLY, club))
        self.assertIn("entry.apply", response.json()["can"])

    def test_validation(self):
        user = self.new_user()
        for payload in (
            {"name": "", "county": "Nakuru"},
            {"name": "Okay FC", "county": "Atlantis"},
            {"name": "Okay FC"},
            {"county": "Nakuru"},
        ):
            self.assertEqual(self.call("post", self.url, user, payload).status_code, 400, payload)
        self.assertFalse(Club.objects.filter(name="Okay FC").exists())

    def test_duplicate_name_in_same_county_is_refused_ignoring_case(self):
        user = self.new_user()
        response = self.call("post", self.url, user, {"name": "gilgil town fc", "county": "nakuru"})
        self.assertEqual(response.status_code, 400)  # lower-case county is not a valid choice anyway
        response = self.call("post", self.url, user, {"name": "GILGIL TOWN FC", "county": "Nakuru"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", response.json()["detail"])
        self.assertEqual(Club.objects.filter(name__iexact="gilgil town fc").count(), 1)

    def test_same_name_in_another_county_is_fine(self):
        response = self.call("post", self.url, self.new_user(), {"name": "Gilgil Town FC", "county": "Mombasa"})
        self.assertEqual(response.status_code, 201, response.content)

    def test_a_user_can_register_at_most_three_clubs(self):
        user = self.new_user()
        for i in range(3):
            ok = self.call("post", self.url, user, {"name": f"Club {i}", "county": "Nakuru"})
            self.assertEqual(ok.status_code, 201)
        fourth = self.call("post", self.url, user, {"name": "Club 4", "county": "Nakuru"})
        self.assertEqual(fourth.status_code, 400)
        self.assertFalse(Club.objects.filter(name="Club 4").exists())


class ClubWorkspaceTests(ClubApiCase):
    def url(self, club=None):
        return f"/api/clubs/{(club or self.club_a).id}/"

    def test_member_sees_club_and_entries(self):
        admin = self.grant("admin@x.test", Role.CLUB_ADMIN, club=self.club_a)
        body = self.call("get", self.url(), admin).json()
        self.assertEqual(body["name"], "Gilgil Town FC")
        self.assertIn("entry.apply", body["can"])
        entry = body["entries"][0]
        self.assertEqual(entry["competition"]["name"], "Division One")
        self.assertEqual(entry["status"], "pending")
        self.assertFalse(entry["can_withdraw"])  # fixtures exist for Division One

    def test_non_members_get_404(self):
        outsider = self.grant("out@x.test", Role.CLUB_ADMIN, club=self.club_b)
        self.assertEqual(self.call("get", self.url(), outsider).status_code, 404)
        owner = self.grant("owner@x.test", Role.ORG_OWNER, organisation=self.fkf)
        self.assertEqual(self.call("get", self.url(), owner).status_code, 404)

    def test_coach_can_see_but_not_edit_or_enter(self):
        coach = self.grant("coach@x.test", Role.COACH, club=self.club_a)
        self.assertEqual(self.call("get", self.url(), coach).status_code, 200)
        self.assertEqual(self.call("patch", self.url(), coach, {"home_venue": "Nowhere"}).status_code, 403)

    def test_admin_edits_venue_and_unverified_club_can_be_renamed(self):
        admin = self.grant("admin@x.test", Role.CLUB_ADMIN, club=self.club_a)
        self.assertEqual(self.call("patch", self.url(), admin, {"home_venue": "New Ground"}).status_code, 200)
        self.assertEqual(self.call("patch", self.url(), admin, {"name": "Gilgil Town United"}).status_code, 200)
        self.club_a.refresh_from_db()
        self.assertEqual((self.club_a.home_venue, self.club_a.name), ("New Ground", "Gilgil Town United"))

    def test_verified_club_cannot_change_identity_but_can_change_venue(self):
        Club.objects.filter(pk=self.club_a.pk).update(is_verified=True)
        admin = self.grant("admin@x.test", Role.CLUB_ADMIN, club=self.club_a)
        blocked = self.call("patch", self.url(), admin, {"name": "Impostors FC"})
        self.assertEqual(blocked.status_code, 409)
        same_name = self.call("patch", self.url(), admin, {"name": "Gilgil Town FC", "home_venue": "Pitch 2"})
        self.assertEqual(same_name.status_code, 200)
        self.club_a.refresh_from_db()
        self.assertEqual(self.club_a.name, "Gilgil Town FC")

    def test_rename_cannot_collide_with_another_club(self):
        admin = self.grant("admin@x.test", Role.CLUB_ADMIN, club=self.club_a)
        response = self.call("patch", self.url(), admin, {"name": "naivasha united"})
        self.assertEqual(response.status_code, 400)


class OpenCompetitionsTests(ClubApiCase):
    url = "/api/competitions/open/"

    def test_lists_only_competitions_that_are_taking_entries(self):
        open_one = self.open_competition("Open Cup")
        closed = Competition.objects.create(organisation=self.fkf, name="Closed Cup", entries_open=False)
        started = self.open_competition("Started Cup")
        Fixture.objects.create(
            competition=started, round_number=1,
            home_team=Team.objects.create(club=self.club_a, competition=started),
            away_team=Team.objects.create(club=self.club_b, competition=started),
        )
        self.sponsor.is_active = False
        self.sponsor.save()
        hidden = Competition.objects.create(organisation=self.sponsor, name="Hidden Cup", entries_open=True)

        response = self.client.get(self.url)  # public, no login
        self.assertEqual(response.status_code, 200)
        names = [c["name"] for c in response.json()]
        self.assertEqual(names, ["Open Cup"])
        card = response.json()[0]
        self.assertEqual(card["entry_fee_cents"], 50000)
        self.assertEqual(card["organisation"]["slug"], "fkf-kenya")
        self.assertNotIn("teams", card)


class EnterCompetitionTests(ClubApiCase):
    def url(self, club=None):
        return f"/api/clubs/{(club or self.club_a).id}/entries/"

    def admin(self, club=None):
        return self.grant(f"admin{(club or self.club_a).id}@x.test", Role.CLUB_ADMIN, club=club or self.club_a)

    def test_club_admin_enters_an_open_competition_as_pending(self):
        competition = self.open_competition()
        response = self.call("post", self.url(), self.admin(), {"competition": competition.id})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["status"], "pending")
        self.assertTrue(Team.objects.filter(club=self.club_a, competition=competition, status="pending").exists())

    def test_closed_started_or_unknown_competitions_are_refused(self):
        admin = self.admin()
        closed = Competition.objects.create(organisation=self.fkf, name="Closed", entries_open=False)
        self.assertEqual(self.call("post", self.url(), admin, {"competition": closed.id}).status_code, 400)
        started = self.open_competition("Started")
        other = Team.objects.create(club=self.club_b, competition=started)
        third = Club.objects.create(name="Third FC", county="Nakuru")
        Fixture.objects.create(competition=started, round_number=1,
                               home_team=other, away_team=Team.objects.create(club=third, competition=started))
        self.assertEqual(self.call("post", self.url(), admin, {"competition": started.id}).status_code, 400)
        self.assertEqual(self.call("post", self.url(), admin, {"competition": 99999}).status_code, 400)
        self.assertEqual(self.call("post", self.url(), admin, {"competition": "abc"}).status_code, 400)
        self.assertEqual(self.call("post", self.url(), admin, {}).status_code, 400)
        self.assertFalse(Team.objects.filter(club=self.club_a, competition__in=[closed, started]).exists())

    def test_competitions_of_inactive_organisations_are_refused(self):
        competition = Competition.objects.create(organisation=self.sponsor, name="Dead", entries_open=True)
        self.sponsor.is_active = False
        self.sponsor.save()
        self.assertEqual(self.call("post", self.url(), self.admin(), {"competition": competition.id}).status_code, 400)

    def test_cannot_enter_twice(self):
        competition = self.open_competition()
        admin = self.admin()
        self.call("post", self.url(), admin, {"competition": competition.id})
        again = self.call("post", self.url(), admin, {"competition": competition.id})
        self.assertEqual(again.status_code, 400)
        self.assertEqual(Team.objects.filter(club=self.club_a, competition=competition).count(), 1)

    def test_coach_and_other_clubs_cannot_enter_for_this_club(self):
        competition = self.open_competition()
        coach = self.grant("coach@x.test", Role.COACH, club=self.club_a)
        self.assertEqual(self.call("post", self.url(), coach, {"competition": competition.id}).status_code, 403)
        rival = self.grant("rival@x.test", Role.CLUB_ADMIN, club=self.club_b)
        self.assertEqual(self.call("post", self.url(), rival, {"competition": competition.id}).status_code, 404)
        self.assertFalse(Team.objects.filter(club=self.club_a, competition=competition).exists())

    def test_organisation_roles_cannot_enter_on_behalf_of_a_club(self):
        competition = self.open_competition()
        owner = self.grant("owner@x.test", Role.ORG_OWNER, organisation=self.fkf)
        self.assertEqual(self.call("post", self.url(), owner, {"competition": competition.id}).status_code, 404)

    def test_withdrawing_an_entry(self):
        competition = self.open_competition()
        admin = self.admin()
        entry_id = self.call("post", self.url(), admin, {"competition": competition.id}).json()["id"]
        response = self.call("delete", f"{self.url()}{entry_id}/", admin)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Team.objects.filter(pk=entry_id).exists())

    def test_cannot_withdraw_after_fixtures_exist_or_from_another_club(self):
        admin = self.admin()
        locked = self.call("delete", f"{self.url()}{self.team_a.id}/", admin)  # Division One has fixtures
        self.assertEqual(locked.status_code, 409)
        self.assertTrue(Team.objects.filter(pk=self.team_a.pk).exists())
        # team_b belongs to club_b, so it is invisible through club_a's URL
        foreign = self.call("delete", f"{self.url()}{self.team_b.id}/", admin)
        self.assertEqual(foreign.status_code, 404)
        self.assertTrue(Team.objects.filter(pk=self.team_b.pk).exists())