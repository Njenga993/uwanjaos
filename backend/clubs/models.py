import uuid

from django.db import models


def club_crest_path(instance, filename):
    # A fresh name for every upload, so browsers never show an old crest.
    return f"crests/{instance.id}-{uuid.uuid4().hex[:8]}.png"


class Club(models.Model):
    name = models.CharField(max_length=150)
    county = models.CharField(max_length=80, blank=True)
    home_venue = models.CharField(max_length=150, blank=True)
    is_verified = models.BooleanField(default=False)
    crest = models.ImageField(upload_to=club_crest_path, blank=True)  # optional club badge
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def crest_url(self):
        """Relative URL (/media/...) of the crest, or None."""
        return self.crest.url if self.crest else None

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["name", "county"], name="uniq_club_name_per_county")]

class Team(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="teams")
    competition = models.ForeignKey("federation.Competition", on_delete=models.CASCADE, related_name="teams")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ("club", "competition")


def player_photo_path(instance, filename):
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else "jpg"
    return f"players/{instance.club_id}/{instance.id_number}.{extension}"


class Player(models.Model):
    """A person on a club's books. Which competitions they play in is a PlayerRegistration."""

    class IdType(models.TextChoices):
        NATIONAL_ID = "national_id", "National ID"
        BIRTH_CERTIFICATE = "birth_certificate", "Birth certificate"

    class Position(models.TextChoices):
        GOALKEEPER = "GK", "Goalkeeper"
        DEFENDER = "DF", "Defender"
        MIDFIELDER = "MF", "Midfielder"
        FORWARD = "FW", "Forward"

    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="players")
    first_name = models.CharField(max_length=60)
    last_name = models.CharField(max_length=60)
    date_of_birth = models.DateField()
    id_type = models.CharField(max_length=20, choices=IdType.choices)
    id_number = models.CharField(max_length=20)  # stored upper-case, no spaces
    position = models.CharField(max_length=2, choices=Position.choices, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    photo = models.ImageField(upload_to=player_photo_path)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["last_name", "first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["club", "id_type", "id_number"], name="uniq_player_id_per_club"
            )
        ]

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


class PlayerRegistration(models.Model):
    """A player entered into one competition (league rules). The organiser reviews it."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    ACTIVE = ("pending", "approved")  # these hold the player's ID in the competition

    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="registrations")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="registrations")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    card_number = models.CharField(max_length=30, blank=True)
    note = models.CharField(max_length=200, blank=True)  # the organiser's reason when rejecting
    reviewed_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["player", "team"], name="uniq_registration_per_team"),
            models.CheckConstraint(
                condition=~models.Q(status="approved") | ~models.Q(card_number=""),
                name="approved_registration_has_a_card_number",
            ),
        ]


class SquadMember(models.Model):
    """
    Someone who can appear in a match for a team (goals, cards, substitutions
    point at this). Tournament entries get them from the squad list; league
    entries get one for every approved player registration (see matches.events).
    """

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="squad")
    shirt_number = models.PositiveSmallIntegerField(null=True, blank=True)  # leagues may not have one
    name = models.CharField(max_length=60)
    # League squad members link to the registered Player (and so to a profile page later).
    player = models.ForeignKey(
        Player, null=True, blank=True, on_delete=models.SET_NULL, related_name="squad_entries"
    )
    active = models.BooleanField(default=True)  # False once a league registration is withdrawn
    # Tournament squads have no Player record, so the position lives here
    # (blank = not said). League members take it from their Player.
    position = models.CharField(max_length=2, choices=Player.Position.choices, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def role(self):
        """GK / DF / MF / FW, or "" when unknown."""
        if self.player_id and self.player.position:
            return self.player.position
        return self.position

    class Meta:
        ordering = ["shirt_number", "name"]
        constraints = [
            models.UniqueConstraint(fields=["team", "shirt_number"], name="uniq_shirt_per_squad"),
            models.CheckConstraint(
                condition=models.Q(shirt_number__isnull=True)
                | models.Q(shirt_number__gte=1, shirt_number__lte=99),
                name="shirt_number_between_1_and_99",
            ),
        ]
