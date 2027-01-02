import { useCallback, useEffect, useMemo, useState } from "react";

import { deleteTeamLineup, getTeamLineup, listTeamLineups, saveTeamLineup } from "../../api/lineups";
import { ErrorList } from "../../components/Alerts";
import Pitch from "../../components/Pitch";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { formatDate, formatKickoff } from "../../utils/format";

const GROUPS = [
  ["GK", "Goalkeepers"],
  ["DF", "Defenders"],
  ["MF", "Midfielders"],
  ["FW", "Forwards"],
  ["", "Position not set"],
];

// ---- pure helpers (the pitch logic) ----

// The role of each of the eleven spots: spot 0 is the goalkeeper.
export function spotRoles(rows) {
  const roles = ["GK"];
  rows.forEach((row) => {
    for (let i = 0; i < row.count; i++) roles.push(row.role);
  });
  return roles;
}

// Outfield spots first, the goalkeeper spot last: a stray player should not end up in goal.
const FILL_ORDER = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 0];

function emptySpotFor(slots, roles, position) {
  if (position) {
    const match = roles.findIndex((role, i) => slots[i] === null && role === position);
    if (match >= 0) return match;
  }
  const order = position === "GK" ? [0, ...FILL_ORDER] : FILL_ORDER;
  return order.find((i) => slots[i] === null) ?? -1;
}

// Put players on a formation, each into a spot that suits their position first.
export function placeByRole(ids, roles, byId) {
  const slots = Array(11).fill(null);
  const rest = [];
  ids.forEach((id) => {
    const position = byId[id]?.position;
    const index = position ? roles.findIndex((role, i) => slots[i] === null && role === position) : -1;
    if (index >= 0) slots[index] = id;
    else rest.push(id);
  });
  rest.forEach((id) => {
    const index = FILL_ORDER.find((i) => slots[i] === null);
    if (index !== undefined) slots[index] = id;
  });
  return slots;
}

function byShirt(a, b) {
  return (a.shirt_number ?? 999) - (b.shirt_number ?? 999) || a.name.localeCompare(b.name);
}

// ---- the editor for one match ----

