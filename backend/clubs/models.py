from django.db import models


class Club(models.Model):
    """Global: one club can enter competitions run by many organisations."""

    name = models.CharField(max_length=150)
    county = models.CharField(max_length=80, blank=True)
    home_venue = models.CharField(max_length=150, blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["name", "county"], name="uniq_club_name_per_county"),
        ]

    def __str__(self):
        return self.name


class Team(models.Model):
    """A club's entry into one competition. Tenant is competition.organisation."""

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