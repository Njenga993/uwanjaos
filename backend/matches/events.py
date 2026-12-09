"""
Match events: who may appear in a match, what an event must look like, and
how the score follows from the goals.

The score is DERIVED from goal events: a goal counts for the scorer's side,
an own goal counts for the other side. A match is only "played" once the
organiser or referee presses Full time, which writes that count onto the
fixture. Goals can only be added or removed while the match is open; to
correct one after full time, reopen the match (clear its result) first.
"""

from clubs.models import PlayerRegistration, SquadMember
from federation.models import Competition

from .models import Fixture, MatchEvent

MAX_MINUTE = 130
MAX_YELLOWS = 2


def sync_league_squad(team):
    """League entries: one squad member per approved player registration."""
    approved = list(
        team.registrations.filter(status=PlayerRegistration.Status.APPROVED).select_related("player")
    )
    existing = {m.player_id: m for m in team.squad.filter(player__isnull=False)}
    keep = set()
    for registration in approved:
        player = registration.player
        keep.add(player.id)
        member = existing.get(player.id)
        if member is None:
            SquadMember.objects.create(team=team, player=player, name=player.full_name)
        elif not member.active or member.name != player.full_name:
            member.active, member.name = True, player.full_name
            member.save(update_fields=["active", "name"])
    for player_id, member in existing.items():
        if player_id not in keep and member.active:
            member.active = False
            member.save(update_fields=["active"])


def squad_for(team):
    """Everyone who can appear for this team in a match."""
    if team.competition.format == Competition.Format.LEAGUE:
        sync_league_squad(team)
    return list(team.squad.filter(active=True))


def side_of(fixture, member):
    if member.team_id == fixture.home_team_id:
        return "home"
    if member.team_id == fixture.away_team_id:
        return "away"
    return None


def score_from_events(fixture):
    """(home, away) goals according to the goal events."""
    home = away = 0
    for event in fixture.events.filter(kind__in=MatchEvent.GOAL_KINDS).select_related("member"):
        scoring_side = side_of(fixture, event.member)
        if event.kind == MatchEvent.Kind.OWN_GOAL:
            scoring_side = "away" if scoring_side == "home" else "home"
        if scoring_side == "home":
            home += 1
        else:
            away += 1
    return home, away


def has_goal_events(fixture):
    return fixture.events.filter(kind__in=MatchEvent.GOAL_KINDS).exists()


def _is_sent_off(fixture, member):
    cards = fixture.events.filter(member=member, kind__in=("red", "yellow")).values_list("kind", flat=True)
    cards = list(cards)
    return "red" in cards or cards.count("yellow") >= MAX_YELLOWS


def check_event(fixture, kind, member, related, minute, eligible_ids):
    """Return an error message if this event is not allowed, else None."""
    if kind not in MatchEvent.Kind.values:
        return "Choose what happened: goal, own goal, yellow card, red card or substitution."
    if not isinstance(minute, int) or not 1 <= minute <= MAX_MINUTE:
        return f"The minute must be between 1 and {MAX_MINUTE}."
    if member is None or member.id not in eligible_ids:
        return "That player is not in either team's squad for this match."
    if related is not None and (related.id not in eligible_ids or related.team_id != member.team_id):
        return "The second player must be from the same team."
    if related is not None and related.id == member.id:
        return "Choose two different players."

    if kind == MatchEvent.Kind.SUB:
        if related is None:
            return "Choose the player coming on."
        if _is_sent_off(fixture, member) or _is_sent_off(fixture, related):
            return "A player who has been sent off cannot be substituted."
        subs = fixture.events.filter(kind=MatchEvent.Kind.SUB)
        if subs.filter(member=member).exists():
            return "That player has already been substituted."
        if subs.filter(related=member).exists():
            return "That player came on as a substitute and cannot be taken off again."
        if subs.filter(member=related).exists() or subs.filter(related=related).exists():
            return "The player coming on has already been involved in a substitution."
        return None

    if kind in (MatchEvent.Kind.OWN_GOAL, MatchEvent.Kind.YELLOW, MatchEvent.Kind.RED) and related is not None:
        return "Only goals and substitutions have a second player."

    if kind in (MatchEvent.Kind.YELLOW, MatchEvent.Kind.RED):
        if _is_sent_off(fixture, member):
            return "That player has already been sent off."
    return None
