import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchPlayerProfile } from "../../api/standings";
import { clip, count } from "../../seo";
import usePageMeta from "../../utils/usePageMeta";
import MatchReport from "../portal/MatchReport";

const WORDS = { goal: "Goal", own_goal: "Own goal", yellow: "Yellow card", red: "Red card" };

export default function PlayerProfilePage() {
  const { memberId } = useParams();
  const [player, setPlayer] = useState(null);
  const [failed, setFailed] = useState(false);
  const [report, setReport] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setPlayer(null);
    fetchPlayerProfile(memberId)
      .then((d) => !cancelled && setPlayer(d))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [memberId]);

  usePageMeta(
    player
      ? {
          title: `${player.name} (${player.club})`,
          description: clip(`${player.name} plays for ${player.club}. ${count(player.totals.goals, "goal")}, ${count(player.totals.assists, "assist")}, ${count(player.totals.yellow, "yellow card")} and ${count(player.totals.red, "red card")}.`),
        }
      : null,
  );

  if (failed) return <p className="field-error">This player could not be found.</p>;
  if (!player) return <p>Loading...</p>;

  const t = player.totals;
  return (
    <section className="player-profile">
      <div className="profile-head">
        {player.photo && <img className="card-photo" src={player.photo} alt={player.name} />}
        <div>
          <h2>{player.name}</h2>
          <p className="muted">
            <Link className="entity-link" to={`/teams/${player.team_id}`}>
              {player.club}
            </Link>
            {player.shirt_number ? ` | #${player.shirt_number}` : ""}
            {player.position ? ` | ${player.position}` : ""}
            {player.age ? ` | ${player.age} years` : ""}
          </p>
        </div>
      </div>

      <div className="stat-row">
        {[
          ["Goals", t.goals],
          ["Assists", t.assists],
          ["Yellow", t.yellow],
          ["Red", t.red],
        ].map(([label, value]) => (
          <div key={label} className="stat">
            <strong>{value}</strong>
            <span className="muted">{label}</span>
          </div>
        ))}
      </div>

      {player.teams.length > 0 && (
        <p className="muted">
          Plays in:{" "}
          {player.teams.map((x, i) => (
            <span key={x.team_id}>
              {i > 0 && ", "}
              <Link className="entity-link" to={`/teams/${x.team_id}`}>
                {x.club}
              </Link>{" "}
              ({x.competition})
            </span>
          ))}
        </p>
      )}

      <h3>Recent events</h3>
      {player.recent.length === 0 ? (
        <p className="muted">Nothing recorded yet.</p>
      ) : (
        <ul className="event-list">
          {player.recent.map((e, i) => (
            <li key={i} className="event-row">
              <span className="event-minute">{e.minute}'</span>
              <span className={`chip spaced event-${e.kind}`}>{WORDS[e.kind]}</span>
              <button type="button" className="link-button" onClick={() => setReport(e.fixture_id)}>
                {e.match}
              </button>
              <span className="muted"> - {e.competition}</span>
            </li>
          ))}
        </ul>
      )}
      {report && <MatchReport fixtureId={report} onClose={() => setReport(null)} />}
    </section>
  );
}
