import { useEffect, useState } from "react";

import { createCompetition, getSeasons } from "../../api/organiser";
import { ErrorList } from "../../components/Alerts";
import Field from "../../components/Field";
import { centsFromKes } from "../../utils/format";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";
import InstalmentFields from "./InstalmentFields";
import { instalmentsBody, NO_INSTALMENTS } from "./instalments";

export default function NewCompetitionForm({ slug, onCreated, onCancel }) {
  const [options, setOptions] = useState(null); // { seasons, allow_no_season }
  const [loadError, setLoadError] = useState(false);

  const [name, setName] = useState("");
  const [format, setFormat] = useState("league");
  const [season, setSeason] = useState("");
  const [startsOn, setStartsOn] = useState("");
  const [fee, setFee] = useState("0");
  const [entriesOpen, setEntriesOpen] = useState(false);
  const [instalments, setInstalments] = useState(NO_INSTALMENTS);
  const [errors, setErrors] = useState([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let ignore = false;
    getSeasons(slug)
      .then((res) => {
        if (ignore) return;
        if (res.status !== 200) return setLoadError(true);
        setOptions(res.data);
        // If an organisation-level competition is not allowed, preselect a season.
        if (!res.data.allow_no_season && res.data.seasons.length) {
          setSeason(String(res.data.seasons[0].id));
        }
      })
      .catch(() => !ignore && setLoadError(true));
    return () => {
      ignore = true;
    };
  }, [slug]);

  async function onSubmit(event) {
    event.preventDefault();
    const cents = centsFromKes(fee);
    if (Number.isNaN(cents)) {
      setErrors(["Entry fee: enter a whole number of shillings, like 500."]);
      return;
    }

    const extra = instalmentsBody(instalments, cents);
    if (extra.error) {
      setErrors([extra.error]);
      return;
    }

    setBusy(true);
    setErrors([]);
    try {
      const res = await createCompetition(slug, {
        ...extra.body,
        name: name.trim(),
        format: format,
        season: season ? Number(season) : null,
        starts_on: startsOn || null,
        entry_fee_cents: cents,
        entries_open: entriesOpen,
      });
      if (res.status === 201) onCreated(res.data);
      else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusy(false);
  }

  if (loadError) return <p className="notice error">Could not load the form. Try again.</p>;
  if (!options) return <p className="muted">Loading...</p>;

  const nothingAllowed = !options.allow_no_season && options.seasons.length === 0;
  if (nothingAllowed) {
    return (
      <p className="notice info">
        Your role does not allow creating competitions in this organisation.
      </p>
    );
  }

  return (
    <form className="panel" onSubmit={onSubmit} noValidate>
      <h2>New competition</h2>
      <ErrorList messages={errors} />

      <Field
        id="comp-name"
        label="Name"
        value={name}
        onChange={(e) => setName(e.target.value)}
        required
      />

      <div className="field">
        <label htmlFor="comp-format">Format</label>
        <select id="comp-format" value={format} onChange={(e) => setFormat(e.target.value)}>
          <option value="league">League (every club plays every other, home and away)</option>
          <option value="cup">Knockout cup (lose and you are out)</option>
          <option value="groups_knockout">Groups, then knockout (needs 6 or more clubs)</option>
        </select>
        <p className="hint">The format cannot be changed after the competition is created.</p>
      </div>

      <div className="field">
        <label htmlFor="comp-season">Season</label>
        <select
          id="comp-season"
          value={season}
          onChange={(e) => setSeason(e.target.value)}
        >
          {options.allow_no_season && <option value="">No season (organisation level)</option>}
          {options.seasons.map((s) => (
            <option key={s.id} value={s.id}>
              {s.league} - {s.name}
              {s.admin_unit ? ` (${s.admin_unit})` : ""}
            </option>
          ))}
        </select>
        <p className="hint">
          The season decides which part of the hierarchy runs this competition.
        </p>
      </div>

      <Field
        id="comp-start"
        label="Start date"
        type="date"
        value={startsOn}
        onChange={(e) => setStartsOn(e.target.value)}
        hint="The first round is played on the first Saturday on or after this date."
      />
      <Field
        id="comp-fee"
        label="Entry fee per club (KES)"
        inputMode="decimal"
        value={fee}
        onChange={(e) => setFee(e.target.value)}
        hint="Whole shillings. 0 means free. The fee is locked once clubs have entered."
      />

      {centsFromKes(fee) > 0 && (
        <InstalmentFields value={instalments} onChange={setInstalments} feeCents={centsFromKes(fee)} />
      )}

      <label className="check">
        <input
          type="checkbox"
          checked={entriesOpen}
          onChange={(e) => setEntriesOpen(e.target.checked)}
        />
        Open for club entries now
      </label>



      <div className="button-row">
        <button className="btn" type="submit" disabled={busy || !name.trim()}>
          {busy ? "Creating..." : "Create competition"}
        </button>
        <button className="btn secondary" type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}