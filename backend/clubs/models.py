from django.db import models


class Club(models.Model):
    name = models.CharField(max_length=150, unique=True)
    admin_unit = models.ForeignKey(
        "federation.AdminUnit",
        on_delete=models.PROTECT,
        related_name="clubs",
        help_text="Where the club is based (usually a sub-county).",
    )
    home_venue = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Team(models.Model):
    """A club's entry into one competition."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="teams")
    competition = models.ForeignKey(
        "federation.Competition", on_delete=models.CASCADE, related_name="teams"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("club", "competition")

    def __str__(self):
        return f"{self.club.name} ({self.competition.name})"