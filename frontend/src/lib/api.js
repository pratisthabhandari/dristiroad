export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";

export const HOME_BY_ROLE = {
  superadmin: "/superadmin",
  officer: "/officer",
  uploader: "/uploader",
};

export const getToken = () => localStorage.getItem("token");

export function getUser() {
  try {
    return JSON.parse(localStorage.getItem("user"));
  } catch {
    return null;
  }
}

export function logout() {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
}

async function request(path, { method = "GET", body, form, blob = false } = {}) {
  const res = await fetch(`${API_URL}${path}`, {
    method,
    headers: {
      // FormData sets its own Content-Type (with the boundary), so never set it here
      ...(body ? { "Content-Type": "application/json" } : {}),
      Authorization: `Bearer ${getToken()}`,
    },
    body: form ?? (body ? JSON.stringify(body) : undefined),
  });

  if (res.status === 401) {
    logout();
    window.location.href = "/login";
    throw new Error("Your session has expired. Please log in again.");
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
    throw new Error(detail || "Something went wrong.");
  }
  return blob ? res.blob() : res.json();
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: "POST", body }),
  postForm: (path, form) => request(path, { method: "POST", form }),
  blob: (path) => request(path, { blob: true }),
};