import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { fetchArchive } from "../api/standings";
import Crest from "./Crest";

const STATE = { finished: "Finished", live: "In progress", upcoming: "Upcoming" };

// Other editions of this competition (same name, other seasons) and who won them.
export default function PastSeasons({ competitionId }) {
  const [editions, setEditions] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setEditions(null);
    fetchArchive(competitionId)
      .then((d) => !cancelled && setEditions(d.editions))
      .catch(() => {}); // an extra: the table works without it
    return () => {
      cancelled = true;
    };
  }, [competitionId]);

  if (!editions || editions.length === 0) return null;

  return (
    <section className="past-seasons" aria-label="Past seasons">
      <h2>Past seasons</h2>
      <ul className="edition-list">
        {editions.map((e) => (
          <li key={e.id}>
            <Link to={`/competitions/${e.id}/standings`} className="edition-card">
              <strong>{e.season || "Season not set"}</strong>
              {e.champion ? (
                <span className="with-crest">
                  <Crest src={e.champion.crest} name={e.champion.team} size={24} />
                  <span>
                    <span className="muted">Champions </span>
                    <strong>{e.champion.team}</strong>
                  </span>
                </span>
              ) : (
                <span className="muted">{STATE[e.state]}</span>
              )}
              <span className="muted">
                {e.teams} teams | {e.matches_played}/{e.matches_total} played
              </span>
              <span className="news-more">View table</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
