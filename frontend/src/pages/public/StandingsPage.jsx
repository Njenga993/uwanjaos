import axios from "axios";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { fetchStandings } from "../../api/standings";
import CompetitionNav from "../../components/CompetitionNav";
import StandingsTable from "../../components/StandingsTable";

export default function StandingsPage() {
  const { competitionId } = useParams();
  const [data, setData] = useState(null);
  useEffect(() => {
    fetchStandings(competitionId, "overall")
      .then(setData)
      .catch((e) => {
        if (axios.isCancel(e)) return;
      });
  }, [competitionId]);
  return (
    <section>
      <CompetitionNav competitionId={competitionId} />
      {data && <StandingsTable rows={data.standings} />}
    </section>
  );
}
