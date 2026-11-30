import axios from "axios";

// Empty baseURL = same origin. In development Vite proxies /api and
// /_allauth to Django; in production one domain serves both.
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? "",
  withCredentials: true,
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
});