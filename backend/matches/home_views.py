"""
Everything the home page shows, in one request: the competitions list, plus
one featured competition with its table, latest results, next fixtures and top
scorers, and the next kickoff anywhere. All public, all computed from matches.
"""

from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from federation.models import Competition

from .models import Fixture
from .public_views import TopScorersView, _competition_card
from .standings import compute_standings

TABLE_ROWS = 6
LIST_ROWS = 5
SCORER_ROWS = 5


def _fixture(f):
    return {
        "id": f.id,
        "competition_id": f.competition_id,
        "competition": f.competition.name,
        "round_number": f.round_number,
        "stage": f.stage,
        "home": f.home_team.club.name,
        "away": f.away_team.club.name,
        "home_team_id": f.home_team_id,
        "away_team_id": f.away_team_id,
        "home_goals": f.home_goals,
        "away_goals": f.away_goals,
        "kickoff": f.kickoff,
        "venue": f.venue,
    }


def _fixtures(queryset):
    return queryset.select_related("competition", "home_team__club", "away_team__club")


def pick_featured(cards):
    """The competition to show: one being played (the most matches in), else the newest."""
    live = [c for c in cards if c["state"] == "live"]
    if live:
        return max(live, key=lambda c: c["matches_played"])
    return cards[0] if cards else None


class HomeView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        competitions = list(
            Competition.objects.filter(organisation__is_active=True)
            .select_related("organisation", "season")
            .order_by("-starts_on", "-id")[:24]
        )
        cards = [_competition_card(c) for c in competitions]
        by_id = {c.id: c for c in competitions}

        featured = None
        card = pick_featured(cards)
        if card:
            competition = by_id[card["id"]]
            fixtures = competition.fixtures
            scorers = TopScorersView().get(request, competition.id).data["scorers"]
            featured = {
                "competition": card,
                "table": compute_standings(competition)[:TABLE_ROWS],
                "results": [
                    _fixture(f)
                    for f in _fixtures(fixtures.filter(status=Fixture.Status.PLAYED)).order_by("-kickoff", "-id")[:LIST_ROWS]
                ],
                "upcoming": [
                    _fixture(f)
                    for f in _fixtures(
                        fixtures.filter(status=Fixture.Status.SCHEDULED, kickoff__gte=timezone.now())
                    ).order_by("kickoff", "id")[:LIST_ROWS]
                ],
                "scorers": scorers[:SCORER_ROWS],
            }

        next_match = (
            _fixtures(
                Fixture.objects.filter(
                    status=Fixture.Status.SCHEDULED,
                    kickoff__gte=timezone.now(),
                    competition__organisation__is_active=True,
                )
            )
            .order_by("kickoff", "id")
            .first()
        )
        return Response(
            {
                "competitions": cards,
                "featured": featured,
                "next_match": _fixture(next_match) if next_match else None,
            }
        )
