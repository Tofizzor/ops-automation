// Teams REST client (Plan 4.2).

const API_BASE = import.meta.env.VITE_API_URL ?? "";

async function parseJson(res) {
  const data = await res.json();
  if (!res.ok) {
    const detail = data?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((d) => d.msg ?? JSON.stringify(d)).join("; ")
          : `Request failed (${res.status})`;
    throw new Error(message);
  }
  return data;
}

export async function fetchTeams() {
  const res = await fetch(`${API_BASE}/api/teams`, { credentials: "include" });
  return parseJson(res);
}

export async function fetchRegions() {
  const res = await fetch(`${API_BASE}/api/teams/meta/regions`, { credentials: "include" });
  return parseJson(res);
}

export async function fetchPendingRequests() {
  const res = await fetch(`${API_BASE}/api/teams/requests/pending`, {
    credentials: "include",
  });
  return parseJson(res);
}

export async function createTeam({ team, region, instance }) {
  const res = await fetch(`${API_BASE}/api/teams`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ team, region, instance: instance || null }),
  });
  return parseJson(res);
}

export async function requestJoinTeam({ team, region }) {
  const res = await fetch(`${API_BASE}/api/teams/request`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ team, region }),
  });
  return parseJson(res);
}

export async function approveMember({ team, region, user_name }) {
  const res = await fetch(`${API_BASE}/api/teams/members/approve`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ team, region, user_name }),
  });
  return parseJson(res);
}

export async function removeMember({ team, region, user_name }) {
  const res = await fetch(`${API_BASE}/api/teams/members/remove`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ team, region, user_name }),
  });
  return parseJson(res);
}
