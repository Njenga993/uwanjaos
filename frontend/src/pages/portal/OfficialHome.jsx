import { useCallback, useEffect, useState } from "react";

import { getMyOfficiating } from "../../api/officials";
import NoAccess from "../../components/NoAccess";
import OfficialsLine, { abandonmentText } from "../../components/OfficialsLine";
import PageHeader, { Stats } from "../../components/PageHeader";
import { NETWORK_MESSAGE } from "../../utils/errors";
import { formatKickoff } from "../../utils/format";
import MatchEvents from "./MatchEvents";

function MatchCard({ match, onRecord }) {
  const played = match.status === "played";
  const open = match.abandonment?.open;
  return (
    <li className="fixture-row">
      <div className="fixture-teams">
        <span className="fixture-home">{match.home_team}</span>
        <span className="score-static">
          {played ? `${match.home_goals} - ${match.away_goals}` : "v"}
        </span>
        <span className="fixture-away">{match.away_team}</span>
      </div>
      <div className="fixture-meta">
        <span className="muted">
          {match.competition.name} | {formatKickoff(match.kickoff)}
          {match.venue ? ` | ${match.venue}` : ""}
        </span>
        <span className="button-row">
          <span className="chip good">{match.my_role_label}</span>
          {match.abandonment && (
            <span className={`chip ${open ? "warn" : ""}`}>{abandonmentText(match.abandonment)}</span>
          )}
          {match.can_record && !played && (
            <button className="btn small" onClick={() => onRecord(match)}>
              {open ? "View match" : "Record match"}
            </button>
          )}
        </span>
      </div>
      <OfficialsLine officials={match.officials} />
    </li>
  );
}

// The signed-in official's own page: their appointments.
export default function OfficialHome() {
  const [phase, setPhase] = useState("loading");
  const [data, setData] = useState(null);
  const [recording, setRecording] = useState(null);

  const load = useCallback(async () => {
    try {
      const res = await getMyOfficiating();
      if (res.status !== 200 || res.data.profiles.length === 0) return setPhase("denied");
      setData(res.data);
      setPhase("ready");
    } catch {
      setPhase("error");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (phase === "loading") return <p className="muted center-pad">Loading...</p>;
  if (phase === "denied") return <NoAccess />;
  if (phase === "error") return <p className="notice error">{NETWORK_MESSAGE}</p>;

  const upcoming = data.matches.filter((m) => m.status !== "played");
  const past = data.matches.filter((m) => m.status === "played").reverse();
  const toRecord = upcoming.filter((m) => m.can_record).length;
  const profile = data.profiles[0];

  return (
    <>
      <PageHeader
        eyebrow="Match official"
        title={profile.name}
        meta={[
          profile.kind_label,
          profile.licence_number ? `Licence ${profile.licence_number}` : null,
          profile.organisation.name,
        ]}
      />

      <Stats
        tour="official-stats"
        items={[
          { label: "Upcoming matches", value: upcoming.length },
          { label: "You record", value: toRecord, note: "As centre referee or commissioner" },
          { label: "Matches officiated", value: past.length },
        ]}
      />

      <div className="section-head">
        <h2>Upcoming</h2>
      </div>
      {upcoming.length === 0 ? (
        <div className="empty-inline" data-tour="upcoming">You have no upcoming appointments. Appointments are made by the organiser.</div>
      ) : (
        <ul className="fixture-list" data-tour="upcoming">
          {upcoming.map((m) => (
            <MatchCard key={m.id} match={m} onRecord={setRecording} />
          ))}
        </ul>
      )}

      {past.length > 0 && (
        <>
          <div className="section-head" style={{ marginTop: 28 }}>
            <h2>Played</h2>
          </div>
          <ul className="fixture-list">
            {past.map((m) => (
              <MatchCard key={m.id} match={m} onRecord={setRecording} />
            ))}
          </ul>
        </>
      )}

      {recording && (
        <MatchEvents
          fixture={recording}
          isCup={Boolean(recording.stage)}
          frozen={false}
          onClose={() => {
            setRecording(null);
            load();
          }}
          onFixtureChanged={() => load()}
        />
      )}
    </>
  );
}
