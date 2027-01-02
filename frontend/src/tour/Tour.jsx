import { useCallback, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { useAuth } from "../auth/useAuth";
import { padRect, placePopover } from "./geometry";
import { findTarget, isWide, resolveSteps, TOURS, tourForPath } from "./steps";
import { markTour, wasSeen } from "./storage";
import "./tour.css";

const PAD = 6;

function reducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

// A guided tour of the current portal page. The first time someone opens a page
// it offers the tour; "Not now" or finishing it is remembered, and the sidebar's
// "Take the tour" button runs it again (replayKey goes up each time it is pressed).
// Mount it with key={pathname} so every page starts fresh.
export default function Tour({ pathname, replayKey }) {
  const { user, markTour: saveTour } = useAuth();
  const email = user?.email;
  const titleId = useId();
  const bodyId = useId();

  // index -1 is the welcome card, 0 and up are the steps.
  const [run, setRun] = useState(null);
  const [rect, setRect] = useState(null);
  const [size, setSize] = useState({ w: 360, h: 220 });
  const [viewport, setViewport] = useState(() => ({ w: window.innerWidth, h: window.innerHeight }));
  const popRef = useRef(null);
  const primaryRef = useRef(null);
  const opener = useRef(null);
  const lastReplay = useRef(replayKey);

  const running = run !== null;
  const index = run?.index;
  const step = running && index >= 0 ? run.steps[index] : null;

  // Start: wait for the page to finish loading, then offer the tour.
  useEffect(() => {
    const id = tourForPath(pathname);
    if (!id || !email) return undefined;
    const forced = replayKey !== lastReplay.current;
    lastReplay.current = replayKey;
    if (!forced && wasSeen(user, id)) return undefined;

    const tour = TOURS[id];
    let tries = 0;
    const timer = setInterval(() => {
      tries += 1;
      const ready = document.querySelector(`[data-tour="${tour.ready}"]`);
      if (ready || tries > 40) {
        clearInterval(timer);
        const steps = ready ? resolveSteps(tour) : [];
        if (steps.length === 0) return;
        opener.current = document.activeElement;
        setRun((current) => current ?? { id, steps, welcome: tour.welcome, index: -1 });
      }
    }, 150);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only decide when the page or replay changes, not when the saved list updates
  }, [pathname, replayKey, email]);

  const finish = useCallback(
    (outcome) => {
      if (run) {
        markTour(email, run.id, outcome);
        saveTour(run.id, outcome);
      }
      setRun(null);
      setRect(null);
      const back = opener.current;
      if (back && typeof back.focus === "function") back.focus();
    },
    [run, email, saveTour]
  );

  const next = useCallback(() => {
    setRun((current) =>
      current ? { ...current, index: Math.min(current.index + 1, current.steps.length - 1) } : current
    );
  }, []);

  const back = useCallback(() => {
    setRun((current) => (current ? { ...current, index: Math.max(current.index - 1, 0) } : current));
  }, []);

  // Keep the highlight on the target: scroll it into view, then follow scrolling and resizing.
  useEffect(() => {
    if (!running) return undefined;
    let frame = 0;
    const measure = () => {
      frame = 0;
      const element = step ? findTarget(step) : null;
      if (element) {
        const r = element.getBoundingClientRect();
        setRect({ top: r.top, left: r.left, right: r.right, bottom: r.bottom, width: r.width, height: r.height });
      } else {
        setRect(null);
      }
      setViewport({ w: window.innerWidth, h: window.innerHeight });
    };
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(measure);
    };
    const element = step ? findTarget(step) : null;
    if (element) {
      element.scrollIntoView({ block: "center", inline: "nearest", behavior: reducedMotion() ? "auto" : "smooth" });
    }
    schedule();
    window.addEventListener("resize", schedule);
    window.addEventListener("scroll", schedule, true);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", schedule);
      window.removeEventListener("scroll", schedule, true);
    };
  }, [running, step]);

  // Measure the card so it can be placed without running off the screen.
  useEffect(() => {
    const element = popRef.current;
    if (!running || !element || typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(() => setSize({ w: element.offsetWidth, h: element.offsetHeight }));
    observer.observe(element);
    return () => observer.disconnect();
  }, [running]);

  // Each card starts with its main button focused, so the keyboard just works.
  useEffect(() => {
    if (running && primaryRef.current) primaryRef.current.focus();
  }, [running, index]);

  // Esc skips, arrows move, Tab stays inside the card.
  useEffect(() => {
    if (!running) return undefined;
    const onKey = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        finish("skipped");
      } else if (event.key === "ArrowRight" && index >= 0 && index < run.steps.length - 1) {
        next();
      } else if (event.key === "ArrowLeft" && index > 0) {
        back();
      } else if (event.key === "Tab" && popRef.current) {
        const items = [...popRef.current.querySelectorAll("button")];
        if (items.length === 0) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [running, index, run, finish, next, back]);

  if (!run) return null;

  const welcome = run.index < 0;
  const card = welcome ? run.welcome : step;
  const total = run.steps.length;
  const last = run.index === total - 1;
  const highlight = !welcome && rect ? padRect(rect, PAD) : null;
  const place = placePopover(highlight, size, viewport.w, viewport.h);
  const body = !welcome && !isWide() && card.mobileBody ? card.mobileBody : card.body;

  return createPortal(
    <div className="tour-root">
      <div className="tour-shield" aria-hidden="true" />
      {highlight ? (
        <div
          className="tour-spot"
          aria-hidden="true"
          style={{ top: highlight.top, left: highlight.left, width: highlight.width, height: highlight.height }}
        />
      ) : (
        <div className="tour-dim" aria-hidden="true" />
      )}

      <div
        ref={popRef}
        className={`tour-pop ${place.side}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={bodyId}
        style={{ top: place.top, left: place.left }}
      >
        {!welcome && (
          <div className="tour-progress" aria-hidden="true">
            <span style={{ width: `${((run.index + 1) / total) * 100}%` }} />
          </div>
        )}
        {!welcome && (
          <p className="tour-count">
            Step {run.index + 1} of {total}
          </p>
        )}
        <h2 id={titleId} className="tour-title">
          {card.title}
        </h2>
        <p id={bodyId} className="tour-body">
          {body}
        </p>

        <div className="tour-actions">
          {welcome ? (
            <>
              <button type="button" className="btn small" ref={primaryRef} onClick={next}>
                Start tour
              </button>
              <button type="button" className="btn small secondary" onClick={() => finish("skipped")}>
                Not now
              </button>
            </>
          ) : (
            <>
              <button type="button" className="tour-skip" onClick={() => finish("skipped")}>
                Skip tour
              </button>
              <span className="tour-nav">
                {run.index > 0 && (
                  <button type="button" className="btn small secondary" onClick={back}>
                    Back
                  </button>
                )}
                <button
                  type="button"
                  className="btn small"
                  ref={primaryRef}
                  onClick={last ? () => finish("done") : next}
                >
                  {last ? "Done" : "Next"}
                </button>
              </span>
            </>
          )}
        </div>
      </div>
    </div>,
    document.body
  );
}
