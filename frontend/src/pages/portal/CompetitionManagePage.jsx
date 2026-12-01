import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  generateFixtures,
  getCompetition,
  getFixtures,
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

  // A saved result replaces one fixture in the list.
  function onFixtureChanged(updated) {
    setFixtures((current) => current.map((f) => (f.id === updated.id ? updated : f)));
  }

  if (phase === "loading") return <p className="muted">Loading...</p>;
  if (phase === "denied") return <NoAccess />;
  if (phase === "error") return <p className="notice error">Could not reach the server.</p>;

  const can = new Set(competition.can);
  const hasFixtures = fixtures.length > 0;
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
      <p>
        <Link to={`/competitions/${competition.id}/standings`}>View public standings</Link>
      </p>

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
              No fixtures yet. Fixtures are generated once, from the approved clubs
              ({approved} approved), and then entries are locked.
            </p>
            <ErrorList messages={genErrors} />
            {can.has("competition.manage") && (
              <button className="btn" onClick={onGenerate} disabled={generating || approved < 2}>
                {generating ? "Generating..." : "Generate fixtures"}
              </button>
            )}
            {can.has("competition.manage") && approved < 2 && (
              <p className="hint">Approve at least two clubs first.</p>
            )}
          </>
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