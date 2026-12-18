"""
Match officials: who may take which seat, who is allowed to record a match,
automatic assignment, and what happens when a match is abandoned.
"""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from accounts.permissions import RESULT_ENTER, Authority
from matches.events import score_from_events
from matches.models import Fixture

from .models import Abandonment, FixtureOfficial, Official

Role = FixtureOfficial.Role
Kind = Official.Kind

ROLE_ORDER = [Role.CENTRE, Role.AR1, Role.AR2, Role.COMMISSIONER]
# Which kinds of official may take each seat.
ELIGIBLE = {
    Role.CENTRE: {Kind.REFEREE},
    Role.AR1: {Kind.REFEREE, Kind.ASSISTANT},
    Role.AR2: {Kind.REFEREE, Kind.ASSISTANT},
    Role.COMMISSIONER: {Kind.COMMISSIONER, Kind.REFEREE},
}
RECORDERS = (Role.CENTRE, Role.COMMISSIONER)  # the seats that may record events
BUSY_WINDOW = timedelta(hours=3)  # an official cannot be at two kick-offs this close


# ---- linking logins ----------------------------------------------------
def link_user(official):
    """Attach the user account whose email matches, if there is one."""
    if official.user_id or not official.email:
        return official
    from django.contrib.auth import get_user_model

    user = get_user_model().objects.filter(email__iexact=official.email).first()
    if user:
        official.user = user
        official.save(update_fields=["user"])
    return official


# ---- who may record a match ---------------------------------------------
def recorders_with_login(fixture):
    return [
        a.official
        for a in fixture.officials.filter(role__in=RECORDERS).select_related("official")
        if a.official.is_active and a.official.user_id
    ]


def recorder_actions(user, fixture):
    """
    The actions `user` holds on this match's events.

    Once a centre referee or match commissioner with a login is assigned,
    ONLY they can record events, cards, full time and abandonment. Until then
    the organisers can (so a match without officials is never stuck).
    """
    actions = set(Authority(user).actions_over(fixture))
    assigned = recorders_with_login(fixture)
    if not assigned:
        return actions
    actions.discard(RESULT_ENTER)
    if any(o.user_id == user.id for o in assigned):
        actions.add(RESULT_ENTER)
    return actions


def open_abandonment(fixture):
    return fixture.abandonments.filter(resolved_at__isnull=True).first()


# ---- assignment ----------------------------------------------------------
def conflicts(official, fixture, exclude_fixture_ids=()):
    """Another match this official already has too close to this kick-off."""
    if fixture.kickoff is None:
        return None
    lo, hi = fixture.kickoff - BUSY_WINDOW, fixture.kickoff + BUSY_WINDOW
    return (
        FixtureOfficial.objects.filter(official=official, fixture__kickoff__gt=lo, fixture__kickoff__lt=hi)
        .exclude(fixture=fixture)
        .exclude(fixture_id__in=exclude_fixture_ids)
        .select_related("fixture__home_team__club", "fixture__away_team__club")
        .first()
    )


def officials_body(fixture):
    """Public view of the match officials: names and seats only."""
    rows = {a.role: a for a in fixture.officials.select_related("official")}
    return [
        {"role": role, "role_label": Role(role).label, "name": rows[role].official.name}
        for role in ROLE_ORDER
        if role in rows
    ]


def abandonment_body(fixture, include_reason=False):
    latest = fixture.abandonments.exclude(decision=Abandonment.Decision.DISMISSED).first()
    if latest is None:
        return None
    if latest.decision == Abandonment.Decision.REPLAY and fixture.status == Fixture.Status.PLAYED:
        return None  # it has since been replayed
    body = {
        "id": latest.id,
        "minute": latest.minute,
        "home_goals": latest.home_goals,
        "away_goals": latest.away_goals,
        "open": latest.is_open,
        "decision": latest.decision,
        "decision_label": latest.get_decision_display() if latest.decision else "Under committee review",
    }
    if include_reason:
        body["reason"] = latest.reason
    return body


def set_officials(fixture, picks, user, auto=False):
    """
    Replace the match's officials. `picks` maps a role code to an Official
    (or None to leave the seat empty). Returns an error message or None.
    """
    chosen = [o for o in picks.values() if o is not None]
    if len({o.id for o in chosen}) != len(chosen):
        return "The same person cannot take two seats at one match."
    for role, official in picks.items():
        if official is None:
            continue
        if not official.is_active:
            return f"{official.name} is not active on the register."
        if official.kind not in ELIGIBLE[role]:
            return f"{official.name} ({official.get_kind_display()}) cannot be the {Role(role).label.lower()}."
        clash = conflicts(official, fixture)
        if clash:
            other = clash.fixture
            return (
                f"{official.name} is already at {other.home_team.club.name} v "
                f"{other.away_team.club.name} at a nearby time."
            )
    with transaction.atomic():
        fixture.officials.filter(role__in=list(picks)).delete()
        for role, official in picks.items():
            if official is not None:
                FixtureOfficial.objects.create(
                    fixture=fixture, official=official, role=role, assigned_by=user, auto=auto
                )
    return None


