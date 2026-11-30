from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from clubs.models import Club, Team
from federation.models import AdminUnit, Competition, League, Season
from matches.models import Fixture

# Fictional test clubs: (name, home venue)
CLUBS = [
    ("Gilgil Town FC", "Gilgil Stadium"),
    ("Kekopey United", "Kekopey Grounds"),
    ("Elementaita Rangers", "Elementaita Ground"),
    ("Mbaruk Warriors", "Mbaruk Primary Field"),
    ("Karunga Stars", "Karunga Pitch"),
    ("Eburru Strikers", "Eburru Grounds"),
    ("Gilgil Rovers", "Gilgil Stadium"),
    ("Murindat Athletic", "Murindat Field"),
]


class Command(BaseCommand):
    help = "Seed the database with a test FKF hierarchy, league and 8 teams."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete all football data (not users) before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            self.reset()

        # --- The FKF pyramid ---
        national = self.unit("FKF HQ", AdminUnit.Level.NATIONAL, None)
        region = self.unit("Rift Valley Region", AdminUnit.Level.REGION, national)
        county = self.unit("Nakuru County", AdminUnit.Level.COUNTY, region)
        sub_county = self.unit("Gilgil Sub-County", AdminUnit.Level.SUB_COUNTY, county)

        # --- League > Season > Competition ---
        league, _ = League.objects.get_or_create(
            name="Gilgil League", defaults={"admin_unit": sub_county}
        )
        season, _ = Season.objects.get_or_create(
            league=league,
            name="2026",
            defaults={
                "start_date": date(2026, 1, 10),
                "end_date": date(2026, 11, 30),
                "is_current": True,
            },
        )
        competition, _ = Competition.objects.get_or_create(
            season=season, name="Division One"
        )

        # --- Clubs and their teams ---
        for name, venue in CLUBS:
            club, _ = Club.objects.get_or_create(
                name=name,
                defaults={"admin_unit": sub_county, "home_venue": venue},
            )
            Team.objects.get_or_create(
                club=club,
                competition=competition,
                defaults={"status": Team.Status.APPROVED},
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded: {AdminUnit.objects.count()} admin units, "
                f"{League.objects.count()} league, "
                f"{Club.objects.count()} clubs, "
                f"{Team.objects.count()} teams."
            )
        )

    def unit(self, name, level, parent):
        obj, _ = AdminUnit.objects.get_or_create(
            name=name, level=level, parent=parent
        )
        return obj

    def reset(self):
        """Delete football data in an order that respects PROTECT relations."""
        Fixture.objects.all().delete()
        Team.objects.all().delete()
        Club.objects.all().delete()
        Competition.objects.all().delete()
        Season.objects.all().delete()
        League.objects.all().delete()
        # Deepest level first, because parents are PROTECTed
        for level in (
            AdminUnit.Level.SUB_COUNTY,
            AdminUnit.Level.COUNTY,
            AdminUnit.Level.REGION,
            AdminUnit.Level.NATIONAL,
        ):
            AdminUnit.objects.filter(level=level).delete()
        self.stdout.write("Existing football data cleared.")