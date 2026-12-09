"""
Knockout rounds, for both formats that have them.

Knockout cup ("cup"):
  * Round 1 is drawn at random from the approved clubs. If the number of clubs
    is not a power of two, round 1 is a "Preliminary round" that plays just
    enough matches to bring the field down to a power of two. The other clubs
    get a bye and go straight through. (6 clubs: 2 matches, 2 byes, 4 left.)

Groups then knockout ("groups_knockout"):
  * The knockout starts from the group qualifiers (see groups.py). The first
    round is seeded: strong against weak, avoiding same-group meetings where
    possible, with byes for the best seeds if the field is not a power of two.

Either way, every later round is drawn at random from the survivors, like the
FA Cup. The organiser presses "Draw next round" once every match has a winner.
A knockout match cannot end level: a drawn score needs a penalty shoot-out.
"""

import random
from datetime import datetime, time, timedelta

from django.utils import timezone

from clubs.models import Team

from .groups import group_tables, pair_seeds, qualifiers
from .models import Fixture

KICKOFF_TIME = time(13, 0)
STAGE_NAMES = {2: "Final", 4: "Semi-final", 8: "Quarter-final"}
CUP = "cup"
GROUPS = "groups_knockout"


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
    """Work out where the knockout stands from the fixtures (nothing is stored)."""
    is_groups = competition.format == GROUPS
    if is_groups:
        # Only the qualifiers are in the knockout, and only fixtures with a stage count.
        seeds = qualifiers(competition)
        teams = {
            t.id: t
            for t in Team.objects.filter(id__in=[s["team_id"] for s in seeds]).select_related("club")
        }
        fixtures = competition.fixtures.exclude(stage="")
    else:
        teams = {
            t.id: t
            for t in Team.objects.filter(
                competition=competition, status=Team.Status.APPROVED
            ).select_related("club")
        }
        fixtures = competition.fixtures.all()
    alive = set(teams)

    rounds = {}
    fixtures = fixtures.select_related("home_team__club", "away_team__club")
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
    """
    What the organiser screen needs to know, or None when there is nothing to
    show yet (a cup before its draw, a groups competition before its groups).
    """
    is_groups = competition.format == GROUPS
    tables = group_tables(competition) if is_groups else None
    if is_groups and not tables["groups"]:
        return None

    state = knockout_state(competition)
    last = state["last_fixtures"]
    if not is_groups and not last:
        return None

    champion = state["champion"]
    summary = {
        "phase": "knockout" if last else "groups",
        "current_round": state["current_round"] if last else None,
        "round_complete": state["round_complete"] if last else False,
        "champion": {"id": champion.id, "name": champion.club.name} if champion else None,
    }
    if last:
        summary["can_draw_next"] = state["round_complete"] and len(state["alive"]) > 1
        no_results = not any(f.status == Fixture.Status.PLAYED for f in last)
        # A cup keeps its first round; groups can always take their knockout back.
        summary["can_undo"] = no_results and (is_groups or state["current_round"] > 1)
    else:
        summary["can_draw_next"] = tables["complete"]
        summary["can_undo"] = False
    if is_groups:
        summary["groups_complete"] = tables["complete"]
        summary["cut_tie"] = any(g["cut_tie"] for g in tables["groups"])
    return summary


def _kickoff_on(day):
    return timezone.make_aware(datetime.combine(day, KICKOFF_TIME))


def _local_date(moment):
    return moment.astimezone(timezone.get_current_timezone()).date()


def _pair_up(competition, teams, round_number, kickoff, stage):
    """`teams` is a flat list: home, away, home, away, ..."""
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
    """Draw round 1 of a knockout cup. Returns the number of fixtures created."""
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


def _draw_first_knockout_round(competition):
    """Groups format: seed the qualifiers into the first knockout round."""
    tables = group_tables(competition)
    if not tables["complete"]:
        raise ValueError("Every group match needs a result before the knockout can be drawn.")

    seeds = qualifiers(competition)
    matches, byes = plan_first_round(len(seeds))
    playing = seeds[byes:]  # the best `byes` seeds go straight through
    teams = {
        t.id: t
        for t in Team.objects.filter(id__in=[s["team_id"] for s in seeds]).select_related("club")
    }
    flat = []
    for higher, lower in pair_seeds(playing):
        flat += [teams[higher["team_id"]], teams[lower["team_id"]]]  # the higher seed is at home

    all_fixtures = list(competition.fixtures.all())
    last_round = max(f.round_number for f in all_fixtures)
    last_day = max(_local_date(f.kickoff) for f in all_fixtures if f.kickoff)
    return _pair_up(
        competition,
        flat,
        round_number=last_round + 1,
        kickoff=_kickoff_on(last_day + timedelta(weeks=1)),
        stage=stage_name(2 * matches, has_byes=byes > 0),
    )


def draw_next_round(competition, rng=None):
    """Draw the next knockout round. Returns the number of fixtures created."""
    rng = rng or random
    is_groups = competition.format == GROUPS
    state = knockout_state(competition)

    if not state["last_fixtures"]:
        if is_groups:
            if not competition.fixtures.exists():
                raise ValueError("Generate the group stage first.")
            return _draw_first_knockout_round(competition)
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
        previous_day = _local_date(max(kickoffs))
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
    """
    Delete the newest knockout round if nothing has been played in it.
    A cup never loses its first round; a groups competition can always take
    its knockout back to the group stage.
    """
    is_groups = competition.format == GROUPS
    state = knockout_state(competition)
    last = state["last_fixtures"]
    if not last or (not is_groups and state["current_round"] <= 1):
        raise ValueError("There is no later round to undo.")
    if any(f.status == Fixture.Status.PLAYED for f in last):
        raise ValueError("Results have been entered in this round, so it cannot be redrawn.")
    count = len(last)
    Fixture.objects.filter(pk__in=[f.pk for f in last]).delete()
    return count