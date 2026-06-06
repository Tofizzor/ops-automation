from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from api.audit_api import router as audit_router
from api.auth_api import router as auth_router
from api.intents_api import router as intents_router
from api.script_config_api import router as script_config_router
from api.teams_api import router as teams_router
from api.websocket import router as ws_router
from app.executor import execute_script
from auth.oauth import register_providers
from config.settings import settings
from db.client import get_client
from db.repositories.teams_repo import ensure_indexes as ensure_team_indexes
from db.repositories.users_repo import ensure_indexes
from log.logger import get_logger

logger = get_logger("app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.session_secret_is_ephemeral:
        logger.warning(
            "SESSION_SECRET is unset; using an ephemeral key. Sessions will not "
            "survive a restart. Set SESSION_SECRET in .env for stable sessions."
        )
    register_providers()
    try:
        await ensure_indexes()
        await ensure_team_indexes()
    except Exception as exc:  # noqa: BLE001 - index creation is best-effort at startup
        logger.warning("database index creation failed (non-fatal): %s", exc)
    if settings.ENV == "dev":
        try:
            from scripts.seed_intents import seed
            await seed()
        except Exception as exc:
            logger.warning("Intent seed failed (non-fatal): %s", exc)
    logger.info("Fully Initialised")
    yield


app = FastAPI(title="Internal Ops Automation Platform", version="0.2.0", lifespan=lifespan)

# Transient session used ONLY for the OAuth handshake state/nonce (Authlib).
# Distinct cookie name so it never collides with our own auth `session` cookie.
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SESSION_SECRET,
    session_cookie="oauth_state",
    same_site="lax",
    https_only=settings.SESSION_COOKIE_SECURE,
    max_age=600,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ws_router)
app.include_router(audit_router)
app.include_router(auth_router)
app.include_router(teams_router)
app.include_router(script_config_router)
app.include_router(intents_router)


@app.get("/api/health")
async def health() -> dict[str, str]:
    mongo_status = "error"
    try:
        await get_client().admin.command("ping")
        mongo_status = "ok"
    except Exception as exc:
        logger.warning("Mongo health-check failed: %s", exc)
    return {"status": "ok", "mongo": mongo_status}


# ---------------------------------------------------------------------------
# DEPRECATED — path-based execution (POC only, dev environment only).
# Use action_execute over WebSocket with an intent_id instead.
# This route will be removed once the WS path is the sole execution mechanism.
# ---------------------------------------------------------------------------

class ExecuteRequest(BaseModel):
    script_path: str = Field(..., min_length=1)
    arguments: str | list[str] | None = None


class ExecuteResponse(BaseModel):
    command: list[str]
    exit_code: int
    stdout: str
    stderr: str


if settings.ENV == "dev":
    @app.post(
        "/api/execute",
        response_model=ExecuteResponse,
        deprecated=True,
        summary="[DEV ONLY / DEPRECATED] Run a script by path",
        description=(
            "Available in dev only. Use `action_execute` over WebSocket with an "
            "`intent_id` instead. This route will be removed in a future slice."
        ),
    )
    def run_script(body: ExecuteRequest) -> ExecuteResponse:
        try:
            result = execute_script(body.script_path, body.arguments)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except TimeoutError as exc:
            raise HTTPException(status_code=408, detail=str(exc)) from exc
        return ExecuteResponse(**result)
