# Agent guide — Internal Ops Automation Platform

## Project summary

This is a full-stack internal operations automation platform: users run onboarded scripts and intents from a React single-page app over a WebSocket connection. The backend is FastAPI with MongoDB for persistence, roles, audit, and environment promotion. Live UI updates (execution output, approvals, menu, audit) flow over WebSocket; CRUD and admin operations use REST.

## Stack and conventions

| Layer | Stack |
|-------|--------|
| Frontend | React 19, Vite, JavaScript; **planned:** Tailwind CSS, shadcn/ui (POC may still use plain CSS until Plan 7.1) |
| Backend | Python, FastAPI, Pydantic, Motor/PyMongo |
| Database | MongoDB (per-environment databases; see `docs/db_setup.md`) |
| Transport | WebSocket for interactive flows; REST for hidden DB CRUD |

**Authoritative docs:** `docs/project_plan.md` (product requirements), `docs/db_setup.md` (collections), `docs/work flow.md` (WS flow), `docs/ws_protocol.md` (message contract).

## Conventions every agent must follow

1. **Read first:** `docs/project_plan.md`, `docs/db_setup.md`, `docs/work flow.md`, `docs/ws_protocol.md`, and this file before changing code.
2. **Plan before code:** produce a short task list (todos) and the file list you will touch, then implement.
3. **Stay in scope:** implement only the current slice. Respect the "Out of scope" list. Do not build future slices' features.
4. **Smallest coherent change:** do not reformat or refactor unrelated files.
5. **Contracts are fixed:** use the exact WebSocket message `type` names and field names from `docs/ws_protocol.md`. If a change is needed, update the doc and call it out.
6. **Schema discipline:** add only the MongoDB fields this slice reads or writes. Do not pre-create the whole `db_setup.md` document.
7. **Security:** never execute from a user-supplied path once intents exist; resolve `script_dir` from onboarded metadata only.
8. **Definition of done:** all acceptance criteria pass, code runs via `docker compose up` (or documented commands), no new linter errors, and a one-paragraph summary of what changed + how to test.
9. **Flag conflicts:** if a task contradicts `docs/project_plan.md`, stop and report per the project-plan rule.

## Common commands

| Task | Command |
|------|---------|
| Dev stack (Mongo + API) | `docker compose up` |
| Backend (local) | From `backend/`: `python run.py` |
| Frontend dev server | From `frontend/`: `npm run dev` |
| Backend tests | From `backend/` (or repo root per layout): `pytest` |

## Build plans and model selection

- **Vertical slices and ready-to-paste agent prompts:** `docs/agent_implementation_plan.md` (one plan per session, in dependency order).
- **Per-slice notes template:** `docs/slices/_template.md` (copy when documenting a slice).
- **Model and reasoning tier guide:** `docs/agent_implementation_plan.md` §4 (match model to slice complexity; security/concurrency → higher reasoning).

## Cursor Cloud specific instructions

### First-time / VM setup

1. Copy env: `cp .env.example .env`
2. **Clear `DB_URL` in `.env` for local Docker dev.** If `DB_URL` is set (the example includes a placeholder Atlas URI), `backend/config/settings.py` overrides `MONGO_URI` and the API will try Atlas instead of the compose `mongo` service. After changing `.env`, recreate the API container: `docker compose up -d --force-recreate api`.
3. Docker is required for Mongo + API (`docker compose up`). The frontend runs separately with `npm run dev` from `frontend/`.
4. System packages needed on a fresh Ubuntu VM: `python3.12-venv`, Docker CE (+ `fuse-overlayfs`, `iptables-legacy`). Start `dockerd` if systemd does not (Cloud Agent VMs): `sudo dockerd &`.

### Running services

| Service | Command | URL |
|---------|---------|-----|
| Mongo + API | `sudo docker compose up -d` (from repo root) | API: http://127.0.0.1:8000 |
| Frontend | `cd frontend && npm run dev -- --host 0.0.0.0` | http://127.0.0.1:5173 (proxies `/api` and `/ws`) |

Vite binds to IPv6 `::1` by default; use `--host 0.0.0.0` if `curl http://127.0.0.1:5173` fails.

### Tests

`pytest` is documented but **no test modules exist yet** in the repo; `pytest` exits with code 5 (no tests collected). Use `/api/health` and the dev-only `POST /api/execute` route (or the UI catalog) to smoke-test.

### Script execution in Docker

The API container does not mount `samples/` or the repo root. POC `POST /api/execute` paths must exist **inside** the container filesystem (e.g. `docker cp samples/hello.py workspace-api-1:/tmp/hello.py`) or run the backend locally with `python run.py` for host-path scripts.
