import { useOutletContext } from "react-router-dom";

export default function TeamHome() {
  const workspace = useOutletContext();
  return (
    <section>
      <p className="workspace-kind">Team portal</p>
      <h1>{workspace.name}</h1>
      <p className="muted">Your role: {workspace.roles.join(", ")}</p>
      <p>
        Squad management, fixtures and competition entries will appear here.
      </p>
    </section>
  );
}