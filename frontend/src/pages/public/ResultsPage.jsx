import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { getFixtures } from "../../api/organiser";
import CompetitionNav from "../../components/CompetitionNav";
import { formatKickoff } from "../../utils/format";
import MatchReport from "../portal/MatchReport";

export default function ResultsPage() {
  const { competitionId } = useParams();
  const [fixtures, setFixtures] = useState(null);
  const [failed, setFailed] = useState(false);
  const [report, setReport] = useState(null);

  useEffect(() => {
    let cancelled = false;
    getFixtures(competitionId)
      .then((res) => {
        if (cancelled) return;
        if (res.status === 200) setFixtures(res.data);
        else setFailed(true);
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [competitionId]);

  const rounds = new Map();
  for (const f of fixtures ?? []) {
    if (!rounds.has(f.round_number)) rounds.set(f.round_number, []);
    rounds.get(f.round_number).push(f);
  }

  return (
    <section>
      <CompetitionNav competitionId={competitionId} />
      {failed && <p className="field-error">Could not load the fixtures.</p>}
      {!fixtures && !failed && <p>Loading...</p>}
      {fixtures && fixtures.length === 0 && <p className="muted">No fixtures yet.</p>}
      <div className="rounds">
        {[...rounds.entries()].map(([round, items]) => (
          <section key={round} className="round">
            <h3>
              Round {round}
              {items[0].stage ? ` - ${items[0].stage}` : items[0].group ? " - Group stage" : ""}
            </h3>
            <ul className="fixture-list">
              {items.map((f) => (
                <li key={f.id} className="fixture-row">
                  {f.group && <span className="chip spaced">{f.group}</span>}
                  <div className="fixture-teams">
                    <span className="fixture-home">{f.home_team}</span>
                    {f.status === "played" ? (
                      <button
                        type="button"
                        className="score-static score-link"
                        title="Open the match report"
                        onClick={() => setReport(f.id)}
                      >
                        {f.home_goals} - {f.away_goals}
                        {f.home_pens !== null && f.home_pens !== undefined
                          ? ` (${f.home_pens}-${f.away_pens} pens)`
                          : ""}
                        {f.walkover ? " (walkover)" : ""}
                      </button>
                    ) : (
                      <span className="score-static">v</span>
                    )}
                    <span className="fixture-away">{f.away_team}</span>
                  </div>
                  <div className="fixture-meta">
                    <span className="muted">
                      {formatKickoff(f.kickoff)}
                      {f.venue ? ` | ${f.venue}` : ""}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
      {report && <MatchReport fixtureId={report} onClose={() => setReport(null)} />}
    </section>
  );
}
