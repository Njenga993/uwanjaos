import { api } from "./client";

const BASE = "/_allauth/browser/v1";
const loose = { validateStatus: (status) => status < 500 };

// Name. `body` is { first_name, last_name }; either may be sent alone.
export const updateProfile = (body) => api.patch("/api/me/profile/", body, loose);

// Picture. `file` is a File from an <input type="file">.
export const uploadPhoto = (file) => {
  const body = new FormData();
  body.append("photo", file);
  return api.post("/api/me/photo/", body, loose);
};
export const deletePhoto = () => api.delete("/api/me/photo/", loose);

// Email addresses (django-allauth). Adding one needs the password first
// (reauthenticate), then a confirmation link is sent to the new address. When the
// link is used it replaces the old address.
export const listEmails = () => api.get(`${BASE}/account/email`, loose);
export const reauthenticate = (password) => api.post(`${BASE}/auth/reauthenticate`, { password }, loose);
export const addEmail = (email) => api.post(`${BASE}/account/email`, { email }, loose);
export const resendEmailConfirmation = (email) => api.put(`${BASE}/account/email`, { email }, loose);
export const removeEmail = (email) => api.delete(`${BASE}/account/email`, { ...loose, data: { email } });
