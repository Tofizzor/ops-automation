import { useEffect, useRef, useState } from "react";
import DynamicForm from "./DynamicForm";

const API_BASE = import.meta.env.VITE_API_URL ?? "";

/**
 * RunPanel — execute the selected intent over WebSocket and render
 * streaming stdout/stderr output followed by the final exit code and status.
 */
export default function RunPanel({
  send,
  subscribe,
  intentId,
  intentName,
  parameters = [],
  authenticated = false,
}) {
  const [executing, setExecuting] = useState(false);
  const [serverError, setServerError] = useState(null);
  const [runs, setRuns] = useState([]);
  const [downloadError, setDownloadError] = useState(null);
  const [downloadingRunId, setDownloadingRunId] = useState(null);
  const pendingRequestRef = useRef(null);

  useEffect(() => {
    setServerError(null);
  }, [intentId, parameters]);

  useEffect(() => {
    return subscribe((msg) => {
      if (!msg?.type) return;

      if (msg.type === "action_ack") {
        const { run_id } = msg.payload ?? {};
        if (!run_id) return;
        setServerError(null);
        setRuns((prev) => [{ run_id, lines: [], result: null }, ...prev]);
      } else if (msg.type === "action_output") {
        const { run_id, stream, chunk } = msg.payload ?? {};
        if (!run_id) return;
        setRuns((prev) =>
          prev.map((r) =>
            r.run_id === run_id
              ? { ...r, lines: [...r.lines, { stream, chunk }] }
              : r
          )
        );
      } else if (msg.type === "action_result") {
        const { run_id, status, exit_code, stdout, stderr } = msg.payload ?? {};
        if (!run_id) return;
        setRuns((prev) =>
          prev.map((r) =>
            r.run_id === run_id
              ? { ...r, result: { status, exit_code, stdout, stderr } }
              : r
          )
        );
        setExecuting(false);
      } else if (msg.type === "error") {
        if (msg.request_id === pendingRequestRef.current) {
          setServerError(msg.payload?.message ?? "Execution failed");
        }
        setExecuting(false);
      }
    });
  }, [subscribe]);

  function handleExecute(params) {
    if (!intentId) return;
    setExecuting(true);
    setServerError(null);
    setDownloadError(null);
    const requestId = send("action_execute", {
      intent_id: intentId,
      params,
    });
    pendingRequestRef.current = requestId;
  }

  async function handleDownloadOutput(runId) {
    setDownloadError(null);
    setDownloadingRunId(runId);
    try {
      const response = await fetch(`${API_BASE}/api/audit/${runId}/output`);
      if (!response.ok) {
        let detail = `Download failed (${response.status})`;
        try {
          const data = await response.json();
          detail = data.detail ?? detail;
        } catch {
          // ignore non-JSON error bodies
        }
        throw new Error(detail);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `run-${runId}-output.zip`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setDownloadError(err.message ?? String(err));
    } finally {
      setDownloadingRunId(null);
    }
  }

  return (
    <section className="card run-panel">
      <h2>Run Intent</h2>

      {!authenticated ? (
        <p className="run-signin-hint">
          You are viewing as a guest. <strong>Sign in</strong> to run intents.
        </p>
      ) : intentId ? (
        <>
          <p className="run-selected">
            Selected: <strong>{intentName ?? intentId}</strong>
            <code className="run-selected-id">{intentId}</code>
          </p>
          <div className="run-controls">
            <DynamicForm
              key={intentId}
              parameters={parameters}
              onSubmit={handleExecute}
              disabled={executing}
              serverError={serverError}
            />
          </div>
        </>
      ) : (
        <p className="catalog-status">Select an intent from the catalog to run it.</p>
      )}

      {downloadError && (
        <p className="run-download-error" role="alert">
          {downloadError}
        </p>
      )}

      {runs.map((run) => (
        <div key={run.run_id} className="run-entry">
          <p className="run-meta">
            run_id: <code>{run.run_id}</code>
          </p>

          <pre className="run-output">
            {run.lines.length === 0 && !run.result && (
              <span className="run-waiting">waiting for output…</span>
            )}
            {run.lines.map((line, i) => (
              <span
                key={i}
                className={line.stream === "stderr" ? "run-stderr" : "run-stdout"}
              >
                {line.chunk}
              </span>
            ))}
          </pre>

          {run.result ? (
            <div className="run-result-actions">
              <p className={`run-status run-status-${run.result.status}`}>
                Finished — status: <strong>{run.result.status}</strong>, exit code:{" "}
                <strong>{run.result.exit_code}</strong>
              </p>
              <button
                type="button"
                className="run-download-btn"
                disabled={downloadingRunId === run.run_id}
                onClick={() => handleDownloadOutput(run.run_id)}
              >
                {downloadingRunId === run.run_id ? "Downloading…" : "Download output"}
              </button>
            </div>
          ) : (
            <p className="run-status run-status-running">Running…</p>
          )}
        </div>
      ))}
    </section>
  );
}
