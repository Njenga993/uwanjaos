import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import Avatar from "../components/Avatar";
import Icon from "../components/Icons";
import Logo from "../components/Logo";
import ThemeToggle from "../components/ThemeToggle";
import { displayName, fullName } from "../auth/displayName";
import { useAuth } from "../auth/useAuth";
import { useOfficialWorkspace } from "../auth/useOfficialWorkspace";
import { workspacesFor } from "../auth/workspaces";
import Tour from "../tour/Tour";
import { hasReplay } from "../tour/steps";
import "../nav.css";
import "../profile.css";

// Logged-in shell: a sidebar on desktop, a slide-in drawer on phones.
export default function PortalLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [tourRun, setTourRun] = useState(0); // goes up each time "Take the tour" is pressed
  const official = useOfficialWorkspace().workspace;
  const spaces = [...workspacesFor(user), ...(official ? [official] : [])];

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    document.body.style.overflow = open ? "hidden" : "";
    return () => {
      document.body.style.overflow = "";
    };
  }, [open]);

  async function onLogout() {
    await logout();
    navigate("/");
  }

  const link = ({ isActive }) => `side-link${isActive ? " active" : ""}`;

  return (
    <div className="app">
      <Tour key={pathname} pathname={pathname} replayKey={tourRun} />
      <div className={`scrim ${open ? "open" : ""}`} onClick={() => setOpen(false)} />

      <aside className={`sidebar ${open ? "open" : ""}`} aria-label="Portal navigation">
        <Link to="/portal" className="side-brand" aria-label="UwanjaOS portal home">
          <Logo tone="dark" size={34} />
        </Link>

        {spaces.length > 1 && (
          <nav className="side-nav">
            <NavLink to="/portal" end className={link}>
              <Icon name="home" /> All workspaces
            </NavLink>
          </nav>
        )}

        <p className="side-label">{spaces.length === 1 ? "Your workspace" : "Workspaces"}</p>
        <nav className="side-nav" aria-label="Workspaces" data-tour="workspaces">
          {spaces.map((space) => (
            <NavLink key={space.to} to={space.to} className={link}>
              <Icon name={space.kind === "team" ? "users" : space.kind === "official" ? "flag" : "shield"} />
              <span className="side-text">
                <strong>{space.name}</strong>
                <small>{space.kind === "team" ? "Team" : space.kind === "official" ? "Official" : "Organiser"}</small>
              </span>
            </NavLink>
          ))}
          {spaces.length === 0 && <span className="side-label" style={{ margin: "0 12px" }}>None yet</span>}
        </nav>

        <nav className="side-nav" style={{ marginTop: 10 }}>
          <NavLink to="/portal/register-club" className={link} data-tour="register-club">
            <Icon name="plus" /> Register a club
          </NavLink>
        </nav>

        <div className="side-foot">
          <Link to="/" className="side-link">
            <Icon name="globe" /> Public site
          </Link>
          {hasReplay(pathname) && (
            <button
              type="button"
              className="side-link"
              data-tour="take-tour"
              onClick={() => {
                setOpen(false);
                setTourRun((n) => n + 1);
              }}
            >
              <Icon name="help" /> Take the tour
            </button>
          )}
          <ThemeToggle className="in-side side-link" label />
          <NavLink
            to="/portal/profile"
            className={({ isActive }) => `side-user${isActive ? " active" : ""}`}
            title="Your profile"
            data-tour="profile"
          >
            <Avatar user={user} />
            <span className="side-user-name">
              <strong>{displayName(user)}</strong>
              {fullName(user) && <span>{user?.email}</span>}
            </span>
          </NavLink>
          <button type="button" className="side-link" onClick={onLogout}>
            <Icon name="logout" /> Log out
          </button>
        </div>
      </aside>

      <div className="app-main">
        <div className="app-topbar">
          <Link to="/portal" aria-label="UwanjaOS portal home">
            <Logo tone="dark" size={30} />
          </Link>
          <div className="topbar-actions">
            <ThemeToggle />
          <button
            type="button"
            className="icon-btn"
            data-tour="menu"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
          >
            <Icon name={open ? "close" : "menu"} />
          </button>
          </div>
        </div>
        <main className="app-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
