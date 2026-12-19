"""
Players and league registration.

A club manager adds players to the club (details + photo). For a league
competition each player is then REGISTERED with the club's entry in it; the
organiser reviews the registration. If another club already holds the same ID
in that competition the registration is flagged and cannot be approved until
that is sorted out. Approval issues the player's card number.

Tournaments (cups and groups) do not use registrations: they take a squad
list instead (see squad_views).
"""

import re
from datetime import date

from django.db import models, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import ENTRY_REVIEW, SQUAD_MANAGE, Authority
from federation.models import Competition

from .models import Player, PlayerRegistration, Team
from .portal_views import error, load_club
from .squad_views import MAX_SQUAD

MAX_PHOTO_BYTES = 2 * 1024 * 1024
ID_PATTERN = re.compile(r"^[A-Z0-9]{5,20}$")
ADULT_AGE = 18


def age_on(born, today=None):
    today = today or date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def normalise_id(value):
    return re.sub(r"[\s\-/]", "", value or "").upper()


class PlayerInput(serializers.Serializer):
    first_name = serializers.CharField(max_length=60)
    last_name = serializers.CharField(max_length=60)
    date_of_birth = serializers.DateField()
    id_type = serializers.ChoiceField(choices=Player.IdType.choices)
    id_number = serializers.CharField(max_length=30)
    position = serializers.ChoiceField(
        choices=Player.Position.choices, required=False, allow_blank=True, default=""
    )
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    photo = serializers.ImageField(required=False)

    def validate_id_number(self, value):
        cleaned = normalise_id(value)
        if not ID_PATTERN.match(cleaned):
            raise serializers.ValidationError("Enter the ID number using letters and digits only.")
        return cleaned

    def validate_photo(self, value):
        if value.size > MAX_PHOTO_BYTES:
            raise serializers.ValidationError("The photo must be under 2 MB.")
        return value

    def validate(self, attrs):
        # On a partial update only the fields sent are checked together.
        born = attrs.get("date_of_birth", getattr(self.instance, "date_of_birth", None))
        id_type = attrs.get("id_type", getattr(self.instance, "id_type", None))
        if born is not None:
            if born >= date.today():
                raise serializers.ValidationError({"date_of_birth": "Enter a past date."})
            if age_on(born) < 5:
                raise serializers.ValidationError({"date_of_birth": "Check the date of birth."})
        if born is not None and id_type is not None:
            if age_on(born) < ADULT_AGE and id_type != Player.IdType.BIRTH_CERTIFICATE:
                raise serializers.ValidationError(
                    {"id_type": "Players under 18 are registered with a birth certificate number."}
                )
            if age_on(born) >= ADULT_AGE and id_type != Player.IdType.NATIONAL_ID:
                raise serializers.ValidationError(
                    {"id_type": "Players aged 18 and over are registered with a national ID number."}
                )
        return attrs


def photo_url(request, player):
    return request.build_absolute_uri(player.photo.url) if player.photo else None


def registration_body(reg, flagged=False):
    return {
        "id": reg.id,
        "team_id": reg.team_id,
        "competition": {"id": reg.team.competition_id, "name": reg.team.competition.name},
        "status": reg.status,
        "status_label": reg.get_status_display(),
        "card_number": reg.card_number,
        "note": reg.note,
        "flagged": flagged,
    }


def conflicting_registration(reg):
    """
    The registration that already holds this ID in the competition, if any.
    A club holds an ID once its registration is approved, or if it asked first
    (an earlier pending one). So the first club to ask is never flagged and can
    be approved; only the later one is.
    """
    return (
        PlayerRegistration.objects.filter(
            team__competition_id=reg.team.competition_id,
            player__id_type=reg.player.id_type,
            player__id_number=reg.player.id_number,
        )
        .filter(
            models.Q(status=PlayerRegistration.Status.APPROVED)
            | models.Q(status=PlayerRegistration.Status.PENDING, id__lt=reg.id)
        )
        .exclude(pk=reg.pk)
        .select_related("player__club")
        .first()
    )


def player_body(request, player):
    regs = player.registrations.select_related("team__competition")
    return {
        "id": player.id,
        "first_name": player.first_name,
        "last_name": player.last_name,
        "date_of_birth": player.date_of_birth,
        "age": age_on(player.date_of_birth),
        "id_type": player.id_type,
        "id_type_label": player.get_id_type_display(),
        "id_number": player.id_number,
        "position": player.position,
        "phone": player.phone,
        "photo": photo_url(request, player),
        "registrations": [
            registration_body(r, flagged=(
                r.status == PlayerRegistration.Status.PENDING
                and conflicting_registration(r) is not None
            ))
            for r in regs
        ],
    }


