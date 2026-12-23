import { useState } from "react";
import { Link } from "react-router-dom";

// Pieces shared by every account page: the logo lockup and the round status
// icons used on "check your email", "link expired" and similar screens.

export function Wordmark({ light = false }) {
  return (
    <span className={`wordmark ${light ? "light" : ""}`}>
      <span className="wordmark-a">Uwanja</span>
      <span className="wordmark-b">OS</span>
    </span>
  );
}

export function BrandLockup({ light = false }) {
  const [broken, setBroken] = useState(false);
  return (
    <Link to="/" className="auth-brand-lockup" aria-label="UwanjaOS home">
      {!broken && (
        <img src="/uwanjaos_icon.png" alt="" className="auth-icon" onError={() => setBroken(true)} />
      )}
      <Wordmark light={light} />
    </Link>
  );
}

const ICONS = {
  mail: "M4 6h16a1 1 0 011 1v10a1 1 0 01-1 1H4a1 1 0 01-1-1V7a1 1 0 011-1zm0 1l8 6 8-6",
  success: "M5 12.5l4.5 4.5L19 7.5",
  warning: "M12 8v5m0 3.5h.01M10.3 4.2L2.6 17.5A2 2 0 004.3 20.5h15.4a2 2 0 001.7-3L13.7 4.2a2 2 0 00-3.4 0z",
  key: "M15 7a4 4 0 11-3.9 4.9L4 19v-2.5H6V14.5h2.5l2.6-2.6A4 4 0 0115 7zm1.5 1.5h.01",
};

// tone: "info" (green), "success" (green, filled), "warning" (orange)
export function StatusIcon({ name, tone = "info" }) {
  return (
    <span className={`auth-status ${tone}`} aria-hidden="true">
      <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor"
           strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <path d={ICONS[name]} />
      </svg>
    </span>
  );
}
