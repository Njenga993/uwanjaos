from django.db import models


class AdminUnit(models.Model):
    """One node in the FKF pyramid: National > Region > County > Sub-County."""

    class Level(models.TextChoices):
        NATIONAL = "national", "National"
        REGION = "region", "Region"
        COUNTY = "county", "County"
        SUB_COUNTY = "sub_county", "Sub-County"

    name = models.CharField(max_length=120)
    level = models.CharField(max_length=20, choices=Level.choices)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )

    class Meta:
        ordering = ["level", "name"]

    def __str__(self):
        return f"{self.name} ({self.get_level_display()})"

    def ancestors(self):
        """Walk up the tree: parent, grandparent, ... up to National."""
        node = self.parent
        while node is not None:
            yield node
            node = node.parent


class League(models.Model):
    name = models.CharField(max_length=150)
    admin_unit = models.ForeignKey(
        AdminUnit, on_delete=models.PROTECT, related_name="leagues"
    )

    def __str__(self):
        return self.name


class Season(models.Model):
    league = models.ForeignKey(League, on_delete=models.CASCADE, related_name="seasons")
    name = models.CharField(max_length=50)  # e.g. "2026"
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        unique_together = ("league", "name")

    def __str__(self):
        return f"{self.league.name} {self.name}"


class Competition(models.Model):
    season = models.ForeignKey(
        Season, on_delete=models.CASCADE, related_name="competitions"
    )
    name = models.CharField(max_length=150)  # e.g. "Division One"

    class Meta:
        unique_together = ("season", "name")

    def __str__(self):
        return f"{self.name} - {self.season}"