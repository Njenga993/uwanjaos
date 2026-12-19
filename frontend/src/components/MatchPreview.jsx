import { useEffect, useState } from "react";
import { fetchMatchPreview } from "../api/standings";
import { formatDay } from "../utils/format";
import Crest from "./Crest";
import FormStrip from "./FormStrip";

function Side({ side }) {
  return (
    <div className="preview-side">
      <span className="with-crest">
        <Crest src={side.crest} name={side.team} size={26} />
        <strong>{side.team}</strong>
      </span>
      <span className="muted">
        {side.position ? `${ordinal(side.position)} | ${side.points} pts` : "Not in the table yet"}
      </span>
      <FormStrip form={side.form} />
      {side.form.length > 0 && (
        <span className="muted preview-goals">
          {side.form_goals_for} scored, {side.form_goals_against} conceded
        </span>
      )}
    </div>
  );
}

function ordinal(n) {
  const mod100 = n % 100;
  if (mod100 >= 11 && mod100 <= 13) return `${n}th`;
  return `${n}${{ 1: "st", 2: "nd", 3: "rd" }[n % 10] ?? "th"}`;
}

// Form going into the match and the two clubs' earlier meetings.
export default function MatchPreview({ fixtureId }) {
  const [data, setData] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setData(null);
    fetchMatchPreview(fixtureId)
      .then((d) => !cancelled && setData(d))
      .catch(() => {}); // the preview is a bonus: the report works without it
    return () => {
      cancelled = true;
    };
  }, [fixtureId]);

  if (!data) return null;
  const { home, away, head_to_head: h } = data;

  return (
    <section className="match-preview" aria-label="Form and head to head">
      <h4>Going into the match</h4>
      <div className="preview-sides">
        <Side side={home} />
        <Side side={away} />
      </div>

      <h4>Head to head</h4>
      {h.played === 0 ? (
        <p className="muted">These clubs have not met before on UwanjaOS.</p>
      ) : (
        <>
          <div className="h2h-bar" role="img" aria-label={`${home.team} ${h.home_wins} wins, ${h.draws} draws, ${away.team} ${h.away_wins} wins`}>
            <span className="h2h-home" style={{ flexGrow: h.home_wins }}>{h.home_wins || ""}</span>
            <span className="h2h-draw" style={{ flexGrow: h.draws }}>{h.draws || ""}</span>
            <span className="h2h-away" style={{ flexGrow: h.away_wins }}>{h.away_wins || ""}</span>
          </div>
          <p className="muted preview-goals">
            {h.played} {h.played === 1 ? "meeting" : "meetings"} | goals {h.home_goals} - {h.away_goals}
          </p>
          <ul className="meetings">
            {h.meetings.map((m) => (
              <li key={m.fixture_id}>
                <span className="muted">{m.kickoff ? formatDay(m.kickoff) : "Date n/a"}</span>
                <span>
                  {m.home_team} <strong>{m.home_goals} - {m.away_goals}</strong> {m.away_team}
                </span>
                <span className="muted">{m.competition}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
