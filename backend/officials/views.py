"""Match officials API: the register, match assignments, abandonment and the committee's review."""

from datetime import datetime, time, timedelta

from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import COMPETITION_MANAGE, RESULT_ENTER, Authority
from federation.models import Competition
from federation.organiser_views import error, member_organisation, require
from matches.event_views import FIXTURE_RELATED, load_fixture
from matches.models import Fixture
from matches.serializers import FixtureSerializer

from . import services
from .models import Abandonment, FixtureOfficial, Official

ROLE_KEYS = [r.value for r in services.ROLE_ORDER]  # cr, ar1, ar2, mc
TEXT_FIELDS = ("name", "email", "phone", "licence_number", "county")


def official_body(o):
    return {
        "id": o.id,
        "name": o.name,
        "kind": o.kind,
        "kind_label": o.get_kind_display(),
        "email": o.email,
        "phone": o.phone,
        "licence_number": o.licence_number,
        "county": o.county,
        "is_active": o.is_active,
        "has_login": o.user_id is not None,
        "matches": getattr(o, "match_count", None),
    }


def fixture_brief(fixture, include_reason=False):
    return {
        "id": fixture.id,
        "competition": {"id": fixture.competition_id, "name": fixture.competition.name},
        "round_number": fixture.round_number,
        "stage": fixture.stage,
        "group": fixture.group,
        "home_pens": fixture.home_pens,
        "away_pens": fixture.away_pens,
        "home_team": fixture.home_team.club.name,
        "away_team": fixture.away_team.club.name,
        "kickoff": fixture.kickoff,
        "venue": fixture.venue,
        "status": fixture.status,
        "home_goals": fixture.home_goals,
        "away_goals": fixture.away_goals,
        "walkover": fixture.walkover,
        "officials": services.officials_body(fixture),
        "abandonment": services.abandonment_body(fixture, include_reason=include_reason),
    }


def clean_text(data, field):
    value = data.get(field, "")
    return value.strip() if isinstance(value, str) else ""


def manage_registry(authority, organisation):
    if not authority.can(COMPETITION_MANAGE, organisation):
        raise PermissionDenied("Only organisation-wide administrators can change the officials register.")


# ---- the register -------------------------------------------------------
class OrganisationOfficialsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        authority = Authority(request.user)
        organisation = member_organisation(authority, slug)
        officials = Official.objects.filter(organisation=organisation).annotate(match_count=Count("assignments"))
        return Response(
            {
                "can_manage": authority.can(COMPETITION_MANAGE, organisation),
                "officials": [official_body(o) for o in officials],
            }
        )

    def post(self, request, slug):
        authority = Authority(request.user)
        organisation = member_organisation(authority, slug)
        manage_registry(authority, organisation)
        data = request.data
        name, email = clean_text(data, "name"), clean_text(data, "email").lower()
        if len(name) < 2:
            return error("Enter the official's name.")
        if data.get("kind") not in Official.Kind.values:
            return error("Choose referee, assistant referee or match commissioner.")
        if email and Official.objects.filter(organisation=organisation, email__iexact=email).exists():
            return error("An official with that email is already on the register.", status.HTTP_409_CONFLICT)
        official = Official.objects.create(
            organisation=organisation, name=name, kind=data["kind"], email=email,
            phone=clean_text(data, "phone"), licence_number=clean_text(data, "licence_number"),
            county=clean_text(data, "county"),
        )
        services.link_user(official)
        return Response(official_body(official), status=status.HTTP_201_CREATED)


class OfficialDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _load(self, request, slug, official_id):
        authority = Authority(request.user)
        organisation = member_organisation(authority, slug)
        manage_registry(authority, organisation)
        return get_object_or_404(Official, pk=official_id, organisation=organisation)

    def patch(self, request, slug, official_id):
        official = self._load(request, slug, official_id)
        data = request.data
        for field in TEXT_FIELDS:
            if field in data:
                value = clean_text(data, field)
                official_value = value.lower() if field == "email" else value
                if field == "name" and len(value) < 2:
                    return error("Enter the official's name.")
                setattr(official, field, official_value)
        if "kind" in data:
            if data["kind"] not in Official.Kind.values:
                return error("Choose referee, assistant referee or match commissioner.")
            official.kind = data["kind"]
        if "is_active" in data:
            official.is_active = bool(data["is_active"])
        clash = (
            official.email
            and Official.objects.filter(organisation=official.organisation, email__iexact=official.email)
            .exclude(pk=official.pk)
            .exists()
        )
        if clash:
            return error("Another official already uses that email.", status.HTTP_409_CONFLICT)
        official.user = None if "email" in data else official.user
        official.save()
        services.link_user(official)
        return Response(official_body(official))

    def delete(self, request, slug, official_id):
        official = self._load(request, slug, official_id)
        if official.assignments.exists():
            return error(
                "This official has match appointments. Mark them inactive instead of deleting.",
                status.HTTP_409_CONFLICT,
            )
        official.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---- appointing officials to a match -----------------------------------
class FixtureOfficialsView(APIView):
    permission_classes = [IsAuthenticated]

    def _body(self, fixture, actions):
        pool = Official.objects.filter(organisation=fixture.competition.organisation, is_active=True)
        return {
            "fixture": fixture_brief(fixture),
            "can_edit": COMPETITION_MANAGE in actions,
            "seats": {
                a.role: {"official": a.official_id, "name": a.official.name, "auto": a.auto}
                for a in fixture.officials.select_related("official")
            },
            "pool": [official_body(o) for o in pool],
            "recorders_locked": bool(services.recorders_with_login(fixture)),
        }

    def get(self, request, pk):
        fixture = load_fixture(pk)
        actions = require(Authority(request.user), fixture)
        return Response(self._body(fixture, actions))

    def put(self, request, pk):
        fixture = load_fixture(pk)
        actions = require(Authority(request.user), fixture, COMPETITION_MANAGE)
        if fixture.status == Fixture.Status.PLAYED:
            return error("This match has been played, so its officials can no longer change.", status.HTTP_409_CONFLICT)
        organisation = fixture.competition.organisation
        picks = {}
        for key in ROLE_KEYS:
            if key not in request.data:
                continue
            value = request.data[key]
            if value in (None, ""):
                picks[key] = None
                continue
            try:
                official = Official.objects.get(pk=int(value), organisation=organisation)
            except (TypeError, ValueError, Official.DoesNotExist):
                return error("Choose officials from this organisation's register.")
            picks[key] = official
        problem = services.set_officials(fixture, picks, request.user)
        if problem:
            return error(problem, status.HTTP_409_CONFLICT)
        return Response(self._body(fixture, actions))


