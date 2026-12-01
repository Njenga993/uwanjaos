from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase
from django.utils import timezone

from clubs.models import Club, Team
from federation.models import AdminUnit, Competition, League, Season
from matches.models import Fixture
from organisations.models import Organisation

from .models import Membership
from .permissions import (
    CLUB_MANAGE,
    COMPETITION_MANAGE,
    ENTRY_REVIEW,
    MEMBER_MANAGE,
    RESULT_ENTER,
    ROLE_ACTIONS,
    ROLE_RANK,
    SQUAD_MANAGE,
    Authority,
    has_authority_over,
)

Role = Membership.Role
User = get_user_model()


def make_user(email):
    return User.objects.create_user(email=email, password="not-used-in-tests")


class PermissionTestCase(TestCase):
    """
    FKF Kenya:  HQ (national)
                |- Rift Valley Region -> Nakuru County -> Gilgil Sub-County
                `- Coast Region -> Mombasa County
    Competitions: Gilgil (under Gilgil Sub-County), Mombasa (under Mombasa
    County), National Cup (no league, so organisation level), and Demo
    Sponsor's own cup in a different organisation.
    """

    @classmethod
    def setUpTestData(cls):
        cls.fkf = Organisation.objects.create(name="FKF Kenya", slug="fkf-kenya", kind="federation")
        cls.sponsor = Organisation.objects.create(name="Demo Sponsor", slug="demo-sponsor", kind="company")

        def unit(name, level, parent=None):
            return AdminUnit.objects.create(organisation=cls.fkf, name=name, level=level, parent=parent)

        cls.hq = unit("FKF HQ", "national")
        cls.rift = unit("Rift Valley Region", "region", cls.hq)
        cls.nakuru = unit("Nakuru County", "county", cls.rift)
        cls.gilgil = unit("Gilgil Sub-County", "sub_county", cls.nakuru)
        cls.coast = unit("Coast Region", "region", cls.hq)
        cls.mombasa = unit("Mombasa County", "county", cls.coast)
        cls.sponsor_unit = AdminUnit.objects.create(
            organisation=cls.sponsor, name="Sponsor HQ", level="national"
        )

        def competition(name, unit=None, organisation=None):
            organisation = organisation or cls.fkf
            season = None
            if unit is not None:
                league = League.objects.create(organisation=organisation, name=f"{name} League", admin_unit=unit)
                season = Season.objects.create(
                    league=league, name="2026", start_date=date(2026, 1, 1), end_date=date(2026, 12, 1)
                )
            return Competition.objects.create(organisation=organisation, season=season, name=name)

        cls.gilgil_cup = competition("Division One", cls.gilgil)
        cls.mombasa_cup = competition("Coast Division", cls.mombasa)
        cls.national_cup = competition("National Cup")
        cls.sponsor_cup = competition("Sponsor Cup", organisation=cls.sponsor)

        cls.club_a = Club.objects.create(name="Gilgil Town FC", county="Nakuru")
        cls.club_b = Club.objects.create(name="Naivasha United", county="Nakuru")
        cls.team_a = Team.objects.create(club=cls.club_a, competition=cls.gilgil_cup)
        cls.team_b = Team.objects.create(club=cls.club_b, competition=cls.gilgil_cup)
        cls.fixture = Fixture.objects.create(
            competition=cls.gilgil_cup, round_number=1,
            home_team=cls.team_a, away_team=cls.team_b, kickoff=timezone.now(),
        )

    def grant(self, email, role, *, organisation=None, club=None, admin_unit=None):
        user = make_user(email)
        Membership.objects.create(
            user=user, role=role, organisation=organisation, club=club, admin_unit=admin_unit
        )
        return user


class RoleTableTests(TestCase):
    def test_every_role_has_actions_and_a_rank(self):
        for value, _label in Membership._meta.get_field("role").choices:
            self.assertIn(value, ROLE_ACTIONS, f"{value} has no actions")
            self.assertIn(value, ROLE_RANK, f"{value} has no rank")


