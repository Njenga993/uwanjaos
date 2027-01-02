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

// Players and league registration
export const listPlayers = (clubId) => api.get(`/api/clubs/${clubId}/players/`, loose);
// `body` is a FormData (the photo is a file upload).
export const addPlayer = (clubId, body) => api.post(`/api/clubs/${clubId}/players/`, body, loose);
export const deletePlayer = (clubId, playerId) =>
  api.delete(`/api/clubs/${clubId}/players/${playerId}/`, loose);
export const registerPlayer = (clubId, playerId, teamId) =>
  api.post(`/api/clubs/${clubId}/players/${playerId}/registrations/`, { team: teamId }, loose);
export const withdrawRegistration = (clubId, registrationId) =>
  api.delete(`/api/clubs/${clubId}/registrations/${registrationId}/`, loose);

// Player cards and tournament squad lists
export const getPlayerCard = (clubId, registrationId) =>
  api.get(`/api/clubs/${clubId}/registrations/${registrationId}/card/`, loose);
export const getSquad = (clubId, teamId) =>
  api.get(`/api/clubs/${clubId}/entries/${teamId}/squad/`, loose);
export const saveSquad = (clubId, teamId, players) =>
  api.put(`/api/clubs/${clubId}/entries/${teamId}/squad/`, { players }, loose);

// M-Pesa entry fee
export const getEntryPayment = (clubId, teamId) =>
  api.get(`/api/clubs/${clubId}/entries/${teamId}/payment/`, loose);
// `amountKes` is optional: it is only used when the competition allows instalments.
export const payEntry = (clubId, teamId, phone, amountKes) =>
  api.post(
    `/api/clubs/${clubId}/entries/${teamId}/payment/`,
    amountKes === undefined ? { phone } : { phone, amount_kes: amountKes },
    loose
  );
// Demo only (server in simulate mode): pretend the phone approved or declined.
export const simulatePayment = (clubId, teamId, paymentId, success) =>
  api.post(`/api/clubs/${clubId}/entries/${teamId}/payment/${paymentId}/simulate/`, { success }, loose);
// Ask Safaricom how the latest prompt ended (when its report never reached us).
export const checkEntryPayment = (clubId, teamId) =>
  api.post(`/api/clubs/${clubId}/entries/${teamId}/payment/check/`, {}, loose);

// Club crest (optional badge). `file` is a File from an <input type="file">.
export const uploadCrest = (clubId, file) => {
  const body = new FormData();
  body.append("crest", file);
  return api.post(`/api/clubs/${clubId}/crest/`, body, loose);
};
export const deleteCrest = (clubId) => api.delete(`/api/clubs/${clubId}/crest/`, loose);
