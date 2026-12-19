import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchRecentForm } from "../../api/standings";
import Crest from "../../components/Crest";
import CompetitionNav from "../../components/CompetitionNav";
import FormStrip from "../../components/FormStrip";

const signed = (n) => (n > 0 ? `+${n}` : String(n));

// Table of results over each team's last 3, 5 or 7 matches.
export default function FormPage() {
  const { competitionId } = useParams();
  const [n, setN] = useState(5);
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setFailed(false);
    fetchRecentForm(competitionId, n)
      .then((d) => !cancelled && setData(d))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [competitionId, n]);

  return (
    <section>
      <CompetitionNav competitionId={competitionId} />
      <div className="section-head">
        <h2>Who is in form</h2>
        <div className="tabs" role="tablist" aria-label="Number of matches">
          {[3, 5, 7].map((size) => (
            <button
              key={size}
              type="button"
              role="tab"
              aria-selected={n === size}
              className={`tab ${n === size ? "active" : ""}`}
              onClick={() => setN(size)}
            >
              Last {size}
            </button>
          ))}
        </div>
      </div>
      <p className="muted" style={{ marginBottom: 14 }}>
        Teams ranked by the points they won in their last {n} matches, home and away together.
      </p>
      {failed && <p className="field-error">Could not load the form table.</p>}
      {!data && !failed && <p>Loading...</p>}
      {data && data.rows.length === 0 && <p className="muted">No teams yet.</p>}
      {data && data.rows.length > 0 && (
        <div className="table-wrap">
          <table className="standings">
            <thead>
              <tr>
                <th>#</th>
                <th className="left">Team</th>
                <th title="Played">P</th>
                <th title="Won">W</th>
                <th title="Drawn">D</th>
                <th title="Lost">L</th>
                <th title="Goals for">GF</th>
                <th title="Goals against">GA</th>
                <th title="Goal difference">GD</th>
                <th title="Points">Pts</th>
                <th>Form</th>
              </tr>
            </thead>
            <tbody>
              {data.rows.map((r) => (
                <tr key={r.team_id} className={r.position === 1 && r.played > 0 ? "leader" : ""}>
                  <td>{r.position}</td>
                  <td className="left team">
                    <Link className="entity-link with-crest" to={`/teams/${r.team_id}`}>
                      <Crest src={r.crest} name={r.team} size={26} />
                      {r.team}
                    </Link>
                  </td>
                  <td>{r.played}</td>
                  <td>{r.won}</td>
                  <td>{r.drawn}</td>
                  <td>{r.lost}</td>
                  <td>{r.goals_for}</td>
                  <td>{r.goals_against}</td>
                  <td>{signed(r.goal_difference)}</td>
                  <td className="points">{r.points}</td>
                  <td>
                    <FormStrip form={r.form} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
