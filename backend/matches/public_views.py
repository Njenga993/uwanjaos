"""
Public football statistics (no account needed): a competition's top scorers
and a player's profile. Everything is computed from match events.

Privacy: a player under 18 is shown by name, club and numbers only. No photo,
no age, and never any ID number or phone for anyone.
"""

from datetime import date

from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import SquadMember, Team
from federation.models import Competition

from .events import side_of
from .models import Fixture, MatchEvent
from .standings import compute_standings
from .team_analytics import compute_team_analytics


def _age(born, today=None):
    today = today or date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def _counts():
    """Aggregate per squad member: goals, assists, cards, from events of PLAYED matches only."""
    played = Q(events__fixture__status=Fixture.Status.PLAYED)
    return {
        "goals": Count("events", filter=played & Q(events__kind=MatchEvent.Kind.GOAL), distinct=True),
        "yellow": Count("events", filter=played & Q(events__kind=MatchEvent.Kind.YELLOW), distinct=True),
        "red": Count("events", filter=played & Q(events__kind=MatchEvent.Kind.RED), distinct=True),
    }


def _assists_by_member(member_ids):
    rows = (
        MatchEvent.objects.filter(
            kind=MatchEvent.Kind.GOAL,
            related_id__in=member_ids,
            fixture__status=Fixture.Status.PLAYED,
        )
        .values("related_id")
        .annotate(n=Count("id"))
    )
    return {r["related_id"]: r["n"] for r in rows}


class TopScorersView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        competition = get_object_or_404(Competition, pk=pk)
        members = (
            SquadMember.objects.filter(team__competition=competition)
            .select_related("team__club")
            .annotate(**_counts())
        )
        assists = _assists_by_member([m.id for m in members])
        rows = [
            {
                "member_id": m.id,
                "name": m.name,
                "club": m.team.club.name,
                "goals": m.goals,
                "assists": assists.get(m.id, 0),
                "yellow": m.yellow,
                "red": m.red,
            }
            for m in members
            if m.goals > 0
        ]
        rows.sort(key=lambda r: (-r["goals"], -r["assists"], r["name"].lower()))
        rank, previous = 0, None
        for position, row in enumerate(rows, start=1):
            if (row["goals"], row["assists"]) != previous:
                rank, previous = position, (row["goals"], row["assists"])
            row["rank"] = rank
        return Response({"competition": competition.name, "scorers": rows[:50]})


class PlayerProfileView(APIView):
    """Public profile of one squad member (a tournament squad entry or a league player)."""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        member = get_object_or_404(
            SquadMember.objects.select_related("team__club", "team__competition", "player"), pk=pk
        )
        player = member.player
        # Same person in other competitions (league players only).
        entries = [member]
        if player is not None:
            entries = list(
                SquadMember.objects.filter(player=player).select_related("team__club", "team__competition")
            )
        ids = [m.id for m in entries]
        played = Fixture.objects.filter(status=Fixture.Status.PLAYED)
        events = MatchEvent.objects.filter(fixture__in=played).filter(Q(member_id__in=ids) | Q(related_id__in=ids))
        goals = events.filter(kind=MatchEvent.Kind.GOAL, member_id__in=ids).count()
        assists = events.filter(kind=MatchEvent.Kind.GOAL, related_id__in=ids).count()
        yellow = events.filter(kind=MatchEvent.Kind.YELLOW, member_id__in=ids).count()
        red = events.filter(kind=MatchEvent.Kind.RED, member_id__in=ids).count()
        own_goals = events.filter(kind=MatchEvent.Kind.OWN_GOAL, member_id__in=ids).count()

        recent = []
        for event in (
            events.filter(member_id__in=ids)
            .exclude(kind=MatchEvent.Kind.SUB)
            .select_related("fixture__home_team__club", "fixture__away_team__club", "fixture__competition")
            .order_by("-fixture__kickoff", "-fixture_id", "-minute")[:15]
        ):
            f = event.fixture
            recent.append(
                {
                    "fixture_id": f.id,
                    "kind": event.kind,
                    "minute": event.minute,
                    "match": f"{f.home_team.club.name} {f.home_goals} - {f.away_goals} {f.away_team.club.name}",
                    "competition": f.competition.name,
                }
            )

        minor = player is not None and _age(player.date_of_birth) < 18
        position = player.get_position_display() if player and player.position else ""
        photo = None
        if player is not None and player.photo and not minor:
            photo = request.build_absolute_uri(player.photo.url)
        return Response(
            {
                "id": member.id,
                "name": member.name,
                "shirt_number": member.shirt_number,
                "position": position,
                "photo": photo,
                "age": None if (player is None or minor) else _age(player.date_of_birth),
                "club": member.team.club.name,
                "team_id": member.team_id,
                "teams": [
                    {
                        "team_id": m.team_id,
                        "club": m.team.club.name,
                        "competition": m.team.competition.name,
                    }
                    for m in entries
                ],
                "totals": {
                    "goals": goals,
                    "assists": assists,
                    "yellow": yellow,
                    "red": red,
                    "own_goals": own_goals,
                },
                "recent": recent,
            }
        )


