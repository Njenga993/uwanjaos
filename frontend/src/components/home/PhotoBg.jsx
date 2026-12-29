import { useEffect, useRef } from "react";

import { useReducedMotion } from "./hooks";

// A photo that fills its (positioned) parent. It drifts slowly (Ken Burns) and moves a
// little slower than the page as you scroll (parallax). Both stop for reduced motion.
// Needs a parent with position: relative and overflow: hidden.
export default function PhotoBg({ src, position = "center", zoom = 1, parallax = 0.12, drift = true, className = "" }) {
  const wrap = useRef(null);
  const layer = useRef(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const host = wrap.current?.parentElement;
    const el = layer.current;
    if (!host || !el || reduced || !parallax) return undefined;
    let raf = 0;
    const place = () => {
      raf = 0;
      const r = host.getBoundingClientRect();
      const vh = window.innerHeight;
      if (r.bottom < -100 || r.top > vh + 100) return;
      const offset = (r.top + r.height / 2 - vh / 2) * -parallax;
      el.style.transform = `translate3d(0, ${offset.toFixed(1)}px, 0)`;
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
  }, [parallax, reduced]);

  return (
    <div ref={wrap} className={`hm-photo ${className}`} aria-hidden="true">
      <div ref={layer} className="hm-photo-layer">
        <img
          src={src}
          alt=""
          className={drift ? "drift" : ""}
          style={{ objectPosition: position, "--zoom": zoom }}
          decoding="async"
        />
      </div>
    </div>
  );
}