class AutoAssignView(APIView):
    """Fill the empty official seats for a window of matches (default: the next 7 days)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        competition = get_object_or_404(
            Competition.objects.select_related("organisation", "season__league__admin_unit"), pk=pk
        )
        require(Authority(request.user), competition, COMPETITION_MANAGE)
        tz = timezone.get_current_timezone()
        start = end = None
        try:
            if request.data.get("from"):
                start = datetime.combine(datetime.strptime(request.data["from"], "%Y-%m-%d").date(), time.min, tz)
            if request.data.get("to"):
                end = datetime.combine(datetime.strptime(request.data["to"], "%Y-%m-%d").date(), time.max, tz)
        except ValueError:
            return error("Dates must look like 2026-12-19.")
        if start and not end:
            end = start + timedelta(days=7)
        if start and end and end < start:
            return error("The end date is before the start date.")
        result = services.auto_assign(competition=competition, start=start, end=end, user=request.user)
        return Response(result)


# ---- abandoned matches ---------------------------------------------------
class AbandonView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        fixture = load_fixture(pk)
        actions = services.recorder_actions(request.user, fixture)
        if not actions:
            raise Http404
        if RESULT_ENTER not in actions:
            raise PermissionDenied("Only the match's centre referee or commissioner can do this.")
        minute = request.data.get("minute")
        if isinstance(minute, str) and minute.strip().isdigit():
            minute = int(minute)
        abandonment, problem = services.abandon(fixture, minute, request.data.get("reason"), request.user)
        if problem:
            return error(problem, status.HTTP_409_CONFLICT if "already" in problem else status.HTTP_400_BAD_REQUEST)
        return Response(FixtureSerializer(fixture).data, status=status.HTTP_201_CREATED)


class CompetitionIssuesView(APIView):
    """What the league committee reviews: abandoned matches and walkovers."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        competition = get_object_or_404(
            Competition.objects.select_related("organisation", "season__league__admin_unit"), pk=pk
        )
        require(Authority(request.user), competition, COMPETITION_MANAGE)
        abandonments = (
            Abandonment.objects.filter(fixture__competition=competition)
            .select_related("fixture__home_team__club", "fixture__away_team__club", "fixture__competition", "reported_by")
            .order_by("resolved_at", "-reported_at")  # open ones (null) first
        )
        walkovers = (
            competition.fixtures.exclude(walkover="")
            .select_related("home_team__club", "away_team__club", "competition")
            .order_by("round_number", "kickoff")
        )
        return Response(
            {
                "abandoned": [
                    {
                        "id": a.id,
                        "fixture": fixture_brief(a.fixture, include_reason=True),
                        "minute": a.minute,
                        "reason": a.reason,
                        "home_goals": a.home_goals,
                        "away_goals": a.away_goals,
                        "reported_by": a.reported_by.email if a.reported_by else None,
                        "reported_at": a.reported_at,
                        "open": a.is_open,
                        "decision": a.decision,
                        "decision_label": a.get_decision_display() if a.decision else "",
                        "note": a.note,
                    }
                    for a in abandonments
                ],
                "walkovers": [fixture_brief(f) for f in walkovers],
            }
        )


class ResolveAbandonmentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        abandonment = get_object_or_404(
            Abandonment.objects.select_related(*(f"fixture__{r}" for r in FIXTURE_RELATED)), pk=pk
        )
        require(Authority(request.user), abandonment.fixture, COMPETITION_MANAGE)
        response, problem = services.resolve_abandonment(
            abandonment, request.data.get("decision"), request.data.get("note"), request.user
        )
        if response is not None and response.status_code >= 400:
            return response
        if problem:
            return error(problem, status.HTTP_409_CONFLICT if "already" in problem else status.HTTP_400_BAD_REQUEST)
        return Response({"ok": True, "decision": abandonment.decision})


# ---- the official's own page -----------------------------------------------
class MyOfficiatingView(APIView):
    """Matches the signed-in official is appointed to."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        for official in Official.objects.filter(user__isnull=True, email__iexact=request.user.email):
            services.link_user(official)
        profiles = list(
            Official.objects.filter(user=request.user, is_active=True).select_related("organisation")
        )
        rows = (
            FixtureOfficial.objects.filter(official__in=profiles)
            .select_related(
                "fixture__home_team__club", "fixture__away_team__club", "fixture__competition", "official"
            )
        )
        far = timezone.now() + timedelta(days=36500)
        matches = []
        for row in sorted(rows, key=lambda r: (r.fixture.kickoff or far, r.fixture_id)):
            item = fixture_brief(row.fixture)
            item["my_role"] = row.role
            item["my_role_label"] = row.get_role_display()
            item["can_record"] = row.role in services.RECORDERS
            matches.append(item)
        return Response(
            {
                "profiles": [
                    {
                        "id": p.id,
                        "name": p.name,
                        "kind_label": p.get_kind_display(),
                        "licence_number": p.licence_number,
                        "organisation": {"name": p.organisation.name, "slug": p.organisation.slug},
                    }
                    for p in profiles
                ],
                "matches": matches,
            }
        )
