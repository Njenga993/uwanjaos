import { Navigate, Outlet, useLocation, useParams } from "react-router-dom";

import NoAccess from "../components/NoAccess";
import { useAuth } from "./useAuth";
import { workspacesFor } from "./workspaces";

// Wraps every logged-in page. This is for convenience: the real access
// checks happen on the server for every request.
export function RequireAuth() {
  const { status, refresh } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return <p className="muted center-pad">Loading...</p>;
  }
  if (status === "error") {
    return (
      <div className="container center-pad">
        <p className="notice error">Could not reach the server.</p>
        <button className="btn" onClick={refresh}>
          Try again
        </button>
      </div>
    );
  }
  if (status === "anonymous") {
    return <Navigate to="/account/login" replace state={{ from: location }} />;
  }
  return <Outlet />;
}

// Only lets in users who hold a membership in the workspace named by the URL.
export function RequireWorkspace({ kind }) {
  const { user } = useAuth();
  const params = useParams();

  const wanted =
    kind === "team"
      ? `/portal/team/${params.clubId}`
      : `/portal/org/${params.orgSlug}`;
  const workspace = workspacesFor(user).find(
    (w) => w.kind === kind && w.to === wanted
  );

  if (!workspace) return <NoAccess />;
  return <Outlet context={workspace} />;
}