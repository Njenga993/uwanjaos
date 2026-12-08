import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  drawNextRound,
  generateFixtures,
  getCompetition,
  getFixtures,
  undoLastRound,
} from "../../api/organiser";
import { ErrorList } from "../../components/Alerts";
import NoAccess from "../../components/NoAccess";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { formatDate, formatFee } from "../../utils/format";
import CompetitionSettings from "./CompetitionSettings";
import EntriesTable from "./EntriesTable";
import FixtureList from "./FixtureList";

export default function CompetitionManagePage() {
  const { orgSlug, competitionId } = useParams();

  // "loading" | "ready" | "denied" | "error"
  const [phase, setPhase] = useState("loading");
  const [competition, setCompetition] = useState(null);
  const [fixtures, setFixtures] = useState([]);
  const [genErrors, setGenErrors] = useState([]);
  const [generating, setGenerating] = useState(false);
  const [roundErrors, setRoundErrors] = useState([]);
  const [roundBusy, setRoundBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [compRes, fixRes] = await Promise.all([
        getCompetition(competitionId),
        getFixtures(competitionId),
      ]);
      // The server answers 404 when this user has no access at all.
      if (compRes.status !== 200) return setPhase("denied");
      setCompetition(compRes.data);
      setFixtures(fixRes.status === 200 ? fixRes.data : []);
      setPhase("ready");
    } catch {
      setPhase("error");
    }
  }, [competitionId]);

  useEffect(() => {
    setPhase("loading");
    load();
  }, [load]);

  async function onGenerate() {
    setGenerating(true);
    setGenErrors([]);
    try {
      const res = await generateFixtures(competitionId);
      if (res.status === 201) await load();
      else setGenErrors(errorMessages(res));
    } catch {
      setGenErrors([NETWORK_MESSAGE]);
    }
    setGenerating(false);
  }

  // A saved result replaces one fixture in the list. In a cup the result may
  // also decide whether the next round can be drawn, so refresh the summary.
  function onFixtureChanged(updated) {
    setFixtures((current) => current.map((f) => (f.id === updated.id ? updated : f)));
    if (competition?.format === "cup") load();
  }

  async function runRoundAction(action) {
    setRoundBusy(true);
    setRoundErrors([]);
    try {
      const res = await action();
      if (res.status >= 200 && res.status < 300) await load();
      else setRoundErrors(errorMessages(res));
    } catch {
      setRoundErrors([NETWORK_MESSAGE]);
    }
    setRoundBusy(false);
  }

  function onUndo() {
    if (!window.confirm("Throw away the latest draw? You can then draw it again.")) return;
    runRoundAction(() => undoLastRound(competitionId));
  }

  if (phase === "loading") return <p className="muted">Loading...</p>;
  if (phase === "denied") return <NoAccess />;
  if (phase === "error") return <p className="notice error">Could not reach the server.</p>;

  const can = new Set(competition.can);
  const hasFixtures = fixtures.length > 0;
  const isCup = competition.format === "cup";
  const knockout = competition.knockout;
  const approved = competition.teams.filter((t) => t.status === "approved").length;
  const played = fixtures.filter((f) => f.status === "played").length;

  return (
    <section>
      <p>
        <Link to={`/portal/org/${orgSlug}`}>&larr; {competition.organisation.name}</Link>
      </p>
      <p className="workspace-kind">Competition</p>
      <h1>{competition.name}</h1>
      <p className="muted">
        {[competition.league?.name, competition.season?.name, competition.admin_unit?.name]
          .filter(Boolean)
          .join(" - ") || "Organisation level"}
        {" | "}Starts {formatDate(competition.starts_on)}
        {" | "}Entry: {formatFee(competition.entry_fee_cents, competition.currency)}
      </p>
      <p className="muted">{competition.format_label}</p>
      {!isCup && (
        <p>
          <Link to={`/competitions/${competition.id}/standings`}>View public standings</Link>
        </p>
      )}

      {can.has("competition.manage") && (
        <CompetitionSettings
          competition={competition}
          hasEntries={competition.teams.length > 0}
          onSaved={load}
        />
      )}

      <EntriesTable
        teams={competition.teams}
        canReview={can.has("entry.review")}
        locked={hasFixtures}
        onChanged={load}
      />

      <div className="panel">
        <div className="section-head">
          <h2>Fixtures</h2>
          {hasFixtures && (
            <span className="muted">
              {played} of {fixtures.length} played
            </span>
          )}
        </div>

        {!hasFixtures && (
          <>
            <p className="muted">
              {isCup
                ? `No draw yet. The first round is drawn at random from the approved clubs (${approved} approved), and then entries are locked. If the number of clubs is not a power of two, some clubs get a bye.`
                : `No fixtures yet. Fixtures are generated once, from the approved clubs (${approved} approved), and then entries are locked.`}
            </p>
            <ErrorList messages={genErrors} />
            {can.has("competition.manage") && (
              <button className="btn" onClick={onGenerate} disabled={generating || approved < 2}>
                {generating ? "Generating..." : isCup ? "Draw first round" : "Generate fixtures"}
              </button>
            )}
            {can.has("competition.manage") && approved < 2 && (
              <p className="hint">Approve at least two clubs first.</p>
            )}
          </>
        )}

        {isCup && knockout?.champion && (
          <p className="notice success" role="status">
            Champions: <strong>{knockout.champion.name}</strong>
          </p>
        )}

        {isCup && knockout && !knockout.champion && (
          <div className="round-actions">
            <ErrorList messages={roundErrors} />
            {knockout.can_draw_next ? (
              <p className="muted">Round {knockout.current_round} is complete.</p>
            ) : (
              <p className="muted">
                Round {knockout.current_round} in progress. Every match needs a winner
                (level scores need a penalty shoot-out) before the next round can be drawn.
              </p>
            )}
            {can.has("competition.manage") && (
              <span className="button-row">
                <button
                  className="btn"
                  disabled={roundBusy || !knockout.can_draw_next}
                  onClick={() => runRoundAction(() => drawNextRound(competitionId))}
                >
                  {roundBusy ? "Working..." : "Draw next round"}
                </button>
                {knockout.can_undo && (
                  <button className="btn secondary" disabled={roundBusy} onClick={onUndo}>
                    Undo latest draw
                  </button>
                )}
              </span>
            )}
          </div>
        )}

        {hasFixtures && (
          <FixtureList
            fixtures={fixtures}
            canEnter={can.has("result.enter")}
            onFixtureChanged={onFixtureChanged}
          />
        )}
      </div>
    </section>
  );
}