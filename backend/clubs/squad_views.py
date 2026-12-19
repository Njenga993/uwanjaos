"""
Tournament squad lists.

Cups and groups competitions have no player registration. The club manager
just submits a list of up to 30 names with shirt numbers. The list is saved
as a whole: shirt number is the key, so a number that is still on the list
keeps its row (and, later, the match events attached to it).
"""

from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import SQUAD_MANAGE, Authority
from federation.models import Competition
from matches.models import Fixture

from .models import Player, SquadMember, Team
from .portal_views import error, load_club

MAX_SQUAD = 30


class SquadMemberInput(serializers.Serializer):
    shirt_number = serializers.IntegerField(min_value=1, max_value=99)
    name = serializers.CharField(max_length=60)
    position = serializers.ChoiceField(choices=Player.Position.choices, required=False, allow_blank=True)

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Enter a name.")
        return value


class SquadInput(serializers.Serializer):
    players = SquadMemberInput(many=True, allow_empty=False)

    def validate_players(self, players):
        if len(players) > MAX_SQUAD:
            raise serializers.ValidationError(f"A squad list can have at most {MAX_SQUAD} players.")
        numbers = [p["shirt_number"] for p in players]
        if len(set(numbers)) != len(numbers):
            raise serializers.ValidationError("Two players have the same shirt number.")
        names = [p["name"].lower() for p in players]
        if len(set(names)) != len(names):
            raise serializers.ValidationError("The same name appears twice.")
        return players


def squad_body(team):
    return {
        "team_id": team.id,
        "competition": {"id": team.competition_id, "name": team.competition.name},
        "max": MAX_SQUAD,
        "locked": team.competition.fixtures.filter(status=Fixture.Status.PLAYED).exists(),
        "players": [
            {"id": m.id, "shirt_number": m.shirt_number, "name": m.name, "position": m.role}
            for m in team.squad.select_related("player")
        ],
    }


class SquadView(APIView):
    permission_classes = [IsAuthenticated]

    def _team(self, request, pk, team_id, action):
        club, _ = load_club(Authority(request.user), pk, action)
        team = get_object_or_404(
            Team.objects.select_related("competition"), pk=team_id, club=club
        )
        return team

    def get(self, request, pk, team_id):
        return Response(squad_body(self._team(request, pk, team_id, None)))

    def put(self, request, pk, team_id):
        team = self._team(request, pk, team_id, SQUAD_MANAGE)
        if team.competition.format == Competition.Format.LEAGUE:
            return error("League players are registered one by one, not as a squad list.")
        if team.status == Team.Status.REJECTED:
            return error("This entry was rejected, so it cannot have a squad.")
        if team.competition.fixtures.filter(status=Fixture.Status.PLAYED).exists():
            return error(
                "The tournament has started, so squad lists are closed. Contact the organiser.",
                status.HTTP_409_CONFLICT,
            )

        serializer = SquadInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        wanted = {p["shirt_number"]: p["name"] for p in serializer.validated_data["players"]}
        positions = {p["shirt_number"]: p.get("position", "") for p in serializer.validated_data["players"]}

        try:
            with transaction.atomic():
                existing = {m.shirt_number: m for m in team.squad.select_for_update()}
                team.squad.exclude(shirt_number__in=wanted).delete()
                for number, name in wanted.items():
                    if number in existing:
                        member = existing[number]
                        if member.name != name or member.position != positions[number]:
                            member.name, member.position = name, positions[number]
                            member.save(update_fields=["name", "position"])
                    else:
                        SquadMember.objects.create(
                            team=team, shirt_number=number, name=name, position=positions[number]
                        )
        except ProtectedError:
            return error(
                "A player you removed already has goals, cards or substitutions in a match, "
                "so they must stay on the list.",
                status.HTTP_409_CONFLICT,
            )
        team.refresh_from_db()
        return Response(squad_body(team))
