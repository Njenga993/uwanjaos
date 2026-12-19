import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchFairplay } from "../../api/standings";
import Crest from "../../components/Crest";
import CompetitionNav from "../../components/CompetitionNav";

// Cards by team and by player. Fewer fair play points is better.
export default function FairplayPage() {
  const { competitionId } = useParams();
  const [view, setView] = useState("teams");
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchFairplay(competitionId)
      .then((d) => !cancelled && setData(d))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [competitionId]);

  return (
    <section>
      <CompetitionNav competitionId={competitionId} />
      <div className="section-head">
        <h2>Fair play</h2>
        <div className="tabs" role="tablist" aria-label="Fair play view">
          {[
            ["teams", "Teams"],
            ["players", "Players"],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={view === key}
              className={`tab ${view === key ? "active" : ""}`}
              onClick={() => setView(key)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {data && (
        <p className="muted" style={{ marginBottom: 14 }}>
          A yellow card is {data.rule.yellow} point and a red card is {data.rule.red} points.
          {view === "teams"
            ? " The cleanest teams are at the top."
            : " Players with the most points are at the top."}
        </p>
      )}
      {failed && <p className="field-error">Could not load the fair play table.</p>}
      {!data && !failed && <p>Loading...</p>}

      {data && view === "teams" && (
        <div className="table-wrap">
          <table className="standings">
            <thead>
              <tr>
                <th>#</th>
                <th className="left">Team</th>
                <th title="Yellow cards">YC</th>
                <th title="Red cards">RC</th>
                <th title="Fair play points">Pts</th>
              </tr>
            </thead>
            <tbody>
              {data.teams.map((t) => (
                <tr key={t.team_id}>
                  <td>{t.rank}</td>
                  <td className="left team">
                    <Link className="entity-link with-crest" to={`/teams/${t.team_id}`}>
                      <Crest src={t.crest} name={t.team} size={26} />
                      {t.team}
                    </Link>
                  </td>
                  <td>{t.yellow}</td>
                  <td>{t.red}</td>
                  <td className="points">{t.points}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {data && view === "players" &&
        (data.players.length === 0 ? (
          <p className="muted">No cards have been shown yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="standings">
              <thead>
                <tr>
                  <th>#</th>
                  <th className="left">Player</th>
                  <th className="left">Club</th>
                  <th title="Yellow cards">YC</th>
                  <th title="Red cards">RC</th>
                  <th title="Fair play points">Pts</th>
                </tr>
              </thead>
              <tbody>
                {data.players.map((p) => (
                  <tr key={p.member_id}>
                    <td>{p.rank}</td>
                    <td className="left team">
                      <Link className="entity-link" to={`/players/${p.member_id}`}>
                        {p.name}
                      </Link>
                    </td>
                    <td className="left">
                      <Link className="entity-link" to={`/teams/${p.team_id}`}>
                        {p.club}
                      </Link>
                    </td>
                    <td>{p.yellow}</td>
                    <td>{p.red}</td>
                    <td className="points">{p.points}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
    </section>
  );
}
