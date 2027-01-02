"""
Organiser API: create and run competitions.

Every view does the same three things:
  1. find the thing,
  2. ask accounts.permissions what THIS user may do to it,
  3. answer 404 (no access at all, so existence is not revealed),
     403 (can see it, may not do this), or go ahead.
"""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import (
    COMPETITION_MANAGE,
    ENTRY_REVIEW,
    RESULT_ENTER,
    Authority,
)
from clubs.models import Team
from matches.events import has_goal_events, score_from_events
from matches.groups import group_tables
from matches.knockout import draw_next_round, knockout_summary, undo_last_round
from matches.models import Fixture
from matches.serializers import FixtureSerializer
from matches.services import generate_fixtures
from officials.services import open_abandonment
from organisations.models import Organisation
from payments.services import fee_summary, payment_status

from .models import Competition, Season

MAX_FEE_CENTS = 100_000_000  # KES 1,000,000
COMPETITION_RELATED = ("organisation", "season__league__admin_unit")
KNOCKOUT_FORMATS = (Competition.Format.CUP, Competition.Format.GROUPS_KNOCKOUT)


# ---- helpers -----------------------------------------------------------
def member_organisation(authority, slug):
    organisation = get_object_or_404(Organisation, slug=slug, is_active=True)
    if not authority.is_member_of(organisation):
        raise Http404
    return organisation


def require(authority, target, action=None):
    """Return the user's actions on `target`; 404 if none, 403 if `action` is missing."""
    actions = authority.actions_over(target)
    if not actions:
        raise Http404
    if action is not None and action not in actions:
        raise PermissionDenied("Your role does not allow this.")
    return actions


def validate_whole_shillings(value):
    if value % 100:
        raise serializers.ValidationError(
            "Enter a whole number of shillings (M-Pesa does not accept cents)."
        )


