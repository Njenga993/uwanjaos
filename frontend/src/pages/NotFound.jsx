import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="auth-shell">
      <main className="auth-card">
        <h1>Page not found</h1>
        <p>
          <Link to="/">Go to the home page</Link>
        </p>
      </main>
    </div>
  );
}