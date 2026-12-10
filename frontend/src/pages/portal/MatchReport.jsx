import { useEffect, useState } from "react";

import { getMatchReport } from "../../api/organiser";
import { NETWORK_MESSAGE } from "../../utils/errors";
import { formatKickoff } from "../../utils/format";

const WORDS = { goal: "Goal", own_goal: "Own goal", yellow: "Yellow card", red: "Red card", sub: "Substitution" };

function describe(ev) {
  const who = ev.shirt_number ? `${ev.shirt_number}. ${ev.player}` : ev.player;
  if (ev.kind === "sub") return `${who} off, ${ev.related} on`;
  if (ev.kind === "goal" && ev.related) return `${who} (assist ${ev.related})`;
  return who;
}

export default function MatchReport({ fixtureId, onClose }) {
  const [report, setReport] = useState(null);
  const [problem, setProblem] = useState(null);

  useEffect(() => {
    let cancelled = false;
    getMatchReport(fixtureId)
      .then((res) => {
        if (cancelled) return;
        if (res.status === 200) setReport(res.data);
        else setProblem("There is no report for this match yet.");
      })
      .catch(() => !cancelled && setProblem(NETWORK_MESSAGE));
    return () => {
      cancelled = true;
    };
  }, [fixtureId]);

  const f = report?.fixture;
  const walkoverTeam = f?.walkover === "home" ? f.home_team : f?.walkover === "away" ? f.away_team : null;

  return (
    <div className="card-overlay" role="dialog" aria-modal="true" aria-label="Match report">
      <div className="card-modal events-modal">
        {problem && <p className="field-error">{problem}</p>}
        {!report && !problem && <p>Loading...</p>}
        {f && (
          <>
            <p className="muted">
              {f.group || f.stage || `Round ${f.round_number}`} | {formatKickoff(f.kickoff)}
              {f.venue ? ` | ${f.venue}` : ""}
            </p>
            <h3>
              {f.home_team} {f.home_goals} - {f.away_goals} {f.away_team}
            </h3>
            {f.home_pens !== null && f.home_pens !== undefined && (
              <p>
                Penalties: {f.home_pens} - {f.away_pens}
              </p>
            )}
            {walkoverTeam ? (
              <p className="notice">
                Walkover. {walkoverTeam} were awarded a 2-0 win because the other team did not turn up.
              </p>
            ) : report.events.length === 0 ? (
              <p className="muted">No match events were recorded for this match.</p>
            ) : (
              <ul className="event-list">
                {report.events.map((ev) => (
                  <li key={ev.id} className={`event-row ${ev.side}`}>
                    <span className="event-minute">{ev.minute}'</span>
                    <span className={`chip spaced event-${ev.kind}`}>{WORDS[ev.kind]}</span>
                    <span>
                      {describe(ev)}
                      <span className="muted"> - {ev.side === "home" ? f.home_team : f.away_team}</span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
        <div className="card-actions">
          <button className="btn secondary" onClick={onClose}>Close</button>
        </div>
      </div>
    </div>
  );
}
