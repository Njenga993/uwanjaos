import { api } from "./client";

const loose = { validateStatus: (status) => status < 500 };

// Club side: a team's matches, and one match's lineup.
export const listTeamLineups = (clubId, teamId) =>
  api.get(`/api/clubs/${clubId}/entries/${teamId}/lineups/`, loose);
export const getTeamLineup = (clubId, teamId, fixtureId) =>
  api.get(`/api/clubs/${clubId}/entries/${teamId}/lineups/${fixtureId}/`, loose);
export const saveTeamLineup = (clubId, teamId, fixtureId, body) =>
  api.put(`/api/clubs/${clubId}/entries/${teamId}/lineups/${fixtureId}/`, body, loose);
export const deleteTeamLineup = (clubId, teamId, fixtureId) =>
  api.delete(`/api/clubs/${clubId}/entries/${teamId}/lineups/${fixtureId}/`, loose);

// Public: the published lineups of a match.
export const fetchFixtureLineups = (fixtureId) => api.get(`/api/fixtures/${fixtureId}/lineups/`, loose);
