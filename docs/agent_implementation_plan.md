# Agent Implementation Plan — Internal Ops Automation Platform

> **Purpose of this document.** This is the master build plan for completing the platform using AI agents in Cursor. It contains: (1) a deep analysis of the current state and target, (2) the build methodology, (3) conventions every agent must follow, (4) a model + reasoning selection guide, and (5) a sequence of **self-contained "plans" (vertical slices)**, each with a **ready-to-send agent message** you can paste into a fresh Cursor agent session.
>
> **How to use it.** Build **one plan per agent session, in order.** Paste the plan's message, let the agent produce its own task list and implement, verify the acceptance criteria, commit, then move to the next plan. Do **not** ask one session to do multiple plans.
>
> **Source of truth.** `docs/project_plan.md` is authoritative (see `.cursor/rules/project-plan.mdc`). Related: `docs/db_setup.md` (collections), `docs/work flow.md` (WebSocket flow). If a plan conflicts with `project_plan.md`, the agent must flag it, not silently diverge.

---

## 1. Deep analysis

### 1.1 Where the project is today

| Area | State | Evidence |
|------|-------|----------|
| Script execution | **Working** — multi-language, Windows-aware arg splitting, 120s timeout | `backend/app/executor.py` |
| REST execute | **Working POC** — `POST /api/execute` with Pydantic models, CORS | `backend/app/main.py` |
| Frontend | **Working POC** — React 19 + Vite 6, **plain CSS**, single form, `/api` proxy only | `frontend/src/App.jsx`, `frontend/vite.config.js` |
| Sample scripts | Present | `samples/hello.py`, `samples/hello.ps1` |
| Design docs | **Strong** — plan, DB layout, WS flow, storage model | `docs/*`, `backend/onboarding/script.py` |
| WebSocket | **Not built** — `backend/api/websocket.py` empty | — |
| MongoDB | **Designed only** — no driver, no client, no models | `docs/db_setup.md` |
| API routers | **Stubs** — docstrings only (`roles`, `menu_data`, `intents`, `script_config`) | `backend/api/*.py` |
| Auth / roles / teams | **Notes only** | `backend/onboarding/*.py` |
| Audit, approvals, promotion, remote (SSH/WinRM) | **Designed, not built** | `docs/db_setup.md`, `backend/onboarding/script.py` |
| Config / logging | **Empty** | `backend/config/settings.py`, `backend/logging/logger.py` |

**Slice zero already exists:** the executor + path-based execute prove the hardest primitive (run an arbitrary script, capture output). Everything else is product structure around that primitive.

### 1.2 Locked decisions (from you)

1. **No dev Mongo instance yet** → the foundation plan provisions Mongo via Docker Compose.
2. **Sample scripts first** → `samples/hello.*` are the first onboarded intents; no real internal scripts yet.
3. **WebSocket first, REST later** → execution, menu, output, approvals, audit updates flow over WS; hidden DB CRUD (onboarding, admin) uses REST.
4. **`onboarder` is a role** → five roles: `viewer`, `operator`, `approver`, `onboarder`, `admin` (now reflected in `project_plan.md`).

### 1.3 Target architecture (end state)

```mermaid
flowchart LR
  subgraph Client [React SPA]
    UI[Pages: catalog, run, approvals, onboarding, admin]
    WS[WebSocket client]
    REST[REST client]
  end
  subgraph Server [FastAPI]
    WSH[WS router + connection mgr]
    API[REST routers]
    AUTH[Auth + RBAC]
    EXE[Executor local + remote]
    REPO[Mongo repositories]
  end
  DB[(MongoDB per env)]
  HOSTS[Remote hosts SSH / WinRM]

  UI <--> WS <--> WSH
  UI <--> REST <--> API
  WSH --> AUTH --> REPO --> DB
  API --> AUTH
  WSH --> EXE
  EXE --> HOSTS
  API --> REPO
```

### 1.4 Gaps between POC and plan (what these plans must close)

- Execution by **`intent_id`** resolved from onboarded metadata — **never** from a user-supplied path (security boundary in `backend/onboarding/script.py`).
- **WebSocket protocol** with `request_id` correlation, heartbeat/ack, live output, error envelope.
- **MongoDB persistence** for intents, users, teams, roles, audit, approvals, instances.
- **YAML-driven** parameters and **dynamic form generation**.
- **OAuth** identity + **RBAC** keyed on role + `action_type`.
- **Approval workflow** and **environment promotion** (DEV → UAT beta → UAT → PROD beta → PROD).
- **Remote execution** + deploy (SSH/WinRM) and instance registry/heartbeats.
- **Tailwind + shadcn** UI (plan specifies these; POC uses plain CSS).

### 1.5 Risks & how the plan mitigates them

| Risk | Mitigation in this plan |
|------|--------------------------|
| Agent over-builds the whole `db_setup.md` schema at once | Each plan defines **only the fields its slice needs**; schema grows per slice |
| Arbitrary path execution leaks into product | Path-based execute is **deprecated in Plan 1.3**, removed after Mongo intents work |
| WebSocket + Mongo + auth land tangled | Strict slice ordering + explicit in/out-of-scope per message |
| Agent "helpfully" refactors unrelated code | Every message says: smallest coherent change, do not touch out-of-scope files |
| Contracts drift between front and back | WS message contract is fixed in §6 and in `docs/ws_protocol.md` (Plan 0.1) before feature work |
| `db_setup.md` typos propagate (`isetance_heartbeats`, `uset_info`) | Normalized names defined per slice; agents told to use corrected names |

---

## 2. Build methodology — thin platform + vertical slices

**Do not build layer-by-layer** (all models → all repos → all routes → UI). Instead:

1. **Build a thin platform once** (Plans 0.x): Docker + Mongo, config, logging, DB client, WS envelope. Only generic, cross-cutting technical concerns live here.
2. **Add product as vertical slices** (Plans 1.x +): each slice is one user-visible capability that cuts through **every layer it needs** — data → server → transport → UI → manual test — and is independently demoable.
3. **Contracts before code:** WS message shapes and the minimal collection fields for a slice are agreed first (this doc + `docs/ws_protocol.md`), so each agent implements against a fixed target.
4. **Two passes per slice:** Pass A = make it work end-to-end (happy path). Pass B = extract shared patterns / add tests **only when a second slice needs them**. Avoid premature abstraction.
5. **Strangler, not rewrite:** keep the POC `POST /api/execute` alive until the WS execute path replaces it, then remove it.

This is the recommended structure for AI-assisted builds: a single slice gives the agent complete, coherent context and an immediately verifiable result, instead of scattering one feature across ten half-built files.

---

## 3. Conventions every agent must follow

Put these in `AGENTS.md` (created in Plan 0.1) so every session inherits them. Each plan message also restates the critical ones.

1. **Read first:** `docs/project_plan.md`, `docs/db_setup.md`, `docs/work flow.md`, `docs/ws_protocol.md`, and `AGENTS.md` before changing code.
2. **Plan before code:** produce a short task list (todos) and the file list you will touch, then implement.
3. **Stay in scope:** implement only the current slice. Respect the "Out of scope" list. Do not build future slices' features.
4. **Smallest coherent change:** do not reformat or refactor unrelated files.
5. **Contracts are fixed:** use the exact WS message `type` names and field names from `docs/ws_protocol.md`. If a change is needed, update the doc and call it out.
6. **Schema discipline:** add only the MongoDB fields this slice reads or writes. Do not pre-create the whole `db_setup.md` document.
7. **Security:** never execute from a user-supplied path once intents exist; resolve `script_dir` from onboarded metadata only.
8. **Definition of done:** all acceptance criteria pass, code runs via `docker compose up` (or documented commands), no new linter errors, and a one-paragraph summary of what changed + how to test.
9. **Flag conflicts:** if a task contradicts `project_plan.md`, stop and report per the project-plan rule.

---

## 4. Model & reasoning selection guide (Cursor)

