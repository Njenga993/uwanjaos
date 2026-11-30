from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user. Empty for now, but having it from day one saves pain later."""
    pass


class RoleAssignment(models.Model):
    class Role(models.TextChoices):
        SUPER_ADMIN = "super_admin", "Super admin"
        REGIONAL_ADMIN = "regional_admin", "Regional admin"
        COUNTY_ADMIN = "county_admin", "County admin"
        SUB_COUNTY_ADMIN = "sub_county_admin", "Sub-county admin"
        LEAGUE_ADMIN = "league_admin", "League admin"
        CLUB_ADMIN = "club_admin", "Club admin"
        COACH = "coach", "Coach"
        REFEREE = "referee", "Referee"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="role_assignments",
    )
    role = models.CharField(max_length=30, choices=Role.choices)

    # FKF-side roles are scoped to a place in the hierarchy
    admin_unit = models.ForeignKey(
        "federation.AdminUnit", null=True, blank=True, on_delete=models.CASCADE
    )
    # Team-side roles are scoped to a club
    club = models.ForeignKey(
        "clubs.Club", null=True, blank=True, on_delete=models.CASCADE
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        scope = self.admin_unit or self.club or "global"
        return f"{self.user} - {self.role} ({scope})"