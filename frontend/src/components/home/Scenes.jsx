// Four small animated pictures, one per step of a season. They loop while `on` is set.
// Pure SVG and CSS, so they cost nothing to run and stop under reduced motion.

export function RegisterScene({ on }) {
  return (
    <svg viewBox="0 0 360 280" className={`hm-scene ${on ? "on" : ""}`} aria-hidden="true" focusable="false">
      <g className="sc-card">
        <rect x="50" y="36" width="260" height="190" rx="16" className="sc-paper" />
        <circle cx="112" cy="104" r="30" className="sc-photo" />
        <circle cx="112" cy="95" r="11" className="sc-head" />
        <path d="M92 128 Q112 108 132 128" className="sc-head" />
        <rect x="166" y="76" width="104" height="11" rx="5" className="sc-line l1" />
        <rect x="166" y="100" width="76" height="9" rx="4" className="sc-line l2" />
        <rect x="166" y="122" width="90" height="9" rx="4" className="sc-line l3" />
        <rect x="76" y="164" width="208" height="9" rx="4" className="sc-line l4" />
        <rect x="76" y="184" width="140" height="9" rx="4" className="sc-line l5" />
      </g>
      <g transform="translate(244 188) rotate(-12)">
        <g className="sc-stamp">
          <rect x="-62" y="-22" width="124" height="44" rx="8" />
          <text x="0" y="7" textAnchor="middle">Approved</text>
        </g>
      </g>
    </svg>
  );
}

export function PayScene({ on }) {
  return (
    <svg viewBox="0 0 360 280" className={`hm-scene ${on ? "on" : ""}`} aria-hidden="true" focusable="false">
      <g className="sc-slip">
        <rect x="136" y="204" width="88" height="70" rx="4" className="sc-paper" />
        <rect x="150" y="220" width="60" height="6" rx="3" className="sc-line" />
        <rect x="150" y="234" width="44" height="6" rx="3" className="sc-line" />
        <rect x="150" y="248" width="52" height="6" rx="3" className="sc-line" />
      </g>
      <rect x="104" y="14" width="152" height="214" rx="26" className="sc-phone" />
      <text x="180" y="58" textAnchor="middle" className="sc-small">Entry fee</text>
      <text x="180" y="88" textAnchor="middle" className="sc-big">KES 500</text>
      <circle cx="180" cy="148" r="38" className="sc-ring-bg" />
      <circle cx="180" cy="148" r="38" pathLength="1" className="sc-ring" />
      <path d="M163 148 L175 160 L199 134" pathLength="1" className="sc-tick" />
    </svg>
  );
}

export function PlayScene({ on }) {
  return (
    <svg viewBox="0 0 360 280" className={`hm-scene ${on ? "on" : ""}`} aria-hidden="true" focusable="false">
      <defs>
        <clipPath id="sc-clip-h"><rect x="86" y="70" width="80" height="110" rx="12" /></clipPath>
        <clipPath id="sc-clip-a"><rect x="194" y="70" width="80" height="110" rx="12" /></clipPath>
      </defs>
      <rect x="86" y="70" width="80" height="110" rx="12" className="sc-plate" />
      <rect x="194" y="70" width="80" height="110" rx="12" className="sc-plate" />
      <g clipPath="url(#sc-clip-h)">
        <g className="sc-reel home">
          {[0, 1, 2].map((n) => <text key={n} x="126" y={146 + n * 110} textAnchor="middle">{n}</text>)}
        </g>
      </g>
      <g clipPath="url(#sc-clip-a)">
        <g className="sc-reel away">
          {[0, 1].map((n) => <text key={n} x="234" y={146 + n * 110} textAnchor="middle">{n}</text>)}
        </g>
      </g>
      <path d="M40 224 H320" className="sc-axis" />
      {[70, 130, 190, 250].map((x, i) => (
        <circle key={x} cx={x} cy="224" r="8" className="sc-dot" style={{ "--i": i }} />
      ))}
    </svg>
  );
}

const ROWS = [
  { name: "Falcons", before: 9, after: 9 },
  { name: "Rangers", before: 8, after: 8 },
  { name: "Hornets", before: 7, after: 10 },
  { name: "Lions", before: 4, after: 4 },
];
export function PublishScene({ on }) {
  return (
    <svg viewBox="0 0 360 280" className={`hm-scene ${on ? "on" : ""}`} aria-hidden="true" focusable="false">
      {ROWS.map((r, i) => (
        <g key={r.name} className={`sc-row r${r.name.toLowerCase()}`} transform={`translate(0 ${34 + i * 54})`}>
          <g className="sc-row-in">
            <rect x="44" y="0" width="272" height="44" rx="10" className="sc-plate-row" />
            <text x="64" y="28" className="sc-name">{r.name}</text>
            <text x="296" y="28" textAnchor="end" className="sc-pts before">{r.before}</text>
            <text x="296" y="28" textAnchor="end" className="sc-pts after">{r.after}</text>
          </g>
        </g>
      ))}
    </svg>
  );
}
