"""
Public players directory: everyone on an approved team of an active
organisation, by name only (the same rules as search and player profiles).
"""

from django.db.models import Q
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import SquadMember, Team

from .public_views import _counts

DEFAULT_PAGE_SIZE = 24
MAX_PAGE_SIZE = 60
SORTS = {
    "name": ("name", "id"),
    "goals": ("-goals", "name", "id"),
}


def _int(value, default, low, high):
    try:
        return max(low, min(int(value), high))
    except (TypeError, ValueError):
        return default


class PlayersDirectoryView(APIView):
    """
    GET /api/players/?q=&competition=&sort=name|goals&page=1&page_size=24
    """

    permission_classes = [AllowAny]

    def get(self, request):
        params = request.query_params
        q = " ".join(params.get("q", "").split())[:60]
        sort = params.get("sort", "name")
        if sort not in SORTS:
            sort = "name"
        page_size = _int(params.get("page_size"), DEFAULT_PAGE_SIZE, 1, MAX_PAGE_SIZE)

        live_teams = Team.objects.filter(status=Team.Status.APPROVED, competition__organisation__is_active=True)
        members = SquadMember.objects.filter(active=True, team__in=live_teams)
        if q:
            members = members.filter(Q(name__icontains=q) | Q(team__club__name__icontains=q))
        competition = params.get("competition")
        if competition:
            members = members.filter(team__competition_id=_int(competition, 0, 0, 10**9))

        count = members.count()
        pages = max(1, -(-count // page_size))
        page = _int(params.get("page"), 1, 1, pages)
        start = (page - 1) * page_size

        rows = list(
            members.select_related("team__club", "team__competition")
            .annotate(**_counts())
            .order_by(*SORTS[sort])[start : start + page_size]
        )
        return Response(
            {
                "query": q,
                "sort": sort,
                "count": count,
                "page": page,
                "pages": pages,
                "results": [
                    {
                        "member_id": m.id,
                        "name": m.name,
                        "shirt_number": m.shirt_number,
                        "team_id": m.team_id,
                        "club": m.team.club.name,
                        "crest": m.team.club.crest_url,
                        "competition_id": m.team.competition_id,
                        "competition": m.team.competition.name,
                        "goals": m.goals,
                        "yellow": m.yellow,
                        "red": m.red,
                    }
                    for m in rows
                ],
            }
        )
