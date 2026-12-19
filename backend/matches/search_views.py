"""
Public search (no account needed): competitions, teams and players matching
what the visitor typed. Only approved teams of active organisations are shown,
and players by name only, exactly as on the player profile page.
"""

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import SquadMember, Team
from federation.models import Competition

MIN_LENGTH = 2
DEFAULT_LIMIT = 6
MAX_LIMIT = 30


class SearchView(APIView):
    """GET /api/search/?q=gilgil&limit=6"""

    permission_classes = [AllowAny]

    def get(self, request):
        q = " ".join(request.query_params.get("q", "").split())[:60]
        try:
            limit = max(1, min(int(request.query_params.get("limit", DEFAULT_LIMIT)), MAX_LIMIT))
        except ValueError:
            limit = DEFAULT_LIMIT

        empty = {"query": q, "competitions": [], "teams": [], "players": []}
        if len(q) < MIN_LENGTH:
            return Response(empty)

        live_teams = Team.objects.filter(
            status=Team.Status.APPROVED, competition__organisation__is_active=True
        )

        competitions = (
            Competition.objects.filter(organisation__is_active=True, name__icontains=q)
            .select_related("organisation", "season")
            .order_by("-starts_on", "name")[:limit]
        )
        teams = (
            live_teams.filter(club__name__icontains=q)
            .select_related("club", "competition")
            .order_by("club__name", "-competition__starts_on")[:limit]
        )
        players = (
            SquadMember.objects.filter(active=True, team__in=live_teams, name__icontains=q)
            .select_related("team__club", "team__competition")
            .order_by("name")[:limit]
        )
        return Response(
            {
                "query": q,
                "competitions": [
                    {
                        "id": c.id,
                        "name": c.name,
                        "organisation": c.organisation.name,
                        "format_label": c.get_format_display(),
                        "season": c.season.name if c.season_id else "",
                    }
                    for c in competitions
                ],
                "teams": [
                    {
                        "id": t.id,
                        "club": t.club.name,
                        "crest": t.club.crest_url,
                        "county": t.club.county,
                        "competition": t.competition.name,
                        "competition_id": t.competition_id,
                    }
                    for t in teams
                ],
                "players": [
                    {
                        "member_id": m.id,
                        "name": m.name,
                        "shirt_number": m.shirt_number,
                        "club": m.team.club.name,
                        "team_id": m.team_id,
                        "competition": m.team.competition.name,
                    }
                    for m in players
                ],
            }
        )
