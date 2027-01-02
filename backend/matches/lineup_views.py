"""
Lineups. The club side lets a coach pick a formation, place players on the
pitch and name the bench; the public side shows published lineups on a match.
"""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import SQUAD_MANAGE, Authority
from clubs.models import Team
from clubs.portal_views import error, load_club
from django.db.models import Q

from .event_views import load_fixture
from .events import squad_for
from payments.services import balance_cents, is_overdue
from .lineups import FORMATIONS, MAX_BENCH, STARTERS, check_lineup, formations_body, public_body, save_lineup
from .models import Fixture, Lineup


def _team_fixture(club, team_id, fixture_id):
    team = get_object_or_404(Team.objects.select_related("competition", "club"), pk=team_id, club=club)
    fixture = get_object_or_404(
        Fixture.objects.select_related("home_team__club", "away_team__club"),
        Q(home_team=team) | Q(away_team=team),
        pk=fixture_id,
    )
    return team, fixture


def _fixture_line(fixture, team, lineup):
    home = fixture.home_team_id == team.id
    opponent = fixture.away_team if home else fixture.home_team
    return {
        "id": fixture.id,
        "round_number": fixture.round_number,
        "stage": fixture.stage,
        "group": fixture.group,
        "kickoff": fixture.kickoff,
        "venue": fixture.venue,
        "status": fixture.status,
        "home": home,
        "opponent": opponent.club.name,
        "home_goals": fixture.home_goals,
        "away_goals": fixture.away_goals,
        "lineup": None if lineup is None else ("published" if lineup.published else "draft"),
    }


class FormationsView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(formations_body())


class TeamLineupsView(APIView):
    """A team's matches, each with the state of its lineup."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk, team_id):
        club, _ = load_club(Authority(request.user), pk, None)
        team = get_object_or_404(Team.objects.select_related("competition"), pk=team_id, club=club)
        fixtures = (
            Fixture.objects.filter(Q(home_team=team) | Q(away_team=team))
            .select_related("home_team__club", "away_team__club")
            .order_by("kickoff", "round_number", "id")
        )
        lineups = {l.fixture_id: l for l in Lineup.objects.filter(team=team)}
        return Response(
            {
                "team_id": team.id,
                "competition": {"id": team.competition_id, "name": team.competition.name},
                "lineups_locked_for_fee": bool(team.competition.lock_lineups_when_overdue and is_overdue(team)),
                "fee_balance_kes": balance_cents(team) // 100,
                "fee_due_on": team.competition.balance_due_on,
                "fixtures": [_fixture_line(f, team, lineups.get(f.id)) for f in fixtures],
            }
        )


class TeamLineupView(APIView):
    permission_classes = [IsAuthenticated]

    def _body(self, team, fixture):
        lineup = Lineup.objects.filter(fixture=fixture, team=team).prefetch_related("entries").first()
        entries = list(lineup.entries.all()) if lineup else []
        return {
            "fixture": _fixture_line(fixture, team, lineup),
            "locked": fixture.status == Fixture.Status.PLAYED,
            "max_bench": MAX_BENCH,
            "starters_needed": STARTERS,
            "formations": formations_body(),
            "squad": [
                {"id": m.id, "name": m.name, "shirt_number": m.shirt_number, "position": m.role}
                for m in squad_for(team)
            ],
            "lineup": None
            if lineup is None
            else {
                "formation": lineup.formation,
                "published": lineup.published,
                "starters": [{"slot": e.slot, "member": e.member_id} for e in entries if e.slot is not None],
                "bench": [e.member_id for e in sorted(entries, key=lambda e: e.bench_order) if e.slot is None],
            },
        }

    def get(self, request, pk, team_id, fixture_id):
        club, _ = load_club(Authority(request.user), pk, None)
        team, fixture = _team_fixture(club, team_id, fixture_id)
        return Response(self._body(team, fixture))

    def put(self, request, pk, team_id, fixture_id):
        club, _ = load_club(Authority(request.user), pk, SQUAD_MANAGE)
        team, fixture = _team_fixture(club, team_id, fixture_id)
        if team.status != Team.Status.APPROVED:
            return error("Your entry has to be approved before you can pick a lineup.")
        if fixture.status == Fixture.Status.PLAYED:
            return error("This match has been played, so its lineup is closed.", status.HTTP_409_CONFLICT)
        if team.competition.lock_lineups_when_overdue and is_overdue(team):
            return error(
                f"The entry fee balance of KES {balance_cents(team) // 100} was due on "
                f"{team.competition.balance_due_on:%d %b %Y}. Pay it to save lineups.",
                status.HTTP_409_CONFLICT,
            )
        problem, clean = check_lineup(request.data, team, fixture)
        if problem:
            return error(problem)
        save_lineup(fixture, team, clean, request.user)
        return Response(self._body(team, fixture))

    def delete(self, request, pk, team_id, fixture_id):
        club, _ = load_club(Authority(request.user), pk, SQUAD_MANAGE)
        team, fixture = _team_fixture(club, team_id, fixture_id)
        if fixture.status == Fixture.Status.PLAYED:
            return error("This match has been played, so its lineup is closed.", status.HTTP_409_CONFLICT)
        Lineup.objects.filter(fixture=fixture, team=team).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FixtureLineupsView(APIView):
    """Public: the published lineups of a match. No account needed."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, pk):
        fixture = load_fixture(pk)
        return Response(
            {
                "home": public_body(fixture, fixture.home_team),
                "away": public_body(fixture, fixture.away_team),
            }
        )
