// The match clock. It lives in the browser (per match), so it keeps running
// with no signal and survives a page reload.
//
// state: { phase: "idle" | "running" | "paused", base: seconds, startedAt: ms | null, half: 1 | 2 }

const HALF = 45 * 60;
const KEY = (fixtureId) => `uwanjaos-md-clock-${fixtureId}`;

export const IDLE = { phase: "idle", base: 0, startedAt: null, half: 1 };

export function elapsed(state, now = Date.now()) {
  if (state.phase === "running") return state.base + Math.max(0, (now - state.startedAt) / 1000);
  return state.base;
}

// Football minutes count from 1: the first minute is 0:00 to 0:59.
export function minuteOf(state, now = Date.now()) {
  if (state.phase === "idle") return 1;
  return Math.min(130, Math.max(1, Math.floor(elapsed(state, now) / 60) + 1));
}

export function format(state, now = Date.now()) {
  const secs = Math.floor(elapsed(state, now));
  const m = String(Math.floor(secs / 60)).padStart(2, "0");
  const s = String(secs % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export const kickOff = (now = Date.now()) => ({ phase: "running", base: 0, startedAt: now, half: 1 });

export const halfTime = (state, now = Date.now()) => ({
  phase: "paused",
  base: Math.max(elapsed(state, now), HALF),
  startedAt: null,
  half: 1,
});

export const secondHalf = (state, now = Date.now()) => ({
  phase: "running",
  base: Math.max(state.base, HALF),
  startedAt: now,
  half: 2,
});

// Correct the clock by a number of minutes (the referee's watch is the truth).
export function nudge(state, minutes, now = Date.now()) {
  const next = Math.max(0, elapsed(state, now) + minutes * 60);
  return state.phase === "running"
    ? { ...state, base: next, startedAt: now }
    : { ...state, base: next };
}

export function loadClock(fixtureId) {
  try {
    const s = JSON.parse(localStorage.getItem(KEY(fixtureId)));
    if (s && ["idle", "running", "paused"].includes(s.phase) && Number.isFinite(s.base)) return s;
  } catch {
    // fall through
  }
  return IDLE;
}

export function saveClock(fixtureId, state) {
  try {
    localStorage.setItem(KEY(fixtureId), JSON.stringify(state));
  } catch {
    // private mode: the clock still works while the page stays open
  }
}
