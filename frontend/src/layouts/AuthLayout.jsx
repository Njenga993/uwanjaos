import { Link, Outlet } from "react-router-dom";

import Logo from "../components/Logo";

export default function AuthLayout() {
  return (
    <div className="auth-shell">
      <Link to="/" className="logo" aria-label="UwanjaOS home" style={{ marginBottom: 22 }}>
        <Logo tone="dark" size={38} />
      </Link>
      <main className="auth-card">
        <Outlet />
      </main>
    </div>
  );
}
