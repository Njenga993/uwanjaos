"""
Club side of the platform: register a club, run it, enter competitions.

Same rules as the organiser API: ask accounts.permissions what this user may
do, answer 404 for "no access at all" and 403 for "may look, may not do this".
"""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import CLUB_MANAGE, ENTRY_APPLY, Authority
from federation.models import Competition

from payments.services import fee_summary, payment_status

from .kenya import COUNTIES

from .models import Club, Team

MAX_CLUBS_PER_USER = 3
DUPLICATE_CLUB = (
    "A club with this name already exists in that county. "
    "If it is your club, contact UwanjaOS support to claim it."
)


def error(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({"detail": message}, status=code)


def load_club(authority, pk, action=None):
    club = get_object_or_404(Club, pk=pk)
    actions = authority.actions_over(club)
    if not actions:
        raise Http404
    if action is not None and action not in actions:
        raise PermissionDenied("Your role does not allow this.")
    return club, actions


def club_summary(club, actions):
    return {
        "id": club.id,
        "name": club.name,
        "county": club.county,
        "home_venue": club.home_venue,
        "is_verified": club.is_verified,
        "crest": club.crest_url,
        "can": sorted(actions),
    }


def competition_card(competition):
    season = competition.season
    return {
        "id": competition.id,
        "name": competition.name,
        "organisation": {
            "slug": competition.organisation.slug,
            "name": competition.organisation.name,
        },
        "league": season.league.name if season else None,
        "season": season.name if season else None,
        "format_label": competition.get_format_display(),
        "starts_on": competition.starts_on,
        "entry_fee_cents": competition.entry_fee_cents,
        "currency": competition.currency,
        "allow_instalments": competition.allow_instalments,
        "min_deposit_percent": competition.min_deposit_percent,
        "balance_due_on": competition.balance_due_on,
    }


class ClubInput(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    county = serializers.ChoiceField(choices=COUNTIES)
    home_venue = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")


class ClubUpdateInput(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    county = serializers.ChoiceField(choices=COUNTIES, required=False)
    home_venue = serializers.CharField(max_length=150, required=False, allow_blank=True)


class CountiesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(COUNTIES)


class ClubCreateView(APIView):
    """Anyone with a verified account can register a club and becomes its admin."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ClubInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        owned = Membership.objects.filter(
            user=request.user, role=Membership.Role.CLUB_ADMIN
        ).count()
        if owned >= MAX_CLUBS_PER_USER:
            return error(f"You can register up to {MAX_CLUBS_PER_USER} clubs.")
        if Club.objects.filter(
            name__iexact=data["name"], county__iexact=data["county"]
        ).exists():
            return error(DUPLICATE_CLUB)

        try:
            with transaction.atomic():
                club = Club.objects.create(**data)
                Membership.objects.create(
                    user=request.user, role=Membership.Role.CLUB_ADMIN, club=club
                )
        except IntegrityError:
            return error(DUPLICATE_CLUB)

        actions = Authority(request.user).actions_over(club)
        return Response(club_summary(club, actions), status=status.HTTP_201_CREATED)


class ClubDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        authority = Authority(request.user)
        club, actions = load_club(authority, pk)

        teams = (
            club.teams.select_related("competition__organisation")
            .annotate(fixture_count=Count("competition__fixtures", distinct=True))
            .order_by("-created_at")
        )
        body = club_summary(club, actions)
        body["entries"] = [
            {
                "id": t.id,
                "status": t.status,
                "status_label": t.get_status_display(),
                "can_withdraw": t.fixture_count == 0 and not t.payments.filter(status="paid").exists(),
                "payment_status": payment_status(t),
                "fee": fee_summary(t),
                "competition": {
                    "id": t.competition_id,
                    "name": t.competition.name,
                    "organisation": t.competition.organisation.name,
                    "starts_on": t.competition.starts_on,
                    "entry_fee_cents": t.competition.entry_fee_cents,
                    "currency": t.competition.currency,
                    "format": t.competition.format,
                },
            }
            for t in teams
        ]
        return Response(body)

    def patch(self, request, pk):
        authority = Authority(request.user)
        club, actions = load_club(authority, pk, CLUB_MANAGE)

        serializer = ClubUpdateInput(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        identity_changes = {
            f: v for f, v in data.items()
            if f in ("name", "county") and v != getattr(club, f)
        }
        if identity_changes and club.is_verified:
            return error(
                "A verified club's name and county can only be changed by UwanjaOS support.",
                status.HTTP_409_CONFLICT,
            )
        if identity_changes:
            new_name = data.get("name", club.name)
            new_county = data.get("county", club.county)
            clash = (
                Club.objects.filter(name__iexact=new_name, county__iexact=new_county)
                .exclude(pk=club.pk)
                .exists()
            )
            if clash:
                return error(DUPLICATE_CLUB)

        for field, value in data.items():
            setattr(club, field, value)
        try:
            club.save(update_fields=list(data) or None)
        except IntegrityError:
            return error(DUPLICATE_CLUB)
        return Response(club_summary(club, actions))


class OpenCompetitionsView(APIView):
    """Competitions currently taking entries. Public: nothing secret in here."""

    permission_classes = [AllowAny]

    def get(self, request):
        competitions = (
            Competition.objects.filter(entries_open=True, organisation__is_active=True)
            .annotate(fixture_count=Count("fixtures"))
            .filter(fixture_count=0)
            .select_related("organisation", "season__league")
            .order_by("starts_on", "name")
        )
        return Response([competition_card(c) for c in competitions])


def entry_body(team):
    return {"id": team.id, "status": team.status, "status_label": team.get_status_display()}


class ClubEntriesView(APIView):
    """Enter a competition. The organiser then approves or rejects the entry."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        authority = Authority(request.user)
        club, _ = load_club(authority, pk, ENTRY_APPLY)

        try:
            competition_id = int(request.data.get("competition"))
        except (TypeError, ValueError):
            return error("Choose a competition.")

        competition = Competition.objects.filter(
            pk=competition_id, organisation__is_active=True
        ).first()
        if competition is None:
            return error("That competition does not exist.")
        if not competition.entries_open or competition.fixtures.exists():
            return error("Entries are closed for this competition.")
        if Team.objects.filter(club=club, competition=competition).exists():
            return error("Your club has already entered this competition.")

        try:
            with transaction.atomic():
                team = Team.objects.create(club=club, competition=competition)
        except IntegrityError:
            return error("Your club has already entered this competition.")
        return Response(entry_body(team), status=status.HTTP_201_CREATED)


class ClubEntryDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk, team_id):
        authority = Authority(request.user)
        club, _ = load_club(authority, pk, ENTRY_APPLY)
        team = get_object_or_404(Team, pk=team_id, club=club)

        if team.competition.fixtures.exists():
            return error(
                "Fixtures have been generated, so this entry cannot be withdrawn here. "
                "Contact the organiser.",
                status.HTTP_409_CONFLICT,
            )
        # Money records are never thrown away. A paid entry stays; an unpaid one
        # can go, but not while a payment prompt may still be answered on a phone.
        if team.payments.filter(status="paid").exists():
            return error(
                "This entry's fee is already paid, so it cannot be withdrawn here. "
                "Contact the organiser about a refund.",
                status.HTTP_409_CONFLICT,
            )
        waiting = team.payments.filter(
            status="pending", created_at__gte=timezone.now() - timedelta(minutes=10)
        )
        if waiting.exists():
            return error(
                "A payment is waiting for the phone. Finish or cancel it, then try again.",
                status.HTTP_409_CONFLICT,
            )
        with transaction.atomic():
            team.payments.all().delete()  # cancelled, failed or expired attempts only
            team.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
