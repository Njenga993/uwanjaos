import { useEffect, useRef } from "react";

import { useReducedMotion } from "./hooks";

// One attacking move, played on a loop: five passes, a shot, a goal, a ripple in the net.
// Everything is drawn in SVG. The ball is moved by one animation frame loop that writes
// straight to the elements, so React does not re-render 60 times a second.

const P = {
  a1: [96, 410],
  a2: [236, 132],
  a3: [318, 352],
  a4: [452, 150],
  a5: [512, 304],
  goal: [632, 292],
};
const ATTACKERS = ["a1", "a2", "a3", "a4", "a5"];
const DEFENDERS = [[392, 232], [420, 362], [556, 196], [292, 226]];
const KEEPER = [602, 262];
const DIVE = [598, 226];

const MOVES = [
  { from: "a1", to: "a2", dur: 820, lift: 0 },
  { from: "a2", to: "a3", dur: 760, lift: 0 },
  { from: "a3", to: "a4", dur: 820, lift: 0 },
  { from: "a4", to: "a5", dur: 980, lift: -70 },
  { from: "a5", to: "goal", dur: 440, lift: 0, shot: true },
];
const START = 700;
const HOLD = 260;
const CELEBRATE = 2800;

// When does each move begin? (Computed once.)
const SCHEDULE = [];
let clock = START;
MOVES.forEach((m) => {
  SCHEDULE.push({ ...m, at: clock });
  clock += m.dur + HOLD;
});
const GOAL_AT = SCHEDULE[SCHEDULE.length - 1].at + MOVES[MOVES.length - 1].dur;
const LOOP = GOAL_AT + CELEBRATE;

const ease = (t) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);
const lerp = (a, b, t) => a + (b - a) * t;

function control(from, to, lift) {
  return [(from[0] + to[0]) / 2, (from[1] + to[1]) / 2 + lift];
}
function bezier(a, c, b, t) {
  const u = 1 - t;
  return [u * u * a[0] + 2 * u * t * c[0] + t * t * b[0], u * u * a[1] + 2 * u * t * c[1] + t * t * b[1]];
}

const trailD = SCHEDULE.map((m) => {
  const a = P[m.from];
  const b = P[m.to];
  const c = control(a, b, m.lift);
  return `M${a[0]} ${a[1]} Q${c[0]} ${c[1]} ${b[0]} ${b[1]}`;
});

