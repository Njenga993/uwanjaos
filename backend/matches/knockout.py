"""
Knockout cups.

How a cup runs here:
  * Round 1 is drawn at random from the approved clubs. If the number of clubs
    is not a power of two, round 1 is a "Preliminary round" that plays just
    enough matches to bring the field down to a power of two. The other clubs
    get a bye and go straight through. (6 clubs: 2 matches, 2 byes, 4 left.)
  * Every later round is drawn at random from the survivors, like the FA Cup.
    The organiser presses "Draw next round" once every match has a winner.
  * A match cannot end level: a drawn score needs a penalty shoot-out result.
"""

import random
from datetime import datetime, time, timedelta

from django.utils import timezone

from clubs.models import Team

from .models import Fixture

KICKOFF_TIME = time(13, 0)
STAGE_NAMES = {2: "Final", 4: "Semi-final", 8: "Quarter-final"}


def plan_first_round(team_count):
    """Return (matches, byes) for round 1 of a knockout with this many clubs."""
    if team_count < 2:
        raise ValueError("Need at least 2 approved teams to generate fixtures.")
    top = 1 << (team_count.bit_length() - 1)  # largest power of two <= team_count
    if team_count == top:
        return team_count // 2, 0
    matches = team_count - top
    return matches, team_count - 2 * matches


def stage_name(entering, has_byes=False):
    """Name of a round that `entering` clubs take part in."""
    if has_byes:
        return "Preliminary round"
    return STAGE_NAMES.get(entering, f"Round of {entering}")


def result_of(fixture):
    """(winner_team_id, loser_team_id), or None if the match has no winner yet."""
    if fixture.home_goals is None or fixture.away_goals is None:
        return None
    if fixture.home_goals != fixture.away_goals:
        home_won = fixture.home_goals > fixture.away_goals
    elif (
        fixture.home_pens is not None
        and fixture.away_pens is not None
        and fixture.home_pens != fixture.away_pens
    ):
        home_won = fixture.home_pens > fixture.away_pens
    else:
        return None
    if home_won:
        return fixture.home_team_id, fixture.away_team_id
    return fixture.away_team_id, fixture.home_team_id


def knockout_state(competition):
    """Work out where a cup stands from its fixtures (nothing is stored)."""
    teams = {
        t.id: t
        for t in Team.objects.filter(
            competition=competition, status=Team.Status.APPROVED
        ).select_related("club")
    }
    alive = set(teams)

    rounds = {}
    fixtures = competition.fixtures.select_related("home_team__club", "away_team__club")
    for fixture in fixtures.order_by("round_number", "id"):
        rounds.setdefault(fixture.round_number, []).append(fixture)

    current, complete = 0, False
    for number in sorted(rounds):
        current = number
        results = [result_of(f) for f in rounds[number]]
        if any(r is None for r in results):
            complete = False
            break
        complete = True
        for _winner, loser in results:
            alive.discard(loser)

    champion = None
    if rounds and complete and len(alive) == 1:
        champion = teams[next(iter(alive))]
    return {
        "teams": teams,
        "alive": alive,
        "current_round": current,
        "round_complete": complete,
        "last_fixtures": rounds.get(current, []),
        "champion": champion,
    }


def knockout_summary(competition):
    """What the organiser screen needs to know. None until fixtures exist."""
    state = knockout_state(competition)
    last = state["last_fixtures"]
    if not last:
        return None
    champion = state["champion"]
    return {
        "current_round": state["current_round"],
        "round_complete": state["round_complete"],
        "champion": {"id": champion.id, "name": champion.club.name} if champion else None,
        "can_draw_next": state["round_complete"] and len(state["alive"]) > 1,
        "can_undo": state["current_round"] > 1
        and not any(f.status == Fixture.Status.PLAYED for f in last),
    }


def _kickoff_on(day):
    return timezone.make_aware(datetime.combine(day, KICKOFF_TIME))


def _pair_up(competition, teams, round_number, kickoff, stage):
    fixtures = [
        Fixture(
            competition=competition,
            round_number=round_number,
            home_team=home,
            away_team=away,
            kickoff=kickoff,
            venue=home.club.home_venue,
            stage=stage,
        )
        for home, away in zip(teams[0::2], teams[1::2])
    ]
    Fixture.objects.bulk_create(fixtures)
    return len(fixtures)


def generate_knockout(competition, first_matchday, rng=None):
    """Draw round 1. Returns the number of fixtures created."""
    rng = rng or random
    teams = list(
        Team.objects.filter(competition=competition, status=Team.Status.APPROVED)
        .select_related("club")
        .order_by("id")
    )
    matches, byes = plan_first_round(len(teams))
    rng.shuffle(teams)  # the draw; the last `byes` clubs in the order get a bye
    playing = teams[: 2 * matches]
    return _pair_up(
        competition,
        playing,
        round_number=1,
        kickoff=_kickoff_on(first_matchday),
        stage=stage_name(2 * matches, has_byes=byes > 0),
    )


def draw_next_round(competition, rng=None):
    """Draw the next round from the survivors. Returns the number of fixtures."""
    rng = rng or random
    state = knockout_state(competition)
    if not state["last_fixtures"]:
        raise ValueError("Generate the first round before drawing the next one.")
    if not state["round_complete"]:
        raise ValueError(
            "Every match in the current round needs a winner first. "
            "Drawn matches need a penalty shoot-out result."
        )
    if len(state["alive"]) < 2:
        raise ValueError("The tournament is finished: there is already a champion.")

    survivors = [state["teams"][i] for i in sorted(state["alive"])]
    rng.shuffle(survivors)

    kickoffs = [f.kickoff for f in state["last_fixtures"] if f.kickoff]
    if kickoffs:
        previous_day = max(kickoffs).astimezone(timezone.get_current_timezone()).date()
    else:
        previous_day = competition.starts_on or timezone.localdate()
    return _pair_up(
        competition,
        survivors,
        round_number=state["current_round"] + 1,
        kickoff=_kickoff_on(previous_day + timedelta(weeks=1)),
        stage=stage_name(len(survivors)),
    )


def undo_last_round(competition):
    """Delete the newest round if nothing has been played in it (never round 1)."""
    state = knockout_state(competition)
    last = state["last_fixtures"]
    if not last or state["current_round"] <= 1:
        raise ValueError("There is no later round to undo.")
    if any(f.status == Fixture.Status.PLAYED for f in last):
        raise ValueError("Results have been entered in this round, so it cannot be redrawn.")
    count = len(last)
    Fixture.objects.filter(pk__in=[f.pk for f in last]).delete()
    return count