from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.models import Membership, User
from clubs.models import Club, Team
from federation.models import AdminUnit, Competition

from .models import Organisation


class TenancyTests(TestCase):
    def setUp(self):
        self.fkf = Organisation.objects.create(
            name="FKF", slug="fkf", kind=Organisation.Kind.FEDERATION
        )
        self.sponsor = Organisation.objects.create(
            name="Sponsor", slug="sponsor", kind=Organisation.Kind.COMPANY
        )
        self.fkf_comp = Competition.objects.create(
            organisation=self.fkf, name="Division One"
        )
        self.sponsor_comp = Competition.objects.create(
            organisation=self.sponsor, name="Sponsor Cup"
        )

    def test_for_organisation_returns_only_that_organisations_rows(self):
        self.assertEqual(
            list(Competition.objects.for_organisation(self.fkf)), [self.fkf_comp]
        )
        self.assertEqual(
            list(Competition.objects.for_organisation(self.sponsor)),
            [self.sponsor_comp],
        )

    def test_same_competition_name_is_allowed_in_different_organisations(self):
        Competition.objects.create(organisation=self.sponsor, name="Division One")

    def test_duplicate_name_in_one_organisation_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Competition.objects.create(organisation=self.fkf, name="Division One")

    def test_one_club_can_enter_competitions_of_two_organisations(self):
        club = Club.objects.create(name="Gilgil Town FC", county="Nakuru")
        Team.objects.create(club=club, competition=self.fkf_comp)
        Team.objects.create(club=club, competition=self.sponsor_comp)
        self.assertEqual(club.teams.count(), 2)


class MembershipTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="admin@example.com", password="a-long-test-password-1"
        )
        self.fkf = Organisation.objects.create(
            name="FKF", slug="fkf", kind=Organisation.Kind.FEDERATION
        )
        self.sponsor = Organisation.objects.create(
            name="Sponsor", slug="sponsor", kind=Organisation.Kind.COMPANY
        )
        self.club = Club.objects.create(name="Gilgil Town FC")

    def test_valid_organisation_membership(self):
        Membership(
            user=self.user, organisation=self.fkf, role=Membership.Role.COUNTY_ADMIN
        ).full_clean()

    def test_club_role_cannot_be_used_at_organisation_level(self):
        with self.assertRaises(ValidationError):
            Membership(
                user=self.user, organisation=self.fkf, role=Membership.Role.CLUB_ADMIN
            ).full_clean()

    def test_database_requires_exactly_one_scope(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Membership.objects.create(user=self.user, role=Membership.Role.ORG_ADMIN)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Membership.objects.create(
                user=self.user,
                organisation=self.fkf,
                club=self.club,
                role=Membership.Role.ORG_ADMIN,
            )

    def test_admin_unit_must_belong_to_the_same_organisation(self):
        foreign_unit = AdminUnit.objects.create(
            organisation=self.sponsor, name="Elsewhere", level=AdminUnit.Level.COUNTY
        )
        with self.assertRaises(ValidationError):
            Membership(
                user=self.user,
                organisation=self.fkf,
                role=Membership.Role.COUNTY_ADMIN,
                admin_unit=foreign_unit,
            ).full_clean()