import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { getCounties, registerClub, uploadCrest } from "../../api/club";
import { useAuth } from "../../auth/useAuth";
import { ErrorList } from "../../components/Alerts";
import Field from "../../components/Field";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

export default function RegisterClubPage() {
  const { refresh } = useAuth();
  const navigate = useNavigate();

  const [counties, setCounties] = useState([]);
  const [name, setName] = useState("");
  const [county, setCounty] = useState("");
  const [venue, setVenue] = useState("");
  const [crest, setCrest] = useState(null);
  const [errors, setErrors] = useState([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let ignore = false;
    getCounties()
      .then((res) => !ignore && res.status === 200 && setCounties(res.data))
      .catch(() => {});
    return () => {
      ignore = true;
    };
  }, []);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setErrors([]);
    try {
      const res = await registerClub({
        name: name.trim(),
        county,
        home_venue: venue.trim(),
      });
      if (res.status === 201) {
        if (crest) {
          // The crest is optional: if it fails the club still exists, and it
          // can be added later under Club details.
          try {
            await uploadCrest(res.data.id, crest);
          } catch {
            /* ignore */
          }
        }
        await refresh(); // so the new club shows up among your workspaces
        navigate(`/portal/team/${res.data.id}`);
        return;
      }
      setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusy(false);
  }

  return (
    <section className="narrow">
      <h1>Register your club</h1>
      <p className="muted">
        You become the club admin. UwanjaOS verifies clubs over time, and
        organisers approve each club's entry into their competitions.
      </p>

      <form className="panel" onSubmit={onSubmit} noValidate>
        <ErrorList messages={errors} />
        <Field
          id="club-name"
          label="Club name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />

        <div className="field">
          <label htmlFor="club-county">County</label>
          <select id="club-county" value={county} onChange={(e) => setCounty(e.target.value)}>
            <option value="">Choose a county</option>
            {counties.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <Field
          id="club-venue"
          label="Home venue (optional)"
          value={venue}
          onChange={(e) => setVenue(e.target.value)}
          hint="Used as the venue for your home fixtures."
        />

        <div className="field">
          <label htmlFor="club-crest">Club crest (optional)</label>
          <input
            id="club-crest"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            onChange={(e) => setCrest(e.target.files?.[0] ?? null)}
          />
          <p className="hint">PNG, JPEG or WebP, under 2 MB. You can add or change it later.</p>
        </div>

        <button className="btn" type="submit" disabled={busy || !name.trim() || !county}>
          {busy ? "Registering..." : "Register club"}
        </button>
      </form>
    </section>
  );
}