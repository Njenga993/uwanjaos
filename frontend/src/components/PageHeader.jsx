import { Link } from "react-router-dom";

import Icon from "./Icons";

// Standard header for portal pages: optional back link, small label, title,
// a line of details and any action buttons on the right.
export default function PageHeader({ back, eyebrow, title, badge, meta = [], actions }) {
  const details = meta.filter(Boolean);
  return (
    <header className="page-header">
      <div className="page-header-main">
        {back && (
          <Link to={back.to} className="back-link">
            <Icon name="back" size={16} /> {back.label}
          </Link>
        )}
        {eyebrow && <p className="workspace-kind">{eyebrow}</p>}
        <h1>
          {title} {badge}
        </h1>
        {details.length > 0 && (
          <div className="meta-line">
            {details.map((d, i) => (
              <span key={i}>{d}</span>
            ))}
          </div>
        )}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </header>
  );
}

export function Stats({ items, tour }) {
  return (
    <div className="stats" data-tour={tour}>
      {items.map((s) => (
        <div key={s.label} className={`stat-tile ${s.tone ?? ""}`}>
          <span className="stat-label">{s.label}</span>
          <span className="stat-value">{s.value}</span>
          {s.note && <span className="stat-note">{s.note}</span>}
        </div>
      ))}
    </div>
  );
}
