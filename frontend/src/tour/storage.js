// Has this person already finished or skipped this tour?
// The account is the source of truth (user.tours_seen, saved by the server, so it
// follows them to any device). This browser also keeps a note, so the tour stays
// away even when the server could not be reached. If storage is blocked we treat
// the tour as seen, so it never nags on every visit.
const PREFIX = "uwanjaos-tour-v1";

const keyFor = (email, id) => `${PREFIX}:${email ?? "anonymous"}:${id}`;

export function wasSeen(user, id) {
  if (user?.tours_seen?.[id]) return true;
  try {
    return Boolean(localStorage.getItem(keyFor(user?.email, id)));
  } catch {
    return true;
  }
}

export function markTour(email, id, outcome) {
  try {
    localStorage.setItem(keyFor(email, id), outcome);
  } catch {
    // ignore
  }
}
