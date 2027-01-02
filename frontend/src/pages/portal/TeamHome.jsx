import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { getClub, getCounties, listOpenCompetitions } from "../../api/club";
import NoAccess from "../../components/NoAccess";
import PageHeader, { Stats } from "../../components/PageHeader";
import ClubDetailsForm from "./ClubDetailsForm";
import ClubEntries from "./ClubEntries";
import ClubPlayers from "./ClubPlayers";
import ClubLineups from "./ClubLineups";
import ClubSquad from "./ClubSquad";

export default function TeamHome() {
  const { clubId } = useParams();

  // "loading" | "ready" | "denied" | "error"
  const [phase, setPhase] = useState("loading");
  const [club, setClub] = useState(null);
  const [counties, setCounties] = useState([]);
  const [openCompetitions, setOpenCompetitions] = useState([]);
  const [tab, setTab] = useState("entries");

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
  const entries = club.entries ?? [];
  const approved = entries.filter((e) => e.status === "approved").length;
  const feesDue = entries.filter(
    (e) => e.status !== "rejected" && e.payment_status && !["free", "paid"].includes(e.payment_status)
  ).length;
  const tabs = [
    ["entries", "Entries"],
    ["players", "Players"],
    ["squads", "Squads"],
    ["lineups", "Lineups"],
    ["club", "Club details"],
  ];

  return (
    <>
      <PageHeader
        eyebrow="Team portal"
        title={club.name}
        badge={
          club.is_verified ? (
            <span className="chip good">Verified</span>
          ) : (
            <span className="chip warn">Not yet verified</span>
          )
        }
        meta={[club.county ? `${club.county} County` : null]}
      />

      <Stats
        tour="team-stats"
        items={[
          { label: "Competition entries", value: entries.length },
          { label: "Approved", value: approved, tone: approved > 0 ? "good" : "" },
          {
            label: "Fees to pay",
            value: feesDue,
            tone: feesDue > 0 ? "warn" : "",
            note: feesDue > 0 ? "Pay by M-Pesa in Entries" : "Nothing due",
          },
          { label: "Open to enter", value: openCompetitions.length },
        ]}
      />

      <div className="tabs" role="tablist" aria-label="Team sections">
        {tabs.map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            data-tour={`tab-${key}`}
            aria-selected={tab === key}
            className={`tab ${tab === key ? "active" : ""}`}
            onClick={() => setTab(key)}
          >
            {label}
            {key === "entries" && feesDue > 0 && <span className="count">{feesDue}</span>}
          </button>
        ))}
      </div>

      {tab === "entries" && (
        <ClubEntries
          club={club}
          openCompetitions={openCompetitions}
          canEnter={can.has("entry.apply")}
          onChanged={load}
        />
      )}
      {tab === "players" && <ClubPlayers club={club} canEdit={can.has("squad.manage")} />}
      {tab === "squads" &&
        (entries.length === 0 ? (
          <div className="empty-inline">Enter a competition first, then you can submit its squad list.</div>
        ) : (
          <ClubSquad club={club} canEdit={can.has("squad.manage")} />
        ))}
      {tab === "lineups" && <ClubLineups club={club} canEdit={can.has("squad.manage")} />}
      {tab === "club" && (
        <ClubDetailsForm
          club={club}
          counties={counties}
          canEdit={can.has("club.manage")}
          onSaved={load}
        />
      )}
    </>
  );
}
