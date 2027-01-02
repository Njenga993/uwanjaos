import { useState } from "react";

import { enterCompetition, withdrawEntry } from "../../api/club";
import { ErrorList } from "../../components/Alerts";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { formatDate, formatFee, kes } from "../../utils/format";
import PayEntry from "./PayEntry";

export default function ClubEntries({ club, openCompetitions, canEnter, onChanged }) {
  const [busyKey, setBusyKey] = useState(null);
  const [errors, setErrors] = useState([]);

  const enteredIds = new Set(club.entries.map((e) => e.competition.id));
  const available = openCompetitions.filter((c) => !enteredIds.has(c.id));

  async function run(key, action) {
    setBusyKey(key);
    setErrors([]);
    try {
      const res = await action();
      if (res.status >= 200 && res.status < 300) onChanged();
      else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusyKey(null);
  }

  function onWithdraw(entry) {
    if (!window.confirm(`Withdraw from ${entry.competition.name}?`)) return;
    run(`w${entry.id}`, () => withdrawEntry(club.id, entry.id));
  }

  return (
    <>
      <div className="panel">
        <h2>Your entries</h2>
        <ErrorList messages={errors} />
        {club.entries.length === 0 ? (
          <p className="muted">Your club has not entered any competition yet.</p>
        ) : (
          <ul className="entry-list">
            {club.entries.map((entry) => (
              <li key={entry.id} className="entry-row">
                <div>
                  <strong>{entry.competition.name}</strong>
                  <span className="muted block">
                    {entry.competition.organisation} | Starts{" "}
                    {formatDate(entry.competition.starts_on)} | Entry:{" "}
                    {formatFee(entry.competition.entry_fee_cents, entry.competition.currency)}
                  </span>
                  {entry.fee?.allow_instalments && entry.payment_status !== "paid" && (
                    <span className="muted block">
                      Instalments allowed. Balance {kes(entry.fee.balance_cents)} due by{" "}
                      {formatDate(entry.fee.balance_due_on)}.
                    </span>
                  )}
                </div>
                <div className="entry-actions">
                  <span
                    className={`chip ${
                      entry.status === "pending" ? "warn" : entry.status === "rejected" ? "bad" : "good"
                    }`}
                  >
                    {entry.status_label}
                  </span>
                  {entry.payment_status && entry.payment_status !== "free" && (
                    <span className={`chip ${entry.payment_status === "paid" ? "good" : "warn"}`}>
                      {entry.payment_status === "paid"
                        ? "Fee paid"
                        : entry.payment_status === "pending"
                        ? "Awaiting payment"
                        : entry.payment_status === "part_paid"
                        ? `Part paid: ${kes(entry.fee?.paid_cents)} of ${kes(entry.fee?.fee_cents)}`
                        : "Fee unpaid"}
                    </span>
                  )}
                  {entry.fee?.overdue && <span className="chip bad">Overdue</span>}
                  {canEnter && entry.can_withdraw && (
                    <button
                      className="btn small secondary"
                      disabled={busyKey === `w${entry.id}`}
                      onClick={() => onWithdraw(entry)}
                    >
                      Withdraw
                    </button>
                  )}
                </div>
                {canEnter && entry.status !== "rejected" && entry.payment_status !== "free" && (
                  <div className="entry-pay">
                    <PayEntry clubId={club.id} entry={entry} onPaid={onChanged} />
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="panel">
        <h2>Competitions open for entry</h2>
        {available.length === 0 ? (
          <p className="muted">No competitions are taking entries right now.</p>
        ) : (
          <ul className="entry-list">
            {available.map((c) => (
              <li key={c.id} className="entry-row">
                <div>
                  <strong>{c.name}</strong>
                  <span className="muted block">
                    {c.organisation.name}
                    {c.league ? ` | ${c.league}` : ""} | Starts {formatDate(c.starts_on)}
                  </span>
                  <span className="muted block">
                    Entry fee: {formatFee(c.entry_fee_cents, c.currency)}
                    {c.entry_fee_cents > 0 && " (paid by M-Pesa from your entries list)"}
                  </span>
                  {c.allow_instalments && (
                    <span className="muted block">
                      Pay in instalments: at least {c.min_deposit_percent}% first, the rest by{" "}
                      {formatDate(c.balance_due_on)}.
                    </span>
                  )}
                </div>
                {canEnter && (
                  <button
                    className="btn small"
                    disabled={busyKey === `e${c.id}`}
                    onClick={() => run(`e${c.id}`, () => enterCompetition(club.id, c.id))}
                  >
                    {busyKey === `e${c.id}` ? "Entering..." : "Enter"}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
