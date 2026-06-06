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
