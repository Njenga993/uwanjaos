import { useEffect, useState } from "react";

import { getPlayerCard } from "../../api/club";
import { formatDate } from "../../utils/format";
import "../../playercard.css";

function initials(name = "") {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0])
    .join("")
    .toUpperCase();
}

// Official UwanjaOS player card (credit-card size, 85.6 x 54 mm).
// "Print card" opens the browser's print dialog: print it or save it as a PDF.
export default function PlayerCard({ clubId, registrationId, onClose }) {
  const [card, setCard] = useState(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    let live = true;
    getPlayerCard(clubId, registrationId)
      .then((res) => {
        if (!live) return;
        if (res.status === 200) setCard(res.data);
        else setProblem(res.data?.detail ?? "This card is not available.");
      })
      .catch(() => live && setProblem("Could not reach the server."));
    return () => {
      live = false;
    };
  }, [clubId, registrationId]);

  const season = card?.competition.season ? ` ${card.competition.season}` : "";

  return (
    <div className="card-overlay" role="dialog" aria-modal="true" aria-label="Player card">
      <div className="card-modal pcard-modal">
        {problem && <p className="notice error">{problem}</p>}
        {!card && !problem && <p className="muted">Loading...</p>}

        {card && (
          <article className="pcard">
            <svg className="pcard-pitch" viewBox="0 0 200 130" aria-hidden="true">
              <g fill="none" stroke="currentColor" strokeWidth="1.4">
                <rect x="6" y="6" width="188" height="118" rx="4" />
                <line x1="100" y1="6" x2="100" y2="124" />
                <circle cx="100" cy="65" r="22" />
                <rect x="6" y="38" width="30" height="54" />
                <rect x="164" y="38" width="30" height="54" />
              </g>
            </svg>

            <header className="pcard-top">
              <div className="pcard-brand">
                <img src="/uwanjaos_icon.png" alt="" />
                <span>
                  Uwanja<b>OS</b>
                </span>
              </div>
              <div className="pcard-event">
                <small>Official player card</small>
                <strong>
                  {card.competition.name}
                  {season}
                </strong>
              </div>
            </header>

            <div className="pcard-main">
              <div className="pcard-photo">
                {card.player.photo ? (
                  <img src={card.player.photo} alt={card.player.name} />
                ) : (
                  <span>{initials(card.player.name)}</span>
                )}
              </div>

              <div className="pcard-info">
                <h2 className="pcard-name">{card.player.name}</h2>
                <p className="pcard-club">{card.club.name}</p>
                {card.player.position && <span className="pcard-pos">{card.player.position}</span>}
                <dl className="pcard-grid">
                  <div>
                    <dt>Date of birth</dt>
                    <dd>{formatDate(card.player.date_of_birth)}</dd>
                  </div>
                  <div>
                    <dt>{card.player.id_type_label}</dt>
                    <dd>{card.player.id_number}</dd>
                  </div>
                </dl>
              </div>
            </div>

            <footer className="pcard-foot">
              <span className="pcard-no">
                <small>Card no.</small> {card.card_number}
              </span>
              <span>{card.competition.organisation}</span>
              <span>
                <small>Issued</small>{" "}
                {card.approved_on ? formatDate(card.approved_on.slice(0, 10)) : ""}
              </span>
            </footer>
          </article>
        )}

        <div className="card-actions">
          {card && (
            <button className="btn" onClick={() => window.print()}>
              Print card
            </button>
          )}
          <button className="btn secondary" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