def _competition_card(competition):
    played = competition.fixtures.filter(status=Fixture.Status.PLAYED).count()
    total = competition.fixtures.count()
    return {
        "id": competition.id,
        "name": competition.name,
        "organisation": competition.organisation.name,
        "format": competition.format,
        "format_label": competition.get_format_display(),
        "season": competition.season.name if competition.season_id else "",
        "starts_on": competition.starts_on,
        "teams": competition.teams.filter(status="approved").count(),
        "matches_played": played,
        "matches_total": total,
        "state": "finished" if total and played == total else "live" if played else "upcoming",
    }


class PublicCompetitionsView(APIView):
    """Home page list: every competition of an active organisation, newest first."""

    permission_classes = [AllowAny]

    def get(self, request):
        competitions = (
            Competition.objects.filter(organisation__is_active=True)
            .select_related("organisation", "season")
            .order_by("-starts_on", "-id")[:24]
        )
        return Response({"competitions": [_competition_card(c) for c in competitions]})


class PublicCompetitionView(APIView):
    """Header of a public competition page."""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        competition = get_object_or_404(
            Competition.objects.select_related("organisation", "season"),
            pk=pk,
            organisation__is_active=True,
        )
        return Response(_competition_card(competition))



TABLE_WINDOW = 5


def _table_context(rows, team_id):
    """The few table rows around a team (two above, two below), for its page."""
    index = next((i for i, r in enumerate(rows) if r["team_id"] == team_id), None)
    if index is None:
        return []
    start = max(0, min(index - TABLE_WINDOW // 2, len(rows) - TABLE_WINDOW))
    return [
        {
            "position": r["position"],
            "team_id": r["team_id"],
            "team": r["team"],
            "crest": r["crest"],
            "played": r["played"],
            "goal_difference": r["goal_difference"],
            "points": r["points"],
        }
        for r in rows[start : start + TABLE_WINDOW]
    ]


class PublicTeamView(APIView):
    """
    Public page of one team in one competition: its record, squad and matches.
    Same privacy rules as player profiles: names and numbers only, no photos
    and no ages here.
    """

    permission_classes = [AllowAny]

    def get(self, request, pk):
        team = get_object_or_404(
            Team.objects.select_related("club", "competition__organisation", "competition__season"),
            pk=pk,
            status=Team.Status.APPROVED,
            competition__organisation__is_active=True,
        )
        competition = team.competition

        standings_rows = compute_standings(competition)
        record = next((row for row in standings_rows if row["team_id"] == team.id), None)

        members = list(team.squad.filter(active=True).annotate(**_counts()))
        assists = _assists_by_member([m.id for m in members])
        squad = [
            {
                "member_id": m.id,
                "name": m.name,
                "shirt_number": m.shirt_number,
                "goals": m.goals,
                "assists": assists.get(m.id, 0),
                "yellow": m.yellow,
                "red": m.red,
            }
            for m in members
        ]
        squad.sort(key=lambda r: (-r["goals"], r["shirt_number"] or 999, r["name"].lower()))

        fixtures = (
            Fixture.objects.filter(competition=competition)
            .filter(Q(home_team=team) | Q(away_team=team))
            .select_related("home_team__club", "away_team__club")
            .order_by("kickoff", "round_number", "id")
        )
        fixtures = list(fixtures)
        matches = [
            {
                "id": f.id,
                "round_number": f.round_number,
                "stage": f.stage,
                "group": f.group,
                "kickoff": f.kickoff,
                "venue": f.venue,
                "status": f.status,
                "home_team": f.home_team.club.name,
                "away_team": f.away_team.club.name,
                "home_team_id": f.home_team_id,
                "away_team_id": f.away_team_id,
                "home_crest": f.home_team.club.crest_url,
                "away_crest": f.away_team.club.crest_url,
                "home_goals": f.home_goals,
                "away_goals": f.away_goals,
            }
            for f in fixtures
        ]
        return Response(
            {
                "table_context": _table_context(standings_rows, team.id),
                "id": team.id,
                "club": team.club.name,
                "crest": team.club.crest_url,
                "county": team.club.county,
                "home_venue": team.club.home_venue,
                "competition": {
                    "id": competition.id,
                    "name": competition.name,
                    "format": competition.format,
                    "season": competition.season.name if competition.season_id else "",
                    "organisation": competition.organisation.name,
                },
                "record": record,
                "analytics": compute_team_analytics(team.id, fixtures),
                "squad": squad,
                "matches": matches,
            }
        )
