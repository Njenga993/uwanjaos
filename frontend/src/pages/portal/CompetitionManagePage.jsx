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
import PageHeader, { Stats } from "../../components/PageHeader";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { formatDate, formatFee } from "../../utils/format";
import CompetitionOfficials from "./CompetitionOfficials";
import CompetitionSettings from "./CompetitionSettings";
import EntriesTable from "./EntriesTable";
import FixtureList from "./FixtureList";
import GroupTables from "./GroupTables";
import MatchIssues from "./MatchIssues";
import PlayerRegistrations from "./PlayerRegistrations";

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
  const [tab, setTab] = useState(null); // null = pick a sensible default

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

  // A saved result replaces one fixture in the list. In a cup or groups
  // competition the result also changes the tables and whether the next round
  // can be drawn, so refresh the summary.
  function onFixtureChanged(updated) {
    setFixtures((current) => current.map((f) => (f.id === updated.id ? updated : f)));
    if (competition?.format !== "league") load();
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
  const isLeague = competition.format === "league";
  const isGroups = competition.format === "groups_knockout";
  const hasKnockout = !isLeague; // cups and groups competitions both end in a knockout
  const knockout = competition.knockout;
  const inGroupPhase = isGroups && knockout?.phase === "groups";
  const approved = competition.teams.filter((t) => t.status === "approved").length;
  const played = fixtures.filter((f) => f.status === "played").length;

  const pendingTeams = competition.teams.filter((t) => t.status === "pending").length;
  const showPlayers = isLeague && can.has("entry.review");
  const showSettings = can.has("competition.manage");
  const tabs = [
    ["fixtures", isGroups || hasKnockout ? "Draw & fixtures" : "Fixtures"],
    ["entries", "Club entries"],
    ...(showPlayers ? [["players", "Player registrations"]] : []),
    ...(showSettings && hasFixtures ? [["officials", "Match officials"], ["issues", "Match issues"]] : []),
    ...(showSettings ? [["settings", "Settings"]] : []),
  ];
  const openIssues = fixtures.filter((f) => f.abandonment?.open).length;
  const active = tabs.some(([k]) => k === tab) ? tab : hasFixtures ? "fixtures" : "entries";

  return (
    <>
      <PageHeader
        back={{ to: `/portal/org/${orgSlug}`, label: competition.organisation.name }}
        eyebrow="Competition"
        title={competition.name}
        meta={[
          [competition.league?.name, competition.season?.name, competition.admin_unit?.name]
            .filter(Boolean)
            .join(" - ") || "Organisation level",
          competition.format_label,
          `Starts ${formatDate(competition.starts_on)}`,
          `Entry: ${formatFee(competition.entry_fee_cents, competition.currency)}`,
          competition.allow_instalments &&
            `Instalments: ${competition.min_deposit_percent}% first, balance by ${formatDate(competition.balance_due_on)}`,
        ]}
        actions={
          <Link
            className="btn secondary"
            to={`/competitions/${competition.id}/${isLeague ? "standings" : "results"}`}
          >
            View public page
          </Link>
        }
      />

      <Stats
        items={[
          { label: "Clubs approved", value: approved },
          {
            label: "Awaiting review",
            value: pendingTeams,
            tone: pendingTeams > 0 ? "warn" : "",
            note: pendingTeams > 0 ? "See Club entries" : "All caught up",
          },
          { label: "Matches played", value: `${played}/${fixtures.length}` },
          knockout?.champion
            ? { label: "Champions", value: knockout.champion.name, tone: "good" }
            : { label: "Format", value: isLeague ? "League" : isGroups ? "Groups + KO" : "Cup" },
        ]}
      />

      <div className="tabs" role="tablist" aria-label="Competition sections">
        {tabs.map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={active === key}
            className={`tab ${active === key ? "active" : ""}`}
            onClick={() => setTab(key)}
          >
            {label}
            {key === "entries" && pendingTeams > 0 && <span className="count">{pendingTeams}</span>}
            {key === "issues" && openIssues > 0 && <span className="count">{openIssues}</span>}
          </button>
        ))}
      </div>

      {active === "settings" && showSettings && (
        <CompetitionSettings
          competition={competition}
          hasEntries={competition.teams.length > 0}
          onSaved={load}
        />
      )}

      {active === "entries" && (
        <EntriesTable
          teams={competition.teams}
          canReview={can.has("entry.review")}
          locked={hasFixtures}
          onChanged={load}
        />
      )}

      {active === "officials" && showSettings && (
        <CompetitionOfficials
          orgSlug={orgSlug}
          competition={competition}
          fixtures={fixtures}
          onChanged={load}
        />
      )}

      {active === "issues" && showSettings && (
        <MatchIssues competitionId={competitionId} onChanged={load} />
      )}

      {active === "players" && showPlayers && <PlayerRegistrations competitionId={competitionId} />}

      {active === "fixtures" && (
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
              {isGroups
                ? `No draw yet. The approved clubs (${approved} approved, at least 6 needed) are drawn at random into groups of 3 to 5. Every club plays the others in its group once, and the top 2 of each group go through to a knockout. Entries lock after the draw.`
                : hasKnockout
                  ? `No draw yet. The first round is drawn at random from the approved clubs (${approved} approved), and then entries are locked. If the number of clubs is not a power of two, some clubs get a bye.`
                  : `No fixtures yet. Fixtures are generated once, from the approved clubs (${approved} approved), and then entries are locked.`}
            </p>
            <ErrorList messages={genErrors} />
            {can.has("competition.manage") && (
              <button className="btn" onClick={onGenerate} disabled={generating || approved < (isGroups ? 6 : 2)}>
                {generating
                  ? "Generating..."
                  : isGroups
                    ? "Draw groups"
                    : hasKnockout
                      ? "Draw first round"
                      : "Generate fixtures"}
              </button>
            )}
            {can.has("competition.manage") && approved < (isGroups ? 6 : 2) && (
              <p className="hint">
                Approve at least {isGroups ? "six" : "two"} clubs first.
              </p>
            )}
          </>
        )}

        {hasKnockout && knockout?.champion && (
          <p className="notice success" role="status">
            Champions: <strong>{knockout.champion.name}</strong>
          </p>
        )}

        {hasKnockout && knockout && !knockout.champion && (
          <div className="round-actions">
            <ErrorList messages={roundErrors} />
            {inGroupPhase ? (
              knockout.can_draw_next ? (
                <p className="muted">
                  The group stage is complete. Group winners are seeded against runners-up.
                </p>
              ) : (
                <p className="muted">
                  Group stage in progress. Every group match needs a result before the knockout
                  can be drawn.
                </p>
              )
            ) : knockout.can_draw_next ? (
              <p className="muted">Round {knockout.current_round} is complete.</p>
            ) : (
              <p className="muted">
                Round {knockout.current_round} in progress. Every match needs a winner
                (level scores need a penalty shoot-out) before the next round can be drawn.
              </p>
            )}
            {knockout.cut_tie && inGroupPhase && (
              <p className="notice info">
                A group has clubs level on every tie-break at the qualification line. Entry order
                decided it. Check the tables below before drawing.
              </p>
            )}
            {can.has("competition.manage") && (
              <span className="button-row">
                <button
                  className="btn"
                  disabled={roundBusy || !knockout.can_draw_next}
                  onClick={() => runRoundAction(() => drawNextRound(competitionId))}
                >
                  {roundBusy ? "Working..." : inGroupPhase ? "Draw knockout stage" : "Draw next round"}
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

        {isGroups && <GroupTables groups={competition.groups} />}

        {hasFixtures && (
          <FixtureList
            fixtures={fixtures}
            canEnter={can.has("result.enter")}
            onFixtureChanged={onFixtureChanged}
          />
        )}
      </div>
      )}
    </>
  );
}
