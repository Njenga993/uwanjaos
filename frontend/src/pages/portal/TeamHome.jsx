import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { getClub, getCounties, listOpenCompetitions } from "../../api/club";
import NoAccess from "../../components/NoAccess";
import ClubDetailsForm from "./ClubDetailsForm";
import ClubEntries from "./ClubEntries";
import ClubPlayers from "./ClubPlayers";
import ClubSquad from "./ClubSquad";

export default function TeamHome() {
  const { clubId } = useParams();

  // "loading" | "ready" | "denied" | "error"
  const [phase, setPhase] = useState("loading");
  const [club, setClub] = useState(null);
  const [counties, setCounties] = useState([]);
  const [openCompetitions, setOpenCompetitions] = useState([]);

  const load = useCallback(async () => {
    try {
      const [clubRes, countyRes, openRes] = await Promise.all([
        getClub(clubId),
        getCounties(),
        listOpenCompetitions(),
      ]);
      if (clubRes.status !== 200) return setPhase("denied");
      setClub(clubRes.data);
      setCounties(countyRes.status === 200 ? countyRes.data : []);
      setOpenCompetitions(openRes.status === 200 ? openRes.data : []);
      setPhase("ready");
    } catch {
      setPhase("error");
    }
  }, [clubId]);

  useEffect(() => {
    setPhase("loading");
    load();
  }, [load]);

  if (phase === "loading") return <p className="muted">Loading...</p>;
  if (phase === "denied") return <NoAccess />;
  if (phase === "error") return <p className="notice error">Could not reach the server.</p>;

  const can = new Set(club.can);

  return (
    <section>
      <p className="workspace-kind">Team portal</p>
      <h1>
        {club.name}{" "}
        {club.is_verified ? (
          <span className="chip good">Verified</span>
        ) : (
          <span className="chip warn">Not yet verified</span>
        )}
      </h1>
      <p className="muted">{club.county} County</p>

      <ClubEntries
        club={club}
        openCompetitions={openCompetitions}
        canEnter={can.has("entry.apply")}
        onChanged={load}
      />

      <ClubPlayers club={club} canEdit={can.has("squad.manage")} />
      <ClubSquad club={club} canEdit={can.has("squad.manage")} />

      <ClubDetailsForm
        club={club}
        counties={counties}
        canEdit={can.has("club.manage")}
        onSaved={load}
      />
    </section>
  );
}