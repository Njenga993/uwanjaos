import { useCallback, useEffect, useState } from "react";

import { listRegistrations, reviewRegistration } from "../../api/organiser";
import { ErrorList } from "../../components/Alerts";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

export default function PlayerRegistrations({ competitionId }) {
  const [rows, setRows] = useState([]);
  const [phase, setPhase] = useState("loading");
  const [errors, setErrors] = useState([]);
  const [busyId, setBusyId] = useState(null);

  const load = useCallback(async () => {
    try {
      const res = await listRegistrations(competitionId, "pending");
      if (res.status === 200) {
        setRows(res.data);
        setPhase("ready");
      } else setPhase("error");
    } catch {
      setPhase("error");
    }
  }, [competitionId]);

  useEffect(() => {
    load();
  }, [load]);

  async function review(row, status) {
    let note = "";
    if (status === "rejected") {
      note = window.prompt("Reason for rejecting (the club will see this):", "");
      if (note === null) return;
    }
    setBusyId(row.id);
    setErrors([]);
    try {
      const res = await reviewRegistration(row.id, status, note);
      if (res.status === 200) await load();
      else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusyId(null);
  }

  return (
    <div className="panel">
      <h2>Player registrations</h2>
      <ErrorList messages={errors} />
      {phase === "loading" && <p className="muted">Loading...</p>}
      {phase === "error" && <p className="notice error">Could not load registrations.</p>}
      {phase === "ready" && rows.length === 0 && (
        <p className="muted">No registrations waiting for review.</p>
      )}
      <ul className="player-list">
        {rows.map((row) => (
          <li key={row.id} className="player-row">
            {row.player.photo ? (
              <img className="player-photo" src={row.player.photo} alt={row.player.name} />
            ) : (
              <span className="player-photo" />
            )}
            <div className="player-main">
              <strong>{row.player.name}</strong>
              <span className="muted">
                {" "}
                {row.club.name} | {row.player.age} yrs | {row.player.id_type_label} {row.player.id_number}
              </span>
              {row.flagged && (
                <div>
                  <span className="chip bad">Flagged</span>{" "}
                  This ID is already registered with {row.conflict_club} in this competition. It
                  cannot be approved until that is resolved.
                </div>
              )}
            </div>
            <span className="actions">
              <button
                className="btn small"
                disabled={busyId === row.id || row.flagged}
                onClick={() => review(row, "approved")}
              >
                Approve
              </button>
              <button
                className="btn small secondary"
                disabled={busyId === row.id}
                onClick={() => review(row, "rejected")}
              >
                Reject
              </button>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}