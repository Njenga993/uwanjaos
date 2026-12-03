import { Link, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/useAuth";

export default function PortalLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function onLogout() {
    await logout();
    navigate("/");
  }

  return (
    <div className="shell">
      <header className="site-header">
        <div className="container header-inner">
          <Link to="/portal" className="logo">
            UwanjaOS
          </Link>
          <span className="tagline">Portal</span>

          <nav className="nav" aria-label="Portal">
            <Link to="/portal/register-club">Register a club</Link>
            <Link to="/">Public site</Link>
            <span className="nav-user">{user.email}</span>
            <button className="link-button" onClick={onLogout}>
              Log out
            </button>
          </nav>
        </div>
      </header>

      <main className="container">
        <Outlet />
      </main>
    </div>
  );
}