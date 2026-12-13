import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchTopScorers } from "../../api/standings";
import CompetitionNav from "../../components/CompetitionNav";

export default function TopScorersPage() {
  const { competitionId } = useParams();
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchTopScorers(competitionId)
      .then((d) => !cancelled && setData(d))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [competitionId]);

  if (failed) return <p className="field-error">Could not load the top scorers.</p>;
  if (!data) return <p>Loading...</p>;

  return (
    <section>
      <CompetitionNav competitionId={competitionId} />
      <h2>Top scorers{data.competition ? ` - ${data.competition}` : ""}</h2>
      {data.scorers.length === 0 ? (
        <p className="muted">No goals have been recorded yet.</p>
      ) : (
        <table className="standings">
          <thead>
            <tr>
              <th>#</th>
              <th>Player</th>
              <th>Club</th>
              <th>Goals</th>
              <th>Assists</th>
              <th>YC</th>
              <th>RC</th>
            </tr>
          </thead>
          <tbody>
            {data.scorers.map((row) => (
              <tr key={row.member_id}>
                <td>{row.rank}</td>
                <td>
                  <Link to={`/players/${row.member_id}`}>{row.name}</Link>
                </td>
                <td>{row.club}</td>
                <td>
                  <strong>{row.goals}</strong>
                </td>
                <td>{row.assists}</td>
                <td>{row.yellow}</td>
                <td>{row.red}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
