"""
Public competition statistics built from played matches: the recent-form
table and the fair play (cards) tables. No account needed.
"""

from collections import defaultdict

from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import Team
from federation.models import Competition

from .models import Fixture, MatchEvent
from .standings import DRAW_POINTS, WIN_POINTS

FORM_WINDOWS = (3, 5, 7)
DEFAULT_WINDOW = 5

# Fair play points: fewer is better.
YELLOW_POINTS = 1
RED_POINTS = 3


def _public_competition(pk):
    return get_object_or_404(Competition, pk=pk, organisation__is_active=True)


def _chronological(fixtures):
    """Oldest first. Fixtures without a kickoff fall back to their round."""
    return sorted(
        fixtures,
        key=lambda f: (f.kickoff.timestamp() if f.kickoff else 0, f.round_number, f.id),
    )


def compute_recent_form(competition, window):
    """
    League table over each team's last `window` played matches (home and
    away together). Teams with no played matches are listed last with zeros.
    """
    teams = list(
        Team.objects.filter(competition=competition, status=Team.Status.APPROVED).select_related("club")
    )
    results = defaultdict(list)  # team_id -> [(scored, conceded), ...] oldest first
    played = Fixture.objects.filter(competition=competition, status=Fixture.Status.PLAYED)
    for fixture in _chronological(played):
        results[fixture.home_team_id].append((fixture.home_goals, fixture.away_goals))
        results[fixture.away_team_id].append((fixture.away_goals, fixture.home_goals))

    rows = []
    for team in teams:
        recent = results[team.id][-window:]
        row = {
            "team_id": team.id,
            "team": team.club.name,
            "crest": team.club.crest_url,
            "played": len(recent),
            "won": 0,
            "drawn": 0,
            "lost": 0,
            "goals_for": 0,
            "goals_against": 0,
            "points": 0,
            "form": [],
        }
        for scored, conceded in recent:
            row["goals_for"] += scored
            row["goals_against"] += conceded
            if scored > conceded:
                row["won"] += 1
                row["points"] += WIN_POINTS
                row["form"].append("W")
            elif scored == conceded:
                row["drawn"] += 1
                row["points"] += DRAW_POINTS
                row["form"].append("D")
            else:
                row["lost"] += 1
                row["form"].append("L")
        row["goal_difference"] = row["goals_for"] - row["goals_against"]
        rows.append(row)

    rows.sort(key=lambda r: (-r["points"], -r["goal_difference"], -r["goals_for"], r["team"].lower()))
    for position, row in enumerate(rows, start=1):
        row["position"] = position
    return rows


class RecentFormView(APIView):
    """GET /api/competitions/<id>/recent-form/?n=3|5|7"""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        competition = _public_competition(pk)
        try:
            window = int(request.query_params.get("n", DEFAULT_WINDOW))
        except ValueError:
            window = DEFAULT_WINDOW
        if window not in FORM_WINDOWS:
            window = DEFAULT_WINDOW
        return Response(
            {
                "competition": competition.name,
                "window": window,
                "windows": list(FORM_WINDOWS),
                "rows": compute_recent_form(competition, window),
            }
        )


def _rank(rows, key):
    rank, previous = 0, None
    for position, row in enumerate(rows, start=1):
        if row["points"] != previous:
            rank, previous = position, row["points"]
        row["rank"] = rank
    return rows


class FairplayView(APIView):
    """GET /api/competitions/<id>/fairplay/  Cards from played matches only."""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        competition = _public_competition(pk)
        cards = MatchEvent.objects.filter(
            fixture__competition=competition,
            fixture__status=Fixture.Status.PLAYED,
            kind__in=(MatchEvent.Kind.YELLOW, MatchEvent.Kind.RED),
        )

        per_team = defaultdict(lambda: {"yellow": 0, "red": 0})
        for row in cards.values("member__team_id", "kind").annotate(n=Count("id")):
            per_team[row["member__team_id"]][row["kind"]] += row["n"]

        teams = Team.objects.filter(competition=competition, status=Team.Status.APPROVED).select_related("club")
        team_rows = []
        for team in teams:
            c = per_team[team.id]
            team_rows.append(
                {
                    "team_id": team.id,
                    "team": team.club.name,
                    "crest": team.club.crest_url,
                    "yellow": c["yellow"],
                    "red": c["red"],
                    "points": c["yellow"] * YELLOW_POINTS + c["red"] * RED_POINTS,
                }
            )
        team_rows.sort(key=lambda r: (r["points"], r["team"].lower()))  # cleanest team first

        per_player = defaultdict(lambda: {"yellow": 0, "red": 0})
        names = {}
        for row in cards.values("member_id", "member__name", "member__team_id", "kind").annotate(n=Count("id")):
            per_player[row["member_id"]][row["kind"]] += row["n"]
            names[row["member_id"]] = (row["member__name"], row["member__team_id"])
        club_of = {t.id: t.club.name for t in teams}
        player_rows = []
        for member_id, c in per_player.items():
            name, team_id = names[member_id]
            player_rows.append(
                {
                    "member_id": member_id,
                    "name": name,
                    "team_id": team_id,
                    "club": club_of.get(team_id, ""),
                    "yellow": c["yellow"],
                    "red": c["red"],
                    "points": c["yellow"] * YELLOW_POINTS + c["red"] * RED_POINTS,
                }
            )
        player_rows.sort(key=lambda r: (-r["points"], -r["red"], r["name"].lower()))

        return Response(
            {
                "competition": competition.name,
                "rule": {"yellow": YELLOW_POINTS, "red": RED_POINTS},
                "teams": _rank(team_rows, "points"),
                "players": _rank(player_rows[:50], "points"),
            }
        )
