import { useCallback, useEffect, useState } from "react";
import Catalog from "./components/Catalog";
import Teams from "./components/admin/Teams";
import Login from "./components/Login";
import ScriptOnboard from "./components/onboarding/ScriptOnboard";
import RunPanel from "./components/RunPanel";
import { fetchMe, fetchProviders, logout } from "./lib/auth";
import { useSocket } from "./lib/useSocket";
import "./App.css";

const API_BASE = import.meta.env.VITE_API_URL ?? "";

const CONNECTION_LABELS = {
  connecting: "Connecting…",
  connected: "Connected",
  reconnecting: "Reconnecting…",
  disconnected: "Disconnected",
};

export default function App() {
  const { status, send, subscribe } = useSocket("/ws");
  const [lastHeartbeat, setLastHeartbeat] = useState(null);
  const [selectedIntentId, setSelectedIntentId] = useState(null);
  const [selectedIntentName, setSelectedIntentName] = useState(null);
  const [selectedParameters, setSelectedParameters] = useState([]);

  // --- auth / identity (Plan 4.1) ---
  const [user, setUser] = useState(null); // null = loading; PublicUser otherwise
  const [providers, setProviders] = useState([]);
  const [authError, setAuthError] = useState(false);
  const authenticated = Boolean(user?.authenticated);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("auth_error")) {
      setAuthError(true);
      params.delete("auth_error");
      const qs = params.toString();
      window.history.replaceState(
        {},
        "",
        window.location.pathname + (qs ? `?${qs}` : "")
      );
    }
    fetchMe()
      .then(setUser)
      .catch(() => setUser({ authenticated: false }));
    fetchProviders().then(setProviders);
  }, []);

  const handleLogout = useCallback(async () => {
    await logout();
    setUser({ authenticated: false });
  }, []);

  const refreshUser = useCallback(() => {
    fetchMe()
      .then(setUser)
      .catch(() => setUser({ authenticated: false }));
  }, []);

  const handleSelectIntent = useCallback((intentId, intent) => {
    setSelectedIntentId(intentId);
    setSelectedIntentName(intent?.intent_name ?? intentId);
    setSelectedParameters(intent?.parameters ?? []);
  }, []);

  useEffect(
    () =>
      subscribe((message) => {
        if (message?.type === "heartbeat") {
          setLastHeartbeat(new Date());
        }
      }),
    [subscribe]
  );

  // --- legacy POC REST form (visually demoted) ---
  const [scriptPath, setScriptPath] = useState("");
  const [argumentsText, setArgumentsText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  async function handleSubmit(event) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await fetch(`${API_BASE}/api/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          script_path: scriptPath.trim(),
          arguments: argumentsText.trim() || null,
        }),
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail ?? `Request failed (${response.status})`);
      }
      setResult(data);
    } catch (err) {
      setError(err.message ?? String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <header className="header">
        <div className="header-top">
          <h1>Internal Ops Automation Platform</h1>
          <div className="header-actions">
            {authenticated && (
              <span className="account" title={user.email || user.user_name}>
                <span className="account-name">{user.full_name || user.user_name}</span>
                <button type="button" className="account-logout" onClick={handleLogout}>
                  Sign out
                </button>
              </span>
            )}
            <span
              className={`conn conn-${status}`}
              role="status"
              title={
                lastHeartbeat
                  ? `Last heartbeat ${lastHeartbeat.toLocaleTimeString()}`
                  : "Waiting for heartbeat…"
              }
            >
              <span className="conn-dot" />
              {CONNECTION_LABELS[status] ?? status}
            </span>
          </div>
        </div>
        <p>Browse the catalog and run onboarded intents over WebSocket with live streaming output.</p>
      </header>

      {user && !authenticated && <Login providers={providers} error={authError} />}

      <div className="workspace">
        <Catalog
          send={send}
          subscribe={subscribe}
          status={status}
          selectedIntentId={selectedIntentId}
          onSelect={handleSelectIntent}
        />
        <RunPanel
          send={send}
          subscribe={subscribe}
          intentId={selectedIntentId}
          intentName={selectedIntentName}
          parameters={selectedParameters}
          authenticated={authenticated}
        />
      </div>

      {user && <Teams user={user} onMembershipChange={refreshUser} />}

      {authenticated && user?.is_onboarder ? (
        <ScriptOnboard />
      ) : authenticated ? (
        <section className="card onboard-card">
          <h2>Script Onboarding</h2>
          <p className="teams-muted">Onboarder role required to upload scripts and intents.</p>
        </section>
      ) : null}

      <details className="card poc-details">
        <summary>Legacy POC — direct path execution (REST)</summary>
        <form className="form" onSubmit={handleSubmit}>
          <label>
            Script path
            <input
              type="text"
              value={scriptPath}
              onChange={(e) => setScriptPath(e.target.value)}
              placeholder="C:\path\to\script.ps1"
              required
              spellCheck={false}
            />
          </label>

          <label>
            Arguments
            <input
              type="text"
              value={argumentsText}
              onChange={(e) => setArgumentsText(e.target.value)}
              placeholder='-Name "Alice"  (optional)'
              spellCheck={false}
            />
          </label>

          <button type="submit" disabled={loading || !scriptPath.trim()}>
            {loading ? "Running…" : "Execute"}
          </button>
        </form>

        {error && (
          <section className="error" role="alert">
            <h2>Error</h2>
            <pre>{error}</pre>
          </section>
        )}

        {result && (
          <section className="result">
            <h2>Result</h2>
            <p className="meta">
              Exit code: <strong>{result.exit_code}</strong>
            </p>
            <p className="meta command">
              Command: <code>{result.command.join(" ")}</code>
            </p>
            <div className="streams">
              <div>
                <h3>stdout</h3>
                <pre>{result.stdout || "(empty)"}</pre>
              </div>
              <div>
                <h3>stderr</h3>
                <pre className={result.stderr ? "stderr" : ""}>{result.stderr || "(empty)"}</pre>
              </div>
            </div>
          </section>
        )}
      </details>
    </div>
  );
}
