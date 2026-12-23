import { useEffect, useState } from "react";

import { chooseTheme, getTheme } from "../theme";

const SUN = "M12 16a4 4 0 100-8 4 4 0 000 8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4";
const MOON = "M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z";

// Sun/moon button. Shows the theme you would switch TO.
export default function ThemeToggle({ className = "", label = false }) {
  const [theme, setTheme] = useState(getTheme);

  useEffect(() => {
    const on = (e) => setTheme(e.detail);
    window.addEventListener("uwanjaos-theme", on);
    return () => window.removeEventListener("uwanjaos-theme", on);
  }, []);

  const next = theme === "dark" ? "light" : "dark";
  const text = `Switch to ${next} mode`;
  return (
    <button
      type="button"
      className={`theme-toggle ${className}`}
      onClick={() => chooseTheme(next)}
      aria-label={text}
      title={text}
    >
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d={theme === "dark" ? SUN : MOON} />
      </svg>
      {label && <span>{next === "light" ? "Light mode" : "Dark mode"}</span>}
    </button>
  );
}
