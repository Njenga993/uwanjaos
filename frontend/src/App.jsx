import { Navigate, Route, Routes } from "react-router-dom";

import PublicLayout from "./layouts/PublicLayout";
import StandingsPage from "./pages/public/StandingsPage";

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route
          index
          element={<Navigate to="/competitions/1/standings" replace />}
        />
        <Route
          path="competitions/:competitionId/standings"
          element={<StandingsPage />}
        />
      </Route>
    </Routes>
  );
}