You have a range of models in Cursor. Match the model to the task's **reasoning load**, not its size. Heavier reasoning models cost more time/tokens — reserve them for design-heavy or security-sensitive slices.

| Tier | Model (Cursor) | Reasoning level | Best for |
|------|----------------|-----------------|----------|
| **Architect** | `claude-opus-4-8-thinking-max` | Max thinking | Protocol/architecture design, auth & security, approval workflow, promotion logic, remote execution. The "design the seam" slices. |
| **Architect (alt)** | `gpt-5.5-extra-high` | Extra-high | Second opinion on hard design; deep debugging of tangled async/WS issues. |
| **Workhorse** | `claude-4.6-sonnet-medium-thinking` | Medium thinking | Most implementation slices (WS handlers, repositories, forms, audit). Default choice. |
| **Implementer** | `gpt-5.3-codex` | High (agentic) | Multi-file implementation, test writing, mechanical-but-broad changes following a fixed contract. |
| **Fast coder** | `claude-4-sonnet` | Low/none | Moderate, well-specified slices; UI wiring; refactors. |
| **Scaffolder** | `composer-2.5` | Fast | Boilerplate, config, docs, scaffolding, repetitive edits. |
| **Trivial** | `composer-2.5-fast` | Fastest | Tiny mechanical edits, renames, doc tweaks. |

**Rules of thumb**
- **Design/contract slice** (defines a protocol, schema seam, or security model) → Architect tier, max reasoning.
- **Implementation slice against a fixed contract** → Workhorse or Implementer.
- **Scaffolding / docs / config** → Scaffolder.
- When two models are listed for a plan, the **first** is the recommendation; the second is a fallback / second-opinion option.
- Turn **thinking up** for anything touching concurrency (WebSockets), security (auth/RBAC), or money-path-equivalent (approvals, promotion, remote exec).

---

## 5. Plan map & dependency order

```mermaid
flowchart TD
  P01[0.1 Conventions & contracts] --> P02[0.2 Dev env: Docker + Mongo + config]
  P02 --> P11[1.1 WebSocket shell + heartbeat]
  P11 --> P12[1.2 Execute hello over WS]
  P12 --> P13[1.3 Intents from MongoDB]
  P13 --> P21[2.1 Menu over WS]
  P13 --> P22[2.2 YAML config + dynamic forms]
  P21 --> P31[3.1 Audit pipeline]
  P22 --> P31
  P31 --> P41[4.1 Auth / OAuth]
  P41 --> P42[4.2 Teams]
  P42 --> P43[4.3 Roles & RBAC]
  P43 --> P51[5.1 Script onboarding REST]
  P51 --> P52[5.2 Approval workflow]
  P52 --> P61[6.1 Environment promotion]
  P61 --> P62[6.2 Instances + remote exec]
  P62 --> P71[7.1 UI/UX polish: Tailwind+shadcn]
  P71 --> P72[7.2 Production hardening]
```

**Phases:** 0 Foundation · 1 WS execution core · 2 Catalog & forms · 3 Audit · 4 Identity & access · 5 Onboarding & approvals · 6 Environments & remote · 7 Polish & deploy.

| Plan | Title | Recommended model | Reasoning |
|------|-------|-------------------|-----------|
| 0.1 | Conventions, AGENTS.md & WS contract doc | `composer-2.5` | Fast |
| 0.2 | Dev environment (Docker, Mongo, config, logging, DB client) | `claude-4.6-sonnet-medium-thinking` | Medium |
| 1.1 | WebSocket shell + heartbeat + React hook | `claude-opus-4-8-thinking-max` | Max |
| 1.2 | Execute hello intent over WebSocket | `claude-4.6-sonnet-medium-thinking` | Medium |
| 1.3 | Intents from MongoDB (deprecate path execute) | `claude-4.6-sonnet-medium-thinking` | Medium |
| 2.1 | Menu/catalog over WebSocket | `claude-4-sonnet` | Low |
| 2.2 | YAML config + dynamic form generation | `claude-4.6-sonnet-medium-thinking` | Medium |
| 3.1 | Audit pipeline + downloadable output | `claude-4.6-sonnet-medium-thinking` | Medium |
| 4.1 | Auth / OAuth (Google + GitHub) | `claude-opus-4-8-thinking-max` | Max |
| 4.2 | Teams & membership | `claude-4-sonnet` | Low |
| 4.3 | Roles & RBAC enforcement | `claude-opus-4-8-thinking-max` | Max |
| 5.1 | Script & intent onboarding (REST + artifacts) | `gpt-5.3-codex` | High |
| 5.2 | Approval workflow (display/modify/modify-critical) | `claude-opus-4-8-thinking-max` | Max |
| 6.1 | Environment promotion (DEV→UAT→PROD + beta) | `claude-opus-4-8-thinking-max` | Max |
| 6.2 | Instances registry + remote execution (SSH/WinRM) | `claude-opus-4-8-thinking-max` | Max |
| 7.1 | UI/UX polish (Tailwind + shadcn, search, status views) | `gpt-5.3-codex` | High |
| 7.2 | Production hardening & deployment | `gpt-5.5-extra-high` | Extra-high |

---

## 6. Fixed WebSocket contract (v0)

This is the canonical envelope. Plan 0.1 writes it to `docs/ws_protocol.md`; later plans extend it additively (new `type` values only).

**Envelope (both directions)**

```json
{
  "type": "string",            // message kind, e.g. "action_execute"
  "request_id": "string|null", // client-generated correlation id; echoed by server
  "ts": "ISO-8601 string",
  "payload": {}                // type-specific body
}
```

**Core message types (v0)**

| Direction | `type` | Payload (summary) | Added in |
|-----------|--------|-------------------|----------|
| s2c | `heartbeat` | `{ "interval_ms": 15000 }` | 1.1 |
| c2s | `ack` | `{ "for": "heartbeat" }` | 1.1 |
| s2c | `error` | `{ "code", "message", "request_id" }` | 1.1 |
| c2s | `action_execute` | `{ "intent_id", "params": {} }` | 1.2 |
| s2c | `action_ack` | `{ "request_id", "run_id" }` | 1.2 |
| s2c | `action_output` | `{ "run_id", "stream": "stdout\|stderr", "chunk" }` | 1.2 (stream) |
| s2c | `action_result` | `{ "run_id", "status", "exit_code", "stdout", "stderr" }` | 1.2 |
| c2s | `menu_request` | `{ "team?", "region?", "env?" }` | 2.1 |
| s2c | `menu_data` | `{ "categories": [...] }` | 2.1 |
| s2c | `approval_update` | `{ "request_id", "status", ... }` | 5.2 |

> **Rule:** never repurpose an existing `type`. Add new ones. Keep `request_id` correlation everywhere so the SPA can match responses to requests.

---

## 7. The plans (with ready-to-send agent messages)

Each plan has: **Goal · Depends on · In scope · Out of scope · Key files · Acceptance criteria · Recommended model**. The fenced **Agent message** is what you paste into a new Cursor session. Set the model/reasoning as noted before sending.

---

### Plan 0.1 — Conventions, `AGENTS.md` & WebSocket contract doc

- **Goal:** Create the shared guardrails and the fixed WS contract so every later agent builds against the same rules and message shapes.
- **Depends on:** nothing.
- **In scope:** `AGENTS.md`; `docs/ws_protocol.md`; `docs/slices/` template; no product code.
- **Out of scope:** any backend/frontend logic.
- **Key files:** `AGENTS.md`, `docs/ws_protocol.md`, `docs/slices/_template.md`.
- **Acceptance criteria:** files exist; `ws_protocol.md` matches §6 of this doc; `AGENTS.md` encodes §3 conventions and the model guide pointer.
- **Recommended model:** `composer-2.5` (fast).

````text
Read docs/project_plan.md, docs/db_setup.md, docs/work flow.md, and docs/agent_implementation_plan.md.

