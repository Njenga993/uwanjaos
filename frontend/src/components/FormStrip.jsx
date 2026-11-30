const LABELS = { W: "Win", D: "Draw", L: "Loss" };

export default function FormStrip({ form }) {
  if (!form.length) return <span className="muted">-</span>;
  return (
    <span className="form-strip">
      {form.map((result, i) => (
        <span
          key={i}
          className={`form-badge form-${result}`}
          title={LABELS[result]}
        >
          {result}
        </span>
      ))}
    </span>
  );
}