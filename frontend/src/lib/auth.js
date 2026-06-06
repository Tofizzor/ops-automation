// Auth client helpers (Plan 4.1).
// Talks to the REST auth endpoints. Cookies (the HttpOnly session) are sent
// automatically; `credentials: "include"` keeps it working if the API is ever
// served from a different origin.

const API_BASE = import.meta.env.VITE_API_URL ?? "";

/** Fetch the current identity. Returns a PublicUser ({ authenticated, ... }). */
export async function fetchMe() {
  const res = await fetch(`${API_BASE}/api/me`, { credentials: "include" });
  if (!res.ok) throw new Error(`Failed to load identity (${res.status})`);
  return res.json();
}

/** List OAuth providers configured on the server, e.g. ["google", "github"]. */
export async function fetchProviders() {
  try {
    const res = await fetch(`${API_BASE}/api/auth/providers`, { credentials: "include" });
    if (!res.ok) return [];
    const data = await res.json();
    return data.providers ?? [];
  } catch {
    return [];
  }
}

/** Clear the session server-side, then resolve. */
export async function logout() {
  await fetch(`${API_BASE}/api/auth/logout`, {
    method: "POST",
    credentials: "include",
  });
}

/** Full-page navigation target that starts the OAuth flow for a provider. */
export function loginUrl(provider) {
  return `${API_BASE}/api/auth/${provider}/login`;
}