def auto_assign(competition=None, organisation=None, start=None, end=None, user=None):
    """
    Fill every empty official seat for matches kicking off between `start` and
    `end` (default: now to 7 days ahead), sharing the work evenly and never
    putting one person at two nearby kick-offs. Existing assignments are kept.
    """
    now = timezone.now()
    start = start or now
    end = end or now + timedelta(days=7)
    fixtures = Fixture.objects.filter(kickoff__gte=start, kickoff__lte=end).exclude(
        status=Fixture.Status.PLAYED
    )
    if competition is not None:
        fixtures = fixtures.filter(competition=competition)
        organisation = competition.organisation
    if organisation is not None:
        fixtures = fixtures.filter(competition__organisation=organisation)
    fixtures = fixtures.select_related(
        "home_team__club", "away_team__club", "competition__organisation"
    ).order_by("kickoff", "id")

    pools = {}
    assigned, unfilled = 0, []
    touched = 0
    for fixture in fixtures:
        org = fixture.competition.organisation
        if org.id not in pools:
            pools[org.id] = list(Official.objects.filter(organisation=org, is_active=True).order_by("id"))
        pool = pools[org.id]
        taken = {a.role: a.official_id for a in fixture.officials.all()}
        used = set(taken.values())
        changed = False
        for role in ROLE_ORDER:
            if role in taken:
                continue
            candidates = [
                o for o in pool
                if o.kind in ELIGIBLE[role] and o.id not in used and not conflicts(o, fixture)
            ]
            if not candidates:
                unfilled.append({"fixture": fixture.id, "role": role, "role_label": Role(role).label})
                continue
            pick = min(candidates, key=lambda o: (o.assignments.count(), o.id))
            FixtureOfficial.objects.create(
                fixture=fixture, official=pick, role=role, assigned_by=user, auto=True
            )
            used.add(pick.id)
            assigned += 1
            changed = True
        touched += changed
    return {"assigned": assigned, "matches_updated": touched, "matches_checked": len(fixtures), "unfilled": unfilled}


# ---- abandonment ----------------------------------------------------------
def abandon(fixture, minute, reason, user):
    """Record that the match stopped early. Returns (abandonment, error)."""
    if fixture.status == Fixture.Status.PLAYED:
        return None, "This match is already at full time."
    if open_abandonment(fixture):
        return None, "This match has already been reported as abandoned."
    if not isinstance(minute, int) or not 1 <= minute <= 130:
        return None, "Enter the minute the match was stopped (1 to 130)."
    reason = (reason or "").strip()
    if len(reason) < 5:
        return None, "Give a short reason for the abandonment."
    home, away = score_from_events(fixture)
    return (
        Abandonment.objects.create(
            fixture=fixture, minute=minute, reason=reason, home_goals=home, away_goals=away,
            reported_by=user,
        ),
        None,
    )


def resolve_abandonment(abandonment, decision, note, user):
    """
    The committee's decision. Returns (response_or_None, error).
    stand/award: the match becomes played (points apply); replay: the match is
    reset to be played again; dismissed: the report was a mistake.
    """
    from federation.organiser_views import record_result

    Decision = Abandonment.Decision
    if decision not in Decision.values:
        return None, "Choose a decision."
    if not abandonment.is_open:
        return None, "This abandonment has already been decided."
    fixture = abandonment.fixture
    if decision != Decision.DISMISSED and not (note or "").strip():
        return None, "Add a note explaining the committee's decision."

    with transaction.atomic():
        response = None
        if decision == Decision.STAND:
            response = record_result(fixture, abandonment.home_goals, abandonment.away_goals, None, None)
        elif decision in (Decision.AWARD_HOME, Decision.AWARD_AWAY):
            home, away = (3, 0) if decision == Decision.AWARD_HOME else (0, 3)
            response = record_result(fixture, home, away, None, None)
        elif decision == Decision.REPLAY:
            fixture.events.all().delete()
            fixture.kickoff = None
            fixture.save()
        if response is not None and response.status_code >= 400:
            transaction.set_rollback(True)
            return response, None
        abandonment.decision = decision
        abandonment.note = (note or "").strip()
        abandonment.resolved_by = user
        abandonment.resolved_at = timezone.now()
        abandonment.save()
    return response, None