Create project-wide agent guardrails. Do NOT write any backend or frontend logic.

1. Create AGENTS.md at the repo root containing:
   - 3-sentence project summary (full-stack ops automation platform; users execute onboarded scripts/intents from a React SPA over WebSocket; FastAPI + MongoDB backend).
   - Stack & conventions (React 19 + Vite + Tailwind + shadcn planned; Python + FastAPI + Pydantic + Motor/PyMongo; MongoDB).
   - The "Conventions every agent must follow" list from docs/agent_implementation_plan.md section 3 (read first, plan before code, stay in scope, smallest change, fixed contracts, schema discipline, no user-path execution, definition of done, flag conflicts).
   - Common commands: `docker compose up`, backend `python run.py`, frontend `npm run dev`, tests `pytest`.
   - A pointer: build plans and per-slice prompts live in docs/agent_implementation_plan.md.

2. Create docs/ws_protocol.md capturing the WebSocket contract EXACTLY as defined in section 6 of docs/agent_implementation_plan.md (envelope + the v0 message type table). Note the rule: never repurpose a type; extend additively; always echo request_id.

3. Create docs/slices/_template.md with headings: Goal, Depends on, In scope, Out of scope, Key files, Contracts, Acceptance criteria, Test steps, Notes.

Then give me a one-paragraph summary and the list of files created.
````

---

### Plan 0.2 — Dev environment (Docker + Mongo + config + logging + DB client)

- **Goal:** One command brings up MongoDB + API (+ frontend). Backend reads config from env, logs centrally, and has a Mongo client with a working health check. **No product features.**
- **Depends on:** 0.1.
- **In scope:** `docker-compose.yml`; backend `Dockerfile`; frontend `Dockerfile` (dev) optional; `backend/config/settings.py` (Pydantic Settings); `backend/logging/logger.py`; `backend/db/client.py`; extend `/api/health` to ping Mongo; `.env.example`; update `requirements.txt` (add `pymongo`/`motor`, `pydantic-settings`).
- **Out of scope:** WebSocket, intents, auth, any collection schemas beyond a ping.
- **Key files:** `docker-compose.yml`, `backend/Dockerfile`, `backend/config/settings.py`, `backend/logging/logger.py`, `backend/db/client.py`, `backend/app/main.py`, `backend/requirements.txt`, `.env.example`.
- **Acceptance criteria:** `docker compose up` starts Mongo + API; `GET /api/health` returns Mongo connectivity status; settings load `MONGO_URI`, `ENV` (dev), `SCRIPT_ROOT`, `ARTIFACT_ROOT`, log level; logger writes to console + rotating file; no secrets committed.
- **Recommended model:** `claude-4.6-sonnet-medium-thinking` (medium).

````text
Read AGENTS.md, docs/agent_implementation_plan.md (Plan 0.2), docs/db_setup.md, and docs/project_plan.md.

Build the developer environment and platform foundation only. No product features (no WebSocket logic, no intents, no auth).

Tasks:
1. Add MongoDB connectivity:
   - Add motor (async) and pydantic-settings to backend/requirements.txt with sensible versions.
   - Create backend/config/settings.py using pydantic-settings BaseSettings reading: MONGO_URI, ENV (default "dev"), DB_NAME (default per env, e.g. script_executor_dev), SCRIPT_ROOT, ARTIFACT_ROOT, LOG_LEVEL, LOG_DIR.
   - Create backend/db/client.py exposing an async Mongo client + get_database() using settings.
   - Create backend/logging/logger.py: configurable logger (console + rotating file in LOG_DIR), level from settings, new file per app start.

2. Wire health: in backend/app/main.py, extend GET /api/health to also report mongo: "ok"/"error" by pinging the server.

3. Containerize:
   - backend/Dockerfile (python:3.12-slim, install requirements, run via uvicorn/run.py).
   - docker-compose.yml at repo root: services `mongo` (with named volume) and `api` (build backend, env from .env, depends_on mongo, port 8000). Optionally a `frontend` dev service.
   - .env.example with all settings keys (no real secrets). Ensure .env stays gitignored.

Constraints: keep changes minimal and within listed files; do not add collections or models beyond what health needs.

Plan first (todos + files), then implement. Verify `docker compose up` brings up mongo + api and GET /api/health shows mongo connectivity. Summarize what changed and how to run it.
````

---

### Plan 1.1 — WebSocket shell + heartbeat + React hook

- **Goal:** A live WebSocket channel with the v0 envelope, server heartbeat, client ack, error handling, a connection manager, and a reusable React hook with auto-reconnect. No execution yet.
- **Depends on:** 0.2.
- **In scope:** `backend/api/websocket.py` (WS endpoint + connection manager); register WS route in `main.py`; `backend/ws/protocol.py` (envelope + message models); Vite proxy WS support; `frontend/src/lib/useSocket.js` (or `.jsx`) hook; small status indicator in `App.jsx`.
- **Out of scope:** intents, execution, menu, auth, Mongo writes.
- **Key files:** `backend/ws/protocol.py`, `backend/api/websocket.py`, `backend/app/main.py`, `frontend/vite.config.js`, `frontend/src/lib/useSocket.js`, `frontend/src/App.jsx`.
- **Acceptance criteria:** client connects to `/ws`; server sends `heartbeat`, client replies `ack`; malformed message → `error` envelope with `request_id`; connection drop → client auto-reconnects with backoff; UI shows connected/disconnected.
- **Recommended model:** `claude-opus-4-8-thinking-max` (max) — concurrency + protocol seam. Fallback: `gpt-5.5-extra-high`.

````text
Read AGENTS.md, docs/ws_protocol.md, docs/work flow.md, and docs/agent_implementation_plan.md (Plan 1.1 and section 6).

Implement the WebSocket transport shell. No execution, intents, menu, or auth yet.

Backend:
1. Create backend/ws/protocol.py: Pydantic models for the envelope { type, request_id, ts, payload } and the v0 control messages: heartbeat (s2c), ack (c2s), error (s2c). Include a helper to build error envelopes that echo request_id.
2. Create backend/api/websocket.py: a /ws endpoint with a ConnectionManager (track active connections, send/broadcast, safe disconnect). On connect, start a heartbeat task sending `heartbeat` every 15s. Handle inbound `ack`. On invalid/unknown messages, return an `error` envelope. Log connects/disconnects via the shared logger.
3. Register the WebSocket route in backend/app/main.py.

Frontend:
4. Update frontend/vite.config.js to proxy `/ws` to the backend with ws:true (keep existing /api proxy).
5. Create frontend/src/lib/useSocket.js: a React hook managing a native WebSocket to /ws with: auto-reconnect (exponential backoff, capped), connection state, send(type, payload) that generates request_id, and an onMessage subscription API. Reply `ack` to heartbeats automatically.
6. In frontend/src/App.jsx, add a small connection-status indicator (connected/reconnecting/disconnected) using the hook. Keep the existing POC form for now.

Follow the envelope and type names from docs/ws_protocol.md exactly. Concurrency matters: ensure heartbeat tasks are cancelled on disconnect and there are no leaks.

Plan first, then implement. Test: run backend + `npm run dev`, confirm heartbeat/ack in logs and the UI shows connected, then kill/restart backend and confirm auto-reconnect. Summarize and list files.
````

---

### Plan 1.2 — Execute hello intent over WebSocket

