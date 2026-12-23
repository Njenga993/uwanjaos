import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";

import { fetchCompetition } from "../api/standings";
import usePageMeta from "../utils/usePageMeta";
import { clip } from "../seo";
import PrintButton from "./PrintButton";

// Title block and tabs shared by the public competition pages.
export default function CompetitionNav({ competitionId }) {
  const [info, setInfo] = useState(null);
  const { pathname } = useLocation();
  useEffect(() => {
    let cancelled = false;
    fetchCompetition(competitionId)
      .then((d) => !cancelled && setInfo(d))
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [competitionId]);

  const base = `/competitions/${competitionId}`;
  const tabs = [
    ["standings", "Table"],
    ["form", "In form"],
    ["results", "Fixtures & results"],
    ["scorers", "Top scorers"],
    ["fairplay", "Fair play"],
  ];
  const current = tabs.find(([path]) => pathname.endsWith(`/${path}`));
  usePageMeta(
    info && current
      ? {
          title: `${info.name}${info.season ? ` ${info.season}` : ""}: ${current[1]}`,
          description: clip(`${current[1]} for ${info.name}${info.season ? ` ${info.season}` : ""} (${info.organisation}). ${info.teams} teams, ${info.matches_played} of ${info.matches_total} matches played.`),
        }
      : null,
  );
  const printTitle = info ? `${info.name}${info.season ? ` ${info.season}` : ""} - ${current ? current[1] : "UwanjaOS"}` : undefined;
  return (
    <header className="comp-head">
      {info && (
        <>
          <div className="comp-title-row">
            <div>
              <p className="eyebrow">{info.organisation}</p>
              <h1>{info.name}</h1>
            </div>
            <PrintButton title={printTitle} />
          </div>
          {current && <p className="print-only print-tab">{current[1]}</p>}
          <p className="muted">
            {info.format_label}
            {info.season ? ` | ${info.season}` : ""} | {info.teams} teams | {info.matches_played}/
            {info.matches_total} matches played
          </p>
        </>
      )}
      <nav className="comp-nav" aria-label="Competition">
        {tabs.map(([path, label]) => (
          <NavLink key={path} to={`${base}/${path}`} className={({ isActive }) => (isActive ? "active" : undefined)}>
            {label}
          </NavLink>
        ))}
      </nav>
    </header>
  );
}
