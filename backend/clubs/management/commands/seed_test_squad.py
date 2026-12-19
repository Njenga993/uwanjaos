"""
Give a team a 30-player test squad (3 goalkeepers, 10 defenders, 10
midfielders, 7 forwards) so lineups can be tried out.

    python manage.py seed_test_squad              # first approved team with no players
    python manage.py seed_test_squad --team-id 5
    python manage.py seed_test_squad --team-id 5 --remove   # delete the test players again

League teams get registered, approved players (fake ID numbers starting TEST).
Tournament teams get a squad list. These are test data only: never run this
against a real club's team.
"""

import base64
import random
from datetime import date

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from clubs.models import Player, PlayerRegistration, SquadMember, Team
from federation.models import Competition
from matches.events import sync_league_squad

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
# (position, shirt number)
PLAN = (
    [("GK", n) for n in (1, 13, 23)]
    + [("DF", n) for n in (2, 3, 4, 5, 15, 16, 17, 24, 25, 26)]
    + [("MF", n) for n in (6, 8, 10, 14, 18, 19, 20, 21, 27, 28)]
    + [("FW", n) for n in (7, 9, 11, 12, 22, 29, 30)]
)
# A 1x1 PNG: the player photo is required, a real picture is not needed for a test.
PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4XmPg97ECAAEDAJbfJs6+AAAAAElFTkSuQmCC"
)


class Command(BaseCommand):
    help = "Add a 30-player test squad to a team so lineups can be tested."

    def add_arguments(self, parser):
        parser.add_argument("--team-id", type=int, help="the team (entry) to fill; default: the first approved team with no players")
        parser.add_argument("--remove", action="store_true", help="delete the test players again")

    def handle(self, *args, **options):
        team = self.pick_team(options["team_id"])
        label = f"{team.club.name} ({team.competition.name})"
        if options["remove"]:
            return self.remove(team, label)
        if team.competition.format == Competition.Format.LEAGUE:
            self.fill_league(team)
        else:
            self.fill_tournament(team)
        self.stdout.write(self.style.SUCCESS(
            f"Added 30 test players to {label}: 3 GK, 10 DF, 10 MF, 7 FW. Team id {team.id}, club id {team.club_id}."
        ))

    def pick_team(self, team_id):
        teams = Team.objects.select_related("club", "competition")
        if team_id:
            try:
                return teams.get(pk=team_id)
            except Team.DoesNotExist:
                raise CommandError(f"There is no team with id {team_id}.")
        for team in teams.filter(status=Team.Status.APPROVED).order_by("id"):
            if not team.registrations.exists() and not team.squad.exists():
                return team
        raise CommandError("Every approved team already has players. Pass --team-id to choose one.")

    def fill_league(self, team):
        if team.registrations.exists() or team.squad.exists():
            raise CommandError("This team already has players. Use --remove first, or pick another team.")
        club = team.club
        names = self.names()
        now = timezone.now()
        for index, ((position, number), (first, last)) in enumerate(zip(PLAN, names), start=1):
            player = Player(
                club=club,
                first_name=first,
                last_name=last,
                date_of_birth=date(1998 + index % 8, 1 + index % 12, 1 + index % 27),
                id_type=Player.IdType.NATIONAL_ID,
                id_number=f"TEST{club.id}-{index:02d}",
                position=position,
            )
            player.photo.save(f"test-{index}.png", ContentFile(PIXEL), save=False)
            player.save()
            PlayerRegistration.objects.create(
                player=player, team=team, status=PlayerRegistration.Status.APPROVED,
                card_number=f"TEST-{team.id}-{index:02d}", reviewed_at=now,
            )
        sync_league_squad(team)
        numbers = {first + " " + last: number for (_, number), (first, last) in zip(PLAN, names)}
        for member in team.squad.all():
            member.shirt_number = numbers.get(member.name)
            member.save(update_fields=["shirt_number"])

    def fill_tournament(self, team):
        if team.squad.exists():
            raise CommandError("This team already has a squad list. Pick another team.")
        for (position, number), (first, last) in zip(PLAN, self.names()):
            SquadMember.objects.create(team=team, shirt_number=number, name=f"{first} {last}", position=position)

    def names(self):
        rng = random.Random(7)
        firsts, lasts = FIRST[:], LAST[:]
        rng.shuffle(firsts)
        rng.shuffle(lasts)
        return list(zip(firsts, lasts))

    def remove(self, team, label):
        if team.competition.format == Competition.Format.LEAGUE:
            players = Player.objects.filter(club=team.club, id_number__startswith="TEST")
            count = players.count()
            # Squad entries first (they only point at the player), then the players,
            # which takes their registrations with them.
            SquadMember.objects.filter(player__in=players).delete()
            players.delete()
        else:
            count = team.squad.count()
            team.squad.all().delete()
        self.stdout.write(self.style.SUCCESS(f"Removed {count} test players from {label}."))
