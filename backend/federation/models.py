from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from organisations.models import OrganisationOwned


class AdminUnit(OrganisationOwned):
    """One node in an organisation's hierarchy, e.g. National > Region > County > Sub-County."""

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

    def clean(self):
        if self.parent_id and self.parent.organisation_id != self.organisation_id:
            raise ValidationError("The parent must belong to the same organisation.")

    def ancestors(self):
        node = self.parent
        while node is not None:
            yield node
            node = node.parent


class League(OrganisationOwned):
    name = models.CharField(max_length=150)
    admin_unit = models.ForeignKey(
        AdminUnit,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="leagues",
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


class Competition(OrganisationOwned):
    class Format(models.TextChoices):
        LEAGUE = "league", "League (round-robin)"
        CUP = "cup", "Knockout cup"
        GROUPS_KNOCKOUT = "groups_knockout", "Groups then knockout"

    season = models.ForeignKey(
        Season,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="competitions",
    )
    name = models.CharField(max_length=150)
    format = models.CharField(
        max_length=20, choices=Format.choices, default=Format.LEAGUE
    )
    starts_on = models.DateField(null=True, blank=True)
    entry_fee_cents = models.PositiveIntegerField(
        default=0, help_text="Entry fee in cents (KES 500 = 50000). 0 means free."
    )
    currency = models.CharField(max_length=3, default="KES")

    entries_open = models.BooleanField(
        default=False, help_text="Clubs can enter while this is on and no fixtures exist."
    )

    # Paying the entry fee in instalments. A club pays at least min_deposit_percent
    # of the fee first, then the rest (in any number of payments) by balance_due_on.
    allow_instalments = models.BooleanField(default=False)
    min_deposit_percent = models.PositiveSmallIntegerField(
        default=50, help_text="Smallest first payment, as a percent of the fee (1 to 99)."
    )
    balance_due_on = models.DateField(
        null=True, blank=True, help_text="The whole fee must be paid by this date."
    )
    lock_lineups_when_overdue = models.BooleanField(
        default=False,
        help_text="Clubs with an unpaid balance after the due date cannot save lineups.",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "season", "name"],
                condition=Q(season__isnull=False),
                name="uniq_competition_name_per_season",
            ),
            models.UniqueConstraint(
                fields=["organisation", "name"],
                condition=Q(season__isnull=True),
                name="uniq_competition_name_without_season",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.organisation.name})"

    def clean(self):
        if self.season_id and self.season.league.organisation_id != self.organisation_id:
            raise ValidationError("The season must belong to the same organisation.")