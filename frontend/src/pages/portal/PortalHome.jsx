import { Link, Navigate } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";
import { workspacesFor } from "../../auth/workspaces";

export default function PortalHome() {
  const { user } = useAuth();
  const spaces = workspacesFor(user);

  // One workspace: go straight in.
  if (spaces.length === 1) return <Navigate to={spaces[0].to} replace />;

  if (spaces.length === 0) {
    return (
      <section>
        <h1>Welcome</h1>
        <p>
          You are signed in as <strong>{user.email}</strong>. You are not part of
          a club or organisation yet.
        </p>
        <p>
          <Link className="btn" to="/portal/register-club">
            Register your club
          </Link>
        </p>
        <p className="muted">Organisers are added by UwanjaOS.</p>
      </section>
    );
  }

  return (
    <section>
      <h1>Your workspaces</h1>
      <ul className="workspace-list">
        {spaces.map((space) => (
          <li key={space.to}>
            <Link to={space.to} className="workspace-card">
              <span className="workspace-kind">
                {space.kind === "team" ? "Team" : "Organiser"}
              </span>
              <strong>{space.name}</strong>
              <span className="muted">{space.roles.join(", ")}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}