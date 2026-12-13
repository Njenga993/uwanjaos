import { useCallback, useEffect, useState } from "react";

import { getEntryPayment, payEntry, simulatePayment } from "../../api/club";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

// Pay a competition's entry fee by M-Pesa. Sends an STK push to the phone
// and polls until Safaricom reports the result.
export default function PayEntry({ clubId, entry, onPaid }) {
  const [info, setInfo] = useState(null);
  const [phone, setPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);

  const load = useCallback(async () => {
    try {
      const res = await getEntryPayment(clubId, entry.id);
      if (res.status === 200) {
        setInfo(res.data);
        if (res.data.payment_status === "paid") onPaid?.();
      }
    } catch {
      /* the next poll will try again */
    }
  }, [clubId, entry.id, onPaid]);

  useEffect(() => {
    load();
  }, [load]);

  const status = info?.payment_status ?? entry.payment_status;
  useEffect(() => {
    if (status !== "pending") return undefined;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [status, load]);

  async function send(e) {
    e.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      const res = await payEntry(clubId, entry.id, phone);
      if (res.status === 201) setInfo(res.data);
      else setProblem(errorMessages(res).join(" "));
    } catch {
      setProblem(NETWORK_MESSAGE);
    }
    setBusy(false);
  }

  async function simulate(success) {
    const pending = info?.payments.find((p) => p.status === "pending");
    if (!pending) return;
    setBusy(true);
    const res = await simulatePayment(clubId, entry.id, pending.id, success);
    if (res.status === 200) setInfo(res.data);
    else setProblem(errorMessages(res).join(" "));
    setBusy(false);
  }

  if (status === "free") return null;
  const last = info?.payments?.[0];

  if (status === "paid") {
    const paid = info?.payments.find((p) => p.status === "paid");
    return (
      <p className="hint">
        Entry fee paid{paid?.receipt ? ` (M-Pesa receipt ${paid.receipt})` : ""}.
      </p>
    );
  }

  return (
    <div className="pay-entry">
      {status === "pending" ? (
        <>
          <p className="hint">
            A payment prompt was sent to {last?.phone}. Enter your M-Pesa PIN on the phone to pay KES{" "}
            {info?.fee_kes}. This page updates by itself.
          </p>
          {info?.simulated && (
            <span className="button-row">
              <button className="btn small" disabled={busy} onClick={() => simulate(true)}>
                Demo: phone approved
              </button>
              <button className="btn small secondary" disabled={busy} onClick={() => simulate(false)}>
                Demo: phone declined
              </button>
            </span>
          )}
        </>
      ) : (
        <form onSubmit={send} className="pay-form">
          {last && last.status !== "pending" && (
            <p className="field-error">Last attempt: {last.status_label}. {last.message}</p>
          )}
          <label>
            M-Pesa number
            <input
              type="tel"
              inputMode="tel"
              placeholder="0712345678"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              required
            />
          </label>
          <button className="btn small" type="submit" disabled={busy}>
            {busy ? "Sending..." : `Pay KES ${info?.fee_kes ?? ""} by M-Pesa`}
          </button>
        </form>
      )}
      {problem && <p className="field-error" role="alert">{problem}</p>}
    </div>
  );
}
