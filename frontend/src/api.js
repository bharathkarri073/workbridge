const API = (import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://localhost:5000/api" : "")).replace(/\/$/, "");

async function request(path, options = {}) {
  if (!API) {
    throw new Error("Backend is not configured. Set VITE_API_URL to your deployed API URL ending in /api.");
  }
  const token = localStorage.getItem("token");
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${API}${path}`, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

export const api = {
  login: (body) => request("/auth/login", { method: "POST", body: JSON.stringify(body) }),
  googleLogin: (credential) => request("/auth/google", { method: "POST", body: JSON.stringify({ credential }) }),
  register: (body) => request("/auth/register", { method: "POST", body: JSON.stringify(body) }),
  me: () => request("/me"),
  updateMe: (body) => request("/me", { method: "PUT", body: JSON.stringify(body) }),
  jobs: (params = "") => request(`/jobs${params}`),
  job: (id) => request(`/jobs/${id}`),
  createJob: (body) => request("/jobs", { method: "POST", body: JSON.stringify(body) }),
  deleteJob: (id) => request(`/jobs/${id}`, { method: "DELETE" }),
  match: (id) => request(`/jobs/${id}/match`),
  fairPay: (id) => request(`/jobs/${id}/fair-pay`),
  apply: (id) => request(`/jobs/${id}/apply`, { method: "POST" }),
  jobApplicants: (id) => request(`/jobs/${id}/applicants`),
  applications: () => request("/my/applications"),
  myJobs: () => request("/my/jobs"),
  notifications: () => request("/notifications"),
  markNotificationRead: (id) => request(`/notifications/${id}/read`, { method: "PATCH" }),
  messages: () => request("/messages"),
  sendMessage: (body) => request("/messages", { method: "POST", body: JSON.stringify(body) }),
  seed: () => request("/seed", { method: "POST" })
};
