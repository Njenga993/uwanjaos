import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import { fetchSearch } from "../api/standings";
import Crest from "./Crest";

const MIN = 2;

function flatten(data) {
  if (!data) return [];
  return [
    ...data.teams.map((t) => ({
      key: `t${t.id}`,
      group: "Teams",
      title: t.club,
      crest: t.crest,
      sub: t.competition,
      to: `/teams/${t.id}`,
    })),
    ...data.players.map((p) => ({
      key: `p${p.member_id}`,
      group: "Players",
      title: p.shirt_number ? `${p.shirt_number}. ${p.name}` : p.name,
      sub: `${p.club} | ${p.competition}`,
      to: `/players/${p.member_id}`,
    })),
    ...data.competitions.map((c) => ({
      key: `c${c.id}`,
      group: "Competitions",
      title: c.name,
      sub: [c.organisation, c.season].filter(Boolean).join(" | "),
      to: `/competitions/${c.id}/standings`,
    })),
  ];
}

// Type-ahead search for teams, players and competitions.
export default function SearchBox({ variant = "inline", onDone }) {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const box = useRef(null);

  const query = text.trim();
  const items = useMemo(() => flatten(data), [data]);

  useEffect(() => {
    if (query.length < MIN) {
      setData(null);
      setBusy(false);
      setFailed(false);
      return undefined;
    }
    const controller = new AbortController();
    setBusy(true);
    const timer = setTimeout(() => {
      fetchSearch(query, 5, controller.signal)
        .then((d) => {
          setData(d);
          setFailed(false);
          setActive(-1);
          setBusy(false);
        })
        .catch((e) => {
          if (e.code === "ERR_CANCELED" || e.name === "CanceledError") return;
          setFailed(true);
          setBusy(false);
        });
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  useEffect(() => {
    const away = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, []);

  function go(to) {
    setOpen(false);
    setText("");
    setData(null);
    onDone?.();
    navigate(to);
  }

  function onKeyDown(e) {
    if (e.key === "Escape") {
      setOpen(false);
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      setActive((i) => Math.min(i + 1, items.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => Math.max(i - 1, -1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (active >= 0 && items[active]) go(items[active].to);
      else if (query.length >= MIN) go(`/search?q=${encodeURIComponent(query)}`);
    }
  }

  const showPanel = open && query.length >= MIN;
  const groups = [];
  items.forEach((item, index) => {
    let g = groups.find((x) => x.name === item.group);
    if (!g) groups.push((g = { name: item.group, rows: [] }));
    g.rows.push({ ...item, index });
  });

  return (
    <div className={`searchbox ${variant}`} ref={box}>
      <div className="search-field">
      <svg className="search-icon" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
        <circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2" />
        <path d="m20 20-3.5-3.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      </svg>
      <input
        type="search"
        role="combobox"
        aria-expanded={showPanel}
        aria-controls="search-results"
        aria-autocomplete="list"
        aria-label="Search teams, players and competitions"
        placeholder="Search..."
        value={text}
        autoComplete="off"
        onChange={(e) => {
          setText(e.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={onKeyDown}
      />
      </div>
      {showPanel && (
        <div className="search-panel" id="search-results" role="listbox">
          {busy && !data && <p className="search-note">Searching...</p>}
          {failed && <p className="search-note">Search is not available right now.</p>}
          {data && !busy && items.length === 0 && (
            <p className="search-note">Nothing found for "{query}".</p>
          )}
          {groups.map((g) => (
            <div key={g.name} className="search-group">
              <h4>{g.name}</h4>
              {g.rows.map((r) => (
                <button
                  key={r.key}
                  type="button"
                  role="option"
                  aria-selected={active === r.index}
                  className={`search-row ${active === r.index ? "active" : ""}`}
                  onMouseEnter={() => setActive(r.index)}
                  onClick={() => go(r.to)}
                >
                  <span className="search-row-main">
                    {r.group === "Teams" && <Crest src={r.crest} name={r.title} size={30} />}
                    <span className="search-row-text">
                      <strong>{r.title}</strong>
                      <span>{r.sub}</span>
                    </span>
                  </span>
                </button>
              ))}
            </div>
          ))}
          {items.length > 0 && (
            <button type="button" className="search-all" onClick={() => go(`/search?q=${encodeURIComponent(query)}`)}>
              See all results for "{query}"
            </button>
          )}
        </div>
      )}
    </div>
  );
}
