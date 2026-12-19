from .standings import DRAW_POINTS, WIN_POINTS


def _order_key(fixture):
    return (
        fixture.kickoff is None,
        fixture.kickoff.timestamp() if fixture.kickoff else 0,
        fixture.round_number or 0,
        fixture.id,
    )


def _blank():
    return {
        "played": 0,
        "won": 0,
        "drawn": 0,
        "lost": 0,
        "goals_for": 0,
        "goals_against": 0,
        "goal_difference": 0,
        "points": 0,
        "clean_sheets": 0,
        "failed_to_score": 0,
        "avg_for": 0,
        "avg_against": 0,
        "points_per_game": 0,
    }


def _longest(results, wanted):
    best = run = 0
    for r in results:
        run = run + 1 if r in wanted else 0
        best = max(best, run)
    return best


def compute_team_analytics(team_id, fixtures):
    """
    Deeper numbers for one team, from its PLAYED fixtures only (same rule as
    the league table, so the totals always agree with it).

    Returns overall / home / away splits (with clean sheets and failed-to-score),
    current and longest streaks, and the biggest win and defeat.
    """
    played = sorted((f for f in fixtures if f.status == "played"), key=_order_key)

    splits = {"overall": _blank(), "home": _blank(), "away": _blank()}
    results = []
    biggest_win = None
    biggest_defeat = None
    progress = []
    running_points = 0

    for f in played:
        is_home = f.home_team_id == team_id
        scored, conceded = (f.home_goals, f.away_goals) if is_home else (f.away_goals, f.home_goals)
        if scored is None or conceded is None:
            continue
        venue = "home" if is_home else "away"

        if scored > conceded:
            result = "W"
        elif scored == conceded:
            result = "D"
        else:
            result = "L"
        results.append(result)
        running_points += WIN_POINTS if result == "W" else DRAW_POINTS if result == "D" else 0
        progress.append(
            {
                "n": len(results),
                "fixture_id": f.id,
                "opponent": (f.away_team if is_home else f.home_team).club.name,
                "venue": venue,
                "scored": scored,
                "conceded": conceded,
                "result": result,
                "points": running_points,
            }
        )

        for key in ("overall", venue):
            s = splits[key]
            s["played"] += 1
            s["goals_for"] += scored
            s["goals_against"] += conceded
            if result == "W":
                s["won"] += 1
                s["points"] += WIN_POINTS
            elif result == "D":
                s["drawn"] += 1
                s["points"] += DRAW_POINTS
            else:
                s["lost"] += 1
            if conceded == 0:
                s["clean_sheets"] += 1
            if scored == 0:
                s["failed_to_score"] += 1

        margin = scored - conceded
        entry = {
            "fixture_id": f.id,
            "opponent": (f.away_team if is_home else f.home_team).club.name,
            "opponent_id": f.away_team_id if is_home else f.home_team_id,
            "venue": venue,
            "scored": scored,
            "conceded": conceded,
        }
        if margin > 0 and (biggest_win is None or margin > biggest_win["scored"] - biggest_win["conceded"]):
            biggest_win = entry
        if margin < 0 and (biggest_defeat is None or margin < biggest_defeat["scored"] - biggest_defeat["conceded"]):
            biggest_defeat = entry

    for s in splits.values():
        s["goal_difference"] = s["goals_for"] - s["goals_against"]
        if s["played"]:
            s["avg_for"] = round(s["goals_for"] / s["played"], 2)
            s["avg_against"] = round(s["goals_against"] / s["played"], 2)
            s["points_per_game"] = round(s["points"] / s["played"], 2)

    current = None
    if results:
        last = results[-1]
        length = 0
        for r in reversed(results):
            if r != last:
                break
            length += 1
        current = {"result": last, "length": length}

    return {
        **splits,
        "streaks": {
            "current": current,
            "longest_win": _longest(results, "W"),
            "longest_unbeaten": _longest(results, "WD"),
            "longest_winless": _longest(results, "DL"),
        },
        "progress": progress,
        "biggest_win": biggest_win,
        "biggest_defeat": biggest_defeat,
    }
