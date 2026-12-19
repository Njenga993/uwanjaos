const W = 640;
const H = 220;
const M = { l: 38, r: 14, t: 14, b: 32 };

// Points won, match by match: the line is the running total, each dot is a
// result. Plain SVG, so it scales to any width and needs no library.
export default function PointsChart({ progress }) {
  if (!progress.length) return null;

  const n = progress.length;
  const max = Math.max(3, progress[n - 1].points);
  const step = 3 * Math.max(1, Math.ceil(max / 15));
  const top = Math.ceil(max / step) * step;

  const x = (i) => M.l + (n === 0 ? 0 : (i * (W - M.l - M.r)) / n);   // i = 0 is "before the first match"
  const y = (p) => H - M.b - (p / top) * (H - M.t - M.b);

  const points = [{ n: 0, points: 0 }, ...progress];
  const line = points.map((p, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)} ${y(p.points).toFixed(1)}`).join(" ");
  const area = `${line} L${x(n).toFixed(1)} ${y(0).toFixed(1)} L${x(0).toFixed(1)} ${y(0).toFixed(1)} Z`;

  const ticks = [];
  for (let v = 0; v <= top; v += step) ticks.push(v);
  const every = Math.max(1, Math.ceil(n / 10));
  const radius = n > 30 ? 3 : 4.5;
  const word = { W: "won", D: "drew", L: "lost" };

  return (
    <figure className="points-chart">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Points after each of ${n} matches, ending on ${progress[n - 1].points}`}
      >
        {ticks.map((v) => (
          <g key={v}>
            <line className="chart-grid" x1={M.l} x2={W - M.r} y1={y(v)} y2={y(v)} />
            <text className="chart-label" x={M.l - 8} y={y(v) + 4} textAnchor="end">
              {v}
            </text>
          </g>
        ))}
        <path className="chart-area" d={area} />
        <path className="chart-line" d={line} />
        {progress.map((p, i) => (
          <circle key={p.fixture_id} className={`chart-dot dot-${p.result}`} cx={x(i + 1)} cy={y(p.points)} r={radius}>
            <title>
              {`Match ${p.n}: ${word[p.result]} ${p.scored}-${p.conceded} ${p.venue === "home" ? "v" : "at"} ${p.opponent}. ${p.points} points`}
            </title>
          </circle>
        ))}
        {progress.map((p, i) =>
          (i + 1) % every === 0 || i === 0 ? (
            <text key={`l${p.fixture_id}`} className="chart-label" x={x(i + 1)} y={H - 10} textAnchor="middle">
              {p.n}
            </text>
          ) : null
        )}
      </svg>
      <figcaption className="muted">
        Points after each match. <span className="legend-dot dot-W" /> win <span className="legend-dot dot-D" /> draw{" "}
        <span className="legend-dot dot-L" /> loss
      </figcaption>
    </figure>
  );
}
