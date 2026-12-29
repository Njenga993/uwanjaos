"""
Fill UwanjaOS with a believable DEMO league so every public page has something
to show: a table, results, upcoming fixtures, top scorers, squads, news.

    python manage.py seed_demo               # create the demo league
    python manage.py seed_demo --remove      # delete everything it created
    python manage.py seed_demo --reset       # remove, then create again

Everything it makes is fictional and marked: the organisation slug is
"demo-league", the clubs are in the county "Demo County", player ID numbers
start with DEMO, M-Pesa receipts start with DEMO, and news slugs start with
"demo-". --remove deletes exactly those and nothing else.

Safety: outside DEBUG (for example on Render) it refuses to run unless you add
--allow-production, so it cannot be run on the live site by accident.
"""

import base64
import math
import random
from datetime import date, datetime, timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from clubs.models import Club, Player, PlayerRegistration, Team
from content.models import NewsPost
from federation.models import AdminUnit, Competition, League, Season
from matches.events import sync_league_squad
from matches.models import Fixture, MatchEvent
from matches.services import generate_fixtures
from organisations.models import Organisation
from payments.models import Payment

SLUG = "demo-league"
COUNTY = "Demo County"
FEE_CENTS = 50000  # KES 500

# (club, ground, strength): higher strength wins more often
CLUBS = [
    ("Naivasha Lakers FC", "Lake Road Ground", 1.35),
    ("Gilgil Hornets", "Gilgil Stadium", 1.25),
    ("Kekopey Falcons", "Kekopey Grounds", 1.10),
    ("Elementaita Flamingos", "Soda Lake Pitch", 1.00),
    ("Mbaruk Panthers", "Mbaruk Primary Field", 0.95),
    ("Karunga Highlanders", "Karunga Pitch", 0.85),
    ("Eburru Steam FC", "Eburru Grounds", 0.75),
    ("Murindat Bulls", "Murindat Field", 0.65),
]

FIRST = [
    "Brian", "Kevin", "Dennis", "Peter", "John", "James", "Samuel", "Victor", "Collins", "Eric",
    "Moses", "David", "Felix", "Hassan", "Allan", "Duncan", "Emmanuel", "Joseph", "Martin", "Nelson",
    "Oscar", "Patrick", "Ronald", "Stephen", "Timothy", "Vincent", "Wycliffe", "Isaac", "Ibrahim", "Kelvin",
]
LAST = [
    "Otieno", "Mwangi", "Kamau", "Njoroge", "Omondi", "Wanjala", "Kiprop", "Mutua", "Ochieng", "Kariuki",
    "Wekesa", "Kimani", "Odhiambo", "Barasa", "Chebet", "Mokaya", "Njuguna", "Owino", "Maina", "Juma",
    "Karanja", "Rotich", "Simiyu", "Nyaga", "Okello", "Wafula", "Langat", "Kibet", "Abdi", "Ndungu",
]
# (position, shirt number): a 16-player squad
PLAN = (
    [("GK", 1), ("GK", 13)]
    + [("DF", n) for n in (2, 3, 4, 5, 15)]
    + [("MF", n) for n in (6, 8, 10, 14, 18)]
    + [("FW", n) for n in (7, 9, 11, 12)]
)
# How likely each position is to score
SCORER_WEIGHT = {"GK": 0, "DF": 1, "MF": 4, "FW": 9}

# A 1x1 PNG: the player photo is required, a real picture is not needed here.
PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4XmPg97ECAAEDAJbfJs6+AAAAAElFTkSuQmCC"
)

NEWS = [
    (
        "Demo League kicks off with a full house at Lake Road",
        "Naivasha Lakers opened the season in front of a packed ground.",
        "This is demo content created by the seed_demo command.\n\n"
        "The Demo League began with eight clubs and a lot of noise. Results, tables and "
        "top scorers update automatically as match officials record each game.",
    ),
    (
        "How match events become the score",
        "Goals are recorded one by one, and the score follows from them.",
        "This is demo content created by the seed_demo command.\n\n"
        "A recorder adds each goal, card and substitution as it happens. At full time the "
        "score is taken from the goals, so the result and the scorers can never disagree.",
    ),
    (
        "Registration for the next season opens soon",
        "Clubs can enter and register their players online.",
        "This is demo content created by the seed_demo command.\n\n"
        "Club officials enter the competition, pay the entry fee by M-Pesa and register "
        "their players with photo and ID. The organiser approves each registration.",
    ),
]


