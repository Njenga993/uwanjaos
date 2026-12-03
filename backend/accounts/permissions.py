"""
Who may do what, and where.

A Membership says: this user holds this ROLE in this PLACE.
  - place = an organisation (optionally narrowed to one admin unit), or a club.
  - authority CASCADES DOWN the hierarchy: a regional admin for Rift Valley
    also covers Nakuru County and Gilgil Sub-County beneath it, but nothing
    above it or beside it.

Everything that protects data on the server goes through this file, so the
rules live in one place and are covered by tests.
"""

from .models import Membership

Role = Membership.Role

# ---- Actions -----------------------------------------------------------
COMPETITION_MANAGE = "competition.manage"  # create/edit, set fees, generate fixtures
ENTRY_REVIEW = "entry.review"              # approve / reject team entries
RESULT_ENTER = "result.enter"              # record match results
MEMBER_MANAGE = "member.manage"            # give people roles (see can_assign_role)
SQUAD_MANAGE = "squad.manage"              # club: players and squads
CLUB_MANAGE = "club.manage"                # club: details and entries
ENTRY_APPLY = "entry.apply"                # club: enter and withdraw from competitions

_FULL = frozenset({COMPETITION_MANAGE, ENTRY_REVIEW, RESULT_ENTER, MEMBER_MANAGE})
_RUNNER = frozenset({COMPETITION_MANAGE, ENTRY_REVIEW, RESULT_ENTER})

ROLE_ACTIONS = {
    Role.ORG_OWNER: _FULL,
    Role.ORG_ADMIN: _FULL,
    Role.REGIONAL_ADMIN: _FULL,
    Role.COUNTY_ADMIN: _FULL,
    Role.SUB_COUNTY_ADMIN: _FULL,
    Role.LEAGUE_ADMIN: _RUNNER,
    Role.TOURNAMENT_MANAGER: _RUNNER,
    Role.REFEREE: frozenset({RESULT_ENTER}),
        Role.CLUB_ADMIN: frozenset({CLUB_MANAGE, SQUAD_MANAGE, MEMBER_MANAGE, ENTRY_APPLY}),
    Role.COACH: frozenset({SQUAD_MANAGE}),
}

# Higher rank = more senior. You may only hand out roles BELOW your own
# (an organisation owner may also appoint other owners).
ROLE_RANK = {
    Role.ORG_OWNER: 100,
    Role.ORG_ADMIN: 90,
    Role.REGIONAL_ADMIN: 70,
    Role.COUNTY_ADMIN: 60,
    Role.SUB_COUNTY_ADMIN: 50,
    Role.LEAGUE_ADMIN: 40,
    Role.TOURNAMENT_MANAGER: 30,
    Role.REFEREE: 10,
    Role.CLUB_ADMIN: 20,
    Role.COACH: 5,
}

# These roles always cover the whole organisation.
ORG_WIDE_ROLES = frozenset({Role.ORG_OWNER, Role.ORG_ADMIN})
# These roles are meaningless without an admin unit, so without one they get nothing.
UNIT_ROLES = frozenset(
    {Role.REGIONAL_ADMIN, Role.COUNTY_ADMIN, Role.SUB_COUNTY_ADMIN, Role.LEAGUE_ADMIN}
)
# Tournament managers and referees cover the whole organisation unless narrowed.


def _is_within(unit, root_id):
    """True if `unit` is the unit with id `root_id`, or sits somewhere below it."""
    seen = set()
    node = unit
    while node is not None and node.id not in seen:
        if node.id == root_id:
            return True
        seen.add(node.id)
        node = node.parent
    return False


def competition_unit(competition):
    """The admin unit a competition belongs to (via its league), or None."""
    season = competition.season
    return season.league.admin_unit if season is not None else None


def scope_of(target):
    """Turn a model instance into (organisation, admin_unit)."""
    label = target._meta.label_lower
    if label == "organisations.organisation":
        return target, None
    if label == "federation.adminunit":
        return target.organisation, target
    if label == "federation.league":
        return target.organisation, target.admin_unit
    if label == "federation.season":
        return target.league.organisation, target.league.admin_unit
    if label == "federation.competition":
        return target.organisation, competition_unit(target)
    if label in ("clubs.team", "matches.fixture"):
        return scope_of(target.competition)
    raise TypeError(f"No permission scope defined for {label}")


