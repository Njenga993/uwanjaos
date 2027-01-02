import { Link, Navigate } from "react-router-dom";

import Icon from "../../components/Icons";
import PageHeader from "../../components/PageHeader";
import { useAuth } from "../../auth/useAuth";
import { useOfficialWorkspace } from "../../auth/useOfficialWorkspace";
import { workspacesFor } from "../../auth/workspaces";

export default function PortalHome() {
  const { user } = useAuth();
  const { ready, workspace: official } = useOfficialWorkspace();
  const spaces = [...workspacesFor(user), ...(official ? [official] : [])];

  if (!ready) return <p className="muted center-pad">Loading...</p>;

  // One workspace: go straight in.
  if (spaces.length === 1) return <Navigate to={spaces[0].to} replace />;

  if (spaces.length === 0) {
    return (
      <div className="empty-state">
        <p className="workspace-kind">Welcome</p>
        <h1>Let's get your club on the pitch</h1>
        <p className="muted">
          You are signed in as <strong>{user.email}</strong>. You are not part of a club or
          organisation yet.
        </p>
        <div className="empty-state-actions">
          <Link className="btn" to="/portal/register-club" data-tour="start-register">
            Register your club
          </Link>
        </div>
        <p className="muted small-text">Organisers are added by UwanjaOS.</p>
      </div>
    );
  }

  return (
    <>
      <PageHeader
        eyebrow="Portal"
        title="Your workspaces"
        meta={["Select a workspace to manage your teams and competitions."]}
        actions={
          <Link to="/portal/register-club" className="btn secondary">
            <Icon name="plus" size={16} /> Register a club
          </Link>
        }
      />

      <ul className="workspace-grid">
        {spaces.map((space) => (
          <li key={space.to}>
            <Link to={space.to} className="workspace-card">
              <div className="workspace-card-header">
                <span className="workspace-kind">
                  {space.kind === "team" ? "Team" : space.kind === "official" ? "Official" : "Organiser"}
                </span>
                <Icon name="arrow" />
              </div>
              <strong className="workspace-name">{space.name}</strong>
              <span className="workspace-roles">{space.roles.join(", ")}</span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
