from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address.")
        user = self.model(email=self.normalize_email(email).lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Superuser must have is_staff and is_superuser set.")
        return self._create_user(email, password, **extra_fields)


def photo_path(user, filename):
    return f"avatars/{user.pk}/{filename}"


class User(AbstractUser):
    """One global login per person. What they can do comes from Memberships."""

    username = None
    email = models.EmailField("email address", unique=True)
    # Guided tours this person has finished or skipped: {"team": "done", ...}.
    tours_seen = models.JSONField(default=dict, blank=True)
    # Optional profile picture. Whatever is uploaded is re-encoded (see profile_views.py).
    photo = models.ImageField(upload_to=photo_path, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email


class Membership(models.Model):
    """
    A user's role in ONE place: either an organisation or a club.
    Organisation roles may be narrowed to an admin unit (cascading authority).
    """

    class Role(models.TextChoices):
        # organisation-level
        ORG_OWNER = "org_owner", "Organisation owner"
        ORG_ADMIN = "org_admin", "Organisation admin"
        REGIONAL_ADMIN = "regional_admin", "Regional admin"
        COUNTY_ADMIN = "county_admin", "County admin"
        SUB_COUNTY_ADMIN = "sub_county_admin", "Sub-county admin"
        LEAGUE_ADMIN = "league_admin", "League admin"
        TOURNAMENT_MANAGER = "tournament_manager", "Tournament manager"
        REFEREE = "referee", "Referee"
        # club-level
        CLUB_ADMIN = "club_admin", "Club admin"
        COACH = "coach", "Coach"

    ORGANISATION_ROLES = {
        Role.ORG_OWNER,
        Role.ORG_ADMIN,
        Role.REGIONAL_ADMIN,
        Role.COUNTY_ADMIN,
        Role.SUB_COUNTY_ADMIN,
        Role.LEAGUE_ADMIN,
        Role.TOURNAMENT_MANAGER,
        Role.REFEREE,
    }
    CLUB_ROLES = {Role.CLUB_ADMIN, Role.COACH}

    user = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=30, choices=Role.choices)

    organisation = models.ForeignKey(
        "organisations.Organisation",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    club = models.ForeignKey(
        "clubs.Club",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    admin_unit = models.ForeignKey(
        "federation.AdminUnit",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="memberships",
        help_text="Narrows an organisation role to part of its hierarchy.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(organisation__isnull=False, club__isnull=True)
                    | Q(organisation__isnull=True, club__isnull=False)
                ),
                name="membership_exactly_one_scope",
            ),
        ]

    def __str__(self):
        scope = self.organisation or self.club or "no scope"
        return f"{self.user} - {self.get_role_display()} ({scope})"

    def clean(self):
        if self.organisation_id and self.club_id:
            raise ValidationError("A membership belongs to an organisation or a club, not both.")
        if not self.organisation_id and not self.club_id:
            raise ValidationError("Choose an organisation or a club.")
        if self.organisation_id and self.role not in self.ORGANISATION_ROLES:
            raise ValidationError("That role belongs to a club, not an organisation.")
        if self.club_id and self.role not in self.CLUB_ROLES:
            raise ValidationError("That role belongs to an organisation, not a club.")
        if self.admin_unit_id:
            if not self.organisation_id or self.admin_unit.organisation_id != self.organisation_id:
                raise ValidationError("The admin unit must belong to the same organisation.")