import { NavLink } from "react-router-dom";

// Tabs shared by the public competition pages.
export default function CompetitionNav({ competitionId }) {
  const base = `/competitions/${competitionId}`;
  const tabs = [
    ["standings", "Table"],
    ["results", "Fixtures & results"],
    ["scorers", "Top scorers"],
  ];
  return (
    <nav className="comp-nav" aria-label="Competition">
      {tabs.map(([path, label]) => (
        <NavLink key={path} to={`${base}/${path}`} className={({ isActive }) => (isActive ? "active" : undefined)}>
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