- **Goal:** Run the sample scripts by **`intent_id`** over WS (not by path), streaming output and a final result. Intents come from a small **seed registry file** (no Mongo yet).
- **Depends on:** 1.1.
- **In scope:** `backend/intents/registry.py` (seed dict/JSON mapping `intent_id` → `script_dir`, `script_name`, language, timeout); reuse `app/executor.py` (extend to stream stdout/stderr line-by-line); WS handlers for `action_execute` → `action_ack` → `action_output*` → `action_result`; run id generation; frontend run panel subscribing to a `run_id`.
- **Out of scope:** Mongo, YAML, params validation, auth, audit.
- **Key files:** `backend/intents/registry.py`, `backend/app/executor.py`, `backend/api/websocket.py`, `backend/ws/protocol.py`, `frontend/src/components/RunPanel.jsx`, `frontend/src/App.jsx`.
- **Acceptance criteria:** selecting `hello-py` or `hello-ps1` and sending `action_execute` runs the seeded sample from its known dir; UI shows streaming output then exit code; unknown `intent_id` → `error`; **no path is accepted from the client**.
- **Recommended model:** `claude-4.6-sonnet-medium-thinking` (medium).

````text
Read AGENTS.md, docs/ws_protocol.md, docs/agent_implementation_plan.md (Plan 1.2), and backend/app/executor.py.

Implement execution by intent_id over WebSocket using the sample scripts. SECURITY: the client must NEVER send a path. Resolve script location from a server-side registry only.

Backend:
1. Create backend/intents/registry.py with a seed registry (in-code dict or a JSON file it loads) of two intents:
   - hello-py  -> { script_dir: <repo>/samples, script_name: hello.py, language: python, max_run_time: 60 }
   - hello-ps1 -> { script_dir: <repo>/samples, script_name: hello.ps1, language: powershell, max_run_time: 60 }
   Provide get_intent(intent_id) -> metadata or None.
2. Extend backend/app/executor.py with a streaming runner that yields (stream, chunk) as the process emits stdout/stderr, plus a final result (exit_code, stdout, stderr). Keep the existing function for the POC REST route.
3. In backend/api/websocket.py, handle `action_execute` { intent_id, params }: look up the intent; if missing send `error`. Otherwise generate run_id, send `action_ack` { request_id, run_id }, stream `action_output` { run_id, stream, chunk } as the script runs, and finish with `action_result` { run_id, status, exit_code, stdout, stderr }. Run blocking subprocess work off the event loop (executor thread / asyncio) so heartbeats keep flowing.
4. Add the new message models to backend/ws/protocol.py per section 6.

Frontend:
5. Create frontend/src/components/RunPanel.jsx: pick an intent (hello-py / hello-ps1), Execute button sends action_execute, then renders streaming output by run_id and the final exit code/status. Use the useSocket hook.
6. Mount RunPanel in App.jsx (you may keep or visually demote the old path form).

Use exact message types/fields from docs/ws_protocol.md. Do not add Mongo, YAML parsing, parameter validation, or auth.

Plan first, then implement. Test both samples end-to-end and the unknown-intent error path. Summarize and list files.
````

---

### Plan 1.3 — Intents from MongoDB (and deprecate path execute)

- **Goal:** Move the intent registry into MongoDB (`scripts_and_intents`), add a repository, load intent metadata by id, seed the two samples, and **remove/deprecate** the path-based `POST /api/execute`.
- **Depends on:** 1.2.
- **In scope:** minimal `IntentDocument`/`ScriptDocument` Pydantic models (subset of `db_setup.md`); `backend/db/repositories/intents_repo.py`; a seed script inserting `hello-py`/`hello-ps1`; WS `action_execute` reads from repo; remove POC path execute (or guard behind a dev flag).
- **Out of scope:** YAML, params schema, auth, audit, promotion.
- **Key files:** `backend/models/intents.py`, `backend/db/repositories/intents_repo.py`, `backend/scripts/seed_intents.py`, `backend/api/websocket.py`, `backend/app/main.py`.
- **Acceptance criteria:** seed inserts two intents into `scripts_and_intents` in `script_executor_dev`; WS execute resolves intent from Mongo; restart-safe; old path-based execute removed or clearly dev-gated; only the fields the slice uses are modeled.
- **Recommended model:** `claude-4.6-sonnet-medium-thinking` (medium).

````text
Read AGENTS.md, docs/db_setup.md (collection 1 scripts_and_intents), docs/agent_implementation_plan.md (Plan 1.3), backend/intents/registry.py, and backend/api/websocket.py.

Move intent resolution from the seed registry into MongoDB. Add ONLY the fields this slice needs — do not model the entire scripts_and_intents document.

Tasks:
1. backend/models/intents.py: minimal Pydantic models for a script + intent with only: intent_id, intent_name, script_name, script_location (script_dir), language/operating_system, max_run_time, enabled. Map to a subset of db_setup.md fields; keep names consistent with that doc where practical.
2. backend/db/repositories/intents_repo.py: async repository over the scripts_and_intents collection with get_intent(intent_id) and list/insert helpers.
3. backend/scripts/seed_intents.py: idempotently upsert hello-py and hello-ps1 (pointing at the samples dir) into script_executor_dev. Document how to run it (and optionally run it on API startup in dev).
4. Update backend/api/websocket.py action_execute to resolve the intent via intents_repo instead of registry.py. Keep behavior identical otherwise.
5. Deprecate the path-based POST /api/execute in backend/app/main.py: remove it, or gate it behind ENV=="dev" with a clear deprecation note. The product path is intent_id over WS.

Constraints: no YAML, no parameter schemas, no auth, no audit yet.

Plan first, then implement. Test: run seed, execute both intents over WS resolving from Mongo, restart API and confirm intents persist. Summarize and list files.
````

---

### Plan 2.1 — Menu / catalog over WebSocket

- **Goal:** The SPA requests a menu over WS and renders categories → subcategories → intents (driven by `db_setup.md` intent shape), so users pick from a catalog instead of typing intent ids.
- **Depends on:** 1.3.
- **In scope:** `backend/api/menu_data.py` logic (build menu from `scripts_and_intents`); WS `menu_request`/`menu_data`; seed a category/subcategory on the sample intents; frontend catalog UI feeding `RunPanel`.
- **Out of scope:** auth-based filtering, search ranking, YAML forms.
- **Key files:** `backend/api/menu_data.py`, `backend/api/websocket.py`, `backend/db/repositories/intents_repo.py`, `frontend/src/components/Catalog.jsx`, `frontend/src/App.jsx`.
- **Acceptance criteria:** `menu_request` returns categorized intents; UI lists them grouped; selecting one routes into `RunPanel`; empty optional filters (`team/region/env`) are tolerated.
- **Recommended model:** `claude-4-sonnet` (low) — well-specified, mostly wiring.

````text
Read AGENTS.md, docs/ws_protocol.md, docs/db_setup.md (intents block), docs/agent_implementation_plan.md (Plan 2.1).

Add a menu/catalog served over WebSocket so users choose intents from a list.

Backend:
1. Update the seed (or repo) so the two sample intents carry category, subcategory, intent_name, intent_desc.
2. backend/api/menu_data.py: build_menu(filters) querying scripts_and_intents and returning categories -> subcategories -> [{ intent_id, intent_name, intent_desc }]. Optional filters team/region/env may be omitted in dev.
3. backend/api/websocket.py: handle `menu_request` { team?, region?, env? } -> reply `menu_data` { categories: [...] }. Use exact types from docs/ws_protocol.md.

Frontend:
4. frontend/src/components/Catalog.jsx: on mount, send menu_request and render grouped categories/subcategories/intents; selecting an intent sets the active intent for RunPanel.
5. Wire Catalog + RunPanel together in App.jsx (catalog on the left/top, run panel for the selected intent).

Out of scope: auth/role filtering, fuzzy search, YAML forms.

Plan first, then implement. Test: catalog loads both samples grouped, selecting one lets you execute it. Summarize and list files.
````

---

### Plan 2.2 — YAML config + dynamic form generation

