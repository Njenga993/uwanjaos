import { Link } from "react-router-dom";

export default function NoAccess() {
  return (
    <section>
      <h1>No access</h1>
      <p className="muted">Your account does not have access to this workspace.</p>
      <p>
        <Link to="/portal">Back to your workspaces</Link>
      </p>
    </section>
  );
}