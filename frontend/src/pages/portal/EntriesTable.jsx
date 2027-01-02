import { useState } from "react";

import { reviewTeam } from "../../api/organiser";
import { ErrorList } from "../../components/Alerts";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { kes } from "../../utils/format";

export default function EntriesTable({ teams, canReview, locked, onChanged }) {
  const [busyId, setBusyId] = useState(null);
  const [errors, setErrors] = useState([]);

  async function review(teamId, status) {
    setBusyId(teamId);
    setErrors([]);
    try {
      const res = await reviewTeam(teamId, status);
      if (res.status === 200) onChanged();
      else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusyId(null);
  }

  return (
    <div className="panel">
      <h2>Club entries</h2>
      <ErrorList messages={errors} />
      {locked && canReview && (
        <p className="hint">Fixtures exist, so entries can no longer change.</p>
      )}

      {teams.length === 0 ? (
        <p className="muted">No clubs have entered yet.</p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Club</th>
              <th>County</th>
              <th>Status</th>
              <th>Entry fee</th>
              {canReview && <th aria-label="Actions" />}
            </tr>
          </thead>
          <tbody>
            {teams.map((t) => (
              <tr key={t.id}>
                <td>
                  {t.club.name}
                  {!t.club.is_verified && <span className="chip warn spaced">Unverified</span>}
                </td>
                <td>{t.club.county || "-"}</td>
                <td>
                  <span className={`chip ${t.status === "pending" ? "warn" : t.status === "rejected" ? "bad" : ""}`}>
                    {t.status_label}
                  </span>
                </td>
                <td>
                  {t.payment_status === "free" ? (
                    <span className="muted">No fee</span>
                  ) : (
                    <>
                      <span className={`chip ${t.payment_status === "paid" ? "good" : "warn"}`}>
                        {t.payment_status === "paid"
                          ? "Paid"
                          : t.payment_status === "pending"
                          ? "Awaiting payment"
                          : t.payment_status === "part_paid"
                          ? "Part paid"
                          : "Unpaid"}
                      </span>
                      {t.fee?.overdue && <span className="chip bad spaced">Overdue</span>}
                      {t.fee && t.payment_status !== "paid" && t.fee.paid_cents > 0 && (
                        <span className="muted block">
                          {kes(t.fee.paid_cents)} of {kes(t.fee.fee_cents)}, {kes(t.fee.balance_cents)} left
                        </span>
                      )}
                    </>
                  )}
                </td>
                {canReview && (
                  <td className="actions">
                    <button
                      className="btn small"
                      disabled={locked || busyId === t.id || t.status === "approved"}
                      onClick={() => review(t.id, "approved")}
                    >
                      Approve
                    </button>
                    <button
                      className="btn small secondary"
                      disabled={locked || busyId === t.id || t.status === "rejected"}
                      onClick={() => review(t.id, "rejected")}
                    >
                      Reject
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