export default function PassingPitch({ onGoal }) {
  const ball = useRef(null);
  const halo = useRef(null);
  const keeper = useRef(null);
  const net = useRef(null);
  const trails = useRef([]);
  const section = useRef(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const root = section.current;
    const ballEl = ball.current;
    const haloEl = halo.current;
    const keeperEl = keeper.current;
    const netEl = net.current;
    const trailEls = trails.current;
    if (!root || !ballEl) return undefined;

    // For people who asked for less motion: show the finished move, once.
    if (reduced) {
      trailEls.forEach((el) => el && (el.style.strokeDashoffset = 0));
      ballEl.setAttribute("transform", `translate(${P.goal[0] + 2} ${P.goal[1]})`);
      keeperEl.setAttribute("transform", `translate(${DIVE[0]} ${DIVE[1]})`);
      haloEl.style.opacity = 0;
      onGoal?.(true);
      return undefined;
    }

    let raf;
    let visible = true;
    let scored = false;
    let t0 = performance.now();
    let lastT = 0;

    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible) t0 = performance.now() - lastT; // carry on from where it stopped
    });
    io.observe(root);

    function frame(now) {
      raf = requestAnimationFrame(frame);
      if (!visible) return;
      const t = (now - t0) % LOOP;
      lastT = t;

      // new loop: reset the goal
      if (t < 120 && scored) {
        scored = false;
        onGoal?.(false);
        netEl.classList.remove("hit");
      }

      // where is the ball?
      let pos = P.a1;
      let holder = "a1";
      let flying = false;
      for (let i = 0; i < SCHEDULE.length; i += 1) {
        const m = SCHEDULE[i];
        const p = (t - m.at) / m.dur;
        if (t >= m.at && p < 1) {
          const k = ease(Math.max(0, p));
          const a = P[m.from];
          const b = P[m.to];
          pos = bezier(a, control(a, b, m.lift), b, m.shot ? p : k);
          flying = true;
          trailEls[i].style.strokeDashoffset = 1 - k;
          if (m.shot) {
            keeperEl.setAttribute("transform", `translate(${lerp(KEEPER[0], DIVE[0], k)} ${lerp(KEEPER[1], DIVE[1], k)}) rotate(${-38 * k})`);
          }
        } else if (p >= 1) {
          pos = P[m.to];
          holder = m.to;
          trailEls[i].style.strokeDashoffset = 0;
        } else {
          trailEls[i].style.strokeDashoffset = 1;
        }
      }
      if (t < START) {
        keeperEl.setAttribute("transform", `translate(${KEEPER[0]} ${KEEPER[1]})`);
        trailEls.forEach((el) => (el.style.strokeDashoffset = 1));
      }
      ballEl.setAttribute("transform", `translate(${pos[0]} ${pos[1]})`);

      // ring around whoever has the ball
      if (flying || holder === "goal") {
        haloEl.style.opacity = 0;
      } else {
        haloEl.style.opacity = 1;
        haloEl.setAttribute("transform", `translate(${P[holder][0]} ${P[holder][1]})`);
      }

      // the goal
      if (t >= GOAL_AT && !scored) {
        scored = true;
        onGoal?.(true);
        netEl.classList.add("hit");
      }

      // fade the pass lines out before the loop restarts
      const fade = t > LOOP - 600 ? (LOOP - t) / 600 : 1;
      root.style.setProperty("--trail", String(fade));
    }
    raf = requestAnimationFrame(frame);
    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
    };
  }, [reduced, onGoal]);

  return (
    <svg ref={section} className="hm-play" viewBox="0 0 660 520" role="img" aria-label="A passing move ending in a goal">
      <g className="hm-marks">
        <path d="M660 40 H-500 M660 480 H-500" />
        <path d="M380 100 H632 V424 H380 Z" />
        <path d="M520 190 H632 V334 H520 Z" />
        <path d="M380 205 A74 74 0 0 1 380 319" />
        <circle cx="496" cy="262" r="4" className="hm-fill" />
      </g>

      {/* goal and net */}
      <g ref={net} className="hm-net">
        <path d="M632 214 H656 V310 H632" className="hm-frame" />
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <path key={`v${i}`} d={`M${638 + i * 3.4} 214 V310`} />
        ))}
        {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map((i) => (
          <path key={`h${i}`} d={`M632 ${222 + i * 7.6} H656`} />
        ))}
      </g>
      <path d="M632 214 V310" className="hm-post" />

      {/* pass lines */}
      <g className="hm-trails">
        {trailD.map((d, i) => (
          <path key={d} d={d} pathLength="1" ref={(el) => { trails.current[i] = el; }} />
        ))}
      </g>

      {/* defenders */}
      {DEFENDERS.map(([x, y], i) => (
        <g key={`d${i}`} transform={`translate(${x} ${y})`}>
          <g className="hm-drift" style={{ "--dx": `${i % 2 ? -5 : 5}px`, "--dy": `${i < 2 ? 6 : -6}px`, "--t": `${3 + i * 0.6}s` }}>
            <circle r="15" className="hm-def" />
          </g>
        </g>
      ))}

      {/* attackers */}
      {ATTACKERS.map((k, i) => (
        <g key={k} transform={`translate(${P[k][0]} ${P[k][1]})`}>
          <g className="hm-drift" style={{ "--dx": `${i % 2 ? 4 : -4}px`, "--dy": `${i % 2 ? -5 : 5}px`, "--t": `${2.6 + i * 0.45}s` }}>
            <circle r="16" className="hm-att" />
          </g>
        </g>
      ))}

      {/* keeper */}
      <g ref={keeper} transform={`translate(${KEEPER[0]} ${KEEPER[1]})`}>
        <circle r="15" className="hm-gk" />
      </g>

      <g ref={halo} className="hm-halo">
        <circle r="26" />
      </g>

      <g ref={ball} transform={`translate(${P.a1[0]} ${P.a1[1]})`}>
        <circle r="9" className="hm-ball" />
        <path d="M0 -4 L3.8 -1.2 L2.3 3.2 H-2.3 L-3.8 -1.2 Z" className="hm-ball-patch" />
      </g>
    </svg>
  );
}
