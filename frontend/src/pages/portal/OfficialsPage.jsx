import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { createOfficial, deleteOfficial, listOfficials, updateOfficial } from "../../api/officials";
import NoAccess from "../../components/NoAccess";
import PageHeader, { Stats } from "../../components/PageHeader";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

const KINDS = [
  ["referee", "Referee"],
  ["assistant", "Assistant referee"],
  ["commissioner", "Match commissioner"],
];
const BLANK = { name: "", kind: "referee", email: "", phone: "", licence_number: "", county: "" };

// The organisation's register of match officials.
export default function OfficialsPage() {
  const { orgSlug } = useParams();
  const [phase, setPhase] = useState("loading");
  const [data, setData] = useState(null);
  const [form, setForm] = useState(BLANK);
  const [problem, setProblem] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await listOfficials(orgSlug);
      if (res.status !== 200) return setPhase("denied");
      setData(res.data);
      setPhase("ready");
    } catch {
      setPhase("error");
    }
  }, [orgSlug]);

  useEffect(() => {
    load();
  }, [load]);

  async function run(action, after) {
    setBusy(true);
    setProblem(null);
    try {
      const res = await action();
      if (res.status >= 200 && res.status < 300) {
        after?.();
        await load();
      } else setProblem(errorMessages(res).join(" "));
    } catch {
      setProblem(NETWORK_MESSAGE);
    }
    setBusy(false);
  }

  if (phase === "loading") return <p className="muted center-pad">Loading...</p>;
  if (phase === "denied") return <NoAccess />;
  if (phase === "error") return <p className="notice error">{NETWORK_MESSAGE}</p>;

  const officials = data.officials;
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  return (
    <>
      <PageHeader
        back={{ to: `/portal/org/${orgSlug}`, label: "Back to competitions" }}
        eyebrow="Organiser portal"
        title="Match officials"
        meta={["Referees, assistants and commissioners who can be appointed to matches."]}
      />

      <Stats
        items={[
          { label: "On the register", value: officials.length },
          { label: "Active", value: officials.filter((o) => o.is_active).length, tone: "good" },
          { label: "With a login", value: officials.filter((o) => o.has_login).length },
        ]}
      />

      {data.can_manage && (
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault();
            run(() => createOfficial(orgSlug, form), () => setForm(BLANK));
          }}
        >
          <h2>Add an official</h2>
          <div className="player-form">
            <div className="field">
              <label htmlFor="of-name">Full name</label>
              <input id="of-name" value={form.name} onChange={set("name")} required />
            </div>
            <div className="field">
              <label htmlFor="of-kind">Role on the register</label>
              <select id="of-kind" value={form.kind} onChange={set("kind")}>
                {KINDS.map(([v, t]) => (
                  <option key={v} value={v}>{t}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="of-email">Email (their login)</label>
              <input id="of-email" type="email" value={form.email} onChange={set("email")} />
            </div>
            <div className="field">
              <label htmlFor="of-phone">Phone</label>
              <input id="of-phone" value={form.phone} onChange={set("phone")} />
            </div>
            <div className="field">
              <label htmlFor="of-licence">Licence number</label>
              <input id="of-licence" value={form.licence_number} onChange={set("licence_number")} />
            </div>
            <div className="field">
              <label htmlFor="of-county">County</label>
              <input id="of-county" value={form.county} onChange={set("county")} />
            </div>
          </div>
          <p className="hint">
            To record matches, an official signs up at UwanjaOS with the same email. They are linked
            automatically.
          </p>
          {problem && <p className="field-error" role="alert">{problem}</p>}
          <button className="btn" disabled={busy}>Add to register</button>
        </form>
      )}

      <div className="section-head">
        <h2>Register</h2>
      </div>
      {officials.length === 0 ? (
        <div className="empty-inline">No officials yet.</div>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Role</th>
                <th>Licence</th>
                <th>County</th>
                <th>Login</th>
                <th>Matches</th>
                {data.can_manage && <th />}
              </tr>
            </thead>
            <tbody>
              {officials.map((o) => (
                <tr key={o.id} className={o.is_active ? "" : "dimmed"}>
                  <td>
                    <strong>{o.name}</strong>
                    <div className="muted small-text" style={{ margin: 0 }}>{o.email || o.phone}</div>
                  </td>
                  <td>{o.kind_label}</td>
                  <td>{o.licence_number || "-"}</td>
                  <td>{o.county || "-"}</td>
                  <td>
                    {o.has_login ? (
                      <span className="chip good">Linked</span>
                    ) : (
                      <span className="chip warn">{o.email ? "Waiting for sign-up" : "No email"}</span>
                    )}
                  </td>
                  <td>{o.matches ?? 0}</td>
                  {data.can_manage && (
                    <td className="actions">
                      <button
                        className="btn small secondary"
                        disabled={busy}
                        onClick={() => run(() => updateOfficial(orgSlug, o.id, { is_active: !o.is_active }))}
                      >
                        {o.is_active ? "Deactivate" : "Activate"}
                      </button>
                      {!o.matches && (
                        <button
                          className="btn small secondary"
                          disabled={busy}
                          onClick={() =>
                            window.confirm(`Remove ${o.name} from the register?`) &&
                            run(() => deleteOfficial(orgSlug, o.id))
                          }
                        >
                          Remove
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {problem && !data.can_manage && <p className="field-error">{problem}</p>}
    </>
  );
}
