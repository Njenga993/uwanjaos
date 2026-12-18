from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from officials import services
from organisations.models import Organisation


class Command(BaseCommand):
    help = (
        "Fill every empty match-official seat for matches in the next N days "
        "(default 7). Schedule it for Wednesday to cover the weekend's fixtures."
    )

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=7, help="how many days ahead to cover")
        parser.add_argument("--organisation", help="organisation slug (default: all)")

    def handle(self, *args, **options):
        now = timezone.now()
        end = now + timedelta(days=options["days"])
        orgs = Organisation.objects.filter(is_active=True)
        if options["organisation"]:
            orgs = orgs.filter(slug=options["organisation"])
        for organisation in orgs:
            result = services.auto_assign(organisation=organisation, start=now, end=end)
            self.stdout.write(
                f"{organisation.name}: {result['assigned']} seats filled across "
                f"{result['matches_updated']} of {result['matches_checked']} matches; "
                f"{len(result['unfilled'])} seats could not be filled."
            )
