import { api } from "./client";

// 200 = member, 404 = not a member (or no such organisation).
export const fetchOrganisation = (slug) =>
  api.get(`/api/organisations/${slug}/`, { validateStatus: (s) => s < 500 });