def error(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({"detail": message}, status=code)


def competition_summary(competition, actions):
    season = competition.season
    league = season.league if season else None
    unit = league.admin_unit if league else None
    return {
        "id": competition.id,
        "name": competition.name,
        "format": competition.format,
        "format_label": competition.get_format_display(),
        "starts_on": competition.starts_on,
        "entry_fee_cents": competition.entry_fee_cents,
        "currency": competition.currency,
        "entries_open": competition.entries_open,
        "allow_instalments": competition.allow_instalments,
        "min_deposit_percent": competition.min_deposit_percent,
        "balance_due_on": competition.balance_due_on,
        "lock_lineups_when_overdue": competition.lock_lineups_when_overdue,
        "season": {"id": season.id, "name": season.name} if season else None,
        "league": {"id": league.id, "name": league.name} if league else None,
        "admin_unit": (
            {"id": unit.id, "name": unit.name, "level": unit.level} if unit else None
        ),
        "can": sorted(actions),
    }


def instalment_problem(allow, percent, due_on, fee_cents):
    """A message if these instalment settings do not make sense together, else None."""
    if not allow:
        return None
    if fee_cents == 0:
        return "A free competition has nothing to pay in instalments."
    if not (1 <= percent <= 99):
        return "The minimum deposit must be between 1 and 99 percent."
    if due_on is None:
        return "Choose the date the balance is due."
    return None


# ---- input validation ----------------------------------------------------
class CompetitionCreateInput(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    format = serializers.ChoiceField(
        choices=Competition.Format.choices, default=Competition.Format.LEAGUE
    )
    season = serializers.PrimaryKeyRelatedField(
        queryset=Season.objects.none(), allow_null=True, required=False
    )
    starts_on = serializers.DateField(allow_null=True, required=False)
    entry_fee_cents = serializers.IntegerField(
        min_value=0, max_value=MAX_FEE_CENTS, default=0, validators=[validate_whole_shillings]
    )
    entries_open = serializers.BooleanField(default=False)
    allow_instalments = serializers.BooleanField(default=False)
    min_deposit_percent = serializers.IntegerField(min_value=1, max_value=99, default=50)
    balance_due_on = serializers.DateField(allow_null=True, required=False)
    lock_lineups_when_overdue = serializers.BooleanField(default=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        organisation = self.context["organisation"]
        # Only this organisation's seasons are even visible to the field.
        self.fields["season"].queryset = Season.objects.filter(
            league__organisation=organisation
        ).select_related("league__admin_unit")


class CompetitionUpdateInput(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    starts_on = serializers.DateField(allow_null=True, required=False)
    entry_fee_cents = serializers.IntegerField(
        min_value=0, max_value=MAX_FEE_CENTS, required=False, validators=[validate_whole_shillings]
    )
    entries_open = serializers.BooleanField(required=False)
    allow_instalments = serializers.BooleanField(required=False)
    min_deposit_percent = serializers.IntegerField(min_value=1, max_value=99, required=False)
    balance_due_on = serializers.DateField(allow_null=True, required=False)
    lock_lineups_when_overdue = serializers.BooleanField(required=False)


class ResultInput(serializers.Serializer):
    home_goals = serializers.IntegerField(min_value=0, max_value=99, allow_null=True)
    away_goals = serializers.IntegerField(min_value=0, max_value=99, allow_null=True)
    # Knockout cups only: the penalty shoot-out score for a match that finished level.
    home_pens = serializers.IntegerField(
        min_value=0, max_value=99, allow_null=True, required=False, default=None
    )
    away_pens = serializers.IntegerField(
        min_value=0, max_value=99, allow_null=True, required=False, default=None
    )

    def validate(self, attrs):
        if (attrs["home_goals"] is None) != (attrs["away_goals"] is None):
            raise serializers.ValidationError("Enter both scores, or clear both.")
        if (attrs["home_pens"] is None) != (attrs["away_pens"] is None):
            raise serializers.ValidationError("Enter both shoot-out scores, or neither.")
        return attrs


# ---- views ---------------------------------------------------------------
class OrganisationCompetitionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        authority = Authority(request.user)
        organisation = member_organisation(authority, slug)

        competitions = (
            Competition.objects.filter(organisation=organisation)
            .select_related(*COMPETITION_RELATED)
            .annotate(
                approved_count=Count("teams", filter=Q(teams__status="approved"), distinct=True),
                pending_count=Count("teams", filter=Q(teams__status="pending"), distinct=True),
                fixture_count=Count("fixtures", distinct=True),
            )
            .order_by("-starts_on", "name")
        )

        results = []
        for competition in competitions:
            actions = authority.actions_over(competition)
            if not actions:
                continue  # outside this user's part of the organisation
            summary = competition_summary(competition, actions)
            summary["approved_teams"] = competition.approved_count
            summary["pending_teams"] = competition.pending_count
            summary["fixtures"] = competition.fixture_count
            results.append(summary)
        return Response(results)

    def post(self, request, slug):
        authority = Authority(request.user)
        organisation = member_organisation(authority, slug)

        serializer = CompetitionCreateInput(
            data=request.data, context={"organisation": organisation}
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        season = data.get("season")

        candidate = Competition(
            organisation=organisation,
            season=season,
            name=data["name"],
            format=data["format"],
            starts_on=data.get("starts_on"),
            entry_fee_cents=data["entry_fee_cents"],
            entries_open=data["entries_open"],
            allow_instalments=data["allow_instalments"],
            min_deposit_percent=data["min_deposit_percent"],
            balance_due_on=data.get("balance_due_on"),
            lock_lineups_when_overdue=data["lock_lineups_when_overdue"],
        )
        problem = instalment_problem(
            candidate.allow_instalments, candidate.min_deposit_percent,
            candidate.balance_due_on, candidate.entry_fee_cents,
        )
        if problem:
            return error(problem)
        if not authority.can_over(COMPETITION_MANAGE, candidate):
            raise PermissionDenied("Your role does not allow creating competitions here.")

        if Competition.objects.filter(
            organisation=organisation, season=season, name=candidate.name
        ).exists():
            return error("A competition with this name already exists in that season.")

        try:
            with transaction.atomic():
                candidate.save()
        except IntegrityError:
            return error("A competition with this name already exists in that season.")

        competition = Competition.objects.select_related(*COMPETITION_RELATED).get(
            pk=candidate.pk
        )
        return Response(
            competition_summary(competition, authority.actions_over(competition)),
            status=status.HTTP_201_CREATED,
        )


class OrganisationSeasonsView(APIView):
    """Where may this user create competitions? Feeds the 'new competition' form."""

    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        authority = Authority(request.user)
        organisation = member_organisation(authority, slug)

        seasons = Season.objects.filter(league__organisation=organisation).select_related(
            "league__admin_unit"
        ).order_by("-start_date", "league__name")

        allowed = []
        for season in seasons:
            unit = season.league.admin_unit
            if authority.can(COMPETITION_MANAGE, organisation, unit):
                allowed.append(
                    {
                        "id": season.id,
                        "name": season.name,
                        "league": season.league.name,
                        "admin_unit": unit.name if unit else None,
                    }
                )
        return Response(
            {
                "seasons": allowed,
                "allow_no_season": authority.can(COMPETITION_MANAGE, organisation, None),
            }
        )


class CompetitionManageView(APIView):
    permission_classes = [IsAuthenticated]

    def _load(self, pk):
        return get_object_or_404(
            Competition.objects.select_related(*COMPETITION_RELATED), pk=pk
        )

    def get(self, request, pk):
        authority = Authority(request.user)
        competition = self._load(pk)
        actions = require(authority, competition)

        teams = competition.teams.select_related("club").order_by("club__name")
        body = competition_summary(competition, actions)
        body["organisation"] = {
            "slug": competition.organisation.slug,
            "name": competition.organisation.name,
        }
        body["teams"] = [
            {
                "id": t.id,
                "club": {
                    "id": t.club_id,
                    "name": t.club.name,
                    "county": t.club.county,
                    "is_verified": t.club.is_verified,
                },
                "status": t.status,
                "status_label": t.get_status_display(),
                "payment_status": payment_status(t),
                "fee": fee_summary(t),
            }
            for t in teams
        ]
        body["fixture_count"] = competition.fixtures.count()
        body["played_count"] = competition.fixtures.filter(status="played").count()
        # Where the knockout stands (None for leagues, or before the draw).
        has_knockout = competition.format in KNOCKOUT_FORMATS
        body["knockout"] = knockout_summary(competition) if has_knockout else None
        # Group tables (groups-then-knockout only).
        body["groups"] = (
            group_tables(competition)["groups"]
            if competition.format == Competition.Format.GROUPS_KNOCKOUT
            else None
        )
        return Response(body)

    def patch(self, request, pk):
        authority = Authority(request.user)
        competition = self._load(pk)
        actions = require(authority, competition, COMPETITION_MANAGE)

        locked = {"season", "format", "organisation"} & set(request.data)
        if locked:
            return Response(
                {name: ["This cannot be changed after creation."] for name in locked},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = CompetitionUpdateInput(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        new_fee = data.get("entry_fee_cents")
        if (
            new_fee is not None
            and new_fee != competition.entry_fee_cents
            and competition.teams.exists()
        ):
            return error(
                "The entry fee cannot change once clubs have entered.",
                status.HTTP_409_CONFLICT,
            )

        new_name = data.get("name")
        if new_name is not None and new_name != competition.name:
            clash = (
                Competition.objects.filter(
                    organisation=competition.organisation,
                    season=competition.season,
                    name=new_name,
                )
                .exclude(pk=competition.pk)
                .exists()
            )
            if clash:
                return error("A competition with this name already exists in that season.")

        for field, value in data.items():
            setattr(competition, field, value)
        problem = instalment_problem(
            competition.allow_instalments, competition.min_deposit_percent,
            competition.balance_due_on, competition.entry_fee_cents,
        )
        if problem:
            return error(problem)
        competition.save(update_fields=list(data) or None)
        return Response(competition_summary(competition, actions))


class TeamReviewView(APIView):
    """Approve or reject a club's entry into a competition."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        authority = Authority(request.user)
        team = get_object_or_404(
            Team.objects.select_related(
                "club",
                "competition__organisation",
                "competition__season__league__admin_unit",
            ),
            pk=pk,
        )
        require(authority, team, ENTRY_REVIEW)

        new_status = request.data.get("status")
        if new_status not in (Team.Status.APPROVED, Team.Status.REJECTED):
            return error("Status must be 'approved' or 'rejected'.")
        if team.competition.fixtures.exists():
            return error(
                "Fixtures have been generated, so entries can no longer change.",
                status.HTTP_409_CONFLICT,
            )

        team.status = new_status
        team.save(update_fields=["status"])
        return Response(
            {"id": team.id, "status": team.status, "status_label": team.get_status_display()}
        )


class GenerateFixturesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        authority = Authority(request.user)
        competition = get_object_or_404(
            Competition.objects.select_related(*COMPETITION_RELATED), pk=pk
        )
        require(authority, competition, COMPETITION_MANAGE)

        if competition.fixtures.exists():
            return error("This competition already has fixtures.", status.HTTP_409_CONFLICT)
        if competition.starts_on is None:
            return error("Set a start date first.")

        # First round on the first Saturday on or after the start date.
        start = competition.starts_on
        first_saturday = start + timedelta(days=(5 - start.weekday()) % 7)
        try:
            created = generate_fixtures(competition, first_saturday)
        except ValueError as problem:
            return error(str(problem))
        return Response({"created": created}, status=status.HTTP_201_CREATED)


class DrawNextRoundView(APIView):
    """Knockout cups: draw the next round once every match has a winner."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        authority = Authority(request.user)
        competition = get_object_or_404(
            Competition.objects.select_related(*COMPETITION_RELATED), pk=pk
        )
        require(authority, competition, COMPETITION_MANAGE)

        if competition.format not in KNOCKOUT_FORMATS:
            return error("Only knockout cups and groups competitions have rounds to draw.")
        try:
            with transaction.atomic():
                created = draw_next_round(competition)
        except ValueError as problem:
            return error(str(problem), status.HTTP_409_CONFLICT)
        return Response({"created": created}, status=status.HTTP_201_CREATED)


class UndoLastRoundView(APIView):
    """Knockout cups: throw away the newest draw, if no result is in yet."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        authority = Authority(request.user)
        competition = get_object_or_404(
            Competition.objects.select_related(*COMPETITION_RELATED), pk=pk
        )
        require(authority, competition, COMPETITION_MANAGE)

        if competition.format not in KNOCKOUT_FORMATS:
            return error("Only knockout cups and groups competitions have rounds to undo.")
        try:
            with transaction.atomic():
                undo_last_round(competition)
        except ValueError as problem:
            return error(str(problem), status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)


def record_result(fixture, home, away, home_pens, away_pens, walkover=""):
    """
    Apply the result rules and save the score. Shared by the typed result
    (FixtureResultView) and Full time (matches.event_views). Returns the
    Response to send back.
    """
    # Knockout matches: every cup match, and the stage matches of a groups competition.
    is_knockout = fixture.competition.format == Competition.Format.CUP or bool(fixture.stage)
    if fixture.group and fixture.competition.fixtures.exclude(stage="").exists():
        # The knockout was seeded from the group tables: group results are frozen.
        return error(
            "The knockout stage has been drawn, so group results can no longer change. "
            "Undo the knockout draw first.",
            status.HTTP_409_CONFLICT,
        )
    if is_knockout:
        # The next round was drawn from this round's winners: results are frozen.
        if fixture.competition.fixtures.filter(round_number__gt=fixture.round_number).exists():
            return error(
                "The next round has already been drawn, so this result can no longer change. "
                "Undo the latest draw first.",
                status.HTTP_409_CONFLICT,
            )
        level = home is not None and home == away
        if home_pens is not None:
            if not level:
                return error("A shoot-out is only recorded when the score is level.")
            if home_pens == away_pens:
                return error("A shoot-out must have a winner.")
        elif level:
            return error("Knockout matches cannot end level. Enter the penalty shoot-out score.")
    elif home_pens is not None:
        return error("Shoot-outs only apply to knockout matches.")

    fixture.home_goals, fixture.away_goals = home, away
    fixture.home_pens, fixture.away_pens = home_pens, away_pens
    fixture.walkover = walkover  # any typed score or Full time replaces a walkover
    fixture.save()  # status follows the score
    return Response(FixtureSerializer(fixture).data)


class FixtureResultView(APIView):
    """
    Record, correct or clear a match result by typing the score. When goals
    have been entered as match events the score must agree with them (the
    events decide); use Full time to take the score from the events.
    """

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        authority = Authority(request.user)
        fixture = get_object_or_404(
            Fixture.objects.select_related(
                "home_team__club",
                "away_team__club",
                "competition__organisation",
                "competition__season__league__admin_unit",
            ),
            pk=pk,
        )
        require(authority, fixture, RESULT_ENTER)
        if open_abandonment(fixture):
            return error(
                "This match was abandoned and is waiting for the league committee's decision.",
                status.HTTP_409_CONFLICT,
            )

        serializer = ResultInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        home, away = data["home_goals"], data["away_goals"]
        home_pens, away_pens = data["home_pens"], data["away_pens"]

        if home is not None and has_goal_events(fixture):
            listed = score_from_events(fixture)
            if (home, away) != listed:
                return error(
                    f"The goals listed for this match make it {listed[0]}-{listed[1]}. "
                    "Change the goals, or press Full time to use that score."
                )
        return record_result(fixture, home, away, home_pens, away_pens)