class PlayerListView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, pk):
        club, _ = load_club(Authority(request.user), pk)
        players = club.players.all().prefetch_related("registrations")
        return Response([player_body(request, p) for p in players])

    def post(self, request, pk):
        club, _ = load_club(Authority(request.user), pk, SQUAD_MANAGE)
        serializer = PlayerInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if "photo" not in data:
            return Response({"photo": ["A photo is required."]}, status=status.HTTP_400_BAD_REQUEST)
        if club.players.filter(id_type=data["id_type"], id_number=data["id_number"]).exists():
            return error("This ID number is already on your club's player list.")
        player = Player.objects.create(club=club, **data)
        return Response(player_body(request, player), status=status.HTTP_201_CREATED)


class PlayerDetailView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _player(self, request, pk, player_id, action):
        club, _ = load_club(Authority(request.user), pk, action)
        return club, get_object_or_404(Player, pk=player_id, club=club)

    def get(self, request, pk, player_id):
        _, player = self._player(request, pk, player_id, None)
        return Response(player_body(request, player))

    def patch(self, request, pk, player_id):
        club, player = self._player(request, pk, player_id, SQUAD_MANAGE)
        serializer = PlayerInput(player, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        identity = ("first_name", "last_name", "date_of_birth", "id_type", "id_number")
        changes_identity = any(f in data and data[f] != getattr(player, f) for f in identity)
        if changes_identity and player.registrations.filter(
            status__in=PlayerRegistration.ACTIVE
        ).exists():
            return error(
                "Name, date of birth and ID cannot change while the player is registered. "
                "Withdraw the registration first.",
                status.HTTP_409_CONFLICT,
            )
        new_id = (data.get("id_type", player.id_type), data.get("id_number", player.id_number))
        if changes_identity and club.players.filter(
            id_type=new_id[0], id_number=new_id[1]
        ).exclude(pk=player.pk).exists():
            return error("This ID number is already on your club's player list.")

        for field, value in data.items():
            setattr(player, field, value)
        player.save()
        return Response(player_body(request, player))

    def delete(self, request, pk, player_id):
        _, player = self._player(request, pk, player_id, SQUAD_MANAGE)
        if player.registrations.filter(status__in=PlayerRegistration.ACTIVE).exists():
            return error(
                "This player is registered in a competition. Withdraw the registration first.",
                status.HTTP_409_CONFLICT,
            )
        player.photo.delete(save=False)
        player.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PlayerRegistrationsView(APIView):
    """Register a player with one of the club's league entries."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk, player_id):
        club, _ = load_club(Authority(request.user), pk, SQUAD_MANAGE)
        player = get_object_or_404(Player, pk=player_id, club=club)
        try:
            team_id = int(request.data.get("team"))
        except (TypeError, ValueError):
            return error("Choose a competition entry.")
        team = Team.objects.filter(pk=team_id, club=club).select_related("competition").first()
        if team is None:
            return error("That is not one of your club's entries.")
        if team.status == Team.Status.REJECTED:
            return error("This entry was rejected, so players cannot be registered in it.")
        if team.competition.format != Competition.Format.LEAGUE:
            return error("Tournaments take a squad list instead of player registration.")

        with transaction.atomic():
            # Lock the entry so two managers registering at once cannot both
            # take the last place.
            Team.objects.select_for_update().get(pk=team.pk)
            taken = PlayerRegistration.objects.filter(
                team=team, status__in=PlayerRegistration.ACTIVE
            ).exclude(player=player)
            if taken.count() >= MAX_SQUAD:
                return error(
                    f"A team can have at most {MAX_SQUAD} registered players. "
                    "Withdraw a player before adding another."
                )
            reg, created = PlayerRegistration.objects.get_or_create(player=player, team=team)
            if not created:
                if reg.status in PlayerRegistration.ACTIVE:
                    return error("This player is already registered in that competition.")
                reg.status = PlayerRegistration.Status.PENDING  # try again after a rejection
                reg.card_number, reg.note = "", ""
                reg.reviewed_by, reg.reviewed_at = None, None
                reg.save()
        flagged = conflicting_registration(reg) is not None
        return Response(registration_body(reg, flagged), status=status.HTTP_201_CREATED)


class PlayerRegistrationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk, registration_id):
        club, _ = load_club(Authority(request.user), pk, SQUAD_MANAGE)
        reg = get_object_or_404(PlayerRegistration, pk=registration_id, player__club=club)
        reg.status = PlayerRegistration.Status.WITHDRAWN
        reg.save(update_fields=["status"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class PlayerCardView(APIView):
    """Everything the printable card needs. Only approved registrations have one."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk, registration_id):
        club, _ = load_club(Authority(request.user), pk)
        reg = get_object_or_404(
            PlayerRegistration.objects.select_related(
                "player", "team__club", "team__competition__organisation", "team__competition__season"
            ),
            pk=registration_id,
            player__club=club,
        )
        if reg.status != PlayerRegistration.Status.APPROVED:
            return error("This player has no card yet.", status.HTTP_409_CONFLICT)
        player, competition = reg.player, reg.team.competition
        season = competition.season
        return Response(
            {
                "card_number": reg.card_number,
                "player": {
                    "name": player.full_name,
                    "date_of_birth": player.date_of_birth,
                    "id_type_label": player.get_id_type_display(),
                    "id_number": player.id_number,
                    "position": player.get_position_display() if player.position else "",
                    "photo": photo_url(request, player),
                },
                "club": {"name": club.name, "county": club.county},
                "competition": {
                    "name": competition.name,
                    "organisation": competition.organisation.name,
                    "season": season.name if season else None,
                },
                "approved_on": reg.reviewed_at,
            }
        )


# ---- organiser side -----------------------------------------------------
def load_competition(authority, pk, action):
    competition = get_object_or_404(
        Competition.objects.select_related("organisation", "season__league__admin_unit"), pk=pk
    )
    actions = authority.actions_over(competition)
    if not actions:
        raise Http404
    if action not in actions:
        from rest_framework.exceptions import PermissionDenied

        raise PermissionDenied("Your role does not allow this.")
    return competition


class CompetitionRegistrationsView(APIView):
    """The organiser's queue of player registrations for a league."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        competition = load_competition(Authority(request.user), pk, ENTRY_REVIEW)
        regs = PlayerRegistration.objects.filter(team__competition=competition).select_related(
            "player", "team__club", "team__competition"
        )
        wanted = request.query_params.get("status")
        if wanted:
            regs = regs.filter(status=wanted)
        rows = []
        for reg in regs.order_by("created_at"):
            other = conflicting_registration(reg) if reg.status == "pending" else None
            body = registration_body(reg, flagged=other is not None)
            body["player"] = {
                "id": reg.player_id,
                "name": reg.player.full_name,
                "date_of_birth": reg.player.date_of_birth,
                "age": age_on(reg.player.date_of_birth),
                "id_type_label": reg.player.get_id_type_display(),
                "id_number": reg.player.id_number,
                "position": reg.player.position,
                "photo": photo_url(request, reg.player),
            }
            body["club"] = {"id": reg.team.club_id, "name": reg.team.club.name}
            body["conflict_club"] = other.player.club.name if other else None
            rows.append(body)
        return Response(rows)


class RegistrationReviewView(APIView):
    """Approve (issuing the card number) or reject a player registration."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        authority = Authority(request.user)
        reg = get_object_or_404(
            PlayerRegistration.objects.select_related("player", "team__competition"), pk=pk
        )
        load_competition(authority, reg.team.competition_id, ENTRY_REVIEW)

        new_status = request.data.get("status")
        if new_status not in (
            PlayerRegistration.Status.APPROVED,
            PlayerRegistration.Status.REJECTED,
        ):
            return error("Status must be 'approved' or 'rejected'.")
        note = str(request.data.get("note") or "")[:200]

        with transaction.atomic():
            reg = PlayerRegistration.objects.select_for_update().get(pk=reg.pk)
            if reg.status != PlayerRegistration.Status.PENDING:
                return error("This registration has already been reviewed.", status.HTTP_409_CONFLICT)
            if new_status == PlayerRegistration.Status.APPROVED:
                other = conflicting_registration(reg)
                if other is not None:
                    return error(
                        f"This ID is already registered with {other.player.club.name} in this "
                        "competition. Reject one of the registrations first.",
                        status.HTTP_409_CONFLICT,
                    )
                reg.card_number = f"UOS-{reg.team.competition_id:04d}-{reg.id:06d}"
                note = ""
            reg.status = new_status
            reg.note = note
            reg.reviewed_by = request.user
            reg.reviewed_at = timezone.now()
            reg.save()
        return Response(registration_body(reg))