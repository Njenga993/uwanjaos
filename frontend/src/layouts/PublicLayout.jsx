import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

import Logo from "../components/Logo";
import SearchBox from "../components/SearchBox";
import ThemeToggle from "../components/ThemeToggle";
import { useAuth } from "../auth/useAuth";
import "../nav.css";

export default function PublicLayout() {
  const { status, logout } = useAuth();
  const [open, setOpen] = useState(false); // mobile sheet
  const [scrolled, setScrolled] = useState(false);
  const { pathname } = useLocation();

  const isHome = pathname === "/";

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);

  const authed = status === "authenticated";

  return (
    <div className="shell">
      <header className={`pill-wrap ${scrolled ? "scrolled" : ""}`}>
        <div className="pill">
          <Link to="/" className="pill-logo" aria-label="UwanjaOS home">
            <Logo tone="dark" size={34} />
          </Link>

          <nav className="pill-links" aria-label="Main">
            <NavLink to="/" end>Competitions</NavLink>
            <NavLink to="/players">Players</NavLink>
            <NavLink to="/news">News</NavLink>

            <div className="has-menu">
              <button type="button" className="menu-trigger" aria-haspopup="true">
                Platform <span className="chev" aria-hidden="true" />
              </button>
              <div className="mega" role="menu">
                <ul>
                  <li>
                    <Link to="/account/signup" role="menuitem">
                      <strong>For clubs</strong>
                      <span>Register squads, enter leagues, pay fees by M-Pesa.</span>
                    </Link>
                  </li>
                  <li>
                    <Link to="/account/signup" role="menuitem">
                      <strong>For organisers</strong>
                      <span>Fixtures, results, standings and match reports.</span>
                    </Link>
                  </li>
                  <li>
                    <Link to="/" role="menuitem">
                      <strong>Live scores</strong>
                      <span>Tables, results and top scorers, open to everyone.</span>
                    </Link>
                  </li>
                </ul>
                <Link to="/account/signup" className="mega-card" role="menuitem">
                  <span className="mega-card-text">
                    <b>Run your league</b>
                    <small>Create a free account</small>
                  </span>
                </Link>
              </div>
            </div>

            {authed && <Link to="/portal">Portal</Link>}
          </nav>

          <SearchBox />

          <div className="pill-actions">
            {authed ? (
              <>
                <button type="button" className="pill-signin" onClick={logout}>Log out</button>
                <Link to="/portal" className="pill-cta">Open portal</Link>
              </>
            ) : (
              <>
                <Link to="/account/login" className="pill-signin">Sign in</Link>
                <Link to="/account/signup" className="pill-cta">Get started</Link>
              </>
            )}
          </div>

          <ThemeToggle />

          <button
            type="button"
            className="pill-burger"
            aria-expanded={open}
            aria-controls="pill-sheet"
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpen((v) => !v)}
          >
            <span /><span />
          </button>
        </div>

        <div id="pill-sheet" className={`pill-sheet ${open ? "open" : ""}`}>
          <SearchBox variant="sheet" onDone={() => setOpen(false)} />
          <NavLink to="/" end>Competitions</NavLink>
          <NavLink to="/players">Players</NavLink>
          <NavLink to="/news">News</NavLink>
          <Link to="/account/signup">For clubs</Link>
          <Link to="/contact">Contact</Link>
          <Link to="/account/signup">For organisers</Link>
          {authed ? (
            <>
              <Link to="/portal">Portal</Link>
              <button type="button" onClick={logout}>Log out</button>
            </>
          ) : (
            <>
              <Link to="/account/login">Sign in</Link>
              <Link to="/account/signup" className="sheet-cta">Get started</Link>
            </>
          )}
        </div>
      </header>

      <div className="print-only print-brand">
        <strong>UwanjaOS</strong>
        <span>{window.location.origin}</span>
        <span>Printed {new Date().toLocaleDateString("en-KE", { dateStyle: "long" })}</span>
      </div>

      <main className={isHome ? "page-bleed" : "container page"}>
        <Outlet />
      </main>

      <footer className="site-foot">
        <div className="container foot-grid">
          <div className="foot-about">
            <Logo tone="dark" size={30} />
            <p>The digital pitch for Kenyan football. Leagues, squads, fixtures and fees in one place.</p>
          </div>
          <div className="foot-col">
            <h4>Follow</h4>
            <Link to="/">Competitions</Link>
            <Link to="/">Live tables</Link>
            <Link to="/">Top scorers</Link>
            <Link to="/players">Players</Link>
            <Link to="/news">News</Link>
          </div>
          <div className="foot-col">
            <h4>Clubs</h4>
            <Link to="/account/signup">Register a club</Link>
            <Link to="/account/signup">Enter a league</Link>
            <Link to="/account/login">Club portal</Link>
          </div>
          <div className="foot-col">
            <h4>Organisers</h4>
            <Link to="/account/signup">Run a competition</Link>
            <Link to="/account/login">Organiser portal</Link>
          </div>
          <div className="foot-col">
            <h4>Account</h4>
            <Link to="/account/login">Sign in</Link>
            <Link to="/account/signup">Create account</Link>
            <Link to="/contact">Contact us</Link>
          </div>
        </div>
        <div className="container foot-base">
          <span>&copy; {new Date().getFullYear()} UwanjaOS. Made in Kenya.</span>
          <span className="foot-legal">
            <Link to="/terms">Terms</Link>
            <Link to="/privacy">Privacy</Link>
            <span>Aligned with FKF competition rules.</span>
          </span>
        </div>
        <div className="foot-wordmark" aria-hidden="true">UwanjaOS</div>
      </footer>
    </div>
  );
}
