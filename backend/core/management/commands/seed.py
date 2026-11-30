from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from clubs.models import Club, Team
from federation.models import AdminUnit, Competition, League, Season
from matches.models import Fixture
from organisations.models import Organisation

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
COUNTY = "Nakuru"


class Command(BaseCommand):
    help = "Seed two test organisations, a hierarchy, global clubs and two competitions."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete all football and organisation data (not users) before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            self.reset()

        # --- Organisation 1: a federation with a hierarchy ---
        fkf, _ = Organisation.objects.get_or_create(
            slug="fkf-kenya",
            defaults={"name": "FKF Kenya", "kind": Organisation.Kind.FEDERATION},
        )
        national = self.unit(fkf, "FKF HQ", AdminUnit.Level.NATIONAL, None)
        region = self.unit(fkf, "Rift Valley Region", AdminUnit.Level.REGION, national)
        county = self.unit(fkf, "Nakuru County", AdminUnit.Level.COUNTY, region)
        sub_county = self.unit(fkf, "Gilgil Sub-County", AdminUnit.Level.SUB_COUNTY, county)

        league, _ = League.objects.get_or_create(
            organisation=fkf, name="Gilgil League", defaults={"admin_unit": sub_county}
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
        division_one, _ = Competition.objects.get_or_create(
            organisation=fkf,
            season=season,
            name="Division One",
            defaults={"starts_on": date(2026, 1, 10)},
        )

        # --- Organisation 2: a company running its own tournament ---
        sponsor, _ = Organisation.objects.get_or_create(
            slug="demo-sponsor",
            defaults={
                "name": "Demo Sponsor",
                "kind": Organisation.Kind.COMPANY,
                "primary_colour": "#c1622e",
            },
        )
        sponsor_cup, _ = Competition.objects.get_or_create(
            organisation=sponsor,
            season=None,
            name="Demo Sponsor Cup",
            defaults={
                "starts_on": date(2026, 12, 5),
                "entry_fee_cents": 50000,  # KES 500
            },
        )

        # --- Global clubs, entered into competitions ---
        clubs = []
        for name, venue in CLUBS:
            club, _ = Club.objects.get_or_create(
                name=name, county=COUNTY, defaults={"home_venue": venue}
            )
            clubs.append(club)

        for club in clubs:  # all 8 play Division One
            Team.objects.get_or_create(
                club=club,
                competition=division_one,
                defaults={"status": Team.Status.APPROVED},
            )
        for club in clubs[:4]:  # the same first 4 also play the sponsor's cup
            Team.objects.get_or_create(
                club=club,
                competition=sponsor_cup,
                defaults={"status": Team.Status.APPROVED},
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded: {Organisation.objects.count()} organisations, "
                f"{AdminUnit.objects.count()} admin units, "
                f"{Competition.objects.count()} competitions, "
                f"{Club.objects.count()} clubs, "
                f"{Team.objects.count()} entries."
            )
        )

    def unit(self, organisation, name, level, parent):
        obj, _ = AdminUnit.objects.get_or_create(
            organisation=organisation, name=name, level=level, parent=parent
        )
        return obj

    def reset(self):
        """Delete football data in an order that respects PROTECT relations."""
        Fixture.objects.all().delete()
        Team.objects.all().delete()
        Competition.objects.all().delete()
        Season.objects.all().delete()
        League.objects.all().delete()
        Club.objects.all().delete()
        for level in (
            AdminUnit.Level.SUB_COUNTY,
            AdminUnit.Level.COUNTY,
            AdminUnit.Level.REGION,
            AdminUnit.Level.NATIONAL,
        ):
            AdminUnit.objects.filter(level=level).delete()
        Organisation.objects.all().delete()
        self.stdout.write("Existing football data cleared.")