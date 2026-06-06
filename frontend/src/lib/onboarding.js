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

export async function onboardScript(formData) {
  const res = await fetch(`${API_BASE}/api/scripts/onboard`, {
    method: "POST",
    credentials: "include",
    body: formData,
  });
  return parseJson(res);
}

export async function upsertIntent(payload) {
  const res = await fetch(`${API_BASE}/api/intents`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson(res);
}

export async function fetchScriptIntents(scriptId) {
  const res = await fetch(`${API_BASE}/api/intents/${encodeURIComponent(scriptId)}`, {
    credentials: "include",
  });
  return parseJson(res);
}
