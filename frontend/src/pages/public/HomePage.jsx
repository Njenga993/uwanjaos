import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { fetchPublicCompetitions } from "../../api/standings";
import { formatDate } from "../../utils/format";

const STATE = { live: "In progress", upcoming: "Upcoming", finished: "Finished" };

export default function HomePage() {
  const [items, setItems] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchPublicCompetitions()
      .then((d) => !cancelled && setItems(d.competitions))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <section className="hero">
        <p className="eyebrow">Kenyan football, organised</p>
        <h1>Leagues, cups and tournaments, run properly.</h1>
        <p className="lead">
          Follow fixtures, tables and top scorers. Clubs register players and pay entry
          fees by M-Pesa. Organisers and referees keep every match on record.
        </p>
        <div className="hero-actions">
          <Link to="/account/signup" className="btn">Register your club</Link>
          <a href="#competitions" className="btn secondary">Follow competitions</a>
        </div>
      </section>

      <section className="feature-grid" aria-label="What UwanjaOS does">
        {[
          ["Fair play by design", "Players are checked against duplicate registrations, with printable player cards."],
          ["Every match on record", "Goals, cards and substitutions build the score and a public match report."],
          ["Pay with M-Pesa", "Entry fees are paid straight from the club's phone and confirmed instantly."],
        ].map(([title, text]) => (
          <article key={title} className="feature">
            <h3>{title}</h3>
            <p className="muted">{text}</p>
          </article>
        ))}
      </section>

      <section id="competitions" className="section">
        <div className="section-head">
          <h2>Competitions</h2>
        </div>
        {failed && <p className="field-error">Could not load competitions. Please refresh.</p>}
        {!items && !failed && <p className="muted">Loading...</p>}
        {items && items.length === 0 && <p className="muted">No competitions yet. Check back soon.</p>}
        <ul className="competition-list">
          {(items ?? []).map((c) => (
            <li key={c.id}>
              <Link to={`/competitions/${c.id}/standings`} className="competition-card">
                <span className={`chip ${c.state === "live" ? "good" : c.state === "upcoming" ? "warn" : ""}`}>
                  {STATE[c.state]}
                </span>
                <strong className="competition-name">{c.name}</strong>
                <span className="muted">
                  {c.organisation}
                  {c.season ? ` | ${c.season}` : ""}
                </span>
                <span className="competition-meta">
                  <span>{c.format_label}</span>
                  <span>{c.teams} teams</span>
                  <span>
                    {c.matches_played}/{c.matches_total} played
                  </span>
                </span>
                {c.starts_on && <span className="muted">Starts {formatDate(c.starts_on)}</span>}
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
