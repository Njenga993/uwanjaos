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
        ]

    def __str__(self):
        return f"R{self.round_number}: {self.home_team.club.name} vs {self.away_team.club.name}"