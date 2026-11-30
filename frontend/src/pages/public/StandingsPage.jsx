import axios from "axios";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { fetchStandings } from "../../api/standings";
import StandingsTable from "../../components/StandingsTable";

const VIEWS = [
  { key: "overall", label: "Overall" },
  { key: "home", label: "Home" },
  { key: "away", label: "Away" },
];

export default function StandingsPage() {
  const { competitionId } = useParams();
  const [view, setView] = useState("overall");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    // Cancel the previous request if the user switches tabs quickly,
    // so a slow old response can't overwrite a newer one.
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchStandings(competitionId, view, controller.signal)
      .then(setData)
      .catch((err) => {
        if (axios.isCancel(err)) return;
        setError(
          err.response?.status === 404
            ? "That competition does not exist."
            : "Could not load standings. Is the backend running?"
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [competitionId, view]);

  return (
    <section>
            <div className="page-head">
        <h1>{data ? data.competition : "Standings"}</h1>
        {data && (
          <p className="muted">
            {data.organisation}
            {data.season ? ` - Season ${data.season}` : ""}
          </p>
        )}
      </div>

      <div className="tabs" role="group" aria-label="Table view">
        {VIEWS.map((v) => (
          <button
            key={v.key}
            className={view === v.key ? "tab active" : "tab"}
            aria-pressed={view === v.key}
            onClick={() => setView(v.key)}
          >
            {v.label}
          </button>
        ))}
      </div>

      {error && <p className="notice error">{error}</p>}
      {loading && !data && <p className="muted">Loading standings...</p>}
      {data && !error && (
        <div className={loading ? "dimmed" : ""}>
          <StandingsTable rows={data.standings} />
        </div>
      )}
    </section>
  );
}