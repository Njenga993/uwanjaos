import { useCallback, useEffect, useState } from "react";

import { getIssues, resolveAbandonment } from "../../api/officials";
import OfficialsLine from "../../components/OfficialsLine";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { formatKickoff } from "../../utils/format";

const DECISIONS = [
  ["stand", "Result stands (points count)"],
  ["replay", "Replay the match"],
  ["award_home", "Award 3-0 to the home team"],
  ["award_away", "Award 3-0 to the away team"],
  ["dismissed", "Reported in error (reopen match)"],
];

function Decide({ item, onDone }) {
  const [decision, setDecision] = useState("stand");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);
  const f = item.fixture;

  async function submit(e) {
    e.preventDefault();
    if (!window.confirm("Record this decision? Standings change straight away.")) return;
    setBusy(true);
    setProblem(null);
    try {
      const res = await resolveAbandonment(item.id, decision, note);
      if (res.status === 200) onDone();
      else setProblem(errorMessages(res).join(" "));
    } catch {
      setProblem(NETWORK_MESSAGE);
    }
    setBusy(false);
  }

  return (
    <form className="event-form" onSubmit={submit}>
      <div className="event-grid">
        <label>
          Decision
          <select value={decision} onChange={(e) => setDecision(e.target.value)}>
            {DECISIONS.map(([v, t]) => (
              <option key={v} value={v}>{t}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="field">
        <label htmlFor={`note-${item.id}`}>Committee note</label>
        <textarea
          id={`note-${item.id}`}
          rows="2"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder={`Why ${f.home_team} v ${f.away_team} is decided this way`}
        />
      </div>
      {problem && <p className="field-error" role="alert">{problem}</p>}
      <button className="btn small" disabled={busy}>Record decision</button>
    </form>
  );
}

// What the league committee reviews: abandoned matches and walkovers.
export default function MatchIssues({ competitionId, onChanged }) {
  const [data, setData] = useState(null);
  const [problem, setProblem] = useState(null);

  const load = useCallback(async () => {
    try {
      const res = await getIssues(competitionId);
      if (res.status === 200) setData(res.data);
      else setProblem(errorMessages(res).join(" "));
    } catch {
      setProblem(NETWORK_MESSAGE);
    }
  }, [competitionId]);

  useEffect(() => {
    load();
  }, [load]);

  if (problem) return <p className="field-error">{problem}</p>;
  if (!data) return <p className="muted">Loading...</p>;

  const open = data.abandoned.filter((a) => a.open);
  const decided = data.abandoned.filter((a) => !a.open);
  const done = () => {
    load();
    onChanged?.();
  };

  return (
    <>
      <div className="panel">
        <div className="section-head">
          <h2>Abandoned matches awaiting a decision</h2>
        </div>
        <p className="muted">
          The score at the stoppage is kept, but no points count until the committee decides.
          Review these at mid-season and at the end of the league.
        </p>
        {open.length === 0 ? (
          <div className="empty-inline" style={{ marginTop: 14 }}>No abandoned matches are waiting.</div>
        ) : (
          <ul className="entry-list" style={{ marginTop: 14 }}>
            {open.map((a) => (
              <li key={a.id} className="entry-row" style={{ display: "block" }}>
                <strong>
                  {a.fixture.home_team} {a.home_goals} - {a.away_goals} {a.fixture.away_team}
                </strong>
                <span className="chip warn spaced">Abandoned at {a.minute}'</span>
                <p className="muted" style={{ marginTop: 6 }}>
                  Round {a.fixture.round_number} | {formatKickoff(a.fixture.kickoff)}
                  {a.fixture.venue ? ` | ${a.fixture.venue}` : ""}
                </p>
                <p style={{ margin: "8px 0" }}>
                  <b>Reason:</b> {a.reason}
                </p>
                <p className="muted small-text" style={{ margin: 0 }}>
                  Reported by {a.reported_by ?? "unknown"}
                </p>
                <OfficialsLine officials={a.fixture.officials} />
                <Decide item={a} onDone={done} />
              </li>
            ))}
          </ul>
        )}
      </div>

      {decided.length > 0 && (
        <div className="panel">
          <h2>Decided</h2>
          <ul className="entry-list">
            {decided.map((a) => (
              <li key={a.id} className="entry-row">
                <div>
                  <strong>
                    {a.fixture.home_team} v {a.fixture.away_team}
                  </strong>{" "}
                  <span className="muted">
                    (stopped at {a.minute}', {a.home_goals}-{a.away_goals})
                  </span>
                  {a.note && <p className="muted" style={{ margin: "4px 0 0" }}>{a.note}</p>}
                </div>
                <span className="chip">{a.decision_label}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {data.walkovers.length > 0 && (
        <div className="panel">
          <h2>Walkovers</h2>
          <p className="muted">Matches awarded because one team did not turn up.</p>
          <ul className="entry-list" style={{ marginTop: 14 }}>
            {data.walkovers.map((f) => (
              <li key={f.id} className="entry-row">
                <div>
                  <strong>
                    {f.home_team} {f.home_goals} - {f.away_goals} {f.away_team}
                  </strong>
                  <p className="muted" style={{ margin: "4px 0 0" }}>
                    Round {f.round_number} | {formatKickoff(f.kickoff)}
                  </p>
                </div>
                <span className="chip warn">
                  Walkover to {f.walkover === "home" ? f.home_team : f.away_team}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