def poisson(rng, lam):
    """A small random goal count with the given average."""
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


class Command(BaseCommand):
    help = "Create (or remove) a fictional demo league with clubs, squads, results, fixtures and news."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true", help="delete the demo league and everything it created")
        parser.add_argument("--reset", action="store_true", help="remove the demo league, then create it again")
        parser.add_argument(
            "--allow-production", action="store_true",
            help="allow running when DEBUG is off (for example on Render)",
        )
        parser.add_argument("--played-rounds", type=int, default=8, help="how many rounds already have results (default 8 of 14)")

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["allow_production"]:
            raise CommandError(
                "Refusing to run: DEBUG is off, so this looks like a live site. "
                "Add --allow-production if you really want demo data here."
            )
        if options["remove"] or options["reset"]:
            self.remove()
            if options["remove"]:
                return
        if Organisation.objects.filter(slug=SLUG).exists():
            raise CommandError("The demo league already exists. Use --reset to rebuild it, or --remove to delete it.")
        played = options["played_rounds"]
        if not 0 <= played <= 14:
            raise CommandError("--played-rounds must be between 0 and 14.")
        with transaction.atomic():
            self.create(played)

    # ------------------------------------------------------------------ create
    def create(self, played_rounds):
        rng = random.Random(2026)
        now = timezone.now()

        org = Organisation.objects.create(
            slug=SLUG, name="Demo League Organisers",
            kind=Organisation.Kind.LEAGUE, primary_colour="#0f4c3a",
        )
        county = AdminUnit.objects.create(organisation=org, name=COUNTY, level=AdminUnit.Level.COUNTY, parent=None)
        league = League.objects.create(organisation=org, name="Demo League", admin_unit=county)

        # Round N is played on the Saturday N weeks after the first. Place the first
        # one so that `played_rounds` rounds are already behind us.
        today = timezone.localdate()
        first_day = today - timedelta(weeks=played_rounds)
        first_day += timedelta(days=(5 - first_day.weekday()) % 7)  # roll forward to a Saturday
        season = Season.objects.create(
            league=league, name=f"{first_day.year}/{str(first_day.year + 1)[2:]}",
            start_date=first_day, end_date=first_day + timedelta(weeks=30), is_current=True,
        )
        competition = Competition.objects.create(
            organisation=org, season=season, name="Demo Premier Division",
            format=Competition.Format.LEAGUE, starts_on=first_day,
            entry_fee_cents=FEE_CENTS, entries_open=False,
        )

        photo_name = None
        strength = {}
        teams = []
        for club_name, venue, power in CLUBS:
            club = Club.objects.create(name=club_name, county=COUNTY, home_venue=venue, is_verified=True)
            team = Team.objects.create(club=club, competition=competition, status=Team.Status.APPROVED)
            strength[team.id] = power
            teams.append(team)
            photo_name = self.fill_squad(team, rng, photo_name, now)
            Payment.objects.create(
                team=team, phone="254700000000", amount_cents=FEE_CENTS,
                status=Payment.Status.PAID, checkout_request_id=f"demo-{team.id}",
                mpesa_receipt=f"DEMO{team.id:06d}", result_desc="Demo payment",
                paid_at=now - timedelta(days=60),
            )

        generate_fixtures(competition, first_day, double_round=True)
        played = self.play_rounds(competition, strength, played_rounds, rng)

        for index, (title, summary, body) in enumerate(NEWS):
            NewsPost.objects.create(
                title=title, slug=f"demo-{index + 1}", summary=summary, body=body,
                is_published=True, published_at=now - timedelta(days=index * 3 + 1),
            )

        self.stdout.write(self.style.SUCCESS(
            f"Demo league created: {len(teams)} clubs with {len(PLAN)} players each, "
            f"{competition.fixtures.count()} fixtures ({played} played), {len(NEWS)} news posts."
        ))
        self.stdout.write("Public pages now have data. Remove it any time with: python manage.py seed_demo --remove")

    def fill_squad(self, team, rng, photo_name, now):
        """16 approved league players per team. The photo file is stored once and shared."""
        firsts, lasts = FIRST[:], LAST[:]
        rng.shuffle(firsts)
        rng.shuffle(lasts)
        numbers = {}
        for index, ((position, number), first, last) in enumerate(zip(PLAN, firsts, lasts), start=1):
            player = Player(
                club=team.club, first_name=first, last_name=last,
                date_of_birth=date(1996 + index % 10, 1 + index % 12, 1 + index % 27),
                id_type=Player.IdType.NATIONAL_ID,
                id_number=f"DEMO{team.club_id}-{index:02d}", position=position,
            )
            if photo_name is None:
                player.photo.save("demo-player.png", ContentFile(PIXEL), save=False)
                photo_name = player.photo.name
            else:
                player.photo.name = photo_name
            player.save()
            PlayerRegistration.objects.create(
                player=player, team=team, status=PlayerRegistration.Status.APPROVED,
                card_number=f"DEMO-{team.id}-{index:02d}", reviewed_at=now,
            )
            numbers[f"{first} {last}"] = number
        sync_league_squad(team)
        for member in team.squad.all():
            member.shirt_number = numbers.get(member.name)
            member.save(update_fields=["shirt_number"])
        return photo_name

    def play_rounds(self, competition, strength, rounds, rng):
        """Give every fixture in the first `rounds` rounds a result built from goal events."""
        fixtures = list(
            competition.fixtures.filter(round_number__lte=rounds)
            .select_related("home_team", "away_team").order_by("round_number", "id")
        )
        squads = {}
        for fixture in fixtures:
            for team in (fixture.home_team, fixture.away_team):
                if team.id not in squads:
                    squads[team.id] = list(team.squad.filter(active=True))
        for fixture in fixtures:
            home, away = fixture.home_team, fixture.away_team
            ratio = strength[home.id] / strength[away.id]
            home_goals = poisson(rng, min(3.2, 1.25 * ratio ** 0.8 * 1.1))
            away_goals = poisson(rng, min(3.2, 1.05 / ratio ** 0.8))
            events = []
            for team, goals in ((home, home_goals), (away, away_goals)):
                pool = squads[team.id]
                weights = [SCORER_WEIGHT.get(m.position, 1) for m in pool]
                for _ in range(goals):
                    events.append((rng.randint(2, 90), MatchEvent.Kind.GOAL, rng.choices(pool, weights)[0]))
            for team in (home, away):  # a few yellow cards, never two for one player
                for member in rng.sample(squads[team.id], rng.choice((0, 1, 1, 2, 3))):
                    events.append((rng.randint(10, 88), MatchEvent.Kind.YELLOW, member))
            for minute, kind, member in sorted(events, key=lambda e: e[0]):
                MatchEvent.objects.create(fixture=fixture, kind=kind, minute=minute, member=member)
            fixture.home_goals, fixture.away_goals = home_goals, away_goals
            fixture.save()  # Fixture.save() marks it played
        return len(fixtures)

    # ------------------------------------------------------------------ remove
    @transaction.atomic
    def remove(self):
        org = Organisation.objects.filter(slug=SLUG).first()
        news = NewsPost.objects.filter(slug__startswith="demo-")
        news_count = news.count()
        news.delete()
        clubs = Club.objects.filter(county=COUNTY)
        club_count = clubs.count()
        teams = Team.objects.filter(club__in=clubs)
        Payment.objects.filter(team__in=teams).delete()
        Fixture.objects.filter(home_team__in=teams).delete()
        Fixture.objects.filter(away_team__in=teams).delete()
        teams.delete()
        clubs.delete()
        if org:
            Competition.objects.filter(organisation=org).delete()
            Season.objects.filter(league__organisation=org).delete()
            League.objects.filter(organisation=org).delete()
            AdminUnit.objects.filter(organisation=org).delete()
            org.delete()
        self.stdout.write(f"Demo data removed ({club_count} clubs, {news_count} news posts).")
