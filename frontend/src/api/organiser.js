import { api } from "./client";

// 4xx answers are normal outcomes here (permission denied, validation), so
// axios must not throw on them. Only 5xx and network failures throw.
const loose = { validateStatus: (status) => status < 500 };

export const listCompetitions = (slug) =>
  api.get(`/api/organisations/${slug}/competitions/`, loose);
export const getSeasons = (slug) =>
  api.get(`/api/organisations/${slug}/seasons/`, loose);
export const createCompetition = (slug, body) =>
  api.post(`/api/organisations/${slug}/competitions/`, body, loose);

export const getCompetition = (id) => api.get(`/api/manage/competitions/${id}/`, loose);
export const updateCompetition = (id, body) =>
  api.patch(`/api/manage/competitions/${id}/`, body, loose);
export const generateFixtures = (id) =>
  api.post(`/api/manage/competitions/${id}/generate-fixtures/`, {}, loose);

export const reviewTeam = (teamId, status) =>
  api.post(`/api/manage/teams/${teamId}/review/`, { status }, loose);

// Fixtures are public, so the public endpoint is reused for listing.
export const getFixtures = (competitionId) =>
  api.get(`/api/competitions/${competitionId}/fixtures/`, loose);
export const saveResult = (fixtureId, homeGoals, awayGoals, pens = null) =>
  api.patch(
    `/api/manage/fixtures/${fixtureId}/result/`,
    {
      home_goals: homeGoals,
      away_goals: awayGoals,
      home_pens: pens ? pens.home : null,
      away_pens: pens ? pens.away : null,
    },
    loose
  );

// Knockout cups
export const drawNextRound = (id) =>
  api.post(`/api/manage/competitions/${id}/draw-next-round/`, {}, loose);
export const undoLastRound = (id) =>
  api.delete(`/api/manage/competitions/${id}/rounds/last/`, loose);

// League player registrations
export const listRegistrations = (competitionId, status = "") =>
  api.get(
    `/api/manage/competitions/${competitionId}/registrations/${status ? `?status=${status}` : ""}`,
    loose
  );
export const reviewRegistration = (registrationId, status, note = "") =>
  api.post(`/api/manage/registrations/${registrationId}/review/`, { status, note }, loose);

// Match events (goals, cards, substitutions) and Full time
export const getMatchEvents = (fixtureId) =>
  api.get(`/api/manage/fixtures/${fixtureId}/events/`, loose);
export const addMatchEvent = (fixtureId, body) =>
  api.post(`/api/manage/fixtures/${fixtureId}/events/`, body, loose);
export const deleteMatchEvent = (eventId) =>
  api.delete(`/api/manage/events/${eventId}/`, loose);
export const fullTime = (fixtureId, pens = null) =>
  api.post(
    `/api/manage/fixtures/${fixtureId}/full-time/`,
    pens ? { home_pens: pens.home, away_pens: pens.away } : {},
    loose
  );

// Walkover: the other team did not turn up, so the named side is awarded 2-0.
export const awardWalkover = (fixtureId, winner) =>
  api.post(`/api/manage/fixtures/${fixtureId}/walkover/`, { winner }, loose);

// Public match report (no account needed).
export const getMatchReport = (fixtureId) =>
  api.get(`/api/fixtures/${fixtureId}/report/`, loose);

// Match abandonment (centre referee / commissioner), and the committee's decision.
export const abandonMatch = (fixtureId, minute, reason) =>
  api.post(`/api/manage/fixtures/${fixtureId}/abandon/`, { minute, reason }, loose);
