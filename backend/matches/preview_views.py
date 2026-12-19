from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import Team

from .models import Fixture
from .standings import compute_standings
from .team_analytics import _order_key

FORM_LENGTH = 5
MEETINGS_SHOWN = 5


def _result(scored, conceded):
    return "W" if scored > conceded else "D" if scored == conceded else "L"


def _team_side(team, fixture, rows):
    """Where a team stands going into `fixture`: table place and its last results before it."""
    mine = (
        Fixture.objects.filter(competition=fixture.competition, status=Fixture.Status.PLAYED)
        .filter(Q(home_team=team) | Q(away_team=team))
        .exclude(pk=fixture.pk)
    )
    cutoff = _order_key(fixture)
    before = sorted((f for f in mine if _order_key(f) < cutoff), key=_order_key)[-FORM_LENGTH:]

    form, goals_for, goals_against = [], 0, 0
    for f in before:
        home = f.home_team_id == team.id
        scored, conceded = (f.home_goals, f.away_goals) if home else (f.away_goals, f.home_goals)
        form.append(_result(scored, conceded))
        goals_for += scored
        goals_against += conceded

    row = next((r for r in rows if r["team_id"] == team.id), None)
    return {
        "team_id": team.id,
        "team": team.club.name,
        "crest": team.club.crest_url,
        "position": row["position"] if row else None,
        "points": row["points"] if row else 0,
        "played": row["played"] if row else 0,
        "form": form,
        "form_goals_for": goals_for,
        "form_goals_against": goals_against,
    }


class MatchPreviewView(APIView):
    """
    GET /api/fixtures/<id>/preview/
    Both teams' table place and last five results going into the match, and
    their earlier meetings (any competition on the platform). Names and scores
    only, the same as the match report.
    """

    permission_classes = [AllowAny]

    def get(self, request, pk):
        fixture = get_object_or_404(
            Fixture.objects.select_related(
                "competition__organisation", "home_team__club", "away_team__club"
            ),
            pk=pk,
            competition__organisation__is_active=True,
            home_team__status=Team.Status.APPROVED,
            away_team__status=Team.Status.APPROVED,
        )
        home, away = fixture.home_team, fixture.away_team
        rows = compute_standings(fixture.competition)

        clubs = (home.club_id, away.club_id)
        earlier = (
            Fixture.objects.filter(
                status=Fixture.Status.PLAYED,
                home_team__club_id__in=clubs,
                away_team__club_id__in=clubs,
                competition__organisation__is_active=True,
                home_team__status=Team.Status.APPROVED,
                away_team__status=Team.Status.APPROVED,
            )
            .exclude(pk=fixture.pk)
            .select_related("competition", "home_team__club", "away_team__club")
        )
        cutoff = _order_key(fixture)
        meetings = sorted(
            (f for f in earlier if _order_key(f) < cutoff or fixture.kickoff is None),
            key=_order_key,
            reverse=True,
        )

        summary = {"played": 0, "home_wins": 0, "draws": 0, "away_wins": 0, "home_goals": 0, "away_goals": 0}
        listed = []
        for f in meetings:
            # Everything is from the point of view of THIS match's home club.
            home_was_home = f.home_team.club_id == home.club_id
            home_scored, away_scored = (
                (f.home_goals, f.away_goals) if home_was_home else (f.away_goals, f.home_goals)
            )
            outcome = _result(home_scored, away_scored)
            summary["played"] += 1
            summary["home_goals"] += home_scored
            summary["away_goals"] += away_scored
            summary["home_wins" if outcome == "W" else "draws" if outcome == "D" else "away_wins"] += 1
            if len(listed) < MEETINGS_SHOWN:
                listed.append(
                    {
                        "fixture_id": f.id,
                        "kickoff": f.kickoff,
                        "competition": f.competition.name,
                        "home_team": f.home_team.club.name,
                        "away_team": f.away_team.club.name,
                        "home_goals": f.home_goals,
                        "away_goals": f.away_goals,
                        "result_for_home": outcome,
                    }
                )

        return Response(
            {
                "fixture_id": fixture.id,
                "home": _team_side(home, fixture, rows),
                "away": _team_side(away, fixture, rows),
                "head_to_head": {**summary, "meetings": listed},
            }
        )
