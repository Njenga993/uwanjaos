import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { fetchPlayers, fetchPublicCompetitions } from "../../api/standings";
import Crest from "../../components/Crest";

// Every player on the platform, by name only. Search, filter by competition, sort by goals.
export default function PlayersPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const competition = params.get("competition") ?? "";
  const sort = params.get("sort") === "goals" ? "goals" : "name";
  const page = Math.max(1, Number(params.get("page")) || 1);

  const [text, setText] = useState(q);
  const [competitions, setCompetitions] = useState([]);
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetchPublicCompetitions()
      .then((d) => setCompetitions(d.competitions ?? []))
      .catch(() => {});
  }, []);

  // Typing updates the address after a short pause, so each keystroke is not a request.
  useEffect(() => {
    if (text === q) return undefined;
    const t = setTimeout(() => update({ q: text, page: "" }), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text]);

  useEffect(() => {
    let cancelled = false;
    setFailed(false);
    fetchPlayers({ q, competition, sort, page })
      .then((d) => !cancelled && setData(d))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [q, competition, sort, page]);

  function update(changes) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value === "" || value === null || (key === "sort" && value === "name")) next.delete(key);
      else next.set(key, value);
    }
    setParams(next, { replace: true });
  }

  return (
    <section className="players-page">
      <header className="comp-head">
        <p className="eyebrow">UwanjaOS</p>
        <h1>Players</h1>
        <p className="muted">Find a player or browse a competition. Only names, numbers and match records are shown.</p>
      </header>

      <div className="players-filters">
        <div className="field">
          <label htmlFor="pl-q">Search</label>
          <input id="pl-q" type="search" placeholder="Player or club" value={text} onChange={(e) => setText(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="pl-comp">Competition</label>
          <select id="pl-comp" value={competition} onChange={(e) => update({ competition: e.target.value, page: "" })}>
            <option value="">All competitions</option>
            {competitions.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
                {c.season ? ` (${c.season})` : ""}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="pl-sort">Sort by</label>
          <select id="pl-sort" value={sort} onChange={(e) => update({ sort: e.target.value, page: "" })}>
            <option value="name">Name</option>
            <option value="goals">Goals</option>
          </select>
        </div>
      </div>

      {failed && <p className="notice error">Could not load players. Please try again.</p>}
      {!data && !failed && <p>Loading...</p>}

      {data && (
        <>
          <p className="muted" role="status">
            {data.count} {data.count === 1 ? "player" : "players"}
          </p>
          {data.results.length === 0 ? (
            <p className="muted">No players match that search.</p>
          ) : (
            <div className="table-wrap">
              <table className="standings players-table">
                <thead>
                  <tr>
                    <th>#</th>
                    <th className="left">Player</th>
                    <th className="left">Team</th>
                    <th>Goals</th>
                    <th title="Yellow cards">YC</th>
                    <th title="Red cards">RC</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((p) => (
                    <tr key={p.member_id}>
                      <td>{p.shirt_number ?? "-"}</td>
                      <td className="left team">
                        <Link className="entity-link" to={`/players/${p.member_id}`}>
                          {p.name}
                        </Link>
                      </td>
                      <td className="left">
                        <Link className="entity-link with-crest" to={`/teams/${p.team_id}`}>
                          <Crest src={p.crest} name={p.club} size={22} />
                          {p.club}
                        </Link>
                        <span className="muted players-comp">{p.competition}</span>
                      </td>
                      <td>
                        <strong>{p.goals}</strong>
                      </td>
                      <td>{p.yellow}</td>
                      <td>{p.red}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {data.pages > 1 && (
            <nav className="pager" aria-label="Pages">
              <button type="button" className="btn secondary small" disabled={data.page <= 1} onClick={() => update({ page: data.page - 1 })}>
                Previous
              </button>
              <span className="muted">
                Page {data.page} of {data.pages}
              </span>
              <button type="button" className="btn secondary small" disabled={data.page >= data.pages} onClick={() => update({ page: data.page + 1 })}>
                Next
              </button>
            </nav>
          )}
        </>
      )}
    </section>
  );
}
