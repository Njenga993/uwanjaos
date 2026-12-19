import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getMatchReport } from "../../api/organiser";
import Crest from "../../components/Crest";
import Lineups from "../../components/Lineups";
import MatchPreview from "../../components/MatchPreview";
import OfficialsLine, { abandonmentText } from "../../components/OfficialsLine";
import { NETWORK_MESSAGE } from "../../utils/errors";
import { formatKickoff } from "../../utils/format";

const WORDS = { goal: "Goal", own_goal: "Own goal", yellow: "Yellow card", red: "Red card", sub: "Substitution" };

function PlayerLink({ id, name, shirt, onNavigate }) {
  const text = shirt ? `${shirt}. ${name}` : name;
  if (!id) return <span>{text}</span>;
  return (
    <Link className="entity-link" to={`/players/${id}`} onClick={onNavigate}>
      {text}
    </Link>
  );
}

function Describe({ ev, onNavigate }) {
  const who = <PlayerLink id={ev.member_id} name={ev.player} shirt={ev.shirt_number} onNavigate={onNavigate} />;
  const other = ev.related ? (
    <PlayerLink id={ev.related_id} name={ev.related} onNavigate={onNavigate} />
  ) : null;
  if (ev.kind === "sub") {
    return (
      <>
        {who} off, {other} on
      </>
    );
  }
  if (ev.kind === "goal" && other) {
    return (
      <>
        {who} <span className="muted">(assist </span>
        {other}
        <span className="muted">)</span>
      </>
    );
  }
  return who;
}

function TeamLink({ id, name, crest, size, onNavigate }) {
  if (!id) return <>{name}</>;
  return (
    <Link className={`entity-link ${size ? "with-crest" : ""}`} to={`/teams/${id}`} onClick={onNavigate}>
      {size ? <Crest src={crest} name={name} size={size} /> : null}
      {name}
    </Link>
  );
}

// A match's full report: score, officials, and every event with links to the
// teams and players. `fixture` (optional) is shown for matches that have not
// been played yet, when the server has no report to give.
export default function MatchReport({ fixtureId, fixture, onClose }) {
  const [report, setReport] = useState(null);
  const [problem, setProblem] = useState(null);

  useEffect(() => {
    let cancelled = false;
    getMatchReport(fixtureId)
      .then((res) => {
        if (cancelled) return;
        if (res.status === 200) setReport(res.data);
        else if (fixture) setReport({ fixture, events: [], upcoming: true });
        else setProblem("There is no report for this match yet.");
      })
      .catch(() => !cancelled && setProblem(NETWORK_MESSAGE));
    return () => {
      cancelled = true;
    };
  }, [fixtureId, fixture]);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const f = report?.fixture;
  const upcoming = report?.upcoming;
  const walkoverTeam = f?.walkover === "home" ? f.home_team : f?.walkover === "away" ? f.away_team : null;
  const hasScore = f && f.home_goals !== null && f.home_goals !== undefined;
  const score = hasScore
    ? `${f.home_goals} - ${f.away_goals}`
    : f?.abandonment
    ? `${f.abandonment.home_goals} - ${f.abandonment.away_goals}`
    : "v";

  return (
    <div
      className="card-overlay"
      role="dialog"
      aria-modal="true"
      aria-label="Match report"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="card-modal events-modal">
        {problem && <p className="field-error">{problem}</p>}
        {!report && !problem && <p>Loading...</p>}
        {f && (
          <>
            <p className="muted">
              {f.group || f.stage || `Round ${f.round_number}`} | {formatKickoff(f.kickoff)}
              {f.venue ? ` | ${f.venue}` : ""}
            </p>
            <h3 className="report-score">
              <TeamLink id={f.home_team_id} name={f.home_team} crest={f.home_crest} size={34} onNavigate={onClose} />
              <span className="report-result">{score}</span>
              <TeamLink id={f.away_team_id} name={f.away_team} crest={f.away_crest} size={34} onNavigate={onClose} />
            </h3>
            {f.abandonment && <p className="notice info">{abandonmentText(f.abandonment)}.</p>}
            <OfficialsLine officials={f.officials} />
            {f.home_pens !== null && f.home_pens !== undefined && (
              <p>
                Penalties: {f.home_pens} - {f.away_pens}
              </p>
            )}
            {upcoming ? (
              <p className="muted">This match has not been played yet. Events will appear here after kick-off.</p>
            ) : walkoverTeam ? (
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
                      <Describe ev={ev} onNavigate={onClose} />
                      <span className="muted"> - </span>
                      <TeamLink
                        id={ev.side === "home" ? f.home_team_id : f.away_team_id}
                        name={ev.side === "home" ? f.home_team : f.away_team}
                        onNavigate={onClose}
                      />
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <Lineups fixtureId={f.id} homeName={f.home_team} awayName={f.away_team} onNavigate={onClose} />
            <MatchPreview fixtureId={f.id} />
          </>
        )}
        <div className="card-actions">
          <button className="btn secondary" onClick={onClose}>Close</button>
        </div>
      </div>
    </div>
  );
}
