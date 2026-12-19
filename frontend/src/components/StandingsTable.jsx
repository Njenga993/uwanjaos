import { Link } from "react-router-dom";

import Crest from "./Crest";

import FormStrip from "./FormStrip";

const signed = (n) => (n > 0 ? `+${n}` : String(n));

export default function StandingsTable({ rows }) {
  return (
    <div className="table-wrap">
      <table className="standings">
        <thead>
          <tr>
            <th>#</th>
            <th className="left">Team</th>
            <th title="Played">P</th>
            <th title="Won">W</th>
            <th title="Drawn">D</th>
            <th title="Lost">L</th>
            <th title="Goals for">GF</th>
            <th title="Goals against">GA</th>
            <th title="Goal difference">GD</th>
            <th title="Points">Pts</th>
            <th>Form</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.team_id} className={row.position === 1 ? "leader" : ""}>
              <td>{row.position}</td>
              <td className="left team">
                <Link className="entity-link with-crest" to={`/teams/${row.team_id}`}>
                  <Crest src={row.crest} name={row.team} size={26} />
                  {row.team}
                </Link>
              </td>
              <td>{row.played}</td>
              <td>{row.won}</td>
              <td>{row.drawn}</td>
              <td>{row.lost}</td>
              <td>{row.goals_for}</td>
              <td>{row.goals_against}</td>
              <td>{signed(row.goal_difference)}</td>
              <td className="points">{row.points}</td>
              <td>
                <FormStrip form={row.form} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}