class CascadingAuthorityTests(PermissionTestCase):
    def test_owner_covers_whole_organisation_but_not_another(self):
        owner = self.grant("owner@x.test", Role.ORG_OWNER, organisation=self.fkf)
        for target in (self.fkf, self.gilgil, self.gilgil_cup, self.mombasa_cup,
                       self.national_cup, self.team_a, self.fixture):
            self.assertTrue(has_authority_over(owner, COMPETITION_MANAGE, target), target)
        self.assertFalse(has_authority_over(owner, COMPETITION_MANAGE, self.sponsor_cup))
        self.assertFalse(has_authority_over(owner, COMPETITION_MANAGE, self.sponsor))

    def test_county_admin_covers_own_county_and_below_only(self):
        user = self.grant("county@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.nakuru)
        self.assertTrue(has_authority_over(user, ENTRY_REVIEW, self.nakuru))
        self.assertTrue(has_authority_over(user, ENTRY_REVIEW, self.gilgil))       # below
        self.assertTrue(has_authority_over(user, ENTRY_REVIEW, self.gilgil_cup))   # below
        self.assertTrue(has_authority_over(user, RESULT_ENTER, self.fixture))      # below
        self.assertFalse(has_authority_over(user, ENTRY_REVIEW, self.rift))        # above
        self.assertFalse(has_authority_over(user, ENTRY_REVIEW, self.mombasa))     # sideways
        self.assertFalse(has_authority_over(user, ENTRY_REVIEW, self.mombasa_cup))
        self.assertFalse(has_authority_over(user, ENTRY_REVIEW, self.national_cup))  # org level
        self.assertFalse(has_authority_over(user, ENTRY_REVIEW, self.fkf))

    def test_regional_admin_reaches_down_through_county_to_sub_county(self):
        user = self.grant("region@x.test", Role.REGIONAL_ADMIN, organisation=self.fkf, admin_unit=self.rift)
        self.assertTrue(has_authority_over(user, COMPETITION_MANAGE, self.gilgil_cup))
        self.assertFalse(has_authority_over(user, COMPETITION_MANAGE, self.mombasa_cup))

    def test_sub_county_admin_cannot_reach_up(self):
        user = self.grant("sub@x.test", Role.SUB_COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.gilgil)
        self.assertTrue(has_authority_over(user, COMPETITION_MANAGE, self.gilgil_cup))
        self.assertFalse(has_authority_over(user, COMPETITION_MANAGE, self.nakuru))

    def test_unit_role_without_a_unit_gets_nothing(self):
        user = self.grant("broken@x.test", Role.COUNTY_ADMIN, organisation=self.fkf)
        self.assertFalse(has_authority_over(user, COMPETITION_MANAGE, self.gilgil_cup))
        self.assertFalse(has_authority_over(user, COMPETITION_MANAGE, self.fkf))

    def test_tournament_manager_is_organisation_wide_unless_narrowed(self):
        wide = self.grant("tm@x.test", Role.TOURNAMENT_MANAGER, organisation=self.sponsor)
        self.assertTrue(has_authority_over(wide, COMPETITION_MANAGE, self.sponsor_cup))
        self.assertFalse(has_authority_over(wide, COMPETITION_MANAGE, self.gilgil_cup))

        narrow = self.grant("tm2@x.test", Role.TOURNAMENT_MANAGER, organisation=self.fkf, admin_unit=self.nakuru)
        self.assertTrue(has_authority_over(narrow, COMPETITION_MANAGE, self.gilgil_cup))
        self.assertFalse(has_authority_over(narrow, COMPETITION_MANAGE, self.national_cup))

    def test_each_role_gets_only_its_actions(self):
        league = self.grant("league@x.test", Role.LEAGUE_ADMIN, organisation=self.fkf, admin_unit=self.nakuru)
        self.assertTrue(has_authority_over(league, ENTRY_REVIEW, self.gilgil_cup))
        self.assertFalse(has_authority_over(league, MEMBER_MANAGE, self.gilgil))

        referee = self.grant("ref@x.test", Role.REFEREE, organisation=self.fkf)
        self.assertTrue(has_authority_over(referee, RESULT_ENTER, self.fixture))
        self.assertFalse(has_authority_over(referee, COMPETITION_MANAGE, self.gilgil_cup))
        self.assertFalse(has_authority_over(referee, ENTRY_REVIEW, self.gilgil_cup))

    def test_unit_from_another_organisation_is_never_covered(self):
        user = self.grant("owner2@x.test", Role.ORG_OWNER, organisation=self.fkf)
        self.assertFalse(has_authority_over(user, COMPETITION_MANAGE, self.sponsor_unit))

    def test_memberships_add_up_across_organisations(self):
        user = self.grant("multi@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.nakuru)
        Membership.objects.create(user=user, role=Role.TOURNAMENT_MANAGER, organisation=self.sponsor)
        self.assertTrue(has_authority_over(user, COMPETITION_MANAGE, self.gilgil_cup))
        self.assertTrue(has_authority_over(user, COMPETITION_MANAGE, self.sponsor_cup))
        self.assertFalse(has_authority_over(user, COMPETITION_MANAGE, self.mombasa_cup))

    def test_inactive_organisation_grants_nothing(self):
        user = self.grant("owner3@x.test", Role.ORG_OWNER, organisation=self.sponsor)
        self.sponsor.is_active = False
        self.sponsor.save()
        self.assertFalse(has_authority_over(user, COMPETITION_MANAGE, self.sponsor_cup))
        self.assertFalse(Authority(user).is_member_of(self.sponsor))

    def test_anonymous_and_inactive_users_have_no_authority(self):
        self.assertFalse(has_authority_over(AnonymousUser(), COMPETITION_MANAGE, self.gilgil_cup))
        user = self.grant("gone@x.test", Role.ORG_OWNER, organisation=self.fkf)
        user.is_active = False
        user.save()
        self.assertFalse(has_authority_over(user, COMPETITION_MANAGE, self.gilgil_cup))

    def test_unknown_target_is_an_error_not_a_silent_yes_or_no(self):
        user = self.grant("owner4@x.test", Role.ORG_OWNER, organisation=self.fkf)
        with self.assertRaises(TypeError):
            has_authority_over(user, COMPETITION_MANAGE, user)


class ClubAuthorityTests(PermissionTestCase):
    def test_club_admin_controls_only_their_own_club(self):
        user = self.grant("club@x.test", Role.CLUB_ADMIN, club=self.club_a)
        self.assertTrue(has_authority_over(user, CLUB_MANAGE, self.club_a))
        self.assertTrue(has_authority_over(user, SQUAD_MANAGE, self.club_a))
        self.assertFalse(has_authority_over(user, CLUB_MANAGE, self.club_b))

    def test_coach_can_manage_squad_but_not_the_club(self):
        user = self.grant("coach@x.test", Role.COACH, club=self.club_a)
        self.assertTrue(has_authority_over(user, SQUAD_MANAGE, self.club_a))
        self.assertFalse(has_authority_over(user, CLUB_MANAGE, self.club_a))

    def test_organisation_owner_has_no_power_over_a_club(self):
        owner = self.grant("owner5@x.test", Role.ORG_OWNER, organisation=self.fkf)
        self.assertFalse(has_authority_over(owner, CLUB_MANAGE, self.club_a))
        self.assertFalse(has_authority_over(owner, SQUAD_MANAGE, self.club_a))

    def test_club_admin_has_no_power_over_competitions(self):
        user = self.grant("club2@x.test", Role.CLUB_ADMIN, club=self.club_a)
        self.assertFalse(has_authority_over(user, COMPETITION_MANAGE, self.gilgil_cup))


class AssignRoleTests(PermissionTestCase):
    def test_owner_can_appoint_anyone_in_the_organisation(self):
        owner = Authority(self.grant("o@x.test", Role.ORG_OWNER, organisation=self.fkf))
        self.assertTrue(owner.can_assign_role(Role.ORG_OWNER, organisation=self.fkf))
        self.assertTrue(owner.can_assign_role(Role.ORG_ADMIN, organisation=self.fkf))
        self.assertTrue(owner.can_assign_role(Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.mombasa))
        self.assertFalse(owner.can_assign_role(Role.ORG_ADMIN, organisation=self.sponsor))

    def test_org_admin_cannot_create_equals_or_owners(self):
        admin = Authority(self.grant("a@x.test", Role.ORG_ADMIN, organisation=self.fkf))
        self.assertFalse(admin.can_assign_role(Role.ORG_OWNER, organisation=self.fkf))
        self.assertFalse(admin.can_assign_role(Role.ORG_ADMIN, organisation=self.fkf))
        self.assertTrue(admin.can_assign_role(Role.REGIONAL_ADMIN, organisation=self.fkf, admin_unit=self.rift))

    def test_regional_admin_appoints_only_below_and_only_inside_their_region(self):
        region = Authority(self.grant("r@x.test", Role.REGIONAL_ADMIN, organisation=self.fkf, admin_unit=self.rift))
        self.assertTrue(region.can_assign_role(Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.nakuru))
        self.assertTrue(region.can_assign_role(Role.LEAGUE_ADMIN, organisation=self.fkf, admin_unit=self.gilgil))
        self.assertFalse(region.can_assign_role(Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.mombasa))
        self.assertFalse(region.can_assign_role(Role.REGIONAL_ADMIN, organisation=self.fkf, admin_unit=self.rift))
        self.assertFalse(region.can_assign_role(Role.ORG_ADMIN, organisation=self.fkf))
        # an organisation-wide role would escape the region
        self.assertFalse(region.can_assign_role(Role.TOURNAMENT_MANAGER, organisation=self.fkf))

    def test_unit_role_must_name_a_unit(self):
        owner = Authority(self.grant("o2@x.test", Role.ORG_OWNER, organisation=self.fkf))
        self.assertFalse(owner.can_assign_role(Role.COUNTY_ADMIN, organisation=self.fkf))

    def test_roles_without_member_manage_cannot_assign(self):
        league = Authority(self.grant("l@x.test", Role.LEAGUE_ADMIN, organisation=self.fkf, admin_unit=self.nakuru))
        self.assertFalse(league.can_assign_role(Role.REFEREE, organisation=self.fkf, admin_unit=self.gilgil))

    def test_club_admin_appoints_coaches_only(self):
        admin = Authority(self.grant("c@x.test", Role.CLUB_ADMIN, club=self.club_a))
        self.assertTrue(admin.can_assign_role(Role.COACH, club=self.club_a))
        self.assertFalse(admin.can_assign_role(Role.CLUB_ADMIN, club=self.club_a))
        self.assertFalse(admin.can_assign_role(Role.COACH, club=self.club_b))
        self.assertFalse(admin.can_assign_role(Role.REFEREE, club=self.club_a))

    def test_a_place_must_be_named_exactly_once(self):
        owner = Authority(self.grant("o3@x.test", Role.ORG_OWNER, organisation=self.fkf))
        self.assertFalse(owner.can_assign_role(Role.COACH))
        self.assertFalse(owner.can_assign_role(Role.COACH, organisation=self.fkf, club=self.club_a))

class ActionsOverTests(PermissionTestCase):
    def test_actions_over_reports_what_the_user_may_do_there(self):
        user = self.grant("ao@x.test", Role.COUNTY_ADMIN, organisation=self.fkf, admin_unit=self.nakuru)
        authority = Authority(user)
        self.assertEqual(authority.actions_over(self.gilgil_cup), set(ROLE_ACTIONS[Role.COUNTY_ADMIN]))
        self.assertEqual(authority.actions_over(self.mombasa_cup), set())
        self.assertEqual(authority.actions_over(self.national_cup), set())

    def test_actions_over_a_club(self):
        coach = Authority(self.grant("ao2@x.test", Role.COACH, club=self.club_a))
        self.assertEqual(coach.actions_over(self.club_a), {SQUAD_MANAGE})
        self.assertEqual(coach.actions_over(self.club_b), set())        