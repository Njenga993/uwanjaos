import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { fetchFixtureLineups } from "../api/lineups";
import Crest from "./Crest";
import Pitch from "./Pitch";

const ROLE = { GK: "GK", DF: "DF", MF: "MF", FW: "FW" };

function BenchRow({ player, onNavigate }) {
  return (
    <li className="bench-row">
      <span className="bench-no">{player.shirt_number ?? "-"}</span>
      <Link className="entity-link" to={`/players/${player.member_id}`} onClick={onNavigate}>
        {player.name}
      </Link>
      {ROLE[player.position] && <span className="chip spaced">{player.position}</span>}
      {player.on !== null && player.on !== undefined && <span className="mk-note on">on {player.on}'</span>}
      {player.goals > 0 && <span className="mk-note">&#9917; {player.goals}</span>}
      {player.yellow > 0 && <span className="mk mk-yellow" title="Yellow card" />}
      {player.red > 0 && <span className="mk mk-red" title="Red card" />}
    </li>
  );
}

// The published lineups of a match, shown on the public match page.
export default function Lineups({ fixtureId, homeName, awayName, onNavigate }) {
  const [data, setData] = useState(null);
  const [side, setSide] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetchFixtureLineups(fixtureId)
      .then((res) => {
        if (cancelled || res.status !== 200) return;
        setData(res.data);
        setSide((current) => current ?? (res.data.home ? "home" : res.data.away ? "away" : null));
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [fixtureId]);

  if (!data || (!data.home && !data.away)) return null;
  const lineup = data[side] ?? data.home ?? data.away;
  const current = data[side] ? side : data.home ? "home" : "away";
  const slots = Array(11).fill(null);
  lineup.starters.forEach((p) => {
    slots[p.slot] = p;
  });

  return (
    <section className="lineups" aria-label="Lineups">
      <h4>Lineups</h4>
      <div className="tabs lineup-tabs" role="tablist">
        {[
          ["home", homeName, data.home],
          ["away", awayName, data.away],
        ].map(([key, name, body]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={current === key}
            className={`tab ${current === key ? "active" : ""}`}
            disabled={!body}
            onClick={() => setSide(key)}
          >
            {name}
            {!body && <span className="muted"> (not yet)</span>}
          </button>
        ))}
      </div>
      <p className="lineup-head">
        <span className="with-crest">
          <Crest src={lineup.crest} name={lineup.team} size={26} />
          <strong>{lineup.team}</strong>
        </span>
        <span className="chip">{lineup.formation}</span>
      </p>
      <Pitch rows={lineup.rows} slots={slots} tone={current} linkPlayers onNavigate={onNavigate} />
      {lineup.bench.length > 0 && (
        <>
          <h5>Substitutes</h5>
          <ul className="bench-list">
            {lineup.bench.map((p) => (
              <BenchRow key={p.member_id} player={p} onNavigate={onNavigate} />
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
