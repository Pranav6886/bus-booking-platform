import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || (
  import.meta.env.DEV ? "http://127.0.0.1:8001/api/v1" : undefined
);

if (!API_BASE_URL) {
  throw new Error(
    "VITE_API_BASE_URL must be set for production. Configure it in the deployment environment."
  );
}

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const requestUrl = error.config?.url || "";
    const isLoginRequest = requestUrl.includes("/auth/login");
    const hadToken = Boolean(localStorage.getItem("access_token"));

    if (status === 401 && hadToken && !isLoginRequest) {
      localStorage.removeItem("access_token");
      window.dispatchEvent(
        new CustomEvent("auth:session-expired")
      );
    }

    return Promise.reject(error);
  }
);

export default api;
