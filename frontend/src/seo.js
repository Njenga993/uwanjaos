// Page titles and descriptions for every route, and the code that writes them
// into the page's <head>. One table here instead of a title in 30 files.
import { matchPath } from "react-router-dom";

export const SITE_NAME = "UwanjaOS";
const HOME_TITLE = "UwanjaOS | Kenyan football leagues, tables and fixtures";
const DEFAULT_DESCRIPTION =
  "Follow league tables, fixtures, results, top scorers and match lineups for Kenyan football leagues and cups. Clubs and organisers manage squads, entries and fixtures on UwanjaOS.";

// [route pattern, title, description, private?]. Private pages (accounts and
// the portal) are kept out of search results.
const ROUTES = [
  ["/", null, DEFAULT_DESCRIPTION],
  ["/competitions/:id/standings", "League table", "The current league table: points, goal difference and form for every team."],
  ["/competitions/:id/results", "Fixtures and results", "Every fixture and result in the competition, with scorers, cards and match reports."],
  ["/competitions/:id/form", "Team form", "Who is in form: each team's results over their last five matches."],
  ["/competitions/:id/scorers", "Top scorers", "The leading goal scorers in the competition."],
  ["/competitions/:id/fairplay", "Fair play table", "Yellow and red cards by team, ranked by discipline."],
  ["/players", "Players", "Search registered players by name, club and position."],
  ["/players/:id", "Player profile", "Goals, assists, cards and recent matches for this player."],
  ["/teams/:id", "Club profile", "Results, squad and league position for this club."],
  ["/search", "Search", "Search clubs, players and competitions on UwanjaOS."],
  ["/news", "News", "The latest news from Kenyan football leagues on UwanjaOS."],
  ["/news/:slug", "News", "News from Kenyan football leagues on UwanjaOS."],
  ["/contact", "Contact us", "Get in touch with the UwanjaOS team."],
  ["/privacy", "Privacy notice", "How UwanjaOS collects, uses and protects personal data under the Kenya Data Protection Act."],
  ["/terms", "Terms of use", "The terms for using UwanjaOS."],

  ["/account/login", "Log in", "Log in to UwanjaOS.", true],
  ["/account/signup", "Create your account", "Create a UwanjaOS account for your club.", true],
  ["/account/check-email", "Check your email", "Confirm your email address.", true],
  ["/account/verify-email/:key", "Confirm your email", "Confirm your email address.", true],
  ["/account/password/reset", "Reset your password", "Reset your UwanjaOS password.", true],
  ["/account/password/reset/key/:key", "Choose a new password", "Choose a new UwanjaOS password.", true],

  ["/portal", "Your workspaces", "Your UwanjaOS workspaces.", true],
  ["/portal/register-club", "Register your club", "Register your club on UwanjaOS.", true],
  ["/portal/team/:id", "Team portal", "Manage your club: entries, players, squads and lineups.", true],
  ["/portal/officiating", "Officiating", "Your match appointments.", true],
  ["/portal/org/:slug", "Organiser portal", "Manage your competitions.", true],
  ["/portal/org/:slug/officials", "Officials", "Manage match officials.", true],
  ["/portal/org/:slug/competitions/:id", "Manage competition", "Manage fixtures, entries and results.", true],
];

export function routeMeta(pathname) {
  const clean = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  for (const [pattern, title, description, isPrivate] of ROUTES) {
    if (matchPath({ path: pattern, end: true }, clean)) {
      return { title, description, noindex: Boolean(isPrivate) };
    }
  }
  // Anything else is the "page not found" screen.
  return { title: "Page not found", description: DEFAULT_DESCRIPTION, noindex: true };
}

export function fullTitle(title) {
  return title ? `${title} | ${SITE_NAME}` : HOME_TITLE;
}

export const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

// Short text for a description tag.
export function clip(text, max = 160) {
  const t = String(text ?? "").replace(/\s+/g, " ").trim();
  return t.length <= max ? t : `${t.slice(0, max - 1).trimEnd()}…`;
}

function setTag(selector, create, content) {
  let el = document.head.querySelector(selector);
  if (!el) {
    el = document.createElement(create.tag);
    for (const [k, v] of Object.entries(create.attrs)) el.setAttribute(k, v);
    document.head.appendChild(el);
  }
  el.setAttribute(create.valueAttr, content);
}

const meta = (name, content) =>
  setTag(`meta[name="${name}"]`, { tag: "meta", attrs: { name }, valueAttr: "content" }, content);
const og = (property, content) =>
  setTag(`meta[property="${property}"]`, { tag: "meta", attrs: { property }, valueAttr: "content" }, content);

export function applyMeta({ title, description, noindex }, pathname) {
  const t = fullTitle(title);
  const d = description || DEFAULT_DESCRIPTION;
  const url = `${window.location.origin}${pathname}`;
  document.title = t;
  meta("description", d);
  meta("robots", noindex ? "noindex,nofollow" : "index,follow");
  meta("twitter:title", t);
  meta("twitter:description", d);
  og("og:title", t);
  og("og:description", d);
  og("og:url", url);
  setTag('link[rel="canonical"]', { tag: "link", attrs: { rel: "canonical" }, valueAttr: "href" }, url);
}

// Pages that load their own data (a team, a news story...) can improve on the
// table's wording once they know the name. Kept per address so it never leaks
// to the next page.
let dynamic = { path: null, meta: null };

export function currentMeta(pathname) {
  const base = routeMeta(pathname);
  return dynamic.path === pathname ? { ...base, ...dynamic.meta } : base;
}

export function setDynamicMeta(pathname, patch) {
  dynamic = { path: pathname, meta: patch };
  applyMeta(currentMeta(pathname), pathname);
}

export function clearDynamicMeta(pathname) {
  if (dynamic.path === pathname) dynamic = { path: null, meta: null };
}
