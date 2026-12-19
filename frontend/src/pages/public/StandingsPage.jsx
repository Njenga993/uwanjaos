import axios from "axios";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { fetchStandings } from "../../api/standings";
import CompetitionNav from "../../components/CompetitionNav";
import PastSeasons from "../../components/PastSeasons";
import StandingsTable from "../../components/StandingsTable";

const VIEWS = [
  ["overall", "Overall"],
  ["home", "Home"],
  ["away", "Away"],
];

export default function StandingsPage() {
  const { competitionId } = useParams();
  const [view, setView] = useState("overall");
  const [data, setData] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    fetchStandings(competitionId, view, controller.signal)
      .then(setData)
      .catch((e) => {
        if (axios.isCancel(e)) return;
      });
    return () => controller.abort();
  }, [competitionId, view]);

  return (
    <section>
      <CompetitionNav competitionId={competitionId} />
      <div className="tabs" role="tablist" aria-label="Table view">
        {VIEWS.map(([key, label]) => (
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
      {data && <StandingsTable rows={data.standings} />}
      <PastSeasons competitionId={competitionId} />
    </section>
  );
}