- **Goal:** Each intent's parameters come from a YAML config; the SPA generates a form (types, mandatory, placeholder, default, regex, choices); params are validated server-side and passed to the executor (keyword + positional).
- **Depends on:** 1.3 (parallel-friendly with 2.1).
- **In scope:** `samples/hello.yaml` (+ a 2nd param example); YAML loader + param model (mirror `db_setup.md` `parameters`/`form_parameters`); server-side validation; `action_execute` passes typed params; dynamic form component.
- **Out of scope:** auth, approvals, env defaults per env (stub `param_env_defaults` only).
- **Key files:** `samples/hello.yaml`, `backend/intents/config.py`, `backend/models/params.py`, `backend/api/websocket.py`, `backend/app/executor.py`, `frontend/src/components/DynamicForm.jsx`, `frontend/src/components/RunPanel.jsx`.
- **Acceptance criteria:** `hello.py` exposes a `name` param via YAML; UI renders the field (with placeholder/default/regex); invalid input is rejected (client + server); valid run passes the param and output reflects it; positional vs keyword both supported.
- **Recommended model:** `claude-4.6-sonnet-medium-thinking` (medium).

````text
Read AGENTS.md, docs/db_setup.md (parameters and form_parameters blocks), docs/agent_implementation_plan.md (Plan 2.2), backend/app/executor.py, backend/api/websocket.py.

Drive parameters from YAML and generate the run form dynamically.

Tasks:
1. Add samples/hello.yaml describing parameters for hello-py, e.g. a `name` parameter with: param_name, param_type (string), param_display_name, param_display_type (text), param_mandatory, param_placeholder, param_default, param_regex. Add one more param (e.g. a select with param_choices) to exercise choices.
2. backend/models/params.py: Pydantic models for a parameter definition and a parsed parameter set, mirroring db_setup.md field names (param_name, param_type, param_mandatory, param_regex, param_choices, positional flag, etc.).
3. backend/intents/config.py: load and validate the YAML for an intent; expose its parameter definitions.
4. Validation: when handling action_execute, validate incoming params against the definitions (type, mandatory, regex, choices). On failure send `error` with details. Build the argument list honoring positional vs keyword params, then pass to the executor.
5. frontend/src/components/DynamicForm.jsx: given parameter definitions (delivered with the intent), render inputs (text/select/etc.), apply client-side validation (regex/mandatory), and submit values with action_execute. Integrate into RunPanel.

Note: include param_env_defaults as a passthrough/stub only (dev). No auth, no approvals.

Plan first, then implement. Test: hello-py renders a name field; invalid value blocked client+server; valid run prints the provided name. Summarize and list files.
````

---

### Plan 3.1 — Audit pipeline + downloadable output

- **Goal:** Every execution writes an audit record (`intent_audit`) with timeline, command info, params, output, and (placeholder) requestor; the SPA can download a run's output.
- **Depends on:** 2.2 (and 2.1).
- **In scope:** minimal `intent_audit` model + `audit_repo`; write audit on execute (use `"system"` requestor until auth); `backend/audit/audit.py` helpers; WS includes `run_id`→audit linkage; REST `GET /api/audit/{run_id}/output` for download; basic audit list endpoint.
- **Out of scope:** approver fields population (until 5.2), auth identities.
- **Key files:** `backend/models/audit.py`, `backend/db/repositories/audit_repo.py`, `backend/audit/audit.py`, `backend/api/audit_api.py`, `backend/api/websocket.py`, `frontend/src/components/RunPanel.jsx`.
- **Acceptance criteria:** each run creates an `intent_audit` doc with timeline timestamps, command_info, params, output_payload; download endpoint returns the captured output as a file; audit list returns recent runs.
- **Recommended model:** `claude-4.6-sonnet-medium-thinking` (medium).

````text
Read AGENTS.md, docs/db_setup.md (collection 11 intent_audit), docs/agent_implementation_plan.md (Plan 3.1), backend/api/websocket.py.

Add an audit trail for executions and downloadable output. Model only the audit fields you populate now.

Tasks:
1. backend/models/audit.py: Pydantic model for an intent_audit record using db_setup.md names: audit_timeline (intent_receive_time, cmd_invoke_time, cmd_completed_time, ...), command_info (script_name, script_dir, params, func_type, runtime_user), command_status, output_payload (status_code, output_message, output_message_format), requestor/requestor_name (use "system" for now), intent_id, script_id, ulid, operating_system. Leave approver fields optional/empty.
2. backend/db/repositories/audit_repo.py: insert_audit(), get_audit(run_id/ulid), list_recent(limit).
3. backend/audit/audit.py: helpers to start a timeline at receive, stamp invoke/complete, and assemble the record from an execution.
4. Wire into backend/api/websocket.py action_execute: create the audit at receive, stamp timings, and persist the final record with captured output. Use run_id as/with the ulid for correlation.
5. backend/api/audit_api.py (REST): GET /api/audit/recent (list) and GET /api/audit/{id}/output (returns stdout/stderr as a downloadable text/zip file). Register the router in main.py.
6. Frontend: in RunPanel add a "Download output" action calling the REST endpoint after a run completes.

Out of scope: approver population (later), real user identity (use system).

Plan first, then implement. Test: run an intent, confirm an intent_audit doc with timeline+output, list shows it, download returns the output. Summarize and list files.
````

---

### Plan 4.1 — Auth / OAuth (Google + GitHub)

- **Goal:** Users sign in via Google/GitHub; sessions are established; `user_info` is persisted; new users are view-only with no team; WS/REST can identify the caller.
- **Depends on:** 3.1.
- **In scope:** OAuth (Authlib or similar) for Google + GitHub; session cookie/JWT; `user_info` model + repo capturing browser/platform/ip per `db_setup.md`; `GET /api/me`; pass identity into WS connection; login/logout UI.
- **Out of scope:** team assignment workflow (4.2), role enforcement (4.3).
- **Key files:** `backend/auth/oauth.py`, `backend/auth/session.py`, `backend/models/user.py`, `backend/db/repositories/users_repo.py`, `backend/api/auth_api.py`, `backend/api/websocket.py`, `frontend/src/lib/auth.js`, `frontend/src/components/Login.jsx`, `.env.example`.
- **Acceptance criteria:** login with Google or GitHub creates/updates a `user_info` doc; `GET /api/me` returns the profile; unauthenticated WS connections are anonymous/limited; logout clears session; secrets only via env.
- **Recommended model:** `claude-opus-4-8-thinking-max` (max) — security seam. Fallback: `gpt-5.5-extra-high`.

````text
Read AGENTS.md, docs/project_plan.md (User onboarding), docs/db_setup.md (collection 2 user_info), docs/agent_implementation_plan.md (Plan 4.1).

Implement OAuth sign-in (Google and GitHub) and session identity. This is security-sensitive — be careful and explicit.

Tasks:
1. Add an OAuth library (e.g. Authlib) to requirements. backend/auth/oauth.py: configure Google and GitHub providers using client IDs/secrets from settings/env (add keys to .env.example, never commit secrets).
2. backend/auth/session.py: establish a signed session (HttpOnly cookie or JWT). Provide a dependency get_current_user() for REST and a way to identify the user on the WS handshake (cookie/token).
3. backend/models/user.py + backend/db/repositories/users_repo.py: user_info per db_setup.md (user_name, user_source, user_info.{email, full_name, first/last name, ip, browser, platform, from_mobile}, user_teams [], user_favorites []). New users get no teams and an implicit view-only stance (actual role checks come later).
4. backend/api/auth_api.py: /api/auth/{provider}/login, /callback, /api/auth/logout, GET /api/me. Register in main.py.
5. WS: associate the authenticated user (or anonymous) with the connection in backend/api/websocket.py; expose it to handlers for later use.
6. Frontend: frontend/src/components/Login.jsx (Sign in with Google/GitHub) and frontend/src/lib/auth.js (fetch /api/me, logout). Show the signed-in user; gate the app behind login (anonymous can view only).

Out of scope: team creation/assignment and role-based authorization (next plans). Capture identity now; enforce later.

Plan first, then implement. Test locally with provider dev credentials (document setup in .env.example). Confirm login creates user_info, /api/me works, logout clears session. Summarize, list files, and call out any security considerations.
````

---

### Plan 4.2 — Teams & membership

