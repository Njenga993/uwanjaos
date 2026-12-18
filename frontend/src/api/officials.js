import { api } from "./client";

const loose = { validateStatus: (status) => status < 500 };

// The register of match officials
export const listOfficials = (slug) => api.get(`/api/organisations/${slug}/officials/`, loose);
export const createOfficial = (slug, body) =>
  api.post(`/api/organisations/${slug}/officials/`, body, loose);
export const updateOfficial = (slug, id, body) =>
  api.patch(`/api/organisations/${slug}/officials/${id}/`, body, loose);
export const deleteOfficial = (slug, id) =>
  api.delete(`/api/organisations/${slug}/officials/${id}/`, loose);

// Appointing officials to matches
export const getFixtureOfficials = (fixtureId) =>
  api.get(`/api/manage/fixtures/${fixtureId}/officials/`, loose);
export const setFixtureOfficials = (fixtureId, seats) =>
  api.put(`/api/manage/fixtures/${fixtureId}/officials/`, seats, loose);
export const autoAssignOfficials = (competitionId, range = {}) =>
  api.post(`/api/manage/competitions/${competitionId}/officials/auto-assign/`, range, loose);

// The committee's review of abandoned matches and walkovers
export const getIssues = (competitionId) =>
  api.get(`/api/manage/competitions/${competitionId}/issues/`, loose);
export const resolveAbandonment = (id, decision, note) =>
  api.post(`/api/manage/abandonments/${id}/resolve/`, { decision, note }, loose);

// The signed-in official's own appointments
export const getMyOfficiating = () => api.get("/api/officials/me/", loose);
