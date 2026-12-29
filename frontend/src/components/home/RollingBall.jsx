import { useEffect, useRef } from "react";

import { useReducedMotion } from "./hooks";

// A ball that rolls along the bottom of its section as you scroll through it.
export default function RollingBall({ size = 76 }) {
  const lane = useRef(null);
  const ball = useRef(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const laneEl = lane.current;
    const ballEl = ball.current;
    if (!laneEl || !ballEl) return undefined;
    let raf = 0;
    const place = () => {
      raf = 0;
      const r = laneEl.getBoundingClientRect();
      const vh = window.innerHeight;
      const p = reduced ? 1 : Math.min(1, Math.max(0, (vh - r.top) / (vh * 0.9)));
      const x = p * (r.width - size);
      ballEl.style.transform = `translateX(${x}px) rotate(${(x / (size / 2)) * (180 / Math.PI)}deg)`;
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(place);
    };
    place();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [reduced, size]);

  return (
    <div ref={lane} className="hm-lane" aria-hidden="true">
      <svg ref={ball} className="hm-roll" width={size} height={size} viewBox="-20 -20 40 40">
        <circle r="18" className="hm-ball" />
        <path d="M0 -7.5 L7.2 -2.3 L4.5 6 H-4.5 L-7.2 -2.3 Z" className="hm-ball-patch" />
        <path d="M0 -7.5 V-18 M7.2 -2.3 L17 -5.5 M4.5 6 L10.5 14.6 M-4.5 6 L-10.5 14.6 M-7.2 -2.3 L-17 -5.5" className="hm-ball-seam" />
      </svg>
      <span className="hm-lane-line" />
    </div>
  );
}
