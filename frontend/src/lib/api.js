import axios from "axios";

export const TOKEN_KEY = "aph_token";
export const ADMIN_KEY = "aph_admin";

export const api = axios.create({ baseURL: "/api", timeout: 30000 });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = error?.config?.url || "";
    const status = error?.response?.status;
    // Expired / invalid admin session -> back to login
    if (status === 401 && url.startsWith("/admin")) {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(ADMIN_KEY);
      if (!window.location.pathname.startsWith("/admin/login")) {
        window.location.assign("/admin/login");
      }
    }
    return Promise.reject(error);
  }
);

/** Turn an axios error into a readable message (FastAPI `detail` can be a string or a list). */
export function apiError(error, fallback = "Something went wrong. Please try again.") {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const loc = Array.isArray(item.loc) ? item.loc.filter((p) => p !== "body").join(".") : "";
        return loc ? `${loc}: ${item.msg}` : item.msg;
      })
      .join("; ");
  }
  if (error?.code === "ECONNABORTED") return "Request timed out. Please try again.";
  if (error?.message === "Network Error") return "Cannot reach the server. Is the backend running on port 8000?";
  return error?.message || fallback;
}
