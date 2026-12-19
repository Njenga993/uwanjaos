"""
Match lineups: the formations a coach can choose, and the rules for a team sheet.

A formation is a list of rows from the defence to the attack; the goalkeeper
is always pitch slot 0. Slots then run row by row, left to right:
4-4-2 -> slot 0 GK, 1-4 defence, 5-8 midfield, 9-10 attack.

The position of a row (DF / MF / FW) is only a hint for the coach and for
drawing the pitch. A coach may put anyone anywhere.
"""

from django.db import transaction

from .events import squad_for
from .models import Lineup, LineupEntry, MatchEvent

MAX_BENCH = 9

# name -> [(row role, players in row), ...] from defence to attack
FORMATIONS = {
    "4-4-2": [("DF", 4), ("MF", 4), ("FW", 2)],
    "4-3-3": [("DF", 4), ("MF", 3), ("FW", 3)],
    "4-2-3-1": [("DF", 4), ("MF", 2), ("MF", 3), ("FW", 1)],
    "4-1-4-1": [("DF", 4), ("MF", 1), ("MF", 4), ("FW", 1)],
    "4-5-1": [("DF", 4), ("MF", 5), ("FW", 1)],
    "4-4-1-1": [("DF", 4), ("MF", 4), ("FW", 1), ("FW", 1)],
    "4-3-2-1": [("DF", 4), ("MF", 3), ("FW", 2), ("FW", 1)],
    "4-1-2-1-2": [("DF", 4), ("MF", 1), ("MF", 2), ("MF", 1), ("FW", 2)],
    "4-2-2-2": [("DF", 4), ("MF", 2), ("MF", 2), ("FW", 2)],
    "4-2-4": [("DF", 4), ("MF", 2), ("FW", 4)],
    "3-5-2": [("DF", 3), ("MF", 5), ("FW", 2)],
    "3-4-3": [("DF", 3), ("MF", 4), ("FW", 3)],
    "3-4-1-2": [("DF", 3), ("MF", 4), ("MF", 1), ("FW", 2)],
    "3-4-2-1": [("DF", 3), ("MF", 4), ("FW", 2), ("FW", 1)],
    "3-3-4": [("DF", 3), ("MF", 3), ("FW", 4)],
    "5-3-2": [("DF", 5), ("MF", 3), ("FW", 2)],
    "5-4-1": [("DF", 5), ("MF", 4), ("FW", 1)],
    "5-2-3": [("DF", 5), ("MF", 2), ("FW", 3)],
}
STARTERS = 11


def formations_body():
    return [
        {"name": name, "rows": [{"role": role, "count": count} for role, count in rows]}
        for name, rows in FORMATIONS.items()
    ]


def rows_of(name):
    return [{"role": role, "count": count} for role, count in FORMATIONS[name]]


def check_lineup(data, team, fixture):
    """
    Validate a submitted lineup. Returns (error message or None, clean data).
    data = {formation, published, starters: [{slot, member}], bench: [member ids]}
    """
    formation = data.get("formation")
    if formation not in FORMATIONS:
        return "Choose one of the formations from the list.", None
    starters = data.get("starters")
    bench = data.get("bench", [])
    if not isinstance(starters, list) or not isinstance(bench, list):
        return "The lineup is not in the expected shape.", None
    if len(starters) > STARTERS:
        return f"A team starts with {STARTERS} players, at most.", None
    if len(bench) > MAX_BENCH:
        return f"The bench can hold at most {MAX_BENCH} players.", None

    slots, member_ids = [], []
    for item in starters:
        if not isinstance(item, dict) or not isinstance(item.get("slot"), int) or not isinstance(item.get("member"), int):
            return "The lineup is not in the expected shape.", None
        if not 0 <= item["slot"] < STARTERS:
            return "That is not a place on the pitch.", None
        slots.append(item["slot"])
        member_ids.append(item["member"])
    if len(set(slots)) != len(slots):
        return "Two players are placed in the same spot.", None
    if not all(isinstance(m, int) for m in bench):
        return "The lineup is not in the expected shape.", None
    member_ids += bench
    if len(set(member_ids)) != len(member_ids):
        return "A player cannot be picked twice.", None

    eligible = {m.id for m in squad_for(team)}
    if any(m not in eligible for m in member_ids):
        return "One of the players is not in your squad for this competition.", None
    if data.get("published") and len(starters) != STARTERS:
        return f"Pick all {STARTERS} starters before publishing the lineup.", None
    return None, {
        "formation": formation,
        "published": bool(data.get("published")),
        "starters": [(item["slot"], item["member"]) for item in starters],
        "bench": list(bench),
    }


@transaction.atomic
def save_lineup(fixture, team, clean, user):
    lineup, _ = Lineup.objects.select_for_update().get_or_create(
        fixture=fixture, team=team, defaults={"formation": clean["formation"], "created_by": user}
    )
    lineup.formation = clean["formation"]
    lineup.published = clean["published"]
    lineup.save()
    lineup.entries.all().delete()
    LineupEntry.objects.bulk_create(
        [LineupEntry(lineup=lineup, member_id=member, slot=slot) for slot, member in clean["starters"]]
        + [LineupEntry(lineup=lineup, member_id=member, bench_order=i) for i, member in enumerate(clean["bench"])]
    )
    return lineup


def _marks(fixture):
    """What each player did in the match: goals, cards, substituted off / on."""
    marks = {}

    def mark(member_id):
        return marks.setdefault(member_id, {"goals": 0, "yellow": 0, "red": 0, "off": None, "on": None})

    for event in fixture.events.all():
        if event.kind == MatchEvent.Kind.GOAL:
            mark(event.member_id)["goals"] += 1
        elif event.kind == MatchEvent.Kind.YELLOW:
            mark(event.member_id)["yellow"] += 1
        elif event.kind == MatchEvent.Kind.RED:
            mark(event.member_id)["red"] += 1
        elif event.kind == MatchEvent.Kind.SUB:
            mark(event.member_id)["off"] = event.minute
            if event.related_id:
                mark(event.related_id)["on"] = event.minute
    return marks


def public_body(fixture, team):
    """One side's published lineup, or None."""
    lineup = (
        Lineup.objects.filter(fixture=fixture, team=team, published=True)
        .prefetch_related("entries__member__player")
        .first()
    )
    if lineup is None:
        return None
    marks = _marks(fixture)

    def person(entry):
        m = entry.member
        return {
            "member_id": m.id,
            "name": m.name,
            "shirt_number": m.shirt_number,
            "position": m.role,
            **marks.get(m.id, {"goals": 0, "yellow": 0, "red": 0, "off": None, "on": None}),
        }

    entries = list(lineup.entries.all())
    return {
        "team_id": team.id,
        "team": team.club.name,
        "crest": team.club.crest_url,
        "formation": lineup.formation,
        "rows": rows_of(lineup.formation) if lineup.formation in FORMATIONS else [],
        "starters": [{"slot": e.slot, **person(e)} for e in entries if e.slot is not None],
        "bench": [person(e) for e in sorted((e for e in entries if e.slot is None), key=lambda e: e.bench_order)],
    }
