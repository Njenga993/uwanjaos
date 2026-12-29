import { useState } from "react";
import { Link } from "react-router-dom";

import { saveResult } from "../../api/organiser";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { formatKickoff } from "../../utils/format";
import OfficialsLine, { abandonmentText } from "../../components/OfficialsLine";
import MatchEvents from "./MatchEvents";
import MatchReport from "./MatchReport";

function FixtureRow({ fixture, canEnter, frozen, onSaved }) {
  const [showEvents, setShowEvents] = useState(false);
  const [showReport, setShowReport] = useState(false);
  const [home, setHome] = useState(fixture.home_goals ?? "");
  const [away, setAway] = useState(fixture.away_goals ?? "");
  const [homePens, setHomePens] = useState(fixture.home_pens ?? "");
  const [awayPens, setAwayPens] = useState(fixture.away_pens ?? "");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  const played = fixture.status === "played";
  const isCup = Boolean(fixture.stage); // only knockout fixtures have a stage
  const level = home !== "" && away !== "" && Number(home) === Number(away);
  const needsShootout = isCup && level;
  const abandoned = Boolean(fixture.abandonment);
  const editable = canEnter && !frozen && !fixture.abandonment?.open;

  const unchanged =
    String(home) === String(fixture.home_goals ?? "") &&
    String(away) === String(fixture.away_goals ?? "") &&
    String(needsShootout ? homePens : "") === String(fixture.home_pens ?? "") &&
    String(needsShootout ? awayPens : "") === String(fixture.away_pens ?? "");

  async function send(homeGoals, awayGoals, pens) {
    setBusy(true);
    setMessage(null);
    try {
      const res = await saveResult(fixture.id, homeGoals, awayGoals, pens);
      if (res.status === 200) {
        onSaved(res.data);
        setHome(res.data.home_goals ?? "");
        setAway(res.data.away_goals ?? "");
        setHomePens(res.data.home_pens ?? "");
        setAwayPens(res.data.away_pens ?? "");
      } else {
        setMessage(errorMessages(res).join(" "));
      }
    } catch {
      setMessage(NETWORK_MESSAGE);
    }
    setBusy(false);
  }

  function onSave() {
    if (home === "" || away === "") {
      setMessage("Enter both scores.");
      return;
    }
    if (needsShootout) {
      if (homePens === "" || awayPens === "") {
        setMessage("The match is level. Enter the penalty shoot-out score.");
        return;
      }
      if (Number(homePens) === Number(awayPens)) {
        setMessage("A shoot-out must have a winner.");
        return;
      }
      send(Number(home), Number(away), { home: Number(homePens), away: Number(awayPens) });
      return;
    }
    send(Number(home), Number(away), null);
  }

  const staticScore = played
    ? `${fixture.home_goals} - ${fixture.away_goals}` +
      (fixture.home_pens !== null && fixture.home_pens !== undefined
        ? ` (${fixture.home_pens}-${fixture.away_pens} pens)`
        : "")
    : "v";
  const staticText = played && fixture.walkover ? `${staticScore} (walkover)` : staticScore;

  return (
    <li className="fixture-row">
      {fixture.group && <span className="chip spaced">{fixture.group}</span>}
      <div className="fixture-teams">
        <span className="fixture-home">{fixture.home_team}</span>
        {editable ? (
          <span className="score-inputs">
            <input
              aria-label={`${fixture.home_team} goals`}
              type="number"
              min="0"
              max="99"
              value={home}
              onChange={(e) => setHome(e.target.value)}
            />
            <span aria-hidden="true">-</span>
            <input
              aria-label={`${fixture.away_team} goals`}
              type="number"
              min="0"
              max="99"
              value={away}
              onChange={(e) => setAway(e.target.value)}
            />
          </span>
        ) : (
          played ? (
            <button
              type="button"
              className="score-static score-link"
              title="Open the match report"
              onClick={() => setShowReport(true)}
            >
              {staticText}
            </button>
          ) : (
            <span className="score-static">{staticScore}</span>
          )
        )}
        <span className="fixture-away">{fixture.away_team}</span>
      </div>
      {abandoned && (
        <p style={{ margin: "6px 0 0" }}>
          <span className={`chip ${fixture.abandonment.open ? "warn" : ""}`}>
            {abandonmentText(fixture.abandonment)}
          </span>
        </p>
      )}
      <OfficialsLine officials={fixture.officials} />
      {played && editable && (
        <button type="button" className="link-button" onClick={() => setShowReport(true)}>
          Match report
        </button>
      )}

      {editable && needsShootout && (
        <div className="shootout">
          <span className="muted">Penalties</span>
          <span className="score-inputs">
            <input
              aria-label={`${fixture.home_team} penalties`}
              type="number"
              min="0"
              max="99"
              value={homePens}
              onChange={(e) => setHomePens(e.target.value)}
            />
            <span aria-hidden="true">-</span>
            <input
              aria-label={`${fixture.away_team} penalties`}
              type="number"
              min="0"
              max="99"
              value={awayPens}
              onChange={(e) => setAwayPens(e.target.value)}
            />
          </span>
        </div>
      )}

      <div className="fixture-meta">
        <span className="muted">
          {formatKickoff(fixture.kickoff)}
          {fixture.venue ? ` | ${fixture.venue}` : ""}
          {canEnter && frozen
            ? fixture.group
              ? " | Locked: the knockout is drawn"
              : " | Locked: the next round is drawn"
            : ""}
        </span>
        {editable && (
          <span className="button-row">
            <button className="btn small" disabled={busy || unchanged} onClick={onSave}>
              Save
            </button>
            {played && (
              <button
                className="btn small secondary"
                disabled={busy}
                onClick={() => send(null, null, null)}
              >
                Clear
              </button>
            )}
          </span>
        )}
        {canEnter && (
          <Link className="btn small" to={`/portal/match/${fixture.id}`}>
            Match day
          </Link>
        )}
        {canEnter && (
          <button className="btn small secondary" onClick={() => setShowEvents(true)}>
            Match events
          </button>
        )}
      </div>
      {showReport && <MatchReport fixtureId={fixture.id} onClose={() => setShowReport(false)} />}
      {showEvents && (
        <MatchEvents
          fixture={fixture}
          isCup={isCup}
          frozen={frozen}
          onClose={() => setShowEvents(false)}
          onFixtureChanged={(updated) => {
            onSaved(updated);
            setHome(updated.home_goals ?? "");
            setAway(updated.away_goals ?? "");
            setHomePens(updated.home_pens ?? "");
            setAwayPens(updated.away_pens ?? "");
          }}
        />
      )}
      {message && <p className="field-error">{message}</p>}
    </li>
  );
}

export default function FixtureList({ fixtures, canEnter, onFixtureChanged }) {
  const rounds = new Map();
  for (const fixture of fixtures) {
    if (!rounds.has(fixture.round_number)) rounds.set(fixture.round_number, []);
    rounds.get(fixture.round_number).push(fixture);
  }
  const lastRound = Math.max(...rounds.keys());
  const knockoutDrawn = fixtures.some((f) => f.stage);

  return (
    <div className="rounds">
      {[...rounds.entries()].map(([round, items]) => {
        const stage = items[0].stage;
        const isGroupRound = !stage && Boolean(items[0].group);
        // A knockout round is frozen once the next round is drawn. Group matches
        // are frozen once the knockout (which was seeded from them) is drawn.
        const frozen = stage ? round < lastRound : isGroupRound && knockoutDrawn;
        const ordered = [...items].sort(
          (a, b) => a.group.localeCompare(b.group) || a.id - b.id
        );
        return (
          <section key={round} className="round">
            <h3>
              Round {round}
              {stage ? ` - ${stage}` : isGroupRound ? " - Group stage" : ""}
            </h3>
            <ul className="fixture-list">
              {ordered.map((fixture) => (
                <FixtureRow
                  key={fixture.id}
                  fixture={fixture}
                  canEnter={canEnter}
                  frozen={frozen}
                  onSaved={onFixtureChanged}
                />
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
