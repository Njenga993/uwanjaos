import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { getFixtures } from "../../api/organiser";
import Crest from "../../components/Crest";
import CompetitionNav from "../../components/CompetitionNav";
import OfficialsLine, { abandonmentText } from "../../components/OfficialsLine";
import { formatKickoff } from "../../utils/format";
import MatchReport from "../portal/MatchReport";

export default function ResultsPage() {
  const { competitionId } = useParams();
  const [fixtures, setFixtures] = useState(null);
  const [failed, setFailed] = useState(false);
  const [report, setReport] = useState(null);
  const [filter, setFilter] = useState("");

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
  const needle = filter.trim().toLowerCase();
  const shown = (fixtures ?? []).filter(
    (f) => !needle || f.home_team.toLowerCase().includes(needle) || f.away_team.toLowerCase().includes(needle)
  );
  for (const f of shown) {
    if (!rounds.has(f.round_number)) rounds.set(f.round_number, []);
    rounds.get(f.round_number).push(f);
  }

  return (
    <section>
      <CompetitionNav competitionId={competitionId} />
      {failed && <p className="field-error">Could not load the fixtures.</p>}
      {!fixtures && !failed && <p>Loading...</p>}
      {fixtures && fixtures.length === 0 && <p className="muted">No fixtures yet.</p>}
      {fixtures && fixtures.length > 0 && (
        <div className="fixture-filter">
          <input
            type="search"
            aria-label="Find a team's matches"
            placeholder="Find a team's matches..."
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          />
          {needle && <span className="muted">{shown.length} of {fixtures.length} matches</span>}
        </div>
      )}
      {fixtures && fixtures.length > 0 && shown.length === 0 && (
        <p className="muted">No team matches "{filter}".</p>
      )}
      <div className="rounds">
        {[...rounds.entries()].map(([round, items]) => (
          <section key={round} className="round">
            <h3>
              Round {round}
              {items[0].stage ? ` - ${items[0].stage}` : items[0].group ? " - Group stage" : ""}
            </h3>
            <ul className="fixture-list">
              {items.map((f) => (
                <li key={f.id} className="fixture-row clickable">
                  <button
                    type="button"
                    className="card-hit"
                    aria-label={`Open the match: ${f.home_team} v ${f.away_team}`}
                    onClick={() => setReport(f)}
                  />
                  {f.group && <span className="chip spaced">{f.group}</span>}
                  <div className="fixture-teams">
                    <Link className="fixture-home entity-link with-crest" to={`/teams/${f.home_team_id}`}>
                      {f.home_team}
                      <Crest src={f.home_crest} name={f.home_team} size={30} />
                    </Link>
                    <span className="score-static">
                      {f.status === "played"
                        ? `${f.home_goals} - ${f.away_goals}` +
                          (f.home_pens !== null && f.home_pens !== undefined
                            ? ` (${f.home_pens}-${f.away_pens} pens)`
                            : "") +
                          (f.walkover ? " (walkover)" : "")
                        : f.abandonment
                        ? `${f.abandonment.home_goals} - ${f.abandonment.away_goals}`
                        : "v"}
                    </span>
                    <Link className="fixture-away entity-link with-crest" to={`/teams/${f.away_team_id}`}>
                      <Crest src={f.away_crest} name={f.away_team} size={30} />
                      {f.away_team}
                    </Link>
                  </div>
                  <div className="fixture-meta">
                    <span className="muted">
                      {formatKickoff(f.kickoff)}
                      {f.venue ? ` | ${f.venue}` : ""}
                    </span>
                    <span className="open-hint" aria-hidden="true">Match details</span>
                  </div>
                  {f.abandonment && (
                    <p style={{ margin: "6px 0 0" }}>
                      <span className={`chip ${f.abandonment.open ? "warn" : ""}`}>{abandonmentText(f.abandonment)}</span>
                    </p>
                  )}
                  <OfficialsLine officials={f.officials} />
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
      {report && (
        <MatchReport fixtureId={report.id} fixture={report} onClose={() => setReport(null)} />
      )}
    </section>
  );
}
