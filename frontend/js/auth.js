// Login og session for interne brugere (medlemssteder og hovedkontor).
import { api, setCsrfToken } from "./api.js";

export async function login(loginName, password) {
  const session = await api("/api/auth/login", { method: "POST", body: { login: loginName, password } });
  setCsrfToken(session.csrf_token);
  return session;
}

export async function currentSession() {
  try {
    const session = await api("/api/auth/session");
    setCsrfToken(session.csrf_token);
    return session;
  } catch (err) {
    if (err.status === 401) return null;
    throw err;
  }
}

export async function logout() {
  await api("/api/auth/logout", { method: "POST" });
  setCsrfToken(null);
}
