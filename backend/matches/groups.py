"""
Groups, then knockout.

How it runs here:
  * The approved clubs are drawn at random into groups of 3 to 5 clubs.
    (At least 6 clubs: 6-9 clubs make 2 groups, 10-13 make 3, 14-17 make 4...)
  * Inside a group every club plays every other club once. All groups play
    their round N on the same weekend.
  * The top 2 of every group qualify. Group winners are seeded above
    runners-up, and the first knockout round pairs strong with weak while
    avoiding two clubs from the same group where it can. If the number of
    qualifiers is not a power of two, the best seeds get a bye.
  * After that the knockout works exactly like a cup (see knockout.py).

Table order inside a group: points, goal difference, goals scored, points in
the matches between the tied clubs, then entry order. When the clubs on the
qualification line are still level after all of that, the group is flagged
(`cut_tie`) so the organiser knows entry order decided it; drawing of lots is
not supported yet.
"""

import random
from datetime import datetime, timedelta

from django.utils import timezone

from clubs.models import Team

from .models import Fixture
from .services import KICKOFF_TIME, circle_method_rounds

QUALIFY_PER_GROUP = 2
MIN_CLUBS = 6
MAX_GROUPS = 26


def plan_groups(team_count):
    """How many groups for this many clubs."""
    if team_count < MIN_CLUBS:
        raise ValueError(f"A groups competition needs at least {MIN_CLUBS} approved teams.")
    groups = max(2, (team_count + 2) // 4)
    if groups > MAX_GROUPS:
        raise ValueError("Too many clubs for one groups competition.")
    return groups


def group_name(index):
    return f"Group {chr(ord('A') + index)}"


def generate_group_stage(competition, first_matchday, rng=None):
    """Draw the groups and create every group match. Returns the fixture count."""
    rng = rng or random
    teams = list(
        Team.objects.filter(competition=competition, status=Team.Status.APPROVED)
        .select_related("club")
        .order_by("id")
    )
    group_count = plan_groups(len(teams))
    rng.shuffle(teams)  # the draw
    buckets = [[] for _ in range(group_count)]
    for position, team in enumerate(teams):
        buckets[position % group_count].append(team)  # sizes differ by at most one

    fixtures = []
    for index, members in enumerate(buckets):
        members.sort(key=lambda t: t.id)
        by_id = {t.id: t for t in members}
        for round_index, pairs in enumerate(circle_method_rounds(by_id.keys())):
            matchday = first_matchday + timedelta(weeks=round_index)
            kickoff = timezone.make_aware(datetime.combine(matchday, KICKOFF_TIME))
            for home_id, away_id in pairs:
                home = by_id[home_id]
                fixtures.append(
                    Fixture(
                        competition=competition,
                        round_number=round_index + 1,
                        home_team=home,
                        away_team=by_id[away_id],
                        kickoff=kickoff,
                        venue=home.club.home_venue,
                        group=group_name(index),
                    )
                )
    Fixture.objects.bulk_create(fixtures)
    return len(fixtures)


def _head_to_head_points(team_ids, fixtures):
    """Points each team earned in the played matches among `team_ids` only."""
    ids = set(team_ids)
    points = {t: 0 for t in ids}
    for f in fixtures:
        if f.status != Fixture.Status.PLAYED:
            continue
        if f.home_team_id in ids and f.away_team_id in ids:
            if f.home_goals > f.away_goals:
                points[f.home_team_id] += 3
            elif f.home_goals < f.away_goals:
                points[f.away_team_id] += 3
            else:
                points[f.home_team_id] += 1
                points[f.away_team_id] += 1
    return points


def group_tables(competition):
    """Every group's table, from the fixtures. Nothing is stored."""
    fixtures = list(
        competition.fixtures.exclude(group="")
        .select_related("home_team__club", "away_team__club")
        .order_by("id")
    )
    by_group = {}
    for f in fixtures:
        by_group.setdefault(f.group, []).append(f)

    groups = []
    for name in sorted(by_group):
        matches = by_group[name]
        clubs = {}
        for f in matches:
            clubs[f.home_team_id] = f.home_team.club.name
            clubs[f.away_team_id] = f.away_team.club.name
        stats = {
            t: {"played": 0, "won": 0, "drawn": 0, "lost": 0, "gf": 0, "ga": 0} for t in clubs
        }
        for f in matches:
            if f.status != Fixture.Status.PLAYED:
                continue
            h, a = stats[f.home_team_id], stats[f.away_team_id]
            h["played"] += 1
            a["played"] += 1
            h["gf"] += f.home_goals
            h["ga"] += f.away_goals
            a["gf"] += f.away_goals
            a["ga"] += f.home_goals
            if f.home_goals > f.away_goals:
                h["won"] += 1
                a["lost"] += 1
            elif f.home_goals < f.away_goals:
                a["won"] += 1
                h["lost"] += 1
            else:
                h["drawn"] += 1
                a["drawn"] += 1

        def primary(t):
            s = stats[t]
            return (3 * s["won"] + s["drawn"], s["gf"] - s["ga"], s["gf"])

        # head-to-head only matters between clubs level on the primary keys
        level = {}
        for t in clubs:
            level.setdefault(primary(t), []).append(t)
        h2h = {}
        for tied in level.values():
            h2h.update(_head_to_head_points(tied, matches) if len(tied) > 1 else {tied[0]: 0})

        def full_key(t):
            return primary(t) + (h2h[t],)

        order = sorted(clubs, key=lambda t: tuple(-x for x in full_key(t)) + (t,))
        complete = all(f.status == Fixture.Status.PLAYED for f in matches)
        cut_tie = (
            complete
            and len(order) > QUALIFY_PER_GROUP
            and full_key(order[QUALIFY_PER_GROUP - 1]) == full_key(order[QUALIFY_PER_GROUP])
        )
        rows = []
        for position, t in enumerate(order, start=1):
            s = stats[t]
            points, difference, _ = primary(t)
            rows.append(
                {
                    "team_id": t,
                    "club": clubs[t],
                    "position": position,
                    "played": s["played"],
                    "won": s["won"],
                    "drawn": s["drawn"],
                    "lost": s["lost"],
                    "goals_for": s["gf"],
                    "goals_against": s["ga"],
                    "goal_difference": difference,
                    "points": points,
                    "advances": position <= QUALIFY_PER_GROUP,
                }
            )
        groups.append({"name": name, "complete": complete, "cut_tie": cut_tie, "rows": rows})
    return {"groups": groups, "complete": bool(groups) and all(g["complete"] for g in groups)}


def qualifiers(competition):
    """
    The clubs that go through, best seed first: group winners ranked against
    each other, then runners-up ranked against each other.
    Each item is {"team_id", "group", "position"}.
    """
    tables = group_tables(competition)["groups"]
    seeds = []
    for position in range(1, QUALIFY_PER_GROUP + 1):
        tier = []
        for group in tables:
            if len(group["rows"]) >= position:
                row = group["rows"][position - 1]
                tier.append((row, group["name"]))
        tier.sort(
            key=lambda item: (
                -item[0]["points"],
                -item[0]["goal_difference"],
                -item[0]["goals_for"],
                item[0]["team_id"],
            )
        )
        seeds += [
            {"team_id": r["team_id"], "group": name, "position": position} for r, name in tier
        ]
    return seeds


def pair_seeds(seeds):
    """
    Pair the best remaining seed with the weakest remaining seed from a
    different group (or simply the weakest, if only same-group clubs are left).
    """
    pool = list(seeds)
    pairs = []
    while pool:
        best = pool.pop(0)
        choice = next(
            (i for i in range(len(pool) - 1, -1, -1) if pool[i]["group"] != best["group"]),
            len(pool) - 1,
        )
        pairs.append((best, pool.pop(choice)))
    return pairs