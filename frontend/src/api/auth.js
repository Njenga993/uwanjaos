import { api } from "./client";

const BASE = "/_allauth/browser/v1";

// allauth answers 401 for "not logged in / more steps needed" and 400 for
// validation errors. Those are normal outcomes here, so axios must not throw.
const loose = { validateStatus: (status) => status < 500 };

export const ensureCsrf = () => api.get("/api/csrf/");

export const getSession = () => api.get(`${BASE}/auth/session`, loose);
export const getMe = async () => (await api.get("/api/me/")).data;

// Saves that a guided tour was finished or skipped, on the account.
export const markTourSeen = (tour, outcome) => api.post("/api/me/tours/", { tour, outcome });

export const login = (email, password) =>
  api.post(`${BASE}/auth/login`, { email, password }, loose);
export const signup = (email, password) =>
  api.post(`${BASE}/auth/signup`, { email, password }, loose);
export const logout = () => api.delete(`${BASE}/auth/session`, loose);

export const peekEmailKey = (key) =>
  api.get(`${BASE}/auth/email/verify`, {
    ...loose,
    headers: { "X-Email-Verification-Key": key },
  });
export const verifyEmail = (key) =>
  api.post(`${BASE}/auth/email/verify`, { key }, loose);
export const resendVerification = () =>
  api.post(`${BASE}/auth/email/verify/resend`, {}, loose);

export const requestPasswordReset = (email) =>
  api.post(`${BASE}/auth/password/request`, { email }, loose);
export const peekResetKey = (key) =>
  api.get(`${BASE}/auth/password/reset`, {
    ...loose,
    headers: { "X-Password-Reset-Key": key },
  });
export const resetPassword = (key, password) =>
  api.post(`${BASE}/auth/password/reset`, { key, password }, loose);

// signup/login answer 401 with a pending "verify_email" flow when the email
// address still has to be confirmed.
export function isPendingVerification(res) {
  return (
    res.status === 401 &&
    Boolean(
      res.data?.data?.flows?.some((f) => f.id === "verify_email" && f.is_pending)
    )
  );
}

// Turn an allauth error response into { fields, form, all } for the UI.
export function readErrors(res) {
  const fields = {};
  const form = [];
  for (const error of res.data?.errors ?? []) {
    if (error.param) fields[error.param] = error.message;
    else form.push(error.message);
  }
  if (!Object.keys(fields).length && !form.length) {
    form.push(
      res.status === 429
        ? "Too many attempts. Please wait a moment and try again."
        : "Something went wrong. Please try again."
    );
  }
  return { fields, form, all: [...form, ...Object.values(fields)] };
}

export const NETWORK_ERROR = {
  ok: false,
  fields: {},
  form: ["Could not reach the server. Check your connection and try again."],
  all: ["Could not reach the server. Check your connection and try again."],
};