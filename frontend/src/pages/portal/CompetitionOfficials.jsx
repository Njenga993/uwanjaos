import { useCallback, useEffect, useMemo, useState } from "react";

import {
  autoAssignOfficials,
  getFixtureOfficials,
  listOfficials,
  setFixtureOfficials,
} from "../../api/officials";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { formatKickoff } from "../../utils/format";

const SEATS = [
  ["cr", "Centre referee", ["referee"]],
  ["ar1", "Assistant 1", ["referee", "assistant"]],
  ["ar2", "Assistant 2", ["referee", "assistant"]],
  ["mc", "Commissioner", ["commissioner", "referee"]],
];

function SeatRow({ fixture, pool, seats, onChange, canEdit }) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);

  async function pick(seat, value) {
    setBusy(true);
    setProblem(null);
    try {
      const res = await setFixtureOfficials(fixture.id, { [seat]: value ? Number(value) : null });
      if (res.status === 200) onChange();
      else setProblem(errorMessages(res).join(" "));
    } catch {
      setProblem(NETWORK_MESSAGE);
    }
    setBusy(false);
  }

  return (
    <li className="fixture-row">
      <div className="fixture-teams">
        <span className="fixture-home">{fixture.home_team}</span>
        <span className="score-static">v</span>
        <span className="fixture-away">{fixture.away_team}</span>
      </div>
      <div className="fixture-meta">
        <span className="muted">
          {formatKickoff(fixture.kickoff)}
          {fixture.venue ? ` | ${fixture.venue}` : ""}
        </span>
      </div>
      <div className="event-grid" style={{ marginTop: 12 }}>
        {SEATS.map(([seat, label, kinds]) => (
          <label key={seat}>
            {label}
            <select
              value={seats[seat]?.official ?? ""}
              disabled={busy || !canEdit}
              onChange={(e) => pick(seat, e.target.value)}
            >
              <option value="">Not appointed</option>
              {pool
                .filter((o) => o.is_active && (kinds.includes(o.kind) || seats[seat]?.official === o.id))
                .map((o) => (
                  <option key={o.id} value={o.id}>{o.name}</option>
                ))}
            </select>
          </label>
        ))}
      </div>
      {problem && <p className="field-error" role="alert">{problem}</p>}
    </li>
  );
}

// Appoint centre referee, two assistants and a commissioner to each match.
export default function CompetitionOfficials({ orgSlug, competition, fixtures, onChanged }) {
  const [pool, setPool] = useState([]);
  const [seatsByFixture, setSeatsByFixture] = useState({});
  const [result, setResult] = useState(null);
  const [problem, setProblem] = useState(null);
  const [busy, setBusy] = useState(false);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");

  const open = useMemo(
    () =>
      fixtures
        .filter((f) => f.status !== "played" && !f.abandonment?.open)
        .sort((a, b) => (a.kickoff ?? "9").localeCompare(b.kickoff ?? "9") || a.id - b.id),
    [fixtures]
  );

  const load = useCallback(async () => {
    try {
      const reg = await listOfficials(orgSlug);
      if (reg.status === 200) setPool(reg.data.officials);
      const entries = await Promise.all(
        open.map(async (f) => {
          const res = await getFixtureOfficials(f.id);
          return [f.id, res.status === 200 ? res.data.seats : {}];
        })
      );
      setSeatsByFixture(Object.fromEntries(entries));
    } catch {
      setProblem(NETWORK_MESSAGE);
    }
  }, [orgSlug, open]);

  useEffect(() => {
    load();
  }, [load]);

  async function auto() {
    setBusy(true);
    setProblem(null);
    setResult(null);
    try {
      const range = {};
      if (from) range.from = from;
      if (to) range.to = to;
      const res = await autoAssignOfficials(competition.id, range);
      if (res.status === 200) {
        setResult(res.data);
        await load();
        onChanged?.();
      } else setProblem(errorMessages(res).join(" "));
    } catch {
      setProblem(NETWORK_MESSAGE);
    }
    setBusy(false);
  }

  const missing = pool.length === 0;

  return (
    <>
      <div className="panel">
        <div className="section-head">
          <h2>Appoint match officials</h2>
        </div>
        <p className="muted">
          Each match gets a centre referee, two assistants and a match commissioner. The centre
          referee and commissioner can record the match. Run auto-assign on Wednesday to cover the
          weekend.
        </p>
        {missing && (
          <p className="notice info" style={{ marginTop: 14 }}>
            The register is empty. Add officials under Match officials first.
          </p>
        )}
        <div className="pay-form" style={{ marginTop: 16 }}>
          <label>
            From (optional)
            <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
          </label>
          <label>
            To (optional)
            <input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
          </label>
          <button className="btn" disabled={busy || missing} onClick={auto}>
            {from || to ? "Auto-assign this period" : "Auto-assign the next 7 days"}
          </button>
        </div>
        <p className="hint">
          Existing appointments are kept. Nobody is booked at two matches within 3 hours, and the
          work is shared evenly.
        </p>
        {result && (
          <p className={`notice ${result.unfilled.length ? "info" : "success"}`} style={{ marginTop: 14 }}>
            {result.assigned} seats filled across {result.matches_updated} of {result.matches_checked}{" "}
            matches.
            {result.unfilled.length > 0 &&
              ` ${result.unfilled.length} seats could not be filled. Add more officials or appoint them by hand below.`}
          </p>
        )}
        {problem && <p className="field-error" role="alert">{problem}</p>}
      </div>

      {open.length === 0 ? (
        <div className="empty-inline">There are no upcoming matches to appoint officials to.</div>
      ) : (
        <ul className="fixture-list">
          {open.map((f) => (
            <SeatRow
              key={f.id}
              fixture={f}
              pool={pool}
              seats={seatsByFixture[f.id] ?? {}}
              canEdit
              onChange={() => {
                load();
                onChanged?.();
              }}
            />
          ))}
        </ul>
      )}
    </>
  );
}
