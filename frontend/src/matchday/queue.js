// Match-day mode keeps working with no signal. Everything the recorder does
// (goal, card, substitution, undo, full time) is first written to a queue on
// the phone, then sent to the server in order whenever a connection exists.
//
// Safe to retry: every event carries an id made on the phone, and the server
// ignores an id it has already recorded.

import { addMatchEvent, deleteMatchEvent, fullTime, getMatchEvents } from "../api/organiser";
import { errorMessages } from "../utils/errors";

const KEY = "uwanjaos-md-queue";
const TYPES = ["event", "delete", "fulltime"];

export function newId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

export function loadQueue() {
  try {
    const q = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(q) ? q.filter((i) => i && TYPES.includes(i.type) && i.id && i.fixtureId) : [];
  } catch {
    return [];
  }
}

export function saveQueue(queue) {
  try {
    localStorage.setItem(KEY, JSON.stringify(queue));
  } catch {
    // storage full or blocked: the queue still works until the page closes
  }
}

// One queued action -> one request. Returns the axios response (4xx included).
export async function sendItem(item) {
  if (item.type === "event") return addMatchEvent(item.fixtureId, item.body);
  if (item.type === "fulltime") return fullTime(item.fixtureId, item.pens);
  if (item.type === "delete") {
    let eventId = item.eventId;
    if (!eventId) {
      // The event was made on this phone: find the server's number for it.
      const res = await getMatchEvents(item.fixtureId);
      if (res.status !== 200) return res;
      const found = res.data.events.find((e) => e.client_id === item.clientId);
      if (!found) return { status: 404, data: {} }; // never arrived, so nothing to remove
      eventId = found.id;
    }
    return deleteMatchEvent(eventId);
  }
  return { status: 400, data: { detail: "Unknown action." } };
}

// The server already did this, so the answer is "fine, done".
function alreadyDone(item, res) {
  if (item.type === "delete") return res.status === 404;
  if (item.type === "fulltime") {
    return res.status === 409 && /already at full time/i.test(res.data?.detail || "");
  }
  return false;
}

export function describe(item) {
  if (item.type === "fulltime") return "Full time";
  if (item.type === "delete") return "Removing an event";
  return `${item.label || "Event"}${item.body?.minute ? ` ${item.body.minute}'` : ""}`;
}

/**
 * Send queued actions in order.
 *  - success or "already done": handled, leaves the queue
 *  - the server said no (4xx): handled too, but reported as a problem
 *  - no connection or a server error (5xx, such as a sleeping host): stop here,
 *    keep this and everything after it for the next try
 * `stillQueued(item)` lets the caller cancel an item (undo) before it is sent.
 * Returns { handled: Set of item ids, problems: [{item, message}], reachable, sent }.
 */
export async function processQueue(items, send, { stillQueued = () => true, onSending = () => {} } = {}) {
  const handled = new Set();
  const problems = [];
  let reachable = true;
  let sent = 0;
  for (const item of items) {
    if (!stillQueued(item)) continue;
    onSending(item);
    let res;
    try {
      res = await send(item);
    } catch {
      reachable = false;
      break;
    }
    onSending(null);
    handled.add(item.id);
    if (res.status >= 200 && res.status < 300) sent += 1;
    else if (!alreadyDone(item, res)) problems.push({ item, message: errorMessages(res).join(" ") });
  }
  onSending(null);
  return { handled, problems, reachable, sent };
}
