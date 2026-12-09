export default function GroupTables({ groups }) {
  if (!groups || groups.length === 0) return null;

  return (
    <div className="group-tables">
      {groups.map((group) => (
        <section key={group.name} className="group-table">
          <h3>
            {group.name}
            {group.complete && <span className="chip good spaced">Complete</span>}
          </h3>
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Club</th>
                <th title="Played">P</th>
                <th title="Won">W</th>
                <th title="Drawn">D</th>
                <th title="Lost">L</th>
                <th title="Goal difference">GD</th>
                <th title="Points">Pts</th>
              </tr>
            </thead>
            <tbody>
              {group.rows.map((row) => (
                <tr key={row.team_id} className={row.advances ? "advances" : ""}>
                  <td>{row.position}</td>
                  <td>{row.club}</td>
                  <td>{row.played}</td>
                  <td>{row.won}</td>
                  <td>{row.drawn}</td>
                  <td>{row.lost}</td>
                  <td>{row.goal_difference > 0 ? `+${row.goal_difference}` : row.goal_difference}</td>
                  <td>
                    <strong>{row.points}</strong>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {group.cut_tie && (
            <p className="hint">
              Clubs on the qualification line are level on every tie-break, so entry order
              decided this table.
            </p>
          )}
        </section>
      ))}
      <p className="hint">
        Highlighted clubs go through. Order: points, goal difference, goals scored, then the
        result between the clubs involved.
      </p>
    </div>
  );
}