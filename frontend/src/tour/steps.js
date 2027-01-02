// Guided tours for the portal.
//
// A step points at an element carrying data-tour="name". Steps whose element is
// not on screen (for example a button this person may not use) are left out.
// On phones the sidebar is a drawer, so a step can name a mobileTarget instead.

export const MOBILE_MAX = 960;

const REPLAY = {
  target: "take-tour",
  mobileTarget: "menu",
  title: "Replay this tour any time",
  body: "Choose Take the tour in the sidebar whenever you want a reminder of where things are.",
  mobileBody: "Open the menu and choose Take the tour whenever you want a reminder of where things are.",
};

const WORKSPACES = {
  target: "workspaces",
  mobileTarget: "menu",
  title: "Switch between workspaces",
  body: "If you belong to more than one club or organisation, each one is listed here. You can also register another club.",
  mobileBody: "Open the menu to switch between your clubs and organisations, change the theme or log out.",
};

export const TOURS = {
  team: {
    ready: "team-stats",
    welcome: {
      title: "Welcome to your team portal",
      body: "This short tour shows where to register players, enter competitions and keep your club up to date. You can skip it now and replay it later.",
    },
    steps: [
      {
        target: "team-stats",
        title: "Your club at a glance",
        body: "These tiles show your competition entries, how many are approved, any entry fees waiting to be paid, and how many competitions are open to enter.",
      },
      {
        target: "tab-entries",
        title: "Enter competitions and pay fees",
        body: "See the competitions that are taking entries, apply for one, and pay the entry fee by M-Pesa. The status of each entry is shown here.",
      },
      {
        target: "tab-players",
        title: "Register your players",
        body: "Add the players in your club and keep their details up to date.",
      },
      {
        target: "tab-squads",
        title: "Submit a squad for each competition",
        body: "Choose the players you are putting forward for a competition. This opens up once you have entered one.",
      },
      {
        target: "tab-lineups",
        title: "Set your match lineup",
        body: "Pick who starts and who is on the bench for your matches.",
      },
      {
        target: "tab-club",
        title: "Keep your club details current",
        body: "Update your club name, county and home venue, and upload your crest. The crest appears next to your name in tables and fixtures.",
      },
      WORKSPACES,
      REPLAY,
    ],
  },

  organiser: {
    ready: "org-stats",
    welcome: {
      title: "Welcome to your organiser portal",
      body: "This short tour shows where to run competitions, review club entries and appoint match officials. You can skip it now and replay it later.",
    },
    steps: [
      {
        target: "org-stats",
        title: "Your competitions at a glance",
        body: "See how many competitions you run, how many clubs are approved, how many entries are waiting for your review, and how many fixtures are scheduled.",
      },
      {
        target: "new-competition",
        title: "Create a competition",
        body: "Set the name, season, entry fee and dates, then open entries so clubs can apply.",
      },
      {
        target: "competitions",
        title: "Manage each competition",
        body: "Open a competition to review club entries, approve teams, schedule fixtures and check results.",
      },
      {
        target: "officials",
        title: "Appoint match officials",
        body: "Keep your list of referees and commissioners here and appoint them to matches.",
      },
      WORKSPACES,
      REPLAY,
    ],
  },

  official: {
    ready: "official-stats",
    welcome: {
      title: "Welcome, match official",
      body: "This short tour shows where your appointments are and how to record a match. You can skip it now and replay it later.",
    },
    steps: [
      {
        target: "official-stats",
        title: "Your appointments at a glance",
        body: "See how many matches are coming up, how many you record, and how many you have officiated.",
      },
      {
        target: "upcoming",
        title: "Your upcoming matches",
        body: "Matches you are appointed to appear here. If you are the centre referee or the commissioner, you can record the match from this list.",
      },
      WORKSPACES,
      REPLAY,
    ],
  },

  start: {
    ready: "start-register",
    welcome: {
      title: "Welcome to UwanjaOS",
      body: "You are signed in, but you are not part of a club yet. This takes a few seconds.",
    },
    steps: [
      {
        target: "start-register",
        title: "Register your club",
        body: "Start here. Once your club is registered you get a team portal where you can enter competitions and register players.",
      },
    ],
  },
};

export function tourForPath(pathname) {
  if (/^\/portal\/?$/.test(pathname)) return "start";
  if (/^\/portal\/team\/[^/]+\/?$/.test(pathname)) return "team";
  if (/^\/portal\/org\/[^/]+\/?$/.test(pathname)) return "organiser";
  if (/^\/portal\/officiating\/?$/.test(pathname)) return "official";
  return null;
}

// Pages that get a "Take the tour" button in the sidebar.
export function hasReplay(pathname) {
  const id = tourForPath(pathname);
  return id !== null && id !== "start";
}

export function isWide() {
  return window.innerWidth > MOBILE_MAX;
}

export function targetName(step) {
  return isWide() ? step.target : (step.mobileTarget ?? step.target);
}

// The element a step points at, or null when it is missing or hidden.
export function findTarget(step) {
  const name = targetName(step);
  if (!name) return null;
  const element = document.querySelector(`[data-tour="${name}"]`);
  return element && element.getClientRects().length > 0 ? element : null;
}

export function resolveSteps(tour) {
  return tour.steps.filter((step) => findTarget(step));
}
