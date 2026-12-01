import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { fetchOrganisation } from "../../api/organisations";
import NoAccess from "../../components/NoAccess";

const ACTION_LABELS = {
  "competition.manage": "Create and manage competitions, fees and fixtures",
  "entry.review": "Approve or reject team entries",
  "result.enter": "Enter match results",
  "member.manage": "Give people roles",
};

export default function OrganiserHome() {
  const { orgSlug } = useParams();
  // "loading" | "ready" | "denied" | "error"
  const [state, setState] = useState({ phase: "loading", org: null });

  useEffect(() => {
    let ignore = false;
    setState({ phase: "loading", org: null });
    fetchOrganisation(orgSlug)
      .then((res) => {
        if (ignore) return;
        if (res.status === 200) setState({ phase: "ready", org: res.data });
        else setState({ phase: "denied", org: null });
      })
      .catch(() => !ignore && setState({ phase: "error", org: null }));
    return () => {
      ignore = true;
    };
  }, [orgSlug]);

  if (state.phase === "loading") return <p className="muted">Loading...</p>;
  if (state.phase === "denied") return <NoAccess />;
  if (state.phase === "error")
    return <p className="notice error">Could not reach the server.</p>;

  const { org } = state;
  return (
    <section>
      <p className="workspace-kind">Organiser portal</p>
      <h1>{org.name}</h1>

      <h2>Your roles</h2>
      <ul>
        {org.scopes.map((s, i) => (
          <li key={i}>
            {s.role_label}
            {s.admin_unit ? ` for ${s.admin_unit.name}` : " (whole organisation)"}
          </li>
        ))}
      </ul>

      <h2>What you can do</h2>
      <ul>
        {org.actions.map((a) => (
          <li key={a}>{ACTION_LABELS[a] ?? a}</li>
        ))}
      </ul>
    </section>
  );
}