from datetime import date

from accounts.models import Membership
from accounts.test_permissions import PermissionTestCase
from clubs.models import Club, Team
from matches.models import Fixture

from .models import Competition, Season

Role = Membership.Role


class OrganiserApiCase(PermissionTestCase):
    def call(self, method, url, user=None, data=None):
        if user is not None:
            self.client.force_login(user)
        kwargs = {"content_type": "application/json"} if data is not None else {}
        return getattr(self.client, method)(url, data=data, **kwargs)

    # users used by many tests (created once per test, so calling twice is safe)
    def _cached(self, key, make):
        cache = self.__dict__.setdefault("_users", {})
        if key not in cache:
            cache[key] = make()
        return cache[key]

    def owner(self):
        return self._cached("owner", lambda: self.grant("owner@x.test", Role.ORG_OWNER, organisation=self.fkf))

    def county(self):
        return self._cached("county", lambda: self.grant(
            "county@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.nakuru))

    def referee(self):
        return self._cached("referee", lambda: self.grant("ref@x.test", Role.REFEREE, organisation=self.fkf))

    def league_comp(self, name="League X", teams=4, approved=True, starts_on=date(2026, 1, 7)):
        """A fresh competition in Gilgil's season with some clubs entered."""
        season = self.gilgil_cup.season
        competition = Competition.objects.create(
            organisation=self.fkf, season=season, name=name, starts_on=starts_on
        )
        for i in range(teams):
            club = Club.objects.create(name=f"{name} Club {i}", county="Nakuru", home_venue=f"Ground {i}")
            Team.objects.create(
                club=club, competition=competition,
                status=Team.Status.APPROVED if approved else Team.Status.PENDING,
            )
        return competition


class CompetitionListAndCreateTests(OrganiserApiCase):
    list_url = "/api/organisations/fkf-kenya/competitions/"

    def test_anonymous_is_turned_away(self):
        self.assertIn(self.client.get(self.list_url).status_code, (401, 403))

    def test_non_member_gets_404(self):
        outsider = self.grant("out@x.test", Role.ORG_OWNER, organisation=self.sponsor)
        self.assertEqual(self.call("get", self.list_url, outsider).status_code, 404)

    def test_owner_sees_every_competition_in_the_organisation(self):
        names = {c["name"] for c in self.call("get", self.list_url, self.owner()).json()}
        self.assertEqual(names, {"Division One", "Coast Division", "National Cup"})

    def test_county_admin_only_sees_their_own_part(self):
        names = {c["name"] for c in self.call("get", self.list_url, self.county()).json()}
        self.assertEqual(names, {"Division One"})

    def test_list_carries_counts_and_what_the_user_can_do(self):
        item = next(c for c in self.call("get", self.list_url, self.county()).json())
        self.assertEqual(item["pending_teams"], 2)
        self.assertEqual(item["approved_teams"], 0)
        self.assertIn("entry.review", item["can"])

    def test_owner_creates_competition_in_a_season(self):
        response = self.call("post", self.list_url, self.owner(), {
            "name": "Cup 2027", "season": self.gilgil_cup.season_id,
            "starts_on": "2027-01-09", "entry_fee_cents": 50000,
        })
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertEqual(body["entry_fee_cents"], 50000)
        self.assertEqual(body["format"], "league")
        self.assertEqual(body["admin_unit"]["name"], "Gilgil Sub-County")

    def test_owner_can_create_organisation_level_competition_without_season(self):
        response = self.call("post", self.list_url, self.owner(), {"name": "Super Cup"})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIsNone(response.json()["season"])

    def test_county_admin_can_create_inside_but_not_outside_their_county(self):
        user = self.county()
        ok = self.call("post", self.list_url, user, {"name": "Local Cup", "season": self.gilgil_cup.season_id})
        self.assertEqual(ok.status_code, 201, ok.content)
        outside = self.call("post", self.list_url, user, {"name": "Coast Cup", "season": self.mombasa_cup.season_id})
        self.assertEqual(outside.status_code, 403)
        org_level = self.call("post", self.list_url, user, {"name": "Rogue Cup"})
        self.assertEqual(org_level.status_code, 403)
        self.assertFalse(Competition.objects.filter(name__in=["Coast Cup", "Rogue Cup"]).exists())

    def test_referee_cannot_create(self):
        response = self.call("post", self.list_url, self.referee(), {"name": "Nope"})
        self.assertEqual(response.status_code, 403)

    def test_company_tournament_manager_creates_in_their_own_organisation(self):
        manager = self.grant("tm@x.test", Role.TOURNAMENT_MANAGER, organisation=self.sponsor)
        response = self.call("post", "/api/organisations/demo-sponsor/competitions/", manager, {
            "name": "Mega Cup", "entry_fee_cents": 250000,
        })
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["currency"], "KES")

    def test_validation_errors(self):
        user = self.owner()
        for payload in (
            {"name": ""},
            {"name": "   "},
            {"name": "X", "entry_fee_cents": -1},
            {"name": "X", "entry_fee_cents": 10**10},
            {"name": "X", "format": "bogus"},
            {"name": "X", "starts_on": "not-a-date"},
        ):
            response = self.call("post", self.list_url, user, payload)
            self.assertEqual(response.status_code, 400, payload)

    def test_season_from_another_organisation_is_rejected(self):
        from federation.models import League
        league = League.objects.create(organisation=self.sponsor, name="Sponsor League")
        other = Season.objects.create(league=league, name="2026", start_date=date(2026, 1, 1), end_date=date(2026, 12, 1))
        response = self.call("post", self.list_url, self.owner(), {"name": "Sneaky", "season": other.id})
        self.assertEqual(response.status_code, 400)

    def test_duplicate_names_are_rejected(self):
        response = self.call("post", self.list_url, self.owner(), {
            "name": "Division One", "season": self.gilgil_cup.season_id,
        })
        self.assertEqual(response.status_code, 400)
        again = self.call("post", self.list_url, self.owner(), {"name": "National Cup"})
        self.assertEqual(again.status_code, 400)

    def test_seasons_endpoint_follows_authority(self):
        owner_data = self.call("get", "/api/organisations/fkf-kenya/seasons/", self.owner()).json()
        self.assertEqual(len(owner_data["seasons"]), 2)
        self.assertTrue(owner_data["allow_no_season"])
        county_data = self.call("get", "/api/organisations/fkf-kenya/seasons/", self.county()).json()
        self.assertEqual([s["league"] for s in county_data["seasons"]], ["Division One League"])
        self.assertFalse(county_data["allow_no_season"])


class CompetitionDetailAndUpdateTests(OrganiserApiCase):
    def url(self, competition):
        return f"/api/manage/competitions/{competition.id}/"

    def test_detail_lists_entries_and_permissions(self):
        body = self.call("get", self.url(self.gilgil_cup), self.county()).json()
        self.assertEqual({t["club"]["name"] for t in body["teams"]}, {"Gilgil Town FC", "Naivasha United"})
        self.assertEqual(body["organisation"]["slug"], "fkf-kenya")
        self.assertIn("competition.manage", body["can"])

    def test_detail_is_hidden_from_people_outside_scope(self):
        self.assertEqual(self.call("get", self.url(self.mombasa_cup), self.county()).status_code, 404)
        self.assertEqual(self.call("get", self.url(self.national_cup), self.county()).status_code, 404)
        outsider = self.grant("out@x.test", Role.ORG_OWNER, organisation=self.sponsor)
        self.assertEqual(self.call("get", self.url(self.gilgil_cup), outsider).status_code, 404)
        club = self.grant("club@x.test", Role.CLUB_ADMIN, club=self.club_a)
        self.assertEqual(self.call("get", self.url(self.gilgil_cup), club).status_code, 404)

    def test_manager_can_rename_and_reschedule(self):
        response = self.call("patch", self.url(self.gilgil_cup), self.county(),
                             {"name": "Premier", "starts_on": "2027-02-06"})
        self.assertEqual(response.status_code, 200, response.content)
        self.gilgil_cup.refresh_from_db()
        self.assertEqual(self.gilgil_cup.name, "Premier")
        self.assertEqual(self.gilgil_cup.starts_on, date(2027, 2, 6))

    def test_referee_can_see_but_not_change(self):
        ref = self.referee()
        self.assertEqual(self.call("get", self.url(self.gilgil_cup), ref).status_code, 200)
        self.assertEqual(self.call("patch", self.url(self.gilgil_cup), ref, {"name": "Hacked"}).status_code, 403)

    def test_season_and_format_cannot_be_changed(self):
        response = self.call("patch", self.url(self.gilgil_cup), self.owner(),
                             {"season": self.mombasa_cup.season_id})
        self.assertEqual(response.status_code, 400)
        response = self.call("patch", self.url(self.gilgil_cup), self.owner(), {"format": "cup"})
        self.assertEqual(response.status_code, 400)
        self.gilgil_cup.refresh_from_db()
        self.assertNotEqual(self.gilgil_cup.season_id, self.mombasa_cup.season_id)

    def test_fee_is_frozen_once_clubs_have_entered(self):
        owner = self.owner()
        blocked = self.call("patch", self.url(self.gilgil_cup), owner, {"entry_fee_cents": 70000})
        self.assertEqual(blocked.status_code, 409)
        empty = Competition.objects.create(organisation=self.fkf, name="Empty Cup")
        allowed = self.call("patch", self.url(empty), owner, {"entry_fee_cents": 70000})
        self.assertEqual(allowed.status_code, 200)
        same = self.call("patch", self.url(self.gilgil_cup), owner, {"entry_fee_cents": 0})
        self.assertEqual(same.status_code, 200)  # unchanged value is fine

    def test_rename_cannot_collide(self):
        other = Competition.objects.create(
            organisation=self.fkf, season=self.gilgil_cup.season, name="Division Two"
        )
        response = self.call("patch", self.url(other), self.owner(), {"name": "Division One"})
        self.assertEqual(response.status_code, 400)


class TeamReviewTests(OrganiserApiCase):
    def url(self, team):
        return f"/api/manage/teams/{team.id}/review/"

    def test_county_admin_approves_and_rejects_entries(self):
        user = self.county()
        competition = self.league_comp("Review Cup", teams=2, approved=False)
        first, second = competition.teams.order_by("id")
        ok = self.call("post", self.url(first), user, {"status": "approved"})
        self.assertEqual(ok.status_code, 200, ok.content)
        first.refresh_from_db()
        self.assertEqual(first.status, "approved")
        self.assertEqual(self.call("post", self.url(second), user, {"status": "rejected"}).status_code, 200)

    def test_sideways_admin_gets_404_and_nothing_changes(self):
        coast = self.grant("coast@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.mombasa)
        self.assertEqual(self.call("post", self.url(self.team_a), coast, {"status": "approved"}).status_code, 404)
        self.team_a.refresh_from_db()
        self.assertEqual(self.team_a.status, "pending")

    def test_referee_cannot_review(self):
        self.assertEqual(self.call("post", self.url(self.team_a), self.referee(), {"status": "approved"}).status_code, 403)

    def test_status_must_be_approved_or_rejected(self):
        owner = self.owner()
        for bad in ({"status": "pending"}, {"status": "banana"}, {}):
            self.assertEqual(self.call("post", self.url(self.team_a), owner, bad).status_code, 400)

    def test_entries_lock_once_fixtures_exist(self):
        competition = self.league_comp(teams=4)
        self.call("post", f"/api/manage/competitions/{competition.id}/generate-fixtures/", self.owner())
        team = competition.teams.first()
        response = self.call("post", self.url(team), self.owner(), {"status": "rejected"})
        self.assertEqual(response.status_code, 409)


class GenerateFixturesTests(OrganiserApiCase):
    def url(self, competition):
        return f"/api/manage/competitions/{competition.id}/generate-fixtures/"

    def test_generates_double_round_robin_starting_on_a_saturday(self):
        competition = self.league_comp(teams=4)  # starts Wed 2026-01-07
        response = self.call("post", self.url(competition), self.county())
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["created"], 12)  # 4 teams, home and away
        first = Fixture.objects.filter(competition=competition).order_by("kickoff").first()
        self.assertEqual(first.kickoff.astimezone().weekday(), 5)  # Saturday
        self.assertEqual(Fixture.objects.filter(competition=competition).values("round_number").distinct().count(), 6)

    def test_cannot_generate_twice(self):
        competition = self.league_comp()
        self.call("post", self.url(competition), self.owner())
        self.assertEqual(self.call("post", self.url(competition)).status_code, 409)
        self.assertEqual(Fixture.objects.filter(competition=competition).count(), 12)

    def test_needs_a_start_date_and_two_approved_teams(self):
        owner = self.owner()
        undated = self.league_comp("Undated", starts_on=None)
        self.assertEqual(self.call("post", self.url(undated), owner).status_code, 400)
        pending_only = self.league_comp("Pending", approved=False)
        self.assertEqual(self.call("post", self.url(pending_only), owner).status_code, 400)
        self.assertFalse(Fixture.objects.filter(competition__in=[undated, pending_only]).exists())

    def test_groups_then_knockout_is_not_available_yet(self):
        competition = self.league_comp("Groups")
        competition.format = "groups_knockout"
        competition.save()
        self.assertEqual(self.call("post", self.url(competition), self.owner()).status_code, 400)

    def test_referee_and_outsiders_cannot_generate(self):
        competition = self.league_comp()
        self.assertEqual(self.call("post", self.url(competition), self.referee()).status_code, 403)
        coast = self.grant("coast@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.mombasa)
        self.assertEqual(self.call("post", self.url(competition), coast).status_code, 404)
        self.assertFalse(Fixture.objects.filter(competition=competition).exists())


class ResultEntryTests(OrganiserApiCase):
    def url(self, fixture=None):
        return f"/api/manage/fixtures/{(fixture or self.fixture).id}/result/"

    def test_referee_records_a_result_and_status_follows(self):
        response = self.call("patch", self.url(), self.referee(), {"home_goals": 2, "away_goals": 1})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "played")
        self.fixture.refresh_from_db()
        self.assertEqual((self.fixture.home_goals, self.fixture.away_goals), (2, 1))

    def test_result_can_be_corrected_and_cleared(self):
        ref = self.referee()
        self.call("patch", self.url(), ref, {"home_goals": 2, "away_goals": 1})
        corrected = self.call("patch", self.url(), ref, {"home_goals": 2, "away_goals": 2})
        self.assertEqual(corrected.json()["away_goals"], 2)
        cleared = self.call("patch", self.url(), ref, {"home_goals": None, "away_goals": None})
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(cleared.json()["status"], "scheduled")
        self.fixture.refresh_from_db()
        self.assertIsNone(self.fixture.home_goals)

    def test_bad_scores_are_rejected(self):
        ref = self.referee()
        for bad in ({"home_goals": 1, "away_goals": None}, {"home_goals": -1, "away_goals": 0},
                    {"home_goals": 100, "away_goals": 0}, {"home_goals": "x", "away_goals": 0}, {}):
            self.assertEqual(self.call("patch", self.url(), ref, bad).status_code, 400, bad)
        self.fixture.refresh_from_db()
        self.assertIsNone(self.fixture.home_goals)

    def test_people_outside_scope_cannot_touch_results(self):
        coast = self.grant("coast@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.mombasa)
        self.assertEqual(self.call("patch", self.url(), coast, {"home_goals": 5, "away_goals": 0}).status_code, 404)
        club = self.grant("club@x.test", Role.CLUB_ADMIN, club=self.club_a)
        self.assertEqual(self.call("patch", self.url(), club, {"home_goals": 5, "away_goals": 0}).status_code, 404)
        self.client.logout()
        anonymous = self.client.patch(self.url(), data={"home_goals": 5, "away_goals": 0}, content_type="application/json")
        self.assertIn(anonymous.status_code, (401, 403))
        self.fixture.refresh_from_db()
        self.assertIsNone(self.fixture.home_goals)


class EntriesOpenAndFeeRuleTests(OrganiserApiCase):
    list_url = "/api/organisations/fkf-kenya/competitions/"

    def test_entries_can_be_opened_at_creation_and_toggled_later(self):
        owner = self.owner()
        created = self.call("post", self.list_url, owner, {"name": "Open Cup", "entries_open": True})
        self.assertEqual(created.status_code, 201, created.content)
        self.assertTrue(created.json()["entries_open"])
        competition_id = created.json()["id"]
        closed = self.call("patch", f"/api/manage/competitions/{competition_id}/", owner, {"entries_open": False})
        self.assertEqual(closed.status_code, 200)
        self.assertFalse(closed.json()["entries_open"])

    def test_entries_are_closed_by_default(self):
        created = self.call("post", self.list_url, self.owner(), {"name": "Quiet Cup"})
        self.assertFalse(created.json()["entries_open"])

    def test_fee_must_be_whole_shillings(self):
        owner = self.owner()
        bad = self.call("post", self.list_url, owner, {"name": "Cents Cup", "entry_fee_cents": 50050})
        self.assertEqual(bad.status_code, 400)
        good = self.call("post", self.list_url, owner, {"name": "Shillings Cup", "entry_fee_cents": 50000})
        self.assertEqual(good.status_code, 201)
        empty = Competition.objects.create(organisation=self.fkf, name="Empty Cup")
        patch = self.call("patch", f"/api/manage/competitions/{empty.id}/", owner, {"entry_fee_cents": 12345})
        self.assertEqual(patch.status_code, 400)

    def test_organiser_sees_whether_a_club_is_verified(self):
        Club.objects.filter(pk=self.club_a.pk).update(is_verified=True)
        body = self.call("get", f"/api/manage/competitions/{self.gilgil_cup.id}/", self.owner()).json()
        flags = {t["club"]["name"]: t["club"]["is_verified"] for t in body["teams"]}
        self.assertEqual(flags, {"Gilgil Town FC": True, "Naivasha United": False})