- **Goal:** Admins create teams (name + region APAC/EMEA/AMRS/GLOBAL); users request to join; admins assign/remove; intents associate to a team.
- **Depends on:** 4.1.
- **In scope:** `teams` + `team_contacts` models/repos; REST CRUD for teams; join-request + assignment; attach `team`/`region` to user and intents; admin UI.
- **Out of scope:** full role enforcement matrix (4.3), approvals.
- **Key files:** `backend/models/team.py`, `backend/db/repositories/teams_repo.py`, `backend/api/teams_api.py`, `backend/onboarding/team.py`, `frontend/src/components/admin/Teams.jsx`.
- **Acceptance criteria:** admin creates a team with a valid region; user requests membership; admin approves; user's `user_teams` updates; region enum enforced.
- **Recommended model:** `claude-4-sonnet` (low) — standard CRUD.

````text
Read AGENTS.md, docs/project_plan.md (Team onboarding), docs/db_setup.md (collections 8 teams, 6 team_contacts), docs/agent_implementation_plan.md (Plan 4.2).

Implement team creation and membership.

Tasks:
1. backend/models/team.py: Team { team, region in [APAC,EMEA,AMRS,GLOBAL] } and team_contacts { team, region, contact, email, comments }. Validate region as an enum.
2. backend/db/repositories/teams_repo.py: create_team, list_teams, add_member, remove_member, request_membership.
3. backend/api/teams_api.py (REST): create team (admin), list teams, request to join (current user), approve/remove member (admin). Register in main.py. Use get_current_user from 4.1; do a minimal admin check (full RBAC arrives in 4.3 — leave a clear TODO/seam).
4. Update users so user_teams reflects membership; allow intents to carry team + region.
5. Frontend frontend/src/components/admin/Teams.jsx: admin view to create teams and approve/remove members; a user-facing "request to join a team" control.

Out of scope: full role matrix enforcement and approvals.

Plan first, then implement. Test: create a team, request to join as a user, approve as admin, see user_teams update. Summarize and list files.
````

---

### Plan 4.3 — Roles & RBAC enforcement

- **Goal:** Enforce the five roles (`viewer`, `operator`, `approver`, `onboarder`, `admin`) across execute, menu, onboarding, and admin actions, combined with `action_type` semantics.
- **Depends on:** 4.2.
- **In scope:** `roles` collection + model; role assignment (per team/global); a central authorization module (`backend/auth/rbac.py`); enforce on WS execute + REST routes; menu filtered by permission; UI hides/disables unauthorized actions.
- **Out of scope:** the approval *workflow* itself (5.2) — here only the permission gates that decide *whether approval is required or allowed*.
- **Key files:** `backend/models/role.py`, `backend/auth/rbac.py`, `backend/db/repositories/roles_repo.py`, `backend/api/roles_api.py`, `backend/api/websocket.py`, `backend/api/menu_data.py`, plus guards on REST routers; `frontend` permission-aware rendering.
- **Acceptance criteria:** matrix enforced — `display` runs for anyone permitted to view; `modify`/`modify-critical` gated by role; `onboarder`-only onboarding routes; `admin`-only team/role admin; menu and UI reflect permissions; unauthorized WS execute → `error`.
- **Recommended model:** `claude-opus-4-8-thinking-max` (max) — authorization correctness. Fallback: `gpt-5.5-extra-high`.

````text
Read AGENTS.md, docs/project_plan.md (User roles, Intent/Actions logic, Intent permitted actions), docs/db_setup.md (collection 4 roles), docs/agent_implementation_plan.md (Plan 4.3).

Implement role-based access control. Correctness matters — derive the matrix from project_plan.md and document it.

Tasks:
1. backend/models/role.py + roles_repo.py + seed the five roles: viewer, operator, approver, onboarder, admin (role, purpose). Support assigning a role to a user (global and/or per team).
2. backend/auth/rbac.py: a single authorization module exposing helpers like can_view(user, intent), can_execute(user, intent) and requires_approval(user, intent) based on the user's role and the intent's action_type:
   - display: any permitted viewer can execute, no approval.
   - modify: operators can execute WITH approval; admins WITHOUT approval.
   - modify-critical: operators and admins can execute, but it NEEDS approval.
   - onboarder: may CRUD scripts/intents (onboarding routes); approver: may approve.
   Return a clear decision object (allowed, needs_approval, reason).
3. Enforce in backend/api/websocket.py action_execute (deny or mark "approval required" — actual approval flow is Plan 5.2, so for now deny modify/critical that need approval with a clear error noting approval will be added).
4. Enforce on REST routers (teams/roles/onboarding seams) via dependencies. Filter backend/api/menu_data.py results by can_view.
5. Frontend: hide/disable actions the user can't perform; show role and why an action is blocked.

Write the resulting permission matrix into docs/ (e.g. docs/rbac_matrix.md) for future reference.

Plan first, then implement. Test with users in each role against display/modify/modify-critical intents. Summarize, list files, and include the matrix.
````

---

### Plan 5.1 — Script & intent onboarding (REST + artifacts)

- **Goal:** Onboarders upload a script (file or archive) + `config.yaml` via REST; the backend stores artifacts on disk in the documented layout, computes a manifest/checksum, and writes a `scripts_and_intents` document. This realizes `backend/onboarding/script.py`.
- **Depends on:** 4.3.
- **In scope:** upload endpoints; artifact store `/<ARTIFACT_ROOT>/{env}/{team}/{script_id}/{version}/`; manifest (checksum, file list, OS); YAML validation reuse (2.2); create/update intent docs; onboarding UI; `onboarder` gate.
- **Out of scope:** promotion across envs (6.1), remote deploy (6.2), approvals (5.2 handles approval of *executions*; onboarding approval requests may be stubbed into `onboarding_approval_requests`).
- **Key files:** `backend/onboarding/script.py`, `backend/api/script_config_api.py`, `backend/api/intents_api.py`, `backend/models/intents.py` (expand), `backend/db/repositories/intents_repo.py`, `frontend/src/components/onboarding/ScriptOnboard.jsx`.
- **Acceptance criteria:** an onboarder uploads `hello.py` + `hello.yaml` → artifact dir created with manifest+checksum → `scripts_and_intents` doc written with version/team/region/action_type → it appears in the catalog and runs; non-onboarders are blocked.
- **Recommended model:** `gpt-5.3-codex` (high, agentic) — multi-file, file-IO heavy.

````text
Read AGENTS.md, backend/onboarding/script.py (storage model), docs/db_setup.md (collection 1 + collection 5 onboarding_approval_requests), docs/project_plan.md (Script & Intent onboarding), docs/agent_implementation_plan.md (Plan 5.1).

Implement script/intent onboarding over REST with on-disk artifacts and Mongo metadata, exactly per backend/onboarding/script.py.

Tasks:
1. backend/api/script_config_api.py + intents_api.py: REST endpoints (onboarder-only via RBAC from 4.3) to upload a script file or archive plus a config.yaml, and to create/update an intent. Validate the YAML using the loader from Plan 2.2.
2. backend/onboarding/script.py: implement artifact storage at {ARTIFACT_ROOT}/{env}/{team}/{script_id}/{version}/ containing the entry script, config.yaml, and a manifest (checksum per file, file list, operating_system). Generate script_id and version. Reject path traversal / unsafe archives.
3. Expand backend/models/intents.py + intents_repo.py to persist the documented scripts_and_intents fields actually used: team, region, script{...}, intents{...}, version, action_type, current_status, deploy_status (set "local/dev" for now), created_time, username/user_full_name, script_id.
4. Stub onboarding_approval_requests writes where the plan implies onboarding needs review (can be auto-approved in dev with a clear TODO for promotion/approval plans).
5. Frontend frontend/src/components/onboarding/ScriptOnboard.jsx: a form to upload script + YAML, choose team/region/action_type, submit, and show the created intent. Visible only to onboarders.

