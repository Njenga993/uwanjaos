from django.core.validators import RegexValidator
from django.db import models

hex_colour = RegexValidator(r"^#[0-9a-fA-F]{6}$", "Use a hex colour like #0f4c3a.")


class Organisation(models.Model):
    """A tenant: the body that organises competitions (FKF, a company, a league)."""

    class Kind(models.TextChoices):
        FEDERATION = "federation", "Federation / league body"
        COMPANY = "company", "Company or sponsor"
        LEAGUE = "league", "Independent league"

    name = models.CharField(max_length=150)
    slug = models.SlugField(unique=True)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    primary_colour = models.CharField(
        max_length=7, default="#0f4c3a", validators=[hex_colour]
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class OrganisationQuerySet(models.QuerySet):
    def for_organisation(self, organisation):
        return self.filter(organisation=organisation)


class OrganisationOwned(models.Model):
    """
    Base class for every tenant-owned model. Management endpoints must read
    through Model.objects.for_organisation(org), never Model.objects.all().
    """

    organisation = models.ForeignKey(
        Organisation,
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_set",
    )

    objects = OrganisationQuerySet.as_manager()

    class Meta:
        abstract = True