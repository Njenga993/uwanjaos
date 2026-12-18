import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchPublicTeam } from "../../api/standings";
import FormStrip from "../../components/FormStrip";
import { formatKickoff } from "../../utils/format";
import MatchReport from "../portal/MatchReport";

const signed = (n) => (n > 0 ? `+${n}` : String(n));

// Public page of a team: record, squad with their numbers, and every match.
export default function TeamPublicPage() {
  const { teamId } = useParams();
  const [team, setTeam] = useState(null);
  const [failed, setFailed] = useState(false);
  const [report, setReport] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setTeam(null);
    setFailed(false);
    fetchPublicTeam(teamId)
      .then((d) => !cancelled && setTeam(d))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [teamId]);

  if (failed) return <p className="field-error">This team could not be found.</p>;
  if (!team) return <p>Loading...</p>;

  const r = team.record;
  const comp = team.competition;
  const compPath = `/competitions/${comp.id}/${comp.format === "league" ? "standings" : "results"}`;

  return (
    <section className="team-public">
      <header className="comp-head">
        <p className="eyebrow">{comp.organisation}</p>
        <h1>{team.club}</h1>
        <p className="muted">
          <Link className="entity-link" to={compPath}>
            {comp.name}
          </Link>
          {comp.season ? ` | ${comp.season}` : ""}
          {team.county ? ` | ${team.county}` : ""}
          {team.home_venue ? ` | Home ground: ${team.home_venue}` : ""}
        </p>
      </header>

      {r && (
        <div className="stat-row">
          {[
            ["Position", r.position],
            ["Played", r.played],
            ["Won", r.won],
            ["Drawn", r.drawn],
            ["Lost", r.lost],
            ["Goals", `${r.goals_for}:${r.goals_against}`],
            ["GD", signed(r.goal_difference)],
            ["Points", r.points],
          ].map(([label, value]) => (
            <div key={label} className="stat">
              <strong>{value}</strong>
              <span className="muted">{label}</span>
            </div>
          ))}
          {r.form.length > 0 && (
            <div className="stat">
              <FormStrip form={r.form} />
              <span className="muted">Form</span>
            </div>
          )}
        </div>
      )}

      <h2 style={{ margin: "26px 0 12px" }}>Matches</h2>
      {team.matches.length === 0 ? (
        <p className="muted">No fixtures yet.</p>
      ) : (
        <ul className="fixture-list">
          {team.matches.map((f) => {
            const home = f.home_team_id === team.id;
            const played = f.status === "played";
            return (
              <li key={f.id} className="fixture-row clickable">
                <button
                  type="button"
                  className="card-hit"
                  aria-label={`Open the match: ${f.home_team} v ${f.away_team}`}
                  onClick={() => setReport(f)}
                />
                <div className="fixture-teams">
                  {f.home_team_id === team.id ? (
                    <span className="fixture-home">{f.home_team}</span>
                  ) : (
                    <Link className="fixture-home entity-link" to={`/teams/${f.home_team_id}`}>
                      {f.home_team}
                    </Link>
                  )}
                  <span className="score-static">{played ? `${f.home_goals} - ${f.away_goals}` : "v"}</span>
                  {!home ? (
                    <span className="fixture-away">{f.away_team}</span>
                  ) : (
                    <Link className="fixture-away entity-link" to={`/teams/${f.away_team_id}`}>
                      {f.away_team}
                    </Link>
                  )}
                </div>
                <div className="fixture-meta">
                  <span className="muted">
                    {f.group || f.stage || `Round ${f.round_number}`} | {formatKickoff(f.kickoff)}
                    {f.venue ? ` | ${f.venue}` : ""}
                  </span>
                  <span className="open-hint" aria-hidden="true">Match details</span>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <h2 style={{ margin: "26px 0 12px" }}>Squad</h2>
      {team.squad.length === 0 ? (
        <p className="muted">No players listed yet.</p>
      ) : (
        <div className="table-wrap">
          <table className="standings">
            <thead>
              <tr>
                <th>#</th>
                <th className="left">Player</th>
                <th>Goals</th>
                <th>Assists</th>
                <th>YC</th>
                <th>RC</th>
              </tr>
            </thead>
            <tbody>
              {team.squad.map((p) => (
                <tr key={p.member_id}>
                  <td>{p.shirt_number ?? "-"}</td>
                  <td className="left team">
                    <Link className="entity-link" to={`/players/${p.member_id}`}>
                      {p.name}
                    </Link>
                  </td>
                  <td>
                    <strong>{p.goals}</strong>
                  </td>
                  <td>{p.assists}</td>
                  <td>{p.yellow}</td>
                  <td>{p.red}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {report && <MatchReport fixtureId={report.id} fixture={report} onClose={() => setReport(null)} />}
    </section>
  );
}
