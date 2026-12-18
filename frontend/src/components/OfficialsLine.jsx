const SHORT = { cr: "Referee", ar1: "AR1", ar2: "AR2", mc: "Commissioner" };

// "Referee Peter Otieno | AR1 Asha Wanjiru | AR2 ... | Commissioner ..."
export default function OfficialsLine({ officials }) {
  if (!officials || officials.length === 0) return null;
  return (
    <p className="officials-line">
      {officials.map((o) => (
        <span key={o.role}>
          <b>{SHORT[o.role]}</b> {o.name}
        </span>
      ))}
    </p>
  );
}

// "Abandoned at 70' (1-0), under committee review"
export function abandonmentText(a) {
  if (!a) return "";
  return `Abandoned at ${a.minute}' (${a.home_goals}-${a.away_goals}) - ${a.decision_label.toLowerCase()}`;
}
