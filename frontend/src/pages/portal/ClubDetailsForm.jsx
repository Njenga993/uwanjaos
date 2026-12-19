import { useRef, useState } from "react";

import { deleteCrest, updateClub, uploadCrest } from "../../api/club";
import { ErrorList } from "../../components/Alerts";
import Crest from "../../components/Crest";
import Field from "../../components/Field";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

export default function ClubDetailsForm({ club, counties, canEdit, onSaved }) {
  const [name, setName] = useState(club.name);
  const [county, setCounty] = useState(club.county);
  const [venue, setVenue] = useState(club.home_venue);
  const [errors, setErrors] = useState([]);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [crestBusy, setCrestBusy] = useState(false);
  const [crestMessage, setCrestMessage] = useState(null); // { ok, text }
  const fileInput = useRef(null);

  async function changeCrest(action, okText) {
    setCrestBusy(true);
    setCrestMessage(null);
    try {
      const res = await action();
      if (res.status >= 200 && res.status < 300) {
        setCrestMessage({ ok: true, text: okText });
        onSaved();
      } else {
        setCrestMessage({ ok: false, text: errorMessages(res).join(" ") });
      }
    } catch {
      setCrestMessage({ ok: false, text: NETWORK_MESSAGE });
    }
    setCrestBusy(false);
    if (fileInput.current) fileInput.current.value = "";
  }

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
    <>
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

    <section className="panel">
      <h2>Club crest</h2>
      <p className="muted">
        Optional. Your crest appears next to your club's name in tables, fixtures and match reports.
      </p>
      <div className="crest-field">
        <Crest src={club.crest} name={club.name} size={84} />
        {canEdit && (
          <div>
            <input
              ref={fileInput}
              id="cd-crest"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              disabled={crestBusy}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) changeCrest(() => uploadCrest(club.id, file), "Crest saved.");
              }}
            />
            <p className="hint">PNG, JPEG or WebP, at least 48 x 48 pixels, under 2 MB. A square image on a clear background works best.</p>
            {club.crest && (
              <button
                type="button"
                className="btn small secondary"
                disabled={crestBusy}
                onClick={() => changeCrest(() => deleteCrest(club.id), "Crest removed.")}
              >
                Remove crest
              </button>
            )}
          </div>
        )}
      </div>
      {crestMessage && (
        <p className={crestMessage.ok ? "notice success" : "field-error"} role={crestMessage.ok ? "status" : "alert"}>
          {crestMessage.text}
        </p>
      )}
    </section>
    </>
  );
}
