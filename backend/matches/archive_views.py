"""
Past seasons of a competition. Editions are linked by name: the competition
"Nakuru County League" in season 2025 and in season 2026 are two editions of
the same competition, as long as the organiser gives them the same name.
"""

from django.db.models import F
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import Team
from federation.models import Competition

from .models import Fixture
from .standings import compute_standings


def _winner_of_final(competition):
    final = (
        Fixture.objects.filter(competition=competition, status=Fixture.Status.PLAYED, stage__iexact="final")
        .select_related("home_team__club", "away_team__club")
        .order_by("-kickoff", "-id")
        .first()
    )
    if final is None:
        return None
    if final.home_goals != final.away_goals:
        team = final.home_team if final.home_goals > final.away_goals else final.away_team
    elif final.home_pens is not None and final.away_pens is not None:
        team = final.home_team if final.home_pens > final.away_pens else final.away_team
    else:
        return None
    return {"team_id": team.id, "team": team.club.name, "crest": team.club.crest_url}


def champion_of(competition):
    """The winner of a FINISHED competition, else None (never guess mid-season)."""
    fixtures = Fixture.objects.filter(competition=competition)
    total = fixtures.count()
    if total == 0 or fixtures.filter(status=Fixture.Status.PLAYED).count() < total:
        return None
    if competition.format == Competition.Format.LEAGUE:
        rows = compute_standings(competition)
        if not rows or rows[0]["played"] == 0:
            return None
        top = rows[0]
        return {"team_id": top["team_id"], "team": top["team"], "crest": top["crest"], "points": top["points"]}
    return _winner_of_final(competition)


class CompetitionArchiveView(APIView):
    """GET /api/competitions/<id>/archive/  Other editions, newest first."""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        competition = get_object_or_404(
            Competition.objects.select_related("organisation", "season"),
            pk=pk,
            organisation__is_active=True,
        )
        editions = (
            Competition.objects.filter(
                organisation=competition.organisation,
                name__iexact=competition.name,
                organisation__is_active=True,
            )
            .exclude(pk=competition.pk)
            .select_related("season")
            .order_by(F("season__start_date").desc(nulls_last=True), F("starts_on").desc(nulls_last=True), "-id")
        )
        rows = []
        for c in editions:
            played = Fixture.objects.filter(competition=c, status=Fixture.Status.PLAYED).count()
            total = Fixture.objects.filter(competition=c).count()
            rows.append(
                {
                    "id": c.id,
                    "name": c.name,
                    "season": c.season.name if c.season_id else "",
                    "teams": c.teams.filter(status=Team.Status.APPROVED).count(),
                    "matches_played": played,
                    "matches_total": total,
                    "state": "finished" if total and played == total else "live" if played else "upcoming",
                    "champion": champion_of(c),
                }
            )
        return Response({"competition_id": competition.id, "editions": rows})
