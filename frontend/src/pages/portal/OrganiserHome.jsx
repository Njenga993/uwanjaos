import { useOutletContext } from "react-router-dom";

export default function OrganiserHome() {
  const workspace = useOutletContext();
  return (
    <section>
      <p className="workspace-kind">Organiser portal</p>
      <h1>{workspace.name}</h1>
      <p className="muted">Your role: {workspace.roles.join(", ")}</p>
      <p>
        Competitions, entries, fixtures and results will appear here.
      </p>
    </section>
  );
}