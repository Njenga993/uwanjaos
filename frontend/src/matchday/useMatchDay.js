import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { getMatchEvents } from "../api/organiser";
import { errorMessages, NETWORK_MESSAGE } from "../utils/errors";
import { loadQueue, newId, processQueue, saveQueue, sendItem } from "./queue";

const CACHE = (id) => `uwanjaos-md-cache-${id}`;
const RETRY_MS = 6000;
const REFRESH_MS = 20000;

function readCache(id) {
  try {
    return JSON.parse(localStorage.getItem(CACHE(id)));
  } catch {
    return null;
  }
}
function writeCache(id, data) {
  try {
    localStorage.setItem(CACHE(id), JSON.stringify(data));
  } catch {
    // ignore: only means a reload with no signal cannot start from the cache
  }
}

export function scoreOf(events) {
  let home = 0;
  let away = 0;
  for (const e of events) {
    if (e.kind !== "goal" && e.kind !== "own_goal") continue;
    const scoringHome = e.kind === "goal" ? e.side === "home" : e.side !== "home";
    if (scoringHome) home += 1;
    else away += 1;
  }
  return { home, away };
}

export function useMatchDay(fixtureId) {
  const id = Number(fixtureId);
  const [data, setData] = useState(() => readCache(id));
  const [loading, setLoading] = useState(() => !readCache(id));
  const [loadError, setLoadError] = useState(null);
  const [queue, setQueueState] = useState(loadQueue);
  const [syncing, setSyncing] = useState(false);
  const [reachable, setReachable] = useState(true);
  const [browserOnline, setBrowserOnline] = useState(() => navigator.onLine !== false);
  const [problems, setProblems] = useState([]);

  const queueRef = useRef(queue);
  const dataRef = useRef(data);
  const running = useRef(false);
  const inFlight = useRef(null);

  const setQueue = useCallback((updater) => {
    const next = typeof updater === "function" ? updater(queueRef.current) : updater;
    queueRef.current = next;
    saveQueue(next);
    setQueueState(next);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const res = await getMatchEvents(id);
      if (res.status === 200) {
        dataRef.current = res.data;
        setData(res.data);
        writeCache(id, res.data);
        setLoadError(null);
        setReachable(true);
        return true;
      }
      if (!dataRef.current) setLoadError(errorMessages(res).join(" "));
      return false;
    } catch {
      setReachable(false);
      if (!dataRef.current) setLoadError(NETWORK_MESSAGE);
      return false;
    } finally {
      setLoading(false);
    }
  }, [id]);

  const flush = useCallback(async () => {
    if (running.current || queueRef.current.length === 0) return;
    running.current = true;
    setSyncing(true);
    try {
      const result = await processQueue(queueRef.current.slice(), sendItem, {
        stillQueued: (item) => queueRef.current.some((i) => i.id === item.id),
        onSending: (item) => {
          inFlight.current = item ? item.id : null;
        },
      });
      if (result.handled.size) setQueue((q) => q.filter((i) => !result.handled.has(i.id)));
      if (result.problems.length) {
        setProblems((p) => [
          ...p,
          ...result.problems.map(({ item, message }) => ({ key: item.id, what: item.label || item.type, message })),
        ]);
      }
      setReachable(result.reachable);
      if (result.handled.size) await refresh();
    } finally {
      inFlight.current = null;
      running.current = false;
      setSyncing(false);
    }
  }, [refresh, setQueue]);

  // First load, then keep trying.
  useEffect(() => {
    (async () => {
      await refresh();
      flush();
    })();
  }, [refresh, flush]);

  useEffect(() => {
    const on = () => {
      setBrowserOnline(true);
      refresh().then(flush);
    };
    const off = () => setBrowserOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, [refresh, flush]);

  useEffect(() => {
    if (queue.length === 0) return undefined;
    const t = setInterval(flush, RETRY_MS);
    return () => clearInterval(t);
  }, [queue.length, flush]);

  useEffect(() => {
    // Pick up what another recorder or the organiser did.
    const t = setInterval(() => {
      if (document.visibilityState === "visible" && queueRef.current.length === 0) refresh();
    }, REFRESH_MS);
    return () => clearInterval(t);
  }, [refresh]);

  // ---------------------------------------------------------------- actions
  const members = useMemo(() => {
    const map = new Map();
    for (const side of ["home", "away"]) {
      for (const m of data?.squads?.[side] || []) map.set(m.id, { ...m, side });
    }
    return map;
  }, [data]);

  const addEvent = useCallback(
    ({ kind, member, related, minute, label }) => {
      const body = { kind, member, minute, client_id: newId() };
      if (related) body.related = related;
      setQueue((q) => [...q, { id: newId(), type: "event", fixtureId: id, body, label, at: Date.now() }]);
      flush();
      return body.client_id;
    },
    [id, flush, setQueue]
  );

  const removeEvent = useCallback(
    (row) => {
      if (row.pending) {
        const item = queueRef.current.find((i) => i.type === "event" && i.body.client_id === row.client_id);
        if (item && inFlight.current !== item.id) {
          setQueue((q) => q.filter((i) => i.id !== item.id)); // never left the phone
          return;
        }
      }
      const del = row.client_id ? { clientId: row.client_id } : { eventId: row.id };
      setQueue((q) => [...q, { id: newId(), type: "delete", fixtureId: id, ...del, label: row.label }]);
      flush();
    },
    [id, flush, setQueue]
  );

  const finish = useCallback(
    (pens) => {
      if (queueRef.current.some((i) => i.type === "fulltime" && i.fixtureId === id)) return;
      setQueue((q) => [...q, { id: newId(), type: "fulltime", fixtureId: id, pens: pens || null, label: "Full time" }]);
      flush();
    },
    [id, flush, setQueue]
  );

  const cancelFinish = useCallback(() => {
    const item = queueRef.current.find((i) => i.type === "fulltime" && i.fixtureId === id);
    if (item && inFlight.current !== item.id) setQueue((q) => q.filter((i) => i.id !== item.id));
  }, [id, setQueue]);

  const dismissProblem = useCallback((key) => setProblems((p) => p.filter((x) => x.key !== key)), []);

  // ------------------------------------------------------------------- view
  const mine = useMemo(() => queue.filter((i) => i.fixtureId === id), [queue, id]);
  const view = useMemo(() => {
    const server = (data?.events || []).map((e) => ({ ...e, pending: false }));
    const rows = [...server];
    for (const item of mine) {
      if (item.type !== "event") continue;
      if (rows.some((r) => r.client_id && r.client_id === item.body.client_id)) continue;
      const member = members.get(item.body.member);
      if (!member) continue;
      rows.push({
        id: `p-${item.body.client_id}`,
        client_id: item.body.client_id,
        kind: item.body.kind,
        minute: item.body.minute,
        side: member.side,
        member,
        related: item.body.related ? members.get(item.body.related) || null : null,
        pending: true,
      });
    }
    const deletes = mine.filter((i) => i.type === "delete");
    const shown = rows
      .filter((r) => !deletes.some((d) => (d.clientId && d.clientId === r.client_id) || (d.eventId && d.eventId === r.id)))
      .sort((a, b) => a.minute - b.minute || Number(a.pending) - Number(b.pending));
    const pendingFullTime = mine.some((i) => i.type === "fulltime");
    const serverPlayed = data?.fixture?.status === "played";
    return {
      events: shown,
      score: scoreOf(shown),
      pendingFullTime,
      played: serverPlayed || pendingFullTime,
      serverPlayed,
    };
  }, [data, mine, members]);

  return {
    data,
    loading,
    loadError,
    view,
    waiting: mine.length,
    syncing,
    online: browserOnline && reachable,
    problems,
    dismissProblem,
    addEvent,
    removeEvent,
    finish,
    cancelFinish,
    syncNow: () => refresh().then(flush),
  };
}