class Authority:
    """
    Everything one user is allowed to do. Loads their memberships once, so
    use one Authority per request when checking many things.
    """

    def __init__(self, user):
        usable = (
            user is not None
            and getattr(user, "is_authenticated", False)
            and getattr(user, "is_active", False)
        )
        self._memberships = (
            list(
                Membership.objects.filter(user=user).select_related(
                    "organisation", "club", "admin_unit"
                )
            )
            if usable
            else []
        )

    # -- organisation-level checks ---------------------------------------
    def _live_org_memberships(self, organisation):
        for m in self._memberships:
            if (
                m.organisation_id == organisation.id
                and m.organisation.is_active
                and m.role in ROLE_ACTIONS
            ):
                yield m

    @staticmethod
    def _covers(m, organisation, admin_unit):
        """Does membership `m` reach the given place inside the organisation?"""
        if admin_unit is not None and admin_unit.organisation_id != organisation.id:
            return False  # a unit from another organisation is never covered
        if m.role in ORG_WIDE_ROLES:
            return True
        if m.admin_unit_id is None:
            return m.role not in UNIT_ROLES  # unit roles without a unit: nothing
        if admin_unit is None:
            return False  # org-level things are out of reach of narrowed roles
        return _is_within(admin_unit, m.admin_unit_id)

    def _org_grants(self, action, organisation, admin_unit):
        for m in self._live_org_memberships(organisation):
            if action in ROLE_ACTIONS[m.role] and self._covers(m, organisation, admin_unit):
                yield m

    def can(self, action, organisation, admin_unit=None):
        return any(True for _ in self._org_grants(action, organisation, admin_unit))

    def is_member_of(self, organisation):
        return any(True for _ in self._live_org_memberships(organisation))

    def actions_in(self, organisation):
        """Every action this user holds somewhere in the organisation (for the UI)."""
        actions = set()
        for m in self._live_org_memberships(organisation):
            actions |= ROLE_ACTIONS[m.role]
        return actions

    def memberships_in(self, organisation):
        return list(self._live_org_memberships(organisation))

    # -- club-level checks -----------------------------------------------
    def can_for_club(self, action, club):
        return any(
            m.club_id == club.id and action in ROLE_ACTIONS.get(m.role, ())
            for m in self._memberships
        )

    # -- anything with a scope -------------------------------------------
    def can_over(self, action, target):
        if target._meta.label_lower == "clubs.club":
            return self.can_for_club(action, target)
        organisation, admin_unit = scope_of(target)
        return self.can(action, organisation, admin_unit)

    
    def actions_over(self, target):
        """Every action this user may take on `target` (empty set = no access at all)."""
        if target._meta.label_lower == "clubs.club":
            actions = set()
            for m in self._memberships:
                if m.club_id == target.id:
                    actions |= ROLE_ACTIONS.get(m.role, frozenset())
            return actions
        organisation, admin_unit = scope_of(target)
        actions = set()
        for m in self._live_org_memberships(organisation):
            if self._covers(m, organisation, admin_unit):
                actions |= ROLE_ACTIONS[m.role]
        return actions

    
    # -- handing out roles -------------------------------------------------
    @staticmethod
    def _outranks(holder_role, target_role):
        if holder_role == Role.ORG_OWNER:
            return True
        return ROLE_RANK[holder_role] > ROLE_RANK[target_role]

    def can_assign_role(self, role, *, organisation=None, admin_unit=None, club=None):
        """May this user give someone `role` in that place?"""
        if (organisation is None) == (club is None):
            return False  # exactly one place
        if organisation is not None:
            if role not in Membership.ORGANISATION_ROLES:
                return False
            if role in UNIT_ROLES and admin_unit is None:
                return False
            grants = self._org_grants(MEMBER_MANAGE, organisation, admin_unit)
        else:
            if role not in Membership.CLUB_ROLES:
                return False
            grants = (
                m
                for m in self._memberships
                if m.club_id == club.id and MEMBER_MANAGE in ROLE_ACTIONS.get(m.role, ())
            )
        return any(self._outranks(m.role, role) for m in grants)


def has_authority_over(user, action, target):
    """One-off check: may `user` perform `action` on `target`?"""
    return Authority(user).can_over(action, target)