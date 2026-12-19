from clubs.models import Team

from .models import Fixture

WIN_POINTS = 3
DRAW_POINTS = 1
FORM_LENGTH = 5

VIEWS = ("overall", "home", "away")


def compute_standings(competition, view="overall", before_round=None, with_movement=False):
    """
    Build the league table for a competition from its played fixtures.

    view: "overall" counts every match, "home" only home matches,
          "away" only away matches.
    before_round: only count matches of rounds earlier than this number
          (used to see how the table looked before the latest round).
    with_movement: add "movement" to every row, the places gained (+) or lost
          (-) since before the most recent round. None when there is nothing
          to compare with yet.
    Returns a list of row dicts, best team first.
    """
    if view not in VIEWS:
        raise ValueError(f"view must be one of {VIEWS}")

    teams = Team.objects.filter(
        competition=competition, status=Team.Status.APPROVED
    ).select_related("club")

    rows = {
        team.id: {
            "team_id": team.id,
            "team": team.club.name,
            "crest": team.club.crest_url,
            "played": 0,
            "won": 0,
            "drawn": 0,
            "lost": 0,
            "goals_for": 0,
            "goals_against": 0,
            "goal_difference": 0,
            "points": 0,
            "form": [],
        }
        for team in teams
    }

    played = Fixture.objects.filter(competition=competition, status=Fixture.Status.PLAYED)
    if before_round is not None:
        played = played.filter(round_number__lt=before_round)
    played = played.order_by("kickoff", "id")

    for fixture in played:
        sides = []
        if view in ("overall", "home"):
            sides.append((fixture.home_team_id, fixture.home_goals, fixture.away_goals))
        if view in ("overall", "away"):
            sides.append((fixture.away_team_id, fixture.away_goals, fixture.home_goals))

        for team_id, scored, conceded in sides:
            row = rows.get(team_id)
            if row is None:  # team no longer approved: skip it
                continue

            row["played"] += 1
            row["goals_for"] += scored
            row["goals_against"] += conceded

            if scored > conceded:
                row["won"] += 1
                row["points"] += WIN_POINTS
                row["form"].append("W")
            elif scored == conceded:
                row["drawn"] += 1
                row["points"] += DRAW_POINTS
                row["form"].append("D")
            else:
                row["lost"] += 1
                row["form"].append("L")

    for row in rows.values():
        row["goal_difference"] = row["goals_for"] - row["goals_against"]
        row["form"] = row["form"][-FORM_LENGTH:]  # most recent last

    # Tie-break order lives here, in one place.
    ordered = sorted(
        rows.values(),
        key=lambda r: (-r["points"], -r["goal_difference"], -r["goals_for"], r["team"]),
    )
    for position, row in enumerate(ordered, start=1):
        row["position"] = position
    if with_movement:
        _add_movement(competition, view, ordered)
    return ordered


def _add_movement(competition, view, rows):
    """How many places each team has moved since before the latest played round."""
    rounds = sorted(
        set(
            Fixture.objects.filter(competition=competition, status=Fixture.Status.PLAYED)
            .values_list("round_number", flat=True)
        )
    )
    if len(rounds) < 2:  # the first round has no table before it
        for row in rows:
            row["movement"] = None
        return
    before = compute_standings(competition, view, before_round=rounds[-1])
    was = {r["team_id"]: r["position"] for r in before}
    for row in rows:
        row["movement"] = was[row["team_id"]] - row["position"] if row["team_id"] in was else None