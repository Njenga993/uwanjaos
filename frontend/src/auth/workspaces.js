// A "workspace" is one place a user can work: an organiser (FKF, a company)
// or a team (a club). Several memberships in the same place are merged.
export function workspacesFor(user) {
  if (!user) return [];
  const byPath = new Map();

  for (const m of user.memberships) {
    const isClub = Boolean(m.club);
    const to = isClub
      ? `/portal/team/${m.club.id}`
      : `/portal/org/${m.organisation.slug}`;

    if (!byPath.has(to)) {
      byPath.set(to, {
        to,
        kind: isClub ? "team" : "organiser",
        name: isClub ? m.club.name : m.organisation.name,
        roles: [],
      });
    }
    const label = m.admin_unit
      ? `${m.role_label} (${m.admin_unit.name})`
      : m.role_label;
    byPath.get(to).roles.push(label);
  }
  return [...byPath.values()];
}