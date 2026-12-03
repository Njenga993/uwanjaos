import { api } from "./client";

const loose = { validateStatus: (status) => status < 500 };

export const getCounties = () => api.get("/api/clubs/counties/", loose);
export const registerClub = (body) => api.post("/api/clubs/", body, loose);
export const getClub = (id) => api.get(`/api/clubs/${id}/`, loose);
export const updateClub = (id, body) => api.patch(`/api/clubs/${id}/`, body, loose);

export const listOpenCompetitions = () => api.get("/api/competitions/open/", loose);
export const enterCompetition = (clubId, competitionId) =>
  api.post(`/api/clubs/${clubId}/entries/`, { competition: competitionId }, loose);
export const withdrawEntry = (clubId, teamId) =>
  api.delete(`/api/clubs/${clubId}/entries/${teamId}/`, loose);