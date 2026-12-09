import { useEffect, useState } from "react";

import { getPlayerCard } from "../../api/club";
import { formatDate } from "../../utils/format";

// The player's card, shown over the page. "Print" opens the browser's print
// dialog, where the card can be printed or saved as a PDF.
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

  return (
    <div className="card-overlay" role="dialog" aria-modal="true" aria-label="Player card">
      <div className="card-modal">
        {problem && <p className="notice error">{problem}</p>}
        {!card && !problem && <p className="muted">Loading...</p>}
        {card && (
          <div className="card-sheet">
            <header className="card-head">
              <strong>{card.competition.organisation}</strong>
              <span>
                {card.competition.name}
                {card.competition.season ? ` ${card.competition.season}` : ""}
              </span>
            </header>
            <div className="card-body">
              {card.player.photo ? (
                <img className="card-photo" src={card.player.photo} alt={card.player.name} />
              ) : (
                <span className="card-photo" />
              )}
              <dl>
                <dt>Name</dt>
                <dd className="card-name">{card.player.name}</dd>
                <dt>Club</dt>
                <dd>{card.club.name}</dd>
                <dt>Date of birth</dt>
                <dd>{formatDate(card.player.date_of_birth)}</dd>
                <dt>{card.player.id_type_label}</dt>
                <dd>{card.player.id_number}</dd>
                {card.player.position && (
                  <>
                    <dt>Position</dt>
                    <dd>{card.player.position}</dd>
                  </>
                )}
              </dl>
            </div>
            <footer className="card-foot">
              <span>Card no. {card.card_number}</span>
              <span>Issued {card.approved_on ? formatDate(card.approved_on.slice(0, 10)) : ""}</span>
            </footer>
          </div>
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