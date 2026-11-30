from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from clubs.models import Team

from .models import Fixture

KICKOFF_TIME = time(13, 0)  # fixed 13:00 kickoff


def circle_method_rounds(team_ids):
    """
    Return a list of rounds; each round is a list of (home_id, away_id).
    Every team plays exactly once per round. Odd team counts get a bye.
    """
    teams = list(team_ids)
    if len(teams) % 2:
        teams.append(None)  # None = bye
    n = len(teams)

    rounds = []
    for r in range(n - 1):
        pairs = []
        for i in range(n // 2):
            a, b = teams[i], teams[n - 1 - i]
            if a is None or b is None:
                continue
            # alternate home/away so no team is always at home
            pairs.append((a, b) if (r + i) % 2 == 0 else (b, a))
        rounds.append(pairs)
        # keep the first team fixed, rotate the rest
        teams = [teams[0]] + [teams[-1]] + teams[1:-1]
    return rounds


@transaction.atomic
def generate_fixtures(competition, first_matchday, double_round=True):
    """
    Create all fixtures for a competition. One round per week, on the same
    weekday as first_matchday, at 13:00. Refuses to run if fixtures exist.
    """
    if competition.fixtures.exists():
        raise ValueError("This competition already has fixtures.")

    teams = list(
        Team.objects.filter(
            competition=competition, status=Team.Status.APPROVED
        ).select_related("club").order_by("id")
    )

    if competition.format != competition.Format.LEAGUE:
           raise ValueError("Only league-format competitions can be generated for now.")
    
    if len(teams) < 2:
        raise ValueError("Need at least 2 approved teams to generate fixtures.")

    by_id = {t.id: t for t in teams}
    first_leg = circle_method_rounds(by_id.keys())

    all_rounds = list(first_leg)
    if double_round:
        # second leg: same pairings with home and away swapped
        all_rounds += [[(away, home) for home, away in rnd] for rnd in first_leg]

    fixtures = []
    for index, pairs in enumerate(all_rounds):
        matchday = first_matchday + timedelta(weeks=index)
        kickoff = timezone.make_aware(datetime.combine(matchday, KICKOFF_TIME))
        for home_id, away_id in pairs:
            home = by_id[home_id]
            fixtures.append(
                Fixture(
                    competition=competition,
                    round_number=index + 1,
                    home_team=home,
                    away_team=by_id[away_id],
                    kickoff=kickoff,
                    venue=home.club.home_venue,
                )
            )

    Fixture.objects.bulk_create(fixtures)
    return len(fixtures)