Security: never trust client paths; store under ARTIFACT_ROOT only; the executor must run from the stored script_dir (consistent with earlier slices).

Out of scope: cross-env promotion and remote deploy.

Plan first, then implement. Test: as an onboarder, upload hello.py + hello.yaml, confirm artifact dir + manifest + scripts_and_intents doc, see it in the catalog, run it; confirm a non-onboarder is blocked. Summarize and list files.
````

---

### Plan 5.2 — Approval workflow (display / modify / modify-critical)

- **Goal:** Executions that require approval enter a request→approve/decline flow; approvers act; requesters see live status over WS; audit captures approver + timing.
- **Depends on:** 5.1.
- **In scope:** approval request model + repo; WS `action_execute` branches to "pending approval" when `requires_approval`; approver queue (REST list + WS `approval_update`); on approve → execute + audit (approver, approval_time, reason); decline path; timeouts (`approval_timeout`).
- **Out of scope:** promotion approvals (6.1 reuses this pattern).
- **Key files:** `backend/models/approval.py`, `backend/db/repositories/approvals_repo.py`, `backend/approvals/workflow.py`, `backend/api/websocket.py`, `backend/api/intents_api.py`, `frontend/src/components/Approvals.jsx`, `RunPanel.jsx`.
- **Acceptance criteria:** an operator executing a `modify` intent creates a pending request (no run yet); an approver sees it and approves; the script then runs; requester gets live `approval_update` then output; audit shows approver + timeline; decline blocks execution; timeout expires the request.
- **Recommended model:** `claude-opus-4-8-thinking-max` (max) — stateful workflow + concurrency. Fallback: `gpt-5.5-extra-high`.

````text
Read AGENTS.md, docs/project_plan.md (Actions logic, Request-Approval workflow), docs/db_setup.md (intent_audit approver fields), docs/agent_implementation_plan.md (Plan 5.2), backend/auth/rbac.py.

Implement the request-approval workflow for executions. This is a stateful flow over WebSocket — keep state in Mongo, not memory.

Tasks:
1. backend/models/approval.py + approvals_repo.py: an approval request { request_id, intent_id, requestor, params, action_type, status (pending/approved/declined/expired), approver, approval_time, approval_request_reason, created_time, approval_timeout }.
2. backend/approvals/workflow.py: create_request, approve, decline, expire; on approve, trigger the existing execution path and complete the audit (approver, approver_name, approval_status, approval_time) reusing Plan 3.1.
3. WS (backend/api/websocket.py): when rbac.requires_approval is true, action_execute creates a pending request and replies with a pending status instead of running. Notify approvers via approval_update. When approved, run and stream output to the original requestor by request_id/run_id. Honor approval_timeout (expire + notify).
4. REST (backend/api/intents_api.py): list pending approvals for an approver, and approve/decline endpoints (approver-only). Emit approval_update over WS on changes.
5. Frontend frontend/src/components/Approvals.jsx: approver queue with approve/decline + reason; RunPanel shows "awaiting approval", then live status, then output.

Use exact WS types from docs/ws_protocol.md (add approval_update). Out of scope: environment promotion approvals (later, will reuse this).

Plan first, then implement. Test the full path: operator requests modify intent -> approver approves -> script runs -> requester sees output -> audit shows approver+timeline. Also test decline and timeout. Summarize and list files.
````

---

### Plan 6.1 — Environment promotion (DEV → UAT → PROD, with beta)

- **Goal:** Onboarders promote scripts/intents through environments using `staging_scripts_and_intents`; approvers approve/decline promotions; flow: Dev → UAT beta → UAT, and Prod path UAT → Prod beta → Prod.
- **Depends on:** 5.2.
- **In scope:** `envs` + `staging_scripts_and_intents` models/repos; promotion API; reuse approval pattern for promotions; environment/db routing per `db_setup.md`; promotion UI + history.
- **Out of scope:** remote host deploy mechanics (6.2) — promotion here is metadata/state across env DBs; physical deploy is 6.2.
- **Key files:** `backend/models/env.py`, `backend/promotion/promote.py`, `backend/db/repositories/staging_repo.py`, `backend/api/intents_api.py`, `backend/config/settings.py` (env→db mapping), `frontend/src/components/onboarding/Promote.jsx`.
- **Acceptance criteria:** an intent in DEV is promoted to UAT beta (staging), approved, then to UAT; PROD path mirrored via PROD beta; each env reads its own DB (`script_executor_dev/uat/prod`); promotion history visible; only onboarders initiate, only approvers approve.
- **Recommended model:** `claude-opus-4-8-thinking-max` (max) — multi-env state machine. Fallback: `gpt-5.5-extra-high`.

````text
Read AGENTS.md, docs/project_plan.md (Script & Intent onboarding / promotion), docs/db_setup.md (collections 3 staging_scripts_and_intents, 10 envs), docs/agent_implementation_plan.md (Plan 6.1), backend/approvals/workflow.py.

Implement environment promotion across DEV/UAT/PROD with beta stages. Promotion moves metadata between env databases and is gated by approvals.

Tasks:
1. Env routing: backend/config/settings.py + backend/db/client.py — map env -> database name (script_executor_dev, script_executor_uat (+ uat_testing/beta), script_executor_prod (+ prod beta)). backend/models/env.py for the envs collection.
2. backend/db/repositories/staging_repo.py over staging_scripts_and_intents to hold in-flight promotions.
3. backend/promotion/promote.py: a promotion state machine implementing Dev -> UAT beta -> UAT and UAT -> Prod beta -> Prod. Each promotion creates an approval (reuse backend/approvals/workflow.py) that an approver must approve/decline. On approval, copy/transform the script+intent doc into the target env DB and update current_status/source_instance/version.
4. backend/api/intents_api.py: endpoints to initiate a promotion (onboarder), list pending promotions, approve/decline (approver), and view promotion history. Emit approval_update over WS.
5. Frontend frontend/src/components/onboarding/Promote.jsx: initiate promotions, show stage/status, and history.

Out of scope: physically deploying artifacts to remote hosts (next plan) — here promotion is the metadata/state flow across env DBs.

Plan first, then implement. Test: promote a dev intent to UAT beta -> approve -> UAT, confirm it exists in the UAT db; mirror the prod path. Summarize and list files.
````

---

### Plan 6.2 — Instances registry + remote execution (SSH/WinRM)

- **Goal:** Register execution hosts (`instances`, `instance_heartbeats`); deploy artifacts to a target host (local copy, SSH for Linux, WinRM for Windows); execute the script **on that host** and stream output back; track `deploy_status`.
- **Depends on:** 6.1.
- **In scope:** `instances` + `instance_heartbeats` models/repos; deploy module (local/SSH/WinRM) copying artifacts to `{SCRIPT_ROOT}/{team}/{script_id}/{version}/`; remote executor; heartbeat collector; route execution to the right instance; minimal admin UI for instances.
- **Out of scope:** non-essential polish; treat onboarding/promotion as done.
- **Key files:** `backend/models/instance.py`, `backend/db/repositories/instances_repo.py`, `backend/deploy/deployer.py` (local/ssh/winrm), `backend/app/executor.py` (remote modes), `backend/api/websocket.py` (route to instance), `frontend/src/components/admin/Instances.jsx`.
- **Acceptance criteria:** an instance is registered with host/ports/key path; deploying an intent copies artifacts to the host and sets `deploy_status`; executing routes to that instance (SSH/WinRM or local) and streams output; heartbeats update `instance_heartbeats`; secrets/keys via secure config only.
- **Recommended model:** `claude-opus-4-8-thinking-max` (max) — networked exec + security. Fallback: `gpt-5.5-extra-high`.

````text
Read AGENTS.md, docs/project_plan.md (remote hosts via SSH/WinRM), docs/db_setup.md (collections 7 instances, 9 instance_heartbeats), backend/onboarding/script.py (deploy section), docs/agent_implementation_plan.md (Plan 6.2).

