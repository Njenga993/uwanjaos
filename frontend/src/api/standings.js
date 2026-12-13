import { api } from "./client";

export async function fetchStandings(competitionId, view, signal) {
  const { data } = await api.get(
    `/api/competitions/${competitionId}/standings/`,
    { params: { view }, signal }
  );
  return data;
}

export async function fetchTopScorers(competitionId) {
  const { data } = await api.get(`/api/competitions/${competitionId}/top-scorers/`);
  return data;
}

export async function fetchPlayerProfile(memberId) {
  const { data } = await api.get(`/api/players/${memberId}/profile/`);
  return data;
}
