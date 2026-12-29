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

export async function fetchSearch(q, limit, signal) {
  const { data } = await api.get("/api/search/", { params: { q, limit }, signal });
  return data;
}

export async function fetchRecentForm(competitionId, n) {
  const { data } = await api.get(`/api/competitions/${competitionId}/recent-form/`, { params: { n } });
  return data;
}

export async function fetchFairplay(competitionId) {
  const { data } = await api.get(`/api/competitions/${competitionId}/fairplay/`);
  return data;
}

export async function fetchPublicTeam(teamId) {
  const { data } = await api.get(`/api/teams/${teamId}/public/`);
  return data;
}

// Everything the home page shows, in one request.
export async function fetchHome() {
  const { data } = await api.get("/api/home/");
  return data;
}

export async function fetchPublicCompetitions() {
  const { data } = await api.get("/api/competitions/public/");
  return data;
}

export async function fetchCompetition(competitionId) {
  const { data } = await api.get(`/api/competitions/${competitionId}/`);
  return data;
}

export async function fetchMatchPreview(fixtureId) {
  const { data } = await api.get(`/api/fixtures/${fixtureId}/preview/`);
  return data;
}

export async function fetchArchive(competitionId) {
  const { data } = await api.get(`/api/competitions/${competitionId}/archive/`);
  return data;
}

export async function fetchPlayers({ q, competition, sort, page }) {
  const params = { sort, page };
  if (q) params.q = q;
  if (competition) params.competition = competition;
  const { data } = await api.get("/api/players/", { params });
  return data;
}
