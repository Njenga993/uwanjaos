import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { fetchSearch } from "../../api/standings";
import Crest from "../../components/Crest";

function Section({ title, children }) {
  return (
    <>
      <h2 className="search-h2">{title}</h2>
      <ul className="result-list">{children}</ul>
    </>
  );
}

export default function SearchPage() {
  const [params] = useSearchParams();
  const q = (params.get("q") ?? "").trim();
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (q.length < 2) {
      setData(null);
      return undefined;
    }
    let cancelled = false;
    setData(null);
    setFailed(false);
    fetchSearch(q, 30)
      .then((d) => !cancelled && setData(d))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [q]);

  const total = data ? data.teams.length + data.players.length + data.competitions.length : 0;

  return (
    <section>
      <header className="comp-head">
        <p className="eyebrow">Search</p>
        <h1>{q ? `Results for "${q}"` : "Search UwanjaOS"}</h1>
        {q.length < 2 && <p className="muted">Type at least two letters in the search box.</p>}
      </header>
      {failed && <p className="field-error">Search is not available right now.</p>}
      {q.length >= 2 && !data && !failed && <p>Loading...</p>}
      {data && total === 0 && <p className="muted">Nothing matches "{q}". Try a shorter name.</p>}

      {data && data.teams.length > 0 && (
        <Section title="Teams">
          {data.teams.map((t) => (
            <li key={t.id}>
              <Link to={`/teams/${t.id}`}>
                <strong className="with-crest">
                  <Crest src={t.crest} name={t.club} size={28} />
                  {t.club}
                </strong>
                <span className="muted">
                  {t.competition}
                  {t.county ? ` | ${t.county}` : ""}
                </span>
              </Link>
            </li>
          ))}
        </Section>
      )}
      {data && data.players.length > 0 && (
        <Section title="Players">
          {data.players.map((p) => (
            <li key={p.member_id}>
              <Link to={`/players/${p.member_id}`}>
                <strong>{p.shirt_number ? `${p.shirt_number}. ${p.name}` : p.name}</strong>
                <span className="muted">
                  {p.club} | {p.competition}
                </span>
              </Link>
            </li>
          ))}
        </Section>
      )}
      {data && data.competitions.length > 0 && (
        <Section title="Competitions">
          {data.competitions.map((c) => (
            <li key={c.id}>
              <Link to={`/competitions/${c.id}/standings`}>
                <strong>{c.name}</strong>
                <span className="muted">{[c.organisation, c.format_label, c.season].filter(Boolean).join(" | ")}</span>
              </Link>
            </li>
          ))}
        </Section>
      )}
    </section>
  );
}
