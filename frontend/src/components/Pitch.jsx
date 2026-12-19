import { Link } from "react-router-dom";

// A football pitch with a team laid out on it.
//   rows   [{ role: "DF", count: 4 }, ...]  from defence to attack (goalkeeper is spot 0)
//   slots  eleven entries, spot 0 first: a player object or null
// Spots run row by row, left to right, exactly as the server numbers them.

export function surname(name) {
  const parts = (name || "").trim().split(/\s+/);
  return parts[parts.length - 1] || "";
}

// Where each of the eleven spots sits on the pitch, as percentages.
export function spotPositions(rows) {
  const spots = [{ x: 50, y: 90, role: "GK" }];
  const n = rows.length;
  rows.forEach((row, r) => {
    const y = n === 1 ? 45 : 74 - (r * 60) / (n - 1);
    for (let i = 0; i < row.count; i++) {
      spots.push({ x: ((i + 0.5) / row.count) * 100, y, role: row.role });
    }
  });
  return spots;
}

function Marks({ player }) {
  if (!player) return null;
  const { goals = 0, yellow = 0, red = 0, off = null } = player;
  if (!goals && !yellow && !red && off === null) return null;
  return (
    <span className="pitch-marks" aria-hidden="true">
      {goals > 0 && <span className="mk mk-goal">{goals > 1 ? `${goals}x` : ""}&#9917;</span>}
      {yellow > 0 && !red && <span className="mk mk-yellow" />}
      {red > 0 && <span className="mk mk-red" />}
      {off !== null && <span className="mk mk-off">&#8595;</span>}
    </span>
  );
}

export default function Pitch({ rows, slots, tone = "home", selected = null, onSpot = null, linkPlayers = false, onNavigate }) {
  const spots = spotPositions(rows);
  return (
    <div className={`pitch tone-${tone}`}>
      <svg className="pitch-lines" viewBox="0 0 68 100" preserveAspectRatio="none" aria-hidden="true">
        <rect x="1" y="1" width="66" height="98" />
        <line x1="1" y1="50" x2="67" y2="50" />
        <circle cx="34" cy="50" r="9" />
        <rect x="14" y="1" width="40" height="16" />
        <rect x="25" y="1" width="18" height="6" />
        <rect x="14" y="83" width="40" height="16" />
        <rect x="25" y="93" width="18" height="6" />
      </svg>
      {spots.map((spot, index) => {
        const player = slots[index] ?? null;
        const classes = [
          "pitch-spot",
          index === 0 ? "keeper" : "",
          player ? "filled" : "empty",
          selected === index ? "selected" : "",
        ].join(" ");
        const style = { left: `${spot.x}%`, top: `${spot.y}%` };
        const disc = (
          <span className="pitch-disc">
            {player ? player.shirt_number ?? surname(player.name).slice(0, 2).toUpperCase() : spot.role}
            <Marks player={player} />
          </span>
        );
        const label = <span className="pitch-name">{player ? surname(player.name) : ""}</span>;
        if (onSpot) {
          return (
            <button
              key={index}
              type="button"
              className={classes}
              style={style}
              aria-pressed={selected === index}
              aria-label={player ? `${player.name}, spot ${index + 1}` : `Empty ${spot.role} spot ${index + 1}`}
              onClick={() => onSpot(index)}
            >
              {disc}
              {label}
            </button>
          );
        }
        if (linkPlayers && player) {
          return (
            <Link key={index} className={classes} style={style} to={`/players/${player.member_id}`} onClick={onNavigate}>
              {disc}
              {label}
            </Link>
          );
        }
        return (
          <span key={index} className={classes} style={style}>
            {disc}
            {label}
          </span>
        );
      })}
    </div>
  );
}
