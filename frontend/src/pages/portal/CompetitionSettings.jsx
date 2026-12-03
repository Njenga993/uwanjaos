import { useState } from "react";

import { updateCompetition } from "../../api/organiser";
import { ErrorList } from "../../components/Alerts";
import Field from "../../components/Field";
import { centsFromKes, kesFromCents } from "../../utils/format";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

export default function CompetitionSettings({ competition, hasEntries, onSaved }) {
  const [name, setName] = useState(competition.name);
  const [startsOn, setStartsOn] = useState(competition.starts_on ?? "");
  const [fee, setFee] = useState(kesFromCents(competition.entry_fee_cents));
  const [entriesOpen, setEntriesOpen] = useState(competition.entries_open);
  const [errors, setErrors] = useState([]);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    const cents = centsFromKes(fee);
    if (Number.isNaN(cents)) {
      setErrors(["Entry fee: enter a whole number of shillings, like 500."]);
      return;
    }

    setBusy(true);
    setErrors([]);
    setSaved(false);

    const body = {
      name: name.trim(),
      starts_on: startsOn || null,
      entries_open: entriesOpen,
    };
    // Only send the fee when it changed: it is locked once clubs have entered.
    if (cents !== competition.entry_fee_cents) body.entry_fee_cents = cents;

    try {
      const res = await updateCompetition(competition.id, body);
      if (res.status === 200) {
        setSaved(true);
        onSaved();
      } else {
        setErrors(errorMessages(res));
      }
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusy(false);
  }

  return (
    <form className="panel" onSubmit={onSubmit} noValidate>
      <h2>Settings</h2>
      <ErrorList messages={errors} />
      {saved && <p className="notice success" role="status">Saved.</p>}

      <Field id="s-name" label="Name" value={name} onChange={(e) => setName(e.target.value)} />
      <Field
        id="s-start"
        label="Start date"
        type="date"
        value={startsOn}
        onChange={(e) => setStartsOn(e.target.value)}
      />
      <Field
        id="s-fee"
        label="Entry fee per club (KES)"
        inputMode="decimal"
        value={fee}
        onChange={(e) => setFee(e.target.value)}
        disabled={hasEntries}
        hint={
          hasEntries
            ? "Locked because clubs have already entered."
            : "Whole shillings. 0 means free."
        }
      />

      <label className="check">
        <input
          type="checkbox"
          checked={entriesOpen}
          onChange={(e) => setEntriesOpen(e.target.checked)}
        />
        Open for club entries
      </label>

      <button className="btn" type="submit" disabled={busy || !name.trim()}>
        {busy ? "Saving..." : "Save settings"}
      </button>
    </form>
  );
}