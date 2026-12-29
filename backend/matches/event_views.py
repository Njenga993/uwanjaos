"""
Match events API for organisers and referees: goals, own goals, cards and
substitutions, plus Full time (which turns the goals into the final score).
"""

from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RESULT_ENTER
from clubs.models import SquadMember
from federation.organiser_views import error, record_result
from officials.services import abandonment_body, open_abandonment, recorder_actions, recorders_with_login

from .events import check_event, score_from_events, side_of, squad_for
from .models import Fixture, MatchEvent
from .serializers import FixtureSerializer

FIXTURE_RELATED = (
    "home_team__club",
    "away_team__club",
    "home_team__competition",
    "away_team__competition",
    "competition__organisation",
    "competition__season__league__admin_unit",
)


def load_fixture(pk):
    return get_object_or_404(Fixture.objects.select_related(*FIXTURE_RELATED), pk=pk)


class MatchAbandoned(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This match was abandoned and is waiting for the league committee's decision."


def require_recorder(user, fixture):
    """
    Who may record this match: its centre referee or match commissioner (once
    one with a login is appointed), otherwise the organisers.
    404 = no access at all, 403 = can look but not record.
    """
    actions = recorder_actions(user, fixture)
    if not actions:
        raise Http404
    if RESULT_ENTER not in actions:
        raise PermissionDenied("Only this match's centre referee or match commissioner can record it.")
    if open_abandonment(fixture):
        raise MatchAbandoned()
    return actions


def member_body(member):
    if member is None:
        return None
    return {
        "id": member.id,
        "name": member.name,
        "shirt_number": member.shirt_number,
        "player_id": member.player_id,
    }


def events_body(fixture, actions):
    home_squad = squad_for(fixture.home_team)
    away_squad = squad_for(fixture.away_team)
    live_home, live_away = score_from_events(fixture)
    events = fixture.events.select_related("member", "related")
    return {
        "fixture": FixtureSerializer(fixture).data,
        "live_score": {"home": live_home, "away": live_away},
        "goals_open": fixture.status != Fixture.Status.PLAYED,
        "can_edit": RESULT_ENTER in actions and open_abandonment(fixture) is None,
        "locked_to_officials": bool(recorders_with_login(fixture)),
        "abandonment": abandonment_body(fixture, include_reason=True),
        "squads": {
            "home": [member_body(m) for m in home_squad],
            "away": [member_body(m) for m in away_squad],
        },
        "events": [
            {
                "id": e.id,
                "kind": e.kind,
                "client_id": e.client_id,
                "kind_label": e.get_kind_display(),
                "minute": e.minute,
                "side": side_of(fixture, e.member),
                "member": member_body(e.member),
                "related": member_body(e.related),
            }
            for e in events
        ],
    }


def _id_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class FixtureEventsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        fixture = load_fixture(pk)
        actions = recorder_actions(request.user, fixture)
        if not actions:
            raise Http404
        return Response(events_body(fixture, actions))

    def post(self, request, pk):
        fixture = load_fixture(pk)
        actions = require_recorder(request.user, fixture)

        client_id = request.data.get("client_id") or ""
        if not isinstance(client_id, str) or len(client_id) > 40:
            return error("The event id is not valid.")
        if client_id and fixture.events.filter(client_id=client_id).exists():
            # Already recorded: this is a retry. Answer as if it just worked.
            return Response(events_body(fixture, actions), status=status.HTTP_200_OK)

        kind = request.data.get("kind")
        minute = request.data.get("minute")
        if isinstance(minute, str) and minute.strip().isdigit():
            minute = int(minute)

        if kind in MatchEvent.GOAL_KINDS and fixture.status == Fixture.Status.PLAYED:
            return error(
                "This match is at full time, so goals cannot change. Reopen the match first.",
                status.HTTP_409_CONFLICT,
            )

        eligible = {m.id: m for m in squad_for(fixture.home_team) + squad_for(fixture.away_team)}
        member = eligible.get(_id_or_none(request.data.get("member")))
        related = eligible.get(_id_or_none(request.data.get("related")))
        if request.data.get("related") not in (None, "") and related is None:
            return error("That player is not in either team's squad for this match.")

        problem = check_event(fixture, kind, member, related, minute, set(eligible))
        if problem:
            return error(problem)

        MatchEvent.objects.create(
            fixture=fixture, kind=kind, minute=minute, member=member, related=related,
            created_by=request.user, client_id=client_id,
        )
        return Response(events_body(fixture, actions), status=status.HTTP_201_CREATED)


class EventDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        event = get_object_or_404(MatchEvent.objects.select_related("fixture"), pk=pk)
        fixture = load_fixture(event.fixture_id)
        require_recorder(request.user, fixture)
        if event.kind in MatchEvent.GOAL_KINDS and fixture.status == Fixture.Status.PLAYED:
            return error(
                "This match is at full time, so goals cannot change. Reopen the match first.",
                status.HTTP_409_CONFLICT,
            )
        event.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FullTimeView(APIView):
    """Take the score from the goal events and mark the match played."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        fixture = load_fixture(pk)
        require_recorder(request.user, fixture)
        if fixture.status == Fixture.Status.PLAYED:
            return error("This match is already at full time.", status.HTTP_409_CONFLICT)

        home_pens = request.data.get("home_pens")
        away_pens = request.data.get("away_pens")
        try:
            home_pens = None if home_pens in (None, "") else int(home_pens)
            away_pens = None if away_pens in (None, "") else int(away_pens)
        except (TypeError, ValueError):
            return error("Enter the shoot-out scores as numbers.")
        if (home_pens is None) != (away_pens is None):
            return error("Enter both shoot-out scores, or neither.")

        home, away = score_from_events(fixture)
        with transaction.atomic():
            return record_result(fixture, home, away, home_pens, away_pens)


class WalkoverView(APIView):
    """The other team did not turn up: award the named side a 2-0 win."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        fixture = load_fixture(pk)
        require_recorder(request.user, fixture)
        winner = request.data.get("winner")
        if winner not in ("home", "away"):
            return error("Choose which team is awarded the win.")
        if fixture.status == Fixture.Status.PLAYED:
            return error(
                "This match already has a result. Reopen it before awarding a walkover.",
                status.HTTP_409_CONFLICT,
            )
        if fixture.events.exists():
            return error(
                "This match already has events. Remove them first, or press Full time to play it normally.",
                status.HTTP_409_CONFLICT,
            )
        home, away = (2, 0) if winner == "home" else (0, 2)
        with transaction.atomic():
            return record_result(fixture, home, away, None, None, walkover=winner)


class MatchReportView(APIView):
    """Public match report for a finished match. No account needed."""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        fixture = load_fixture(pk)
        if fixture.status != Fixture.Status.PLAYED and not fixture.abandonments.exists():
            raise Http404
        events = fixture.events.select_related("member", "related")
        return Response(
            {
                "fixture": FixtureSerializer(fixture).data,
                "events": [
                    {
                        "id": e.id,
                        "kind": e.kind,
                        "minute": e.minute,
                        "side": side_of(fixture, e.member),
                        "member_id": e.member_id,
                        "related_id": e.related_id,
                        "player": e.member.name,
                        "shirt_number": e.member.shirt_number,
                        "player_id": e.member.player_id,
                        "related": e.related.name if e.related else None,
                    }
                    for e in events
                ],
            }
        )
