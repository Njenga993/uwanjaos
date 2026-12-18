import { useCallback, useEffect, useState } from "react";

import {
  abandonMatch,
  addMatchEvent,
  awardWalkover,
  deleteMatchEvent,
  fullTime,
  getMatchEvents,
  saveResult,
} from "../../api/organiser";
import OfficialsLine, { abandonmentText } from "../../components/OfficialsLine";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

const KINDS = [
  ["goal", "Goal"],
  ["own_goal", "Own goal"],
  ["yellow", "Yellow card"],
  ["red", "Red card"],
  ["sub", "Substitution"],
];

const ICONS = { goal: "Goal", own_goal: "Own goal", yellow: "Yellow", red: "Red", sub: "Sub" };

function label(member) {
  if (!member) return "";
  return member.shirt_number ? `${member.shirt_number}. ${member.name}` : member.name;
}

export default function MatchEvents({ fixture, isCup, frozen, onClose, onFixtureChanged }) {
  const [data, setData] = useState(null);
  const [problem, setProblem] = useState(null);
  const [busy, setBusy] = useState(false);

  const [kind, setKind] = useState("goal");
  const [side, setSide] = useState("home");
  const [memberId, setMemberId] = useState("");
  const [relatedId, setRelatedId] = useState("");
  const [minute, setMinute] = useState("");
  const [homePens, setHomePens] = useState("");
  const [awayPens, setAwayPens] = useState("");
  const [abandoning, setAbandoning] = useState(false);
  const [abMinute, setAbMinute] = useState("");
  const [abReason, setAbReason] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await getMatchEvents(fixture.id);
      if (res.status === 200) setData(res.data);
      else setProblem(errorMessages(res).join(" "));
    } catch {
      setProblem(NETWORK_MESSAGE);
    }
  }, [fixture.id]);

  useEffect(() => {
    load();
  }, [load]);

  async function run(action, after) {
    setBusy(true);
    setProblem(null);
    try {
      const res = await action();
      if (res.status >= 200 && res.status < 300) {
        await after?.(res);
        await load();
      } else {
        setProblem(errorMessages(res).join(" "));
      }
    } catch {
      setProblem(NETWORK_MESSAGE);
    }
    setBusy(false);
  }

  if (!data) {
    return (
      <div className="card-overlay" role="dialog" aria-modal="true">
        <div className="card-modal events-modal">
          {problem ? <p className="field-error">{problem}</p> : <p>Loading...</p>}
          <button className="btn secondary" onClick={onClose}>Close</button>
        </div>
      </div>
    );
  }

  const current = data.fixture;
  const played = current.status === "played";
  const canEdit = data.can_edit && !frozen;
  const goalsLocked = played;
  const isGoalKind = kind === "goal" || kind === "own_goal";
  const goalKindBlocked = isGoalKind && goalsLocked;
  const squad = data.squads[side];
  const needsSecond = kind === "sub";
  const level = data.live_score.home === data.live_score.away;
  const needsShootout = isCup && level;

  function submit(e) {
    e.preventDefault();
    if (!memberId) {
      setProblem("Choose the player.");
      return;
    }
    if (needsSecond && !relatedId) {
      setProblem("Choose the player coming on.");
      return;
    }
    const body = { kind, member: Number(memberId), minute: Number(minute) };
    if (kind === "goal" && relatedId) body.related = Number(relatedId);
    if (needsSecond) body.related = Number(relatedId);
    run(() => addMatchEvent(fixture.id, body), () => {
      setMemberId("");
      setRelatedId("");
      setMinute("");
    });
  }

  function onFullTime() {
    let pens = null;
    if (needsShootout) {
      if (homePens === "" || awayPens === "") {
        setProblem("The match is level. Enter the penalty shoot-out score.");
        return;
      }
      pens = { home: Number(homePens), away: Number(awayPens) };
    }
    run(() => fullTime(fixture.id, pens), (res) => onFixtureChanged(res.data));
  }

  function onWalkover(winner) {
    const name = winner === "home" ? current.home_team : current.away_team;
    if (!window.confirm(`Award ${name} a 2-0 walkover win? The other team did not turn up.`)) return;
    run(() => awardWalkover(fixture.id, winner), (res) => onFixtureChanged(res.data));
  }

  function onAbandon(e) {
    e.preventDefault();
    if (!abMinute || !abReason.trim()) {
      setProblem("Enter the minute and the reason.");
      return;
    }
    if (!window.confirm(`Abandon the match at ${abMinute}'? The committee will decide the result.`)) return;
    run(() => abandonMatch(fixture.id, Number(abMinute), abReason.trim()), (res) => {
      setAbandoning(false);
      onFixtureChanged(res.data);
    });
  }

  function onReopen() {
    run(() => saveResult(fixture.id, null, null, null), (res) => onFixtureChanged(res.data));
  }

  const secondLabel = kind === "sub" ? "Player coming on" : "Assisted by (optional)";
  const secondList = squad.filter((m) => String(m.id) !== String(memberId));

  return (
    <div className="card-overlay" role="dialog" aria-modal="true" aria-label="Match events">
      <div className="card-modal events-modal">
        <h3>
          {current.home_team} {data.live_score.home} - {data.live_score.away} {current.away_team}
        </h3>
        <p className="muted">
          {current.walkover
            ? "Walkover: the result was awarded 2-0. Reopen the match to change it."
            : played
            ? "Full time. Goals are locked. Cards and substitutions can still be corrected."
            : "In progress. The score follows the goals you add."}
        </p>

        {data.abandonment && (
          <p className={`notice ${data.abandonment.open ? "info" : ""}`}>
            {abandonmentText(data.abandonment)}.{" "}
            {data.abandonment.open && "Events are frozen until the committee decides."}
          </p>
        )}
        <OfficialsLine officials={current.officials} />

        {data.events.length === 0 ? (
          <p className="muted">No events yet.</p>
        ) : (
          <ul className="event-list">
            {data.events.map((ev) => (
              <li key={ev.id} className={`event-row ${ev.side}`}>
                <span className="event-minute">{ev.minute}'</span>
                <span className={`chip spaced event-${ev.kind}`}>{ICONS[ev.kind]}</span>
                <span>
                  {label(ev.member)}
                  {ev.related &&
                    (ev.kind === "sub"
                      ? ` (off) for ${label(ev.related)} (on)`
                      : ` (assist ${label(ev.related)})`)}
                  <span className="muted"> - {ev.side === "home" ? current.home_team : current.away_team}</span>
                </span>
                {canEdit && !(goalsLocked && (ev.kind === "goal" || ev.kind === "own_goal")) && (
                  <button
                    className="btn small secondary"
                    disabled={busy}
                    onClick={() => run(() => deleteMatchEvent(ev.id))}
                  >
                    Remove
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}

        {canEdit && (
          <form className="event-form" onSubmit={submit}>
            <h4>Add an event</h4>
            <div className="event-grid">
              <label>
                What happened
                <select value={kind} onChange={(e) => { setKind(e.target.value); setRelatedId(""); }}>
                  {KINDS.map(([value, text]) => (
                    <option key={value} value={value}>{text}</option>
                  ))}
                </select>
              </label>
              <label>
                Team
                <select value={side} onChange={(e) => { setSide(e.target.value); setMemberId(""); setRelatedId(""); }}>
                  <option value="home">{current.home_team}</option>
                  <option value="away">{current.away_team}</option>
                </select>
              </label>
              <label>
                {kind === "sub" ? "Player going off" : "Player"}
                <select value={memberId} onChange={(e) => setMemberId(e.target.value)}>
                  <option value="">Choose...</option>
                  {squad.map((m) => (
                    <option key={m.id} value={m.id}>{label(m)}</option>
                  ))}
                </select>
              </label>
              {(kind === "goal" || kind === "sub") && (
                <label>
                  {secondLabel}
                  <select value={relatedId} onChange={(e) => setRelatedId(e.target.value)}>
                    <option value="">{kind === "sub" ? "Choose..." : "None"}</option>
                    {secondList.map((m) => (
                      <option key={m.id} value={m.id}>{label(m)}</option>
                    ))}
                  </select>
                </label>
              )}
              <label>
                Minute
                <input type="number" min="1" max="130" value={minute} onChange={(e) => setMinute(e.target.value)} required />
              </label>
            </div>
            {squad.length === 0 && (
              <p className="hint">
                This team has no players listed yet. League teams need approved player cards;
                tournament teams need a squad list.
              </p>
            )}
            {goalKindBlocked && <p className="hint">Goals are locked at full time. Reopen the match to change them.</p>}
            <button className="btn small" type="submit" disabled={busy || goalKindBlocked}>Add event</button>
          </form>
        )}

        {canEdit && !played && (
          <div className="event-fulltime">
            {needsShootout && (
              <div className="shootout">
                <span className="muted">Level at full time. Penalties</span>
                <span className="score-inputs">
                  <input aria-label={`${current.home_team} penalties`} type="number" min="0" max="99" value={homePens} onChange={(e) => setHomePens(e.target.value)} />
                  <span aria-hidden="true">-</span>
                  <input aria-label={`${current.away_team} penalties`} type="number" min="0" max="99" value={awayPens} onChange={(e) => setAwayPens(e.target.value)} />
                </span>
              </div>
            )}
            <button className="btn" disabled={busy} onClick={onFullTime}>
              Full time: {data.live_score.home} - {data.live_score.away}
            </button>
          </div>
        )}
        {canEdit && !played && data.events.length === 0 && (
          <div className="event-fulltime">
            <span className="muted">Other team did not turn up?</span>
            <span className="button-row">
              <button className="btn small secondary" disabled={busy} onClick={() => onWalkover("home")}>
                Walkover: {current.home_team} win 2-0
              </button>
              <button className="btn small secondary" disabled={busy} onClick={() => onWalkover("away")}>
                Walkover: {current.away_team} win 2-0
              </button>
            </span>
          </div>
        )}
        {canEdit && !played && (
          <div className="event-fulltime">
            {abandoning ? (
              <form className="event-form" onSubmit={onAbandon} style={{ width: "100%" }}>
                <h4>Abandon the match</h4>
                <div className="event-grid">
                  <label>
                    Minute stopped
                    <input type="number" min="1" max="130" value={abMinute} onChange={(e) => setAbMinute(e.target.value)} required />
                  </label>
                </div>
                <div className="field">
                  <label htmlFor="ab-reason">Reason (seen by the committee only)</label>
                  <textarea id="ab-reason" rows="2" value={abReason} onChange={(e) => setAbReason(e.target.value)} required />
                </div>
                <p className="hint">The score now ({data.live_score.home} - {data.live_score.away}) is kept, but no points count until the committee decides.</p>
                <span className="button-row">
                  <button className="btn small" disabled={busy}>Abandon match</button>
                  <button type="button" className="btn small secondary" onClick={() => setAbandoning(false)}>Cancel</button>
                </span>
              </form>
            ) : (
              <button className="btn small secondary" disabled={busy} onClick={() => setAbandoning(true)}>
                Abandon match...
              </button>
            )}
          </div>
        )}
        {canEdit && played && !data.locked_to_officials && (
          <button className="btn secondary" disabled={busy} onClick={onReopen}>
            Reopen match (clears the result)
          </button>
        )}
        {data.can_edit && frozen && <p className="hint">This match is locked because a later round or the knockout is drawn.</p>}

        {problem && <p className="field-error" role="alert">{problem}</p>}
        <div className="card-actions">
          <button className="btn secondary" onClick={onClose}>Close</button>
        </div>
      </div>
    </div>
  );
}
