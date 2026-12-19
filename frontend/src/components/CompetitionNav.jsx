import { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";

import { fetchCompetition } from "../api/standings";

// Title block and tabs shared by the public competition pages.
export default function CompetitionNav({ competitionId }) {
  const [info, setInfo] = useState(null);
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
  return (
    <header className="comp-head">
      {info && (
        <>
          <p className="eyebrow">{info.organisation}</p>
          <h1>{info.name}</h1>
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
