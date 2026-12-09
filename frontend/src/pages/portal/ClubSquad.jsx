import { useCallback, useEffect, useState } from "react";

import { getSquad, saveSquad } from "../../api/club";
import { ErrorList } from "../../components/Alerts";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

const LINE = /^\s*(\d{1,2})\s*[.\-:)]?\s+(.+?)\s*$/;

// "7 Peter Mwangi" per line -> [{ shirt_number: 7, name: "Peter Mwangi" }]
function parseList(text) {
  const players = [];
  const bad = [];
  text.split("\n").forEach((line, index) => {
    if (!line.trim()) return;
    const match = LINE.exec(line);
    if (match) players.push({ shirt_number: Number(match[1]), name: match[2] });
    else bad.push(index + 1);
  });
  return { players, bad };
}

function SquadEditor({ clubId, entry, canEdit }) {
  const [squad, setSquad] = useState(null);
  const [text, setText] = useState("");
  const [errors, setErrors] = useState([]);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const show = useCallback((data) => {
    setSquad(data);
    setText(data.players.map((p) => `${p.shirt_number} ${p.name}`).join("\n"));
  }, []);

  useEffect(() => {
    getSquad(clubId, entry.id)
      .then((res) => {
        if (res.status === 200) show(res.data);
        else setErrors(errorMessages(res));
      })
      .catch(() => setErrors([NETWORK_MESSAGE]));
  }, [clubId, entry.id, show]);

  const { players, bad } = parseList(text);

  async function onSave(event) {
    event.preventDefault();
    setErrors([]);
    setSaved(false);
    if (bad.length) {
      return setErrors([`Line ${bad.join(", ")}: start with the shirt number, then the name.`]);
    }
    setSaving(true);
    try {
      const res = await saveSquad(clubId, entry.id, players);
      if (res.status === 200) {
        show(res.data);
        setSaved(true);
      } else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setSaving(false);
  }

  if (!squad) return <ErrorList messages={errors} />;
  const editable = canEdit && !squad.locked;

  return (
    <form className="squad-editor" onSubmit={onSave}>
      <h3>{entry.competition.name}</h3>
      <ErrorList messages={errors} />
      {squad.locked && (
        <p className="notice info">The tournament has started, so this list is closed.</p>
      )}
      <label htmlFor={`squad-${entry.id}`} className="muted">
        One player per line: shirt number, then name (up to {squad.max} players).
      </label>
      <textarea
        id={`squad-${entry.id}`}
        rows={12}
        value={text}
        readOnly={!editable}
        placeholder={"1 John Otieno\n7 Peter Mwangi\n10 Brian Kamau"}
        onChange={(event) => {
          setText(event.target.value);
          setSaved(false);
        }}
      />
      <p className="hint">
        {players.length} of {squad.max} players
        {players.length > squad.max ? " - too many" : ""}
        {saved ? " | Saved" : ""}
      </p>
      {editable && (
        <button className="btn" disabled={saving || players.length === 0 || players.length > squad.max}>
          {saving ? "Saving..." : "Save squad list"}
        </button>
      )}
    </form>
  );
}

export default function ClubSquad({ club, canEdit }) {
  // Tournaments (cups and groups) take a squad list; leagues register players one by one.
  const entries = (club.entries ?? []).filter(
    (e) => e.status !== "rejected" && e.competition.format && e.competition.format !== "league"
  );
  if (entries.length === 0) return null;

  return (
    <div className="panel">
      <h2>Tournament squad lists</h2>
      {entries.map((entry) => (
        <SquadEditor key={entry.id} clubId={club.id} entry={entry} canEdit={canEdit} />
      ))}
    </div>
  );
}