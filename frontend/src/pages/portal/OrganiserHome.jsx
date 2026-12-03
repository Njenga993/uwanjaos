import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { listCompetitions } from "../../api/organiser";
import { fetchOrganisation } from "../../api/organisations";
import NoAccess from "../../components/NoAccess";
import { formatDate, formatFee } from "../../utils/format";
import NewCompetitionForm from "./NewCompetitionForm";

export default function OrganiserHome() {
  const { orgSlug } = useParams();
  const navigate = useNavigate();

  // "loading" | "ready" | "denied" | "error"
  const [phase, setPhase] = useState("loading");
  const [org, setOrg] = useState(null);
  const [competitions, setCompetitions] = useState([]);
  const [creating, setCreating] = useState(false);

  const load = useCallback(async () => {
    try {
      const [orgRes, compRes] = await Promise.all([
        fetchOrganisation(orgSlug),
        listCompetitions(orgSlug),
      ]);
      if (orgRes.status !== 200) return setPhase("denied");
      setOrg(orgRes.data);
      setCompetitions(compRes.status === 200 ? compRes.data : []);
      setPhase("ready");
    } catch {
      setPhase("error");
    }
  }, [orgSlug]);

  useEffect(() => {
    setPhase("loading");
    load();
  }, [load]);

  if (phase === "loading") return <p className="muted">Loading...</p>;
  if (phase === "denied") return <NoAccess />;
  if (phase === "error") return <p className="notice error">Could not reach the server.</p>;

  const canCreate = org.actions.includes("competition.manage");

  return (
    <section>
      <p className="workspace-kind">Organiser portal</p>
      <h1>{org.name}</h1>
      <p className="muted">
        {org.scopes
          .map((s) => (s.admin_unit ? `${s.role_label} for ${s.admin_unit.name}` : s.role_label))
          .join(" | ")}
      </p>

      <div className="section-head">
        <h2>Competitions</h2>
        {canCreate && !creating && (
          <button className="btn" onClick={() => setCreating(true)}>
            New competition
          </button>
        )}
      </div>

      {creating && (
        <NewCompetitionForm
          slug={orgSlug}
          onCancel={() => setCreating(false)}
          onCreated={(created) => navigate(`/portal/org/${orgSlug}/competitions/${created.id}`)}
        />
      )}

      {competitions.length === 0 ? (
        <p className="muted">
          {canCreate
            ? "No competitions yet. Create your first one."
            : "There are no competitions in your area yet."}
        </p>
      ) : (
        <ul className="competition-list">
          {competitions.map((c) => (
            <li key={c.id}>
              <Link to={`/portal/org/${orgSlug}/competitions/${c.id}`} className="competition-card">
                <strong>{c.name}</strong>
                <span className="muted">
                  {[c.league?.name, c.season?.name].filter(Boolean).join(" - ") ||
                    "Organisation level"}
                </span>
                <span className="muted">
                  Starts {formatDate(c.starts_on)} | Entry: {formatFee(c.entry_fee_cents, c.currency)}
                </span>
                <span className="chips">
                 {c.entries_open && <span className="chip good">Entries open</span>}
                  <span className="chip">{c.approved_teams} approved</span>
                  {c.pending_teams > 0 && <span className="chip warn">{c.pending_teams} pending</span>}
                  <span className="chip">{c.fixtures} fixtures</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}