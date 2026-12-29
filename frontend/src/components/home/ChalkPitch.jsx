import { useEffect, useId, useRef, useState } from "react";

// The red-earth pitch behind the home page hero: flat earth, worn patches,
// a scatter of pebbles and chalk lines that draw themselves once.
// Decorative only: the page reads the same without it.

// A fixed pattern (not random per visit) so it never shifts between renders.
function pebbles() {
  let seed = 7;
  const next = () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
  return Array.from({ length: 130 }, () => ({
    x: Math.round(next() * 1600),
    y: Math.round(next() * 760),
    r: +(0.9 + next() * 1.9).toFixed(1),
    dark: next() > 0.45,
  }));
}
const PEBBLES = pebbles();

// pathLength="1" on each line lets one CSS animation draw them all, whatever their length.
function Line({ d, delay = 0, ...rest }) {
  return <path d={d} pathLength="1" className="hm-chalk" style={{ "--d": `${delay}s` }} {...rest} />;
}

export default function ChalkPitch({ whenVisible = false }) {
  const id = `hm-rough-${useId().replace(/:/g, "")}`;
  const ref = useRef(null);
  const [wait, setWait] = useState(whenVisible);

  // The closing pitch is far down the page: draw its lines when it scrolls into view.
  useEffect(() => {
    if (!whenVisible) return undefined;
    const el = ref.current;
    if (!el || !("IntersectionObserver" in window)) {
      setWait(false);
      return undefined;
    }
    const seen = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setWait(false);
        seen.disconnect();
      }
    }, { threshold: 0.2 });
    seen.observe(el);
    return () => seen.disconnect();
  }, [whenVisible]);

  return (
    <svg ref={ref} className={`hm-pitch ${wait ? "wait" : ""}`} viewBox="0 0 1600 760" preserveAspectRatio="xMinYMid slice" aria-hidden="true" focusable="false">
      <defs>
        <filter id={id} x="-2%" y="-2%" width="104%" height="104%">
          <feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="4" result="noise" />
          <feDisplacementMap in="SourceGraphic" in2="noise" scale="3.2" />
        </filter>
      </defs>
      <rect width="1600" height="760" className="hm-earth" />
      <ellipse cx="250" cy="380" rx="150" ry="125" className="hm-worn" />
      <ellipse cx="70" cy="380" rx="70" ry="130" className="hm-worn" />
      <ellipse cx="1180" cy="380" rx="120" ry="100" className="hm-worn" />
      {PEBBLES.map((p, i) => (
        <circle key={i} cx={p.x} cy={p.y} r={p.r} className={p.dark ? "hm-pebble dark" : "hm-pebble"} />
      ))}
      <g filter={`url(#${id})`} className="hm-lines">
        {/* touchlines and the goal line (the right side runs off the page) */}
        <Line d="M1600 52 H58 V708 H1600" delay={0.1} />
        {/* penalty area, goal area, spot and the arc */}
        <Line d="M58 190 H330 V570 H58" delay={0.7} />
        <Line d="M58 300 H160 V460 H58" delay={0.95} />
        <Line d="M330 291 A120 120 0 0 1 330 469" delay={1.2} />
        <circle cx="250" cy="380" r="4.5" className="hm-spot" />
        {/* corner arcs */}
        <Line d="M58 84 A32 32 0 0 0 90 52" delay={1.3} />
        <Line d="M58 676 A32 32 0 0 1 90 708" delay={1.3} />
      </g>
    </svg>
  );
}