Implement an instance registry, artifact deployment, and remote execution. Security-sensitive (remote code execution) — be explicit about credentials and isolation.

Tasks:
1. backend/models/instance.py + instances_repo.py: instances { instance, env, env_level, workflow, host, web_port, api_port, name, intents_db, private_key_path } and instance_heartbeats { instance, last_updated, timestamp } (note: db_setup has a typo "isetance_heartbeats" — use instance_heartbeats).
2. backend/deploy/deployer.py: deploy artifacts to a target host into {SCRIPT_ROOT}/{team}/{script_id}/{version}/ — local copy; remote Linux via SSH (paramiko/asyncssh); remote Windows via WinRM (pywinrm). Update deploy_status per instance. Verify checksums from the manifest after copy.
3. backend/app/executor.py: add remote execution modes (SSH/WinRM) that run from the deployed script_dir on the target host and stream stdout/stderr; keep local mode. Never execute from a user path.
4. backend/api/websocket.py: route action_execute to the correct instance for the intent's team/env; stream output back to the requestor as before.
5. Heartbeats: a background task (or endpoint) updating instance_heartbeats; surface online/offline.
6. Frontend frontend/src/components/admin/Instances.jsx (admin): register/list instances and show heartbeat status and deploy_status.

Credentials: read key paths/secrets from secure settings/env only; document required setup; do not commit secrets.

Plan first, then implement. Test with at least local mode end-to-end (deploy + run on the local instance). Document how to test SSH/WinRM against a reachable host. Summarize, list files, and call out security considerations.
````

---

### Plan 7.1 — UI/UX polish (Tailwind + shadcn, search, status views)

- **Goal:** Bring the SPA up to the plan's UI stack and quality: Tailwind + shadcn, quick search of utilities/scripts, run status/output views, and consistent navigation.
- **Depends on:** 6.2 (functionally complete app).
- **In scope:** add Tailwind + shadcn; migrate components to shared primitives/design tokens; quick search across intents; status/output history view; responsive SPA layout/routing; favorites (`user_favorites`).
- **Out of scope:** backend behavior changes; new endpoints (use existing).
- **Key files:** `frontend/` (Tailwind/shadcn config, `src/components/*`, routing, search), reuse existing APIs/WS.
- **Acceptance criteria:** UI uses shadcn components + Tailwind; quick search filters intents instantly; users see run history/status and can re-open outputs; favorites persist; no backend contract changes.
- **Recommended model:** `gpt-5.3-codex` (high) — broad front-end refactor. Fallback: `claude-4.6-sonnet-medium-thinking`.

````text
Read AGENTS.md, docs/project_plan.md (Stack: Tailwind + Shadcn; Features: quick search, status/output), docs/agent_implementation_plan.md (Plan 7.1). This is a FRONTEND-ONLY plan — do not change backend contracts.

Tasks:
1. Add Tailwind CSS and shadcn/ui to the Vite React app; set up design tokens/theme. Replace ad-hoc CSS with shared primitives (buttons, inputs, dialogs, tables, toasts).
2. Migrate existing components (Catalog, RunPanel, DynamicForm, Approvals, onboarding, admin) to the shadcn/Tailwind system for a consistent, modern look. Keep all behavior and the WS/REST calls identical.
3. Add a quick search box that filters intents/utilities by name/description/category instantly (client-side over menu_data).
4. Add a run status/output view: recent runs (from /api/audit/recent), their status, and re-openable output (download already exists).
5. Add favorites: let users star intents (persist via user_favorites) and surface a favorites section.
6. Add lightweight SPA routing (e.g. react-router) for catalog / run / approvals / onboarding / admin, gated by the user's role.

Constraints: reuse existing endpoints and WS messages; do not modify backend logic or contracts.

Plan first, then implement. Test: app looks consistent (shadcn), search filters live, run history + outputs viewable, favorites persist, routing respects roles. Summarize and list files.
````

---

### Plan 7.2 — Production hardening & deployment

- **Goal:** Make the platform deployable "on any server/host with quick setup": production server config (Gunicorn/Uvicorn workers with WebSocket support), security hardening, env-based config for all envs, and deployment docs.
- **Depends on:** 7.1.
- **In scope:** production `docker-compose` / Dockerfiles; Gunicorn with `uvicorn.workers.UvicornWorker` (WS-safe worker model); reverse proxy notes; secrets via env/secret store; rate limiting + input hardening on WS/REST; healthchecks; structured logging; per-env config (dev/uat/prod) and DB names; README/deploy guide.
- **Out of scope:** new features.
- **Key files:** `docker-compose.prod.yml`, `backend/Dockerfile` (prod target), `backend/run.py`/gunicorn config, `README.md`/`docs/deployment.md`, `.env.example` (complete).
- **Acceptance criteria:** documented one-command-ish deploy; WS works behind the production server/proxy; secrets not in images; healthchecks pass; logs structured; clear env switch for dev/uat/prod.
- **Recommended model:** `gpt-5.5-extra-high` (extra-high) — ops/security reasoning. Fallback: `claude-opus-4-8-thinking-max`.

````text
Read AGENTS.md, docs/project_plan.md (deploy on any server with quick setup; Gunicorn; envs), docs/db_setup.md (per-env DBs), docs/agent_implementation_plan.md (Plan 7.2).

Harden the app for production deployment. No new product features.

Tasks:
1. Production runtime: configure Gunicorn with uvicorn.workers.UvicornWorker (ensure WebSocket-compatible worker/count and timeouts). Provide a gunicorn config and a prod Docker target.
2. docker-compose.prod.yml: api (prod image) + mongo (or external Mongo URI) + optional reverse proxy (e.g. nginx/caddy) terminating TLS and proxying /ws and /api with WebSocket upgrade headers. Document the env switch for dev/uat/prod and the matching DB names.
3. Security hardening: secrets only via env/secret store (never images); restrict CORS to known origins per env; basic rate limiting and message-size limits on WS/REST; validate/scope all inputs; ensure remote-exec credentials are read from secure config.
4. Observability: structured logging, healthchecks (api + mongo), and readiness/liveness notes.
5. Docs: write docs/deployment.md (quick start for a fresh host: configure .env, docker compose -f docker-compose.prod.yml up) and update README. Complete .env.example with every key used across all plans.

Plan first, then implement. Test: prod compose brings up the app, WS works through the proxy, health/readiness pass, and switching ENV targets the right DB. Summarize, list files, and call out remaining security considerations.
````

---

## 8. Working agreement & cadence

- **One plan = one session = one commit (or small PR).** Verify acceptance criteria before moving on.
- **Keep `docs/ws_protocol.md` and `AGENTS.md` updated** whenever a slice extends a contract.
- **Re-read `project_plan.md` at the start of each plan;** you maintain it, and it overrides this document if they ever disagree.
- **Parallelization:** 2.1 and 2.2 can run in parallel (both depend on 1.3) if you use separate sessions/branches. Everything else is largely sequential.
- **Two-pass cleanup:** after a phase (e.g. after Phase 1 or Phase 5), optionally run a `claude-4-sonnet` or `composer-2.5` "cleanup pass" session to extract shared patterns and add tests — only where duplication is real.

## 9. Open questions to resolve as you go

1. **OAuth providers:** which tenant/app credentials for Google + GitHub in dev (Plan 4.1)?
2. **Session strategy:** cookie sessions vs JWT (Plan 4.1) — pick one and record it in `AGENTS.md`.
3. **Remote hosts for real testing (Plan 6.2):** is there a reachable Linux (SSH) and/or Windows (WinRM) host, or is local-mode enough for now?
4. **`db_setup.md` typos** (`isetance_heartbeats`, `uset_info`): normalize to `instance_heartbeats` / `user_info` as slices touch them, and update the doc.
5. **Testing depth:** do you want `pytest` + a frontend test runner wired early (a dedicated mini-plan) or added per slice?
