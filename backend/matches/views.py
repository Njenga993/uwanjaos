from django.shortcuts import get_object_or_404
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from federation.models import Competition

from .models import Fixture
from .serializers import FixtureSerializer
from .standings import VIEWS, compute_standings


class FixtureListView(ListAPIView):
    serializer_class = FixtureSerializer

    def get_queryset(self):
        return (
            Fixture.objects.filter(competition_id=self.kwargs["competition_id"])
            .select_related("home_team__club", "away_team__club")
            .order_by("round_number", "id")
        )


class StandingsView(APIView):
    """Public league table. Optional ?view=overall|home|away"""

    def get(self, request, competition_id):
        competition = get_object_or_404(
            Competition.objects.select_related("organisation", "season__league"),
            pk=competition_id,
        )
        view = request.query_params.get("view", "overall")
        if view not in VIEWS:
            return Response(
                {"detail": f"view must be one of: {', '.join(VIEWS)}"}, status=400
            )

        season = competition.season
        return Response(
            {
                "organisation": competition.organisation.name,
                "competition": competition.name,
                "season": season.name if season else None,
                "league": season.league.name if season else None,
                "view": view,
                "standings": compute_standings(competition, view, with_movement=True),
            }
        )