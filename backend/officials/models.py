from django.conf import settings
from django.db import models
from django.db.models import Q

from organisations.models import OrganisationOwned


class Official(OrganisationOwned):
    """A licensed match official on an organisation's register (e.g. FKF Nakuru)."""

    class Kind(models.TextChoices):
        REFEREE = "referee", "Referee"
        ASSISTANT = "assistant", "Assistant referee"
        COMMISSIONER = "commissioner", "Match commissioner"

    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.REFEREE)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    licence_number = models.CharField(max_length=40, blank=True)
    county = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)
    # The login that lets this official record events. Linked by email.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="official_profiles",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "email"], condition=~Q(email=""),
                name="uniq_official_email_per_organisation",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_kind_display()})"


class FixtureOfficial(models.Model):
    """One official in one role at one match."""

    class Role(models.TextChoices):
        CENTRE = "cr", "Centre referee"
        AR1 = "ar1", "Assistant referee 1"
        AR2 = "ar2", "Assistant referee 2"
        COMMISSIONER = "mc", "Match commissioner"

    fixture = models.ForeignKey("matches.Fixture", on_delete=models.CASCADE, related_name="officials")
    official = models.ForeignKey(Official, on_delete=models.PROTECT, related_name="assignments")
    role = models.CharField(max_length=4, choices=Role.choices)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    auto = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["fixture", "role"], name="one_official_per_role_per_match"),
            models.UniqueConstraint(fields=["fixture", "official"], name="official_once_per_match"),
        ]


class Abandonment(models.Model):
    """
    A match that stopped before full time. The score at the stoppage is kept,
    but no points are awarded until the league committee decides (see
    officials.services.resolve_abandonment).
    """

    class Decision(models.TextChoices):
        STAND = "stand", "Result stands"
        REPLAY = "replay", "Replay the match"
        AWARD_HOME = "award_home", "Award 3-0 to the home team"
        AWARD_AWAY = "award_away", "Award 3-0 to the away team"
        DISMISSED = "dismissed", "Reported in error"

    fixture = models.ForeignKey("matches.Fixture", on_delete=models.CASCADE, related_name="abandonments")
    minute = models.PositiveSmallIntegerField()
    reason = models.TextField()
    home_goals = models.PositiveSmallIntegerField(default=0)
    away_goals = models.PositiveSmallIntegerField(default=0)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reported_at = models.DateTimeField(auto_now_add=True)
    decision = models.CharField(max_length=12, choices=Decision.choices, blank=True)
    note = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-reported_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(minute__gte=1, minute__lte=130), name="abandonment_minute_between_1_and_130"
            ),
            models.UniqueConstraint(
                fields=["fixture"], condition=Q(resolved_at__isnull=True), name="one_open_abandonment_per_match"
            ),
        ]

    @property
    def is_open(self):
        return self.resolved_at is None
