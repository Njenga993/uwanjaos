import { useCallback, useEffect, useRef, useState } from "react";

import { checkEntryPayment, getEntryPayment, payEntry, simulatePayment } from "../../api/club";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import { formatDate } from "../../utils/format";

// The server answers some failures on purpose (M-Pesa not set up, Safaricom not
// answering) with a 5xx and a plain message. Show that message; only a reply
// with no message at all means the server could not be reached.
const failureText = (err) => err?.response?.data?.detail || NETWORK_MESSAGE;

// Pay a competition's entry fee by M-Pesa. Sends an STK push to the phone
// and polls until Safaricom reports the result. When the competition allows
// instalments the club picks how much to pay now (at least the minimum shown).
export default function PayEntry({ clubId, entry, onPaid }) {
  const [info, setInfo] = useState(null);
  const [phone, setPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);
  const [note, setNote] = useState(null);
  const [amount, setAmount] = useState("");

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

  // A prompt that has been answered (paid, or part paid) changes the totals on the page around us.
  const before = useRef(status);
  useEffect(() => {
    if (before.current === "pending" && status !== "pending") onPaid?.();
    before.current = status;
  }, [status, onPaid]);

  useEffect(() => {
    if (status !== "pending") return undefined;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [status, load]);

  // Safaricom reports a payment only once. If we missed it (the server was asleep
  // or restarting), this asks Safaricom directly. Runs by itself while waiting, and
  // from the button.
  const check = useCallback(
    async (manual) => {
      if (manual) {
        setBusy(true);
        setProblem(null);
        setNote(null);
      }
      try {
        const res = await checkEntryPayment(clubId, entry.id);
        if (res.status === 200) {
          setInfo(res.data);
          if (res.data.payment_status === "paid") onPaid?.();
          else if (manual && res.data.payment_status === "pending") {
            setNote("Still waiting for the PIN to be entered on the phone.");
          }
        } else if (manual) {
          setProblem(errorMessages(res).join(" "));
        }
      } catch (err) {
        if (manual) setProblem(failureText(err));
      }
      if (manual) setBusy(false);
    },
    [clubId, entry.id, onPaid]
  );

  const startedAt = info?.payments?.[0]?.created_at;
  useEffect(() => {
    if (status !== "pending" || !startedAt) return undefined;
    const timer = setInterval(() => {
      if (Date.now() - new Date(startedAt).getTime() > 30000) check(false);
    }, 15000);
    return () => clearInterval(timer);
  }, [status, startedAt, check]);

  async function send(e) {
    e.preventDefault();
    setProblem(null);
    let shillings;
    if (instalments) {
      shillings = Number(amountText);
      if (!Number.isInteger(shillings) || shillings < minPay || shillings > balance) {
        setProblem(
          minPay === balance
            ? `Pay the balance of KES ${balance}.`
            : `Enter a whole number of shillings from ${minPay} to ${balance}.`
        );
        return;
      }
    }
    setBusy(true);
    try {
      const res = await payEntry(clubId, entry.id, phone, shillings);
      if (res.status === 201) setInfo(res.data);
      else setProblem(errorMessages(res).join(" "));
    } catch (err) {
      setProblem(failureText(err));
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
  const instalments = Boolean(info?.allow_instalments);
  const balance = info?.balance_kes ?? 0;
  const minPay = info?.min_payment_kes ?? balance;
  const amountText = amount === "" ? String(balance) : amount;
  const due = info?.balance_due_on;

  if (status === "paid") {
    const receipts = (info?.payments ?? []).filter((p) => p.status === "paid" && p.receipt).map((p) => p.receipt);
    return (
      <p className="hint">
        Entry fee paid in full
        {receipts.length ? ` (M-Pesa ${receipts.length > 1 ? "receipts" : "receipt"} ${receipts.reverse().join(", ")})` : ""}.
      </p>
    );
  }

  return (
    <div className="pay-entry">
      {status === "pending" ? (
        <>
          <p className="hint">
            A payment prompt was sent to {last?.phone}. Enter your M-Pesa PIN on the phone to pay KES{" "}
            {last?.amount_kes}. This page updates by itself.
          </p>
          <button className="btn small secondary" type="button" disabled={busy} onClick={() => check(true)}>
            {busy ? "Checking..." : "Check payment status"}
          </button>
          {note && <p className="hint">{note}</p>}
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
          {instalments && (
            <div className="pay-summary">
              <p>
                Paid <strong>KES {info?.paid_kes ?? 0}</strong> of KES {info?.fee_kes}. Balance{" "}
                <strong>KES {balance}</strong>
                {due ? `, due by ${formatDate(due)}` : ""}.
              </p>
              {info?.overdue && (
                <p className="field-error" role="alert">
                  The balance was due on {formatDate(due)}. Please pay it as soon as you can.
                </p>
              )}
            </div>
          )}
          {last && (last.status === "failed" || last.status === "cancelled") && (
            <p className="field-error">Last attempt: {last.status_label}. {last.message}</p>
          )}
          {instalments && minPay < balance && (
            <div className="pay-amount">
              <label>
                Amount to pay now (KES)
                <input
                  type="number"
                  inputMode="numeric"
                  min={minPay}
                  max={balance}
                  step="1"
                  value={amountText}
                  onChange={(e) => setAmount(e.target.value)}
                  required
                />
              </label>
              <span className="button-row">
                <button type="button" className="btn small secondary" onClick={() => setAmount(String(minPay))}>
                  Pay the minimum (KES {minPay})
                </button>
                <button type="button" className="btn small secondary" onClick={() => setAmount(String(balance))}>
                  Pay the full balance (KES {balance})
                </button>
              </span>
            </div>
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
            {busy ? "Sending..." : `Pay KES ${instalments ? amountText : info?.balance_kes ?? info?.fee_kes ?? ""} by M-Pesa`}
          </button>
        </form>
      )}
      {problem && <p className="field-error" role="alert">{problem}</p>}
    </div>
  );
}
