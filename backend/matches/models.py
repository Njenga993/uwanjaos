from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q


class Fixture(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        PLAYED = "played", "Played"
        POSTPONED = "postponed", "Postponed"

    competition = models.ForeignKey(
        "federation.Competition", on_delete=models.CASCADE, related_name="fixtures"
    )
    round_number = models.PositiveIntegerField()
    home_team = models.ForeignKey(
        "clubs.Team", on_delete=models.PROTECT, related_name="home_fixtures"
    )
    away_team = models.ForeignKey(
        "clubs.Team", on_delete=models.PROTECT, related_name="away_fixtures"
    )
    kickoff = models.DateTimeField(null=True, blank=True)
    venue = models.CharField(max_length=150, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.SCHEDULED
    )

    # Filled in when the result is submitted
    home_goals = models.PositiveIntegerField(null=True, blank=True)
    away_goals = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["round_number", "kickoff"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(home_team=F("away_team")),
                name="home_and_away_teams_differ",
            ),
            # Played means both scores exist. Anything else means neither does.
            models.CheckConstraint(
                condition=(
                    Q(
                        status="played",
                        home_goals__isnull=False,
                        away_goals__isnull=False,
                    )
                    | (
                        ~Q(status="played")
                        & Q(home_goals__isnull=True, away_goals__isnull=True)
                    )
                ),
                name="played_iff_score_recorded",
            ),
        ]

    def __str__(self):
        return f"R{self.round_number}: {self.home_team.club.name} vs {self.away_team.club.name}"

    def clean(self):
        if (self.home_goals is None) != (self.away_goals is None):
            raise ValidationError(
                "Enter both home and away goals, or leave both empty."
            )
        if self.status == self.Status.POSTPONED and self.home_goals is not None:
            raise ValidationError("A postponed fixture cannot have a score.")

    def save(self, *args, **kwargs):
        # Status follows the score, so nobody has to remember to set it.
        if self.home_goals is not None and self.away_goals is not None:
            self.status = self.Status.PLAYED
        elif self.status == self.Status.PLAYED:
            self.status = self.Status.SCHEDULED
        super().save(*args, **kwargs)