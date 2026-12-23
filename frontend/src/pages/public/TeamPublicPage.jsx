import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchPublicTeam } from "../../api/standings";
import Crest from "../../components/Crest";
import FormStrip from "../../components/FormStrip";
import PointsChart from "../../components/PointsChart";
import PrintButton from "../../components/PrintButton";
import { clip } from "../../seo";
import { formatKickoff } from "../../utils/format";
import usePageMeta from "../../utils/usePageMeta";
import MatchReport from "../portal/MatchReport";

const SPLITS = [
  ["overall", "Overall"],
  ["home", "Home"],
  ["away", "Away"],
];

function resultText(m) {
  return `${m.scored}-${m.conceded} ${m.venue === "home" ? "v" : "at"} ${m.opponent}`;
}

// The few table rows around this team, with a way to the whole table.
function TableContext({ rows, teamId, compPath, fixturesPath }) {
  if (!rows?.length) return null;
  return (
    <>
      <h2 style={{ margin: "26px 0 12px" }}>In the table</h2>
      <div className="table-wrap">
        <table className="standings">
          <thead>
            <tr>
              <th>#</th>
              <th className="left">Team</th>
              <th>P</th>
              <th>GD</th>
              <th>Pts</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.team_id} className={r.team_id === teamId ? "me" : ""}>
                <td>{r.position}</td>
                <td className="left team">
                  {r.team_id === teamId ? (
                    <span className="with-crest">
                      <Crest src={r.crest} name={r.team} size={24} />
                      <strong>{r.team}</strong>
                    </span>
                  ) : (
                    <Link className="entity-link with-crest" to={`/teams/${r.team_id}`}>
                      <Crest src={r.crest} name={r.team} size={24} />
                      {r.team}
                    </Link>
                  )}
                </td>
                <td>{r.played}</td>
                <td>{signed(r.goal_difference)}</td>
                <td className="points">{r.points}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="table-links">
        <Link className="btn secondary small" to={compPath}>Full table</Link>
        <Link className="btn secondary small" to={fixturesPath}>All fixtures and results</Link>
      </p>
    </>
  );
}

// Clean sheets, home/away split, streaks and best/worst results.
function Analytics({ data }) {
  const [view, setView] = useState("overall");
  if (!data || data.overall.played === 0) return null;
  const s = data[view];
  const { streaks, biggest_win: win, biggest_defeat: loss } = data;
  const streakWord = { W: "won", D: "drawn", L: "lost" };

  const tiles = [
    ["Clean sheets", s.clean_sheets],
    ["Failed to score", s.failed_to_score],
    ["Goals per match", s.avg_for.toFixed(2)],
    ["Conceded per match", s.avg_against.toFixed(2)],
    ["Points per match", s.points_per_game.toFixed(2)],
  ];

  return (
    <>
      <div className="section-head" style={{ margin: "26px 0 12px" }}>
        <h2>Analytics</h2>
        <div className="tabs" role="tablist" aria-label="Analytics view">
          {SPLITS.map(([key, label]) => (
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

      <div className="stat-row">
        {tiles.map(([label, value]) => (
          <div key={label} className="stat">
            <strong>{value}</strong>
            <span className="muted">{label}</span>
          </div>
        ))}
      </div>

      <PointsChart progress={data.progress} />

      {s.played === 0 ? (
        <p className="muted">No {view} matches played yet.</p>
      ) : (
        <div className="table-wrap">
          <table className="standings analytics-table">
            <thead>
              <tr>
                <th className="left"></th>
                <th>P</th>
                <th>W</th>
                <th>D</th>
                <th>L</th>
                <th>GF</th>
                <th>GA</th>
                <th>GD</th>
                <th>Pts</th>
              </tr>
            </thead>
            <tbody>
              {SPLITS.map(([key, label]) => {
                const row = data[key];
                return (
                  <tr key={key} className={key === view ? "me" : ""}>
                    <td className="left team">{label}</td>
                    <td>{row.played}</td>
                    <td>{row.won}</td>
                    <td>{row.drawn}</td>
                    <td>{row.lost}</td>
                    <td>{row.goals_for}</td>
                    <td>{row.goals_against}</td>
                    <td>{signed(row.goal_difference)}</td>
                    <td>
                      <strong>{row.points}</strong>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <ul className="highlights">
        {streaks.current && (
          <li>
            <span className="muted">Current run</span>
            <strong>
              {streakWord[streaks.current.result]} {streaks.current.length} in a row
            </strong>
          </li>
        )}
        <li>
          <span className="muted">Longest unbeaten run</span>
          <strong>{streaks.longest_unbeaten} matches</strong>
        </li>
        <li>
          <span className="muted">Longest winning run</span>
          <strong>{streaks.longest_win} matches</strong>
        </li>
        {win && (
          <li>
            <span className="muted">Biggest win</span>
            <strong>{resultText(win)}</strong>
          </li>
        )}
        {loss && (
          <li>
            <span className="muted">Heaviest defeat</span>
            <strong>{resultText(loss)}</strong>
          </li>
        )}
      </ul>
    </>
  );
}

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

  usePageMeta(
    team
      ? {
          title: `${team.club}: results, squad and table position`,
          description: clip(`Results, squad and league position for ${team.club} in the ${team.competition.name} (${team.competition.organisation}).`),
        }
      : null,
  );

  if (failed) return <p className="field-error">This team could not be found.</p>;
  if (!team) return <p>Loading...</p>;

  const r = team.record;
  const comp = team.competition;
  const compPath = `/competitions/${comp.id}/${comp.format === "league" ? "standings" : "results"}`;

  return (
    <section className="team-public">
      <header className="comp-head">
        <p className="eyebrow">{comp.organisation}</p>
        <div className="comp-title-row">
          <h1 className="team-title">
            <Crest src={team.crest} name={team.club} size={64} />
            {team.club}
          </h1>
          <PrintButton title={`${team.club} - ${comp.name}`} />
        </div>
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

      <Analytics data={team.analytics} />

      <TableContext rows={team.table_context} teamId={team.id} compPath={compPath} fixturesPath={`/competitions/${comp.id}/results`} />

      <h2 style={{ margin: "26px 0 12px" }}>Matches</h2>
      {team.matches.length === 0 ? (
        <p className="muted">No fixtures yet.</p>
      ) : (
        <ul className="fixture-list">
          {team.matches.map((f) => {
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
                    <span className="fixture-home with-crest">
                      {f.home_team}
                      <Crest src={f.home_crest} name={f.home_team} size={28} />
                    </span>
                  ) : (
                    <Link className="fixture-home entity-link with-crest" to={`/teams/${f.home_team_id}`}>
                      {f.home_team}
                      <Crest src={f.home_crest} name={f.home_team} size={28} />
                    </Link>
                  )}
                  <span className="score-static">{played ? `${f.home_goals} - ${f.away_goals}` : "v"}</span>
                  {f.away_team_id === team.id ? (
                    <span className="fixture-away with-crest">
                      <Crest src={f.away_crest} name={f.away_team} size={28} />
                      {f.away_team}
                    </span>
                  ) : (
                    <Link className="fixture-away entity-link with-crest" to={`/teams/${f.away_team_id}`}>
                      <Crest src={f.away_crest} name={f.away_team} size={28} />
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
