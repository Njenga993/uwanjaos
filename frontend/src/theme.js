// Light / dark theme. The choice is kept in the browser; until someone picks,
// the site uses the dark UwanjaOS look.
const KEY = "uwanjaos-theme";
const META_COLOR = { light: "#f6f4ec", dark: "#0d1511" };

export function getTheme() {
  const set = document.documentElement.getAttribute("data-theme");
  return set === "light" ? "light" : "dark";
}

export function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", META_COLOR[theme]);
}

export function chooseTheme(theme) {
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    /* private mode: the choice just lasts until the page is closed */
  }
  applyTheme(theme);
  window.dispatchEvent(new CustomEvent("uwanjaos-theme", { detail: theme }));
}

// Same rule as the small script in index.html, which runs before the page is
// painted so there is no flash of the wrong theme.
export function savedTheme() {
  try {
    const v = localStorage.getItem(KEY);
    return v === "light" || v === "dark" ? v : null;
  } catch {
    return null;
  }
}
