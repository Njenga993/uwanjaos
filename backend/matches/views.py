from rest_framework.generics import ListAPIView

from .models import Fixture
from .serializers import FixtureSerializer


class FixtureListView(ListAPIView):
    serializer_class = FixtureSerializer

    def get_queryset(self):
        return (
            Fixture.objects.filter(competition_id=self.kwargs["competition_id"])
            .select_related("home_team__club", "away_team__club")
            .order_by("round_number", "id")
        )