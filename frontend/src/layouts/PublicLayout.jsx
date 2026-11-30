import { Link, Outlet } from "react-router-dom";

import { useAuth } from "../auth/useAuth";

export default function PublicLayout() {
  const { status, logout } = useAuth();

  return (
    <div className="shell">
      <header className="site-header">
        <div className="container header-inner">
          <Link to="/" className="logo">
            UwanjaOS
          </Link>
          <span className="tagline">the digital pitch for Kenyan football</span>

          <nav className="nav" aria-label="Account">
            {status === "authenticated" && (
              <>
                <Link to="/portal">Portal</Link>
                <button className="link-button" onClick={logout}>
                  Log out
                </button>
              </>
            )}
            {status === "anonymous" && (
              <>
                <Link to="/account/login">Log in</Link>
                <Link to="/account/signup" className="nav-cta">
                  Sign up
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main className="container">
        <Outlet />
      </main>

      <footer className="site-footer">
        <div className="container">UwanjaOS</div>
      </footer>
    </div>
  );
}