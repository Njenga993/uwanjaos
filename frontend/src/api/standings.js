import { api } from "./client";

export async function fetchStandings(competitionId, view, signal) {
  const { data } = await api.get(
    `/api/competitions/${competitionId}/standings/`,
    { params: { view }, signal }
  );
  return data;
}