function LineupEditor({ club, entry, fixtureId, canEdit, onBack }) {
  const [data, setData] = useState(null);
  const [formation, setFormation] = useState("4-4-2");
  const [slots, setSlots] = useState(Array(11).fill(null));
  const [bench, setBench] = useState([]);
  const [published, setPublished] = useState(false);
  const [selected, setSelected] = useState(null);
  const [errors, setErrors] = useState([]);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const apply = useCallback((body) => {
    setData(body);
    const lineup = body.lineup;
    const known = new Set(body.squad.map((p) => p.id));
    setFormation(lineup?.formation ?? "4-4-2");
    const next = Array(11).fill(null);
    (lineup?.starters ?? []).forEach((s) => {
      if (known.has(s.member)) next[s.slot] = s.member;
    });
    setSlots(next);
    setBench((lineup?.bench ?? []).filter((id) => known.has(id)));
    setPublished(Boolean(lineup?.published));
    setSelected(null);
  }, []);

  useEffect(() => {
    getTeamLineup(club.id, entry.id, fixtureId)
      .then((res) => (res.status === 200 ? apply(res.data) : setErrors(errorMessages(res))))
      .catch(() => setErrors([NETWORK_MESSAGE]));
  }, [club.id, entry.id, fixtureId, apply]);

  const byId = useMemo(() => Object.fromEntries((data?.squad ?? []).map((p) => [p.id, p])), [data]);
  const rows = useMemo(
    () => data?.formations.find((f) => f.name === formation)?.rows ?? [],
    [data, formation]
  );
  const roles = useMemo(() => spotRoles(rows), [rows]);

  if (!data) return <ErrorList messages={errors} />;

  const locked = data.locked;
  const editable = canEdit && !locked;
  const picked = new Set([...slots.filter(Boolean), ...bench]);
  const starters = slots.filter(Boolean).length;
  const fixture = data.fixture;

  function touch() {
    setNote("");
    setErrors([]);
  }

  function changeFormation(name) {
    touch();
    const next = data.formations.find((f) => f.name === name);
    setFormation(name);
    setSlots(placeByRole(slots.filter(Boolean), spotRoles(next.rows), byId));
    setSelected(null);
  }

  function addStarter(id) {
    touch();
    const player = byId[id];
    const next = [...slots];
    let target = selected;
    if (target === null) target = emptySpotFor(next, roles, player.position);
    if (target < 0) return setErrors(["Your starting eleven is full. Remove a player, or select a spot to replace."]);
    const old = next.indexOf(id);
    if (old >= 0) next[old] = null;
    next[target] = id;
    setSlots(next);
    setBench(bench.filter((b) => b !== id));
    setSelected(null);
  }

  function removeStarter(id) {
    touch();
    setSlots(slots.map((s) => (s === id ? null : s)));
    setSelected(null);
  }

  function toggleBench(id) {
    touch();
    if (bench.includes(id)) return setBench(bench.filter((b) => b !== id));
    if (bench.length >= data.max_bench) return setErrors([`The bench can hold at most ${data.max_bench} players.`]);
    setSlots(slots.map((s) => (s === id ? null : s)));
    setBench([...bench, id]);
    setSelected(null);
  }

  function onSpot(index) {
    touch();
    if (selected === null || selected === index) return setSelected(selected === index ? null : index);
    if (slots[selected]) {
      const next = [...slots];
      [next[selected], next[index]] = [next[index], next[selected]];
      setSlots(next);
      return setSelected(null);
    }
    setSelected(index);
  }

  function autoFill() {
    touch();
    const next = [...slots];
    const free = data.squad.filter((p) => !picked.has(p.id)).sort(byShirt);
    const used = new Set();
    roles.forEach((role, i) => {
      if (next[i] !== null) return;
      const found = free.find((p) => !used.has(p.id) && p.position === role);
      if (found) {
        next[i] = found.id;
        used.add(found.id);
      }
    });
    next.forEach((value, i) => {
      if (value !== null) return;
      const found = free.find((p) => !used.has(p.id));
      if (found) {
        next[i] = found.id;
        used.add(found.id);
      }
    });
    setSlots(next);
  }

  function clearAll() {
    touch();
    setSlots(Array(11).fill(null));
    setBench([]);
    setSelected(null);
  }

  async function save(publish) {
    touch();
    setBusy(true);
    const body = {
      formation,
      published: publish,
      starters: slots.map((member, slot) => (member ? { slot, member } : null)).filter(Boolean),
      bench,
    };
    try {
      const res = await saveTeamLineup(club.id, entry.id, fixtureId, body);
      if (res.status === 200) {
        apply(res.data);
        setNote(publish ? "Published. The lineup is now on the public match page." : "Saved as a draft. Only your club can see it.");
      } else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusy(false);
  }

  async function remove() {
    if (!window.confirm("Delete this lineup?")) return;
    touch();
    setBusy(true);
    try {
      const res = await deleteTeamLineup(club.id, entry.id, fixtureId);
      if (res.status === 204) onBack();
      else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusy(false);
  }

  const slotPlayers = slots.map((id) => (id ? byId[id] : null));
  const selectedPlayer = selected !== null && slots[selected] ? byId[slots[selected]] : null;

  return (
    <div className="lineup-editor">
      <button type="button" className="btn secondary small" onClick={onBack}>
        &larr; All matches
      </button>
      <h3>
        {fixture.home ? "vs" : "at"} {fixture.opponent}
      </h3>
      <p className="muted">
        {fixture.group || fixture.stage || `Round ${fixture.round_number}`} | {formatKickoff(fixture.kickoff)}
        {fixture.venue ? ` | ${fixture.venue}` : ""}
      </p>
      <ErrorList messages={errors} />
      {locked && <p className="notice info">This match has been played, so its lineup is closed.</p>}
      {note && <p className="notice good">{note}</p>}

      <div className="lineup-toolbar">
        <label className="lineup-formation">
          Formation
          <select value={formation} disabled={!editable} onChange={(e) => changeFormation(e.target.value)}>
            {data.formations.map((f) => (
              <option key={f.name} value={f.name}>
                {f.name}
              </option>
            ))}
          </select>
        </label>
        <span className="lineup-count">
          Starting {starters}/11 | Bench {bench.length}/{data.max_bench}
        </span>
        {editable && (
          <span className="lineup-tools">
            <button type="button" className="btn secondary small" onClick={autoFill}>
              Auto-fill by position
            </button>
            <button type="button" className="btn secondary small" onClick={clearAll}>
              Clear
            </button>
          </span>
        )}
      </div>

      <div className="lineup-grid">
        <div>
          <Pitch
            rows={rows}
            slots={slotPlayers}
            selected={selected}
            onSpot={editable ? onSpot : null}
            tone="home"
          />
          {editable && (
            <p className="pitch-hint muted">
              {selected === null
                ? "Tap a spot, then a player. Tap two filled spots to swap them."
                : selectedPlayer
                ? `${selectedPlayer.name}: tap another spot to swap, or use the buttons.`
                : "Now tap a player in the list to place them here."}
            </p>
          )}
          {editable && selectedPlayer && (
            <p className="pitch-actions">
              <button type="button" className="btn small secondary" onClick={() => removeStarter(selectedPlayer.id)}>
                Remove from XI
              </button>
              <button type="button" className="btn small secondary" onClick={() => toggleBench(selectedPlayer.id)}>
                Move to bench
              </button>
            </p>
          )}
        </div>

        <div className="lineup-squad">
          {data.squad.length === 0 && (
            <p className="notice info">
              This team has no players yet. Add and register players (or submit the squad list) first.
            </p>
          )}
          {GROUPS.map(([key, title]) => {
            const people = data.squad.filter((p) => (p.position || "") === key).sort(byShirt);
            if (people.length === 0) return null;
            return (
              <div key={key || "none"} className="lineup-group">
                <h4>
                  {title} <span className="muted">({people.length})</span>
                </h4>
                <ul>
                  {people.map((p) => {
                    const starting = slots.includes(p.id);
                    const onBench = bench.includes(p.id);
                    return (
                      <li key={p.id} className={`lineup-player ${starting ? "starting" : onBench ? "benched" : ""}`}>
                        <span className="bench-no">{p.shirt_number ?? "-"}</span>
                        <span className="lineup-name">{p.name}</span>
                        {editable ? (
                          <span className="lineup-buttons">
                            <button
                              type="button"
                              className={`btn small ${starting ? "" : "secondary"}`}
                              aria-pressed={starting}
                              onClick={() => (starting ? removeStarter(p.id) : addStarter(p.id))}
                            >
                              {starting ? "In XI" : "XI"}
                            </button>
                            <button
                              type="button"
                              className={`btn small ${onBench ? "" : "secondary"}`}
                              aria-pressed={onBench}
                              onClick={() => toggleBench(p.id)}
                            >
                              {onBench ? "On bench" : "Bench"}
                            </button>
                          </span>
                        ) : (
                          <span className="chip">{starting ? "XI" : onBench ? "Bench" : ""}</span>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>
            );
          })}
        </div>
      </div>

      {editable && (
        <div className="lineup-save">
          {published ? (
            <>
              <button className="btn" disabled={busy || starters !== 11} onClick={() => save(true)}>
                Save changes
              </button>
              <button className="btn secondary" disabled={busy} onClick={() => save(false)}>
                Unpublish (keep as draft)
              </button>
            </>
          ) : (
            <>
              <button className="btn secondary" disabled={busy} onClick={() => save(false)}>
                Save draft
              </button>
              <button className="btn" disabled={busy || starters !== 11} onClick={() => save(true)}>
                Publish lineup
              </button>
            </>
          )}
          {data.lineup && (
            <button className="btn secondary" disabled={busy} onClick={remove}>
              Delete lineup
            </button>
          )}
          <span className="muted">
            {published ? "Published: visible on the match page." : "A draft is only visible to your club."}
            {starters !== 11 && " Pick all 11 starters to publish."}
          </span>
        </div>
      )}
    </div>
  );
}

// ---- the list of a team's matches ----

function MatchList({ club, entry, onOpen, canEdit }) {
  const [data, setData] = useState(null);
  const [errors, setErrors] = useState([]);

  useEffect(() => {
    listTeamLineups(club.id, entry.id)
      .then((res) => (res.status === 200 ? setData(res.data) : setErrors(errorMessages(res))))
      .catch(() => setErrors([NETWORK_MESSAGE]));
  }, [club.id, entry.id]);

  if (!data) return <ErrorList messages={errors} />;
  const upcoming = data.fixtures.filter((f) => f.status !== "played");
  const played = data.fixtures.filter((f) => f.status === "played");

  const row = (f) => (
    <li key={f.id} className="entry-row">
      <div>
        <strong>
          {f.home ? "vs" : "at"} {f.opponent}
        </strong>
        <span className="muted block">
          {f.group || f.stage || `Round ${f.round_number}`} | {formatKickoff(f.kickoff)}
          {f.status === "played" ? ` | ${f.home_goals} - ${f.away_goals}` : ""}
        </span>
      </div>
      <div className="entry-actions">
        <span className={`chip ${f.lineup === "published" ? "good" : f.lineup === "draft" ? "warn" : ""}`}>
          {f.lineup === "published" ? "Lineup published" : f.lineup === "draft" ? "Draft" : "No lineup"}
        </span>
        <button className="btn small secondary" onClick={() => onOpen(f.id)}>
          {f.status === "played" || !canEdit ? "View" : f.lineup ? "Edit lineup" : "Pick lineup"}
        </button>
      </div>
    </li>
  );

  return (
    <>
      <h3>{data.competition.name}</h3>
      {data.lineups_locked_for_fee && (
        <p className="notice error" role="alert">
          Your entry fee balance of KES {data.fee_balance_kes} was due on {formatDate(data.fee_due_on)}, so lineups
          are locked. Pay the balance from the Entries tab to pick lineups again.
        </p>
      )}
      {data.fixtures.length === 0 && (
        <p className="muted">No matches have been scheduled for this team yet. Lineups open once fixtures exist.</p>
      )}
      {upcoming.length > 0 && <ul className="entry-list">{upcoming.map(row)}</ul>}
      {played.length > 0 && (
        <details className="lineup-played">
          <summary>Played matches ({played.length})</summary>
          <ul className="entry-list">{played.map(row)}</ul>
        </details>
      )}
    </>
  );
}

export default function ClubLineups({ club, canEdit }) {
  const entries = (club.entries ?? []).filter((e) => e.status === "approved");
  const [entryId, setEntryId] = useState(entries[0]?.id ?? null);
  const [fixtureId, setFixtureId] = useState(null);

  if (entries.length === 0) {
    return (
      <div className="empty-inline">
        Lineups open once a competition approves your entry and its fixtures are drawn.
      </div>
    );
  }
  const entry = entries.find((e) => e.id === entryId) ?? entries[0];

  return (
    <div className="panel">
      <h2>Match lineups</h2>
      <p className="muted">
        Choose a match, pick a formation, place your players and name the bench. Publish it and it appears on the
        public match page.
      </p>
      {entries.length > 1 && (
        <label className="lineup-formation">
          Competition
          <select
            value={entry.id}
            onChange={(e) => {
              setEntryId(Number(e.target.value));
              setFixtureId(null);
            }}
          >
            {entries.map((e) => (
              <option key={e.id} value={e.id}>
                {e.competition.name}
              </option>
            ))}
          </select>
        </label>
      )}
      {fixtureId ? (
        <LineupEditor
          key={`${entry.id}-${fixtureId}`}
          club={club}
          entry={entry}
          fixtureId={fixtureId}
          canEdit={canEdit}
          onBack={() => setFixtureId(null)}
        />
      ) : (
        <MatchList key={entry.id} club={club} entry={entry} canEdit={canEdit} onOpen={setFixtureId} />
      )}
    </div>
  );
}
