import { useState } from "react";

import { updateClub } from "../../api/club";
import { ErrorList } from "../../components/Alerts";
import Field from "../../components/Field";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

export default function ClubDetailsForm({ club, counties, canEdit, onSaved }) {
  const [name, setName] = useState(club.name);
  const [county, setCounty] = useState(club.county);
  const [venue, setVenue] = useState(club.home_venue);
  const [errors, setErrors] = useState([]);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setErrors([]);
    setSaved(false);

    // A verified club's name and county are locked, so only send what may change.
    const body = { home_venue: venue.trim() };
    if (!club.is_verified) {
      body.name = name.trim();
      body.county = county;
    }

    try {
      const res = await updateClub(club.id, body);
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
      <h2>Club details</h2>
      <ErrorList messages={errors} />
      {saved && <p className="notice success" role="status">Saved.</p>}

      <Field
        id="cd-name"
        label="Club name"
        value={name}
        onChange={(e) => setName(e.target.value)}
        disabled={!canEdit || club.is_verified}
        hint={club.is_verified ? "Verified clubs can only be renamed by UwanjaOS support." : undefined}
      />

      <div className="field">
        <label htmlFor="cd-county">County</label>
        <select
          id="cd-county"
          value={county}
          onChange={(e) => setCounty(e.target.value)}
          disabled={!canEdit || club.is_verified}
        >
          {counties.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      <Field
        id="cd-venue"
        label="Home venue"
        value={venue}
        onChange={(e) => setVenue(e.target.value)}
        disabled={!canEdit}
      />

      {canEdit && (
        <button className="btn" type="submit" disabled={busy || !name.trim()}>
          {busy ? "Saving..." : "Save details"}
        </button>
      )}
    </form>
  );
}