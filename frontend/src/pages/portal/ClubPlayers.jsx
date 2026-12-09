import { useCallback, useEffect, useState } from "react";

import {
  addPlayer,
  deletePlayer,
  listPlayers,
  registerPlayer,
  withdrawRegistration,
} from "../../api/club";
import { ErrorList } from "../../components/Alerts";
import PlayerCard from "./PlayerCard";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

const EMPTY = {
  first_name: "",
  last_name: "",
  date_of_birth: "",
  id_type: "national_id",
  id_number: "",
  position: "",
  phone: "",
};

function ageOf(dateOfBirth) {
  if (!dateOfBirth) return null;
  const born = new Date(dateOfBirth);
  const now = new Date();
  let age = now.getFullYear() - born.getFullYear();
  const beforeBirthday =
    now.getMonth() < born.getMonth() ||
    (now.getMonth() === born.getMonth() && now.getDate() < born.getDate());
  return beforeBirthday ? age - 1 : age;
}

function statusClass(status) {
  if (status === "approved") return "good";
  if (status === "rejected") return "bad";
  return "warn";
}

export default function ClubPlayers({ club, canEdit }) {
  const [players, setPlayers] = useState([]);
  const [phase, setPhase] = useState("loading"); // "loading" | "ready" | "error"
  const [errors, setErrors] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [photo, setPhoto] = useState(null);
  const [saving, setSaving] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [busy, setBusy] = useState(null);
  const [cardFor, setCardFor] = useState(null);

  // League entries are the only ones that take player registration.
  const leagueEntries = (club.entries ?? []).filter(
    (e) => e.status !== "rejected" && e.competition.format === "league"
  );

  const load = useCallback(async () => {
    try {
      const res = await listPlayers(club.id);
      if (res.status === 200) {
        setPlayers(res.data);
        setPhase("ready");
      } else setPhase("error");
    } catch {
      setPhase("error");
    }
  }, [club.id]);

  useEffect(() => {
    load();
  }, [load]);

  const age = ageOf(form.date_of_birth);
  const idHint =
    age === null
      ? "National ID for players 18 and over; birth certificate number for juniors."
      : age < 18
        ? "Under 18: enter the birth certificate number."
        : "18 or over: enter the national ID number.";

  function change(event) {
    const { name, value } = event.target;
    setForm((current) => {
      const next = { ...current, [name]: value };
      if (name === "date_of_birth") {
        const years = ageOf(value);
        if (years !== null) next.id_type = years < 18 ? "birth_certificate" : "national_id";
      }
      return next;
    });
  }

  async function onAdd(event) {
    event.preventDefault();
    setErrors([]);
    if (!photo) return setErrors(["Add a photo of the player."]);
    setSaving(true);
    try {
      const body = new FormData();
      Object.entries(form).forEach(([key, value]) => body.append(key, value));
      body.append("photo", photo);
      const res = await addPlayer(club.id, body);
      if (res.status === 201) {
        setForm(EMPTY);
        setPhoto(null);
        setShowForm(false);
        await load();
      } else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setSaving(false);
  }

  async function act(key, call, confirmText) {
    if (confirmText && !window.confirm(confirmText)) return;
    setBusy(key);
    setErrors([]);
    try {
      const res = await call();
      if (res.status >= 200 && res.status < 300) await load();
      else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusy(null);
  }

  return (
    <div className="panel">
      <div className="section-head">
        <h2>Players</h2>
        {canEdit && (
          <button className="btn small" onClick={() => setShowForm((open) => !open)}>
            {showForm ? "Close" : "Add player"}
          </button>
        )}
      </div>

      <ErrorList messages={errors} />

      {showForm && (
        <form className="player-form" onSubmit={onAdd} encType="multipart/form-data">
          <div className="field">
            <label htmlFor="p-first">First name</label>
            <input id="p-first" name="first_name" value={form.first_name} onChange={change} required />
          </div>
          <div className="field">
            <label htmlFor="p-last">Last name</label>
            <input id="p-last" name="last_name" value={form.last_name} onChange={change} required />
          </div>
          <div className="field">
            <label htmlFor="p-dob">Date of birth</label>
            <input id="p-dob" type="date" name="date_of_birth" value={form.date_of_birth} onChange={change} required />
          </div>
          <div className="field">
            <label htmlFor="p-idtype">ID type</label>
            <select id="p-idtype" name="id_type" value={form.id_type} onChange={change}>
              <option value="national_id">National ID</option>
              <option value="birth_certificate">Birth certificate</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="p-id">ID number</label>
            <input id="p-id" name="id_number" value={form.id_number} onChange={change} required />
            <p className="hint">{idHint}</p>
          </div>
          <div className="field">
            <label htmlFor="p-pos">Position (optional)</label>
            <select id="p-pos" name="position" value={form.position} onChange={change}>
              <option value="">-</option>
              <option value="GK">Goalkeeper</option>
              <option value="DF">Defender</option>
              <option value="MF">Midfielder</option>
              <option value="FW">Forward</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="p-phone">Phone (optional)</label>
            <input id="p-phone" name="phone" value={form.phone} onChange={change} />
          </div>
          <div className="field">
            <label htmlFor="p-photo">Photo</label>
            <input
              id="p-photo"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              onChange={(event) => setPhoto(event.target.files[0] ?? null)}
              required
            />
            <p className="hint">A clear passport-style photo, under 2 MB.</p>
          </div>
          <button className="btn" disabled={saving}>
            {saving ? "Saving..." : "Save player"}
          </button>
        </form>
      )}

      {phase === "loading" && <p className="muted">Loading...</p>}
      {phase === "error" && <p className="notice error">Could not load players.</p>}
      {phase === "ready" && players.length === 0 && (
        <p className="muted">No players yet. Add your first player to get started.</p>
      )}

      <ul className="player-list">
        {players.map((player) => {
          const live = player.registrations.filter((r) => ["pending", "approved"].includes(r.status));
          const free = leagueEntries.filter((e) => !live.some((r) => r.team_id === e.id));
          return (
            <li key={player.id} className="player-row">
              {player.photo ? (
                <img className="player-photo" src={player.photo} alt={`${player.first_name} ${player.last_name}`} />
              ) : (
                <span className="player-photo" />
              )}
              <div className="player-main">
                <strong>
                  {player.first_name} {player.last_name}
                </strong>
                <span className="muted">
                  {" "}
                  {player.age} yrs{player.position ? ` | ${player.position}` : ""} | {player.id_type_label}{" "}
                  {player.id_number}
                </span>
                {player.registrations.map((r) => (
                  <div key={r.id} className="registration-line">
                    <span className={`chip ${statusClass(r.status)}`}>{r.status_label}</span>{" "}
                    {r.competition.name}
                    {r.card_number && <span className="muted"> | Card {r.card_number}</span>}
                    {r.status === "approved" && (
                      <button className="btn small spaced" onClick={() => setCardFor(r.id)}>
                        Print card
                      </button>
                    )}
                    {r.status === "pending" && r.flagged && (
                      <span className="chip bad spaced">Flagged: ID registered elsewhere</span>
                    )}
                    {r.status === "rejected" && r.note && <span className="muted"> | {r.note}</span>}
                    {canEdit && ["pending", "approved"].includes(r.status) && (
                      <button
                        className="btn small secondary spaced"
                        disabled={busy === `w${r.id}`}
                        onClick={() =>
                          act(`w${r.id}`, () => withdrawRegistration(club.id, r.id), "Withdraw this registration?")
                        }
                      >
                        Withdraw
                      </button>
                    )}
                  </div>
                ))}
              </div>
              {canEdit && (
                <span className="actions">
                  {free.length > 0 && (
                    <select
                      aria-label={`Register ${player.first_name}`}
                      value=""
                      disabled={busy === `r${player.id}`}
                      onChange={(event) =>
                        event.target.value &&
                        act(`r${player.id}`, () =>
                          registerPlayer(club.id, player.id, Number(event.target.value))
                        )
                      }
                    >
                      <option value="">Register in...</option>
                      {free.map((e) => (
                        <option key={e.id} value={e.id}>
                          {e.competition.name}
                        </option>
                      ))}
                    </select>
                  )}
                  <button
                    className="btn small secondary"
                    disabled={busy === `d${player.id}`}
                    onClick={() =>
                      act(`d${player.id}`, () => deletePlayer(club.id, player.id), `Remove ${player.first_name} from the club?`)
                    }
                  >
                    Remove
                  </button>
                </span>
              )}
            </li>
          );
        })}
      </ul>
      {cardFor && (
        <PlayerCard clubId={club.id} registrationId={cardFor} onClose={() => setCardFor(null)} />
      )}
      {canEdit && leagueEntries.length === 0 && players.length > 0 && (
        <p className="hint">
          Players are registered into league competitions your club has entered. Tournaments use a squad list instead.
        </p>
      )}
    </div>
  );
}