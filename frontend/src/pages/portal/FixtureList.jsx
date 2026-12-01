import { useState } from "react";

import { saveResult } from "../../api/organiser";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { formatKickoff } from "../../utils/format";

function FixtureRow({ fixture, canEnter, onSaved }) {
  const [home, setHome] = useState(fixture.home_goals ?? "");
  const [away, setAway] = useState(fixture.away_goals ?? "");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  const played = fixture.status === "played";
  const unchanged =
    String(home) === String(fixture.home_goals ?? "") &&
    String(away) === String(fixture.away_goals ?? "");

  async function send(homeGoals, awayGoals) {
    setBusy(true);
    setMessage(null);
    try {
      const res = await saveResult(fixture.id, homeGoals, awayGoals);
      if (res.status === 200) {
        onSaved(res.data);
        setHome(res.data.home_goals ?? "");
        setAway(res.data.away_goals ?? "");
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
    send(Number(home), Number(away));
  }

  return (
    <li className="fixture-row">
      <div className="fixture-teams">
        <span className="fixture-home">{fixture.home_team}</span>
        {canEnter ? (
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
          <span className="score-static">
            {played ? `${fixture.home_goals} - ${fixture.away_goals}` : "v"}
          </span>
        )}
        <span className="fixture-away">{fixture.away_team}</span>
      </div>

      <div className="fixture-meta">
        <span className="muted">
          {formatKickoff(fixture.kickoff)}
          {fixture.venue ? ` | ${fixture.venue}` : ""}
        </span>
        {canEnter && (
          <span className="button-row">
            <button className="btn small" disabled={busy || unchanged} onClick={onSave}>
              Save
            </button>
            {played && (
              <button
                className="btn small secondary"
                disabled={busy}
                onClick={() => send(null, null)}
              >
                Clear
              </button>
            )}
          </span>
        )}
      </div>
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

  return (
    <div className="rounds">
      {[...rounds.entries()].map(([round, items]) => (
        <section key={round} className="round">
          <h3>Round {round}</h3>
          <ul className="fixture-list">
            {items.map((fixture) => (
              <FixtureRow
                key={fixture.id}
                fixture={fixture}
                canEnter={canEnter}
                onSaved={onFixtureChanged}
              />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}