import random

from django.core.management.base import BaseCommand

from matches.models import Fixture


class Command(BaseCommand):
    help = "Fill in random scores for the first N rounds (testing only)."

    def add_arguments(self, parser):
        parser.add_argument("--rounds", type=int, default=5)
        parser.add_argument("--seed", type=int, default=42)
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Remove all scores and set every fixture back to scheduled.",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            count = Fixture.objects.update(
                home_goals=None,
                away_goals=None,
                status=Fixture.Status.SCHEDULED,
            )
            self.stdout.write(self.style.SUCCESS(f"Cleared {count} fixtures."))
            return

        rng = random.Random(options["seed"])  # same seed = same scores every time
        fixtures = Fixture.objects.filter(
            round_number__lte=options["rounds"],
            status=Fixture.Status.SCHEDULED,
        )
        count = 0
        for fixture in fixtures:
            fixture.home_goals = rng.choice([0, 0, 1, 1, 1, 2, 2, 3, 4])
            fixture.away_goals = rng.choice([0, 0, 1, 1, 2, 2, 3])
            fixture.save()
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Played {count} fixtures."))