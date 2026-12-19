import { api } from "./client";

const loose = { validateStatus: (status) => status < 500 };

export async function fetchNews(limit = 12) {
  const { data } = await api.get("/api/news/", { params: { limit } });
  return data.posts;
}

export async function fetchNewsPost(slug) {
  const { data } = await api.get(`/api/news/${encodeURIComponent(slug)}/`);
  return data;
}

export const sendContact = (body) => api.post("/api/contact/", body, loose);
