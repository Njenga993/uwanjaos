import { Link, Outlet } from "react-router-dom";

export default function AuthLayout() {
  return (
    <div className="auth-shell">
      <Link to="/" className="auth-brand">
        UwanjaOS
      </Link>
      <main className="auth-card">
        <Outlet />
      </main>
    </div>
  );
}