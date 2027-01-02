import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { listCompetitions } from "../../api/organiser";
import { fetchOrganisation } from "../../api/organisations";
import NoAccess from "../../components/NoAccess";
import PageHeader, { Stats } from "../../components/PageHeader";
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
  const approved = competitions.reduce((n, c) => n + (c.approved_teams ?? 0), 0);
  const pending = competitions.reduce((n, c) => n + (c.pending_teams ?? 0), 0);
  const fixtures = competitions.reduce((n, c) => n + (c.fixtures ?? 0), 0);

  return (
    <>
      <PageHeader
        eyebrow="Organiser portal"
        title={org.name}
        meta={org.scopes.map((s) =>
          s.admin_unit ? `${s.role_label} for ${s.admin_unit.name}` : s.role_label
        )}
        actions={
          <>
            <Link className="btn secondary" to={`/portal/org/${orgSlug}/officials`} data-tour="officials">
              Match officials
            </Link>
            {canCreate && !creating && (
              <button className="btn" data-tour="new-competition" onClick={() => setCreating(true)}>
                + New competition
              </button>
            )}
          </>
        }
      />

      <Stats
        tour="org-stats"
        items={[
          { label: "Competitions", value: competitions.length },
          { label: "Clubs approved", value: approved },
          {
            label: "Awaiting review",
            value: pending,
            tone: pending > 0 ? "warn" : "",
            note: pending > 0 ? "Open a competition to review" : "All caught up",
          },
          { label: "Fixtures", value: fixtures },
        ]}
      />

      {creating && (
        <NewCompetitionForm
          slug={orgSlug}
          onCancel={() => setCreating(false)}
          onCreated={(created) => navigate(`/portal/org/${orgSlug}/competitions/${created.id}`)}
        />
      )}

      <div className="section-head">
        <h2>Competitions</h2>
      </div>

      {competitions.length === 0 ? (
        <div className="empty-inline" data-tour="competitions">
          {canCreate
            ? "No competitions yet. Create your first one."
            : "There are no competitions in your area yet."}
        </div>
      ) : (
        <ul className="competition-list">
          {competitions.map((c, i) => (
            <li key={c.id} data-tour={i === 0 ? "competitions" : undefined}>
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
                <span className="card-cta">Manage &rarr;</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
