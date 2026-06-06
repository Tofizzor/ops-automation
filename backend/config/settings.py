import secrets
from pathlib import Path

from pydantic import PrivateAttr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve .env relative to this file so it works regardless of CWD.
# config/settings.py -> parents[0]=config, parents[1]=backend, parents[2]=repo root
_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

_DB_NAME_DEFAULTS: dict[str, str] = {
    "dev": "script_executor_dev",
    "uat_testing": "script_executor_uat_testing",
    "uat": "script_executor_uat",
    "prod": "script_executor_prod",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_ENV_FILE), env_file_encoding="utf-8", extra="ignore")

    # Legacy local URI kept as fallback; DB_URL (Atlas / any full URI) takes precedence.
    MONGO_URI: str = "mongodb://localhost:27017"
    DB_URL: str = ""
    DB_PWD: str = ""

    ENV: str = "dev"
    DB_NAME: str = ""
    SCRIPT_ROOT: str = "scripts"
    ARTIFACT_ROOT: str = "artifacts"
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = "logs"
    LOG_ARCHIVE_DIR: str = ""

    # --- Auth / OAuth (Plan 4.1) ---
    # Secret used to sign the session JWT and the transient OAuth state cookie.
    # MUST be set via env in any non-dev environment; a random ephemeral value is
    # generated at startup if left blank (sessions then reset on every restart).
    SESSION_SECRET: str = ""
    SESSION_TTL_HOURS: int = 12
    # Mark cookies Secure (HTTPS-only). Keep false for local http dev; true in prod.
    SESSION_COOKIE_SECURE: bool = False
    # Base URL the browser uses to reach the app. OAuth callbacks are built as
    # <OAUTH_REDIRECT_BASE_URL>/api/auth/{provider}/callback and must match the
    # redirect URI registered with each provider.
    OAUTH_REDIRECT_BASE_URL: str = "http://localhost:5173"
    # Where the browser is sent after a successful login / logout.
    FRONTEND_URL: str = "http://localhost:5173/"
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""

    # --- Teams admin gate (Plan 4.2; replaced by RBAC in 4.3) ---
    # Comma-separated user_name values (typically OAuth emails) treated as admins.
    ADMIN_USERNAMES: str = ""
    # Transitional onboarding gate for Plan 5.1 until full role assignments land.
    ONBOARDER_USERNAMES: str = ""

    # Set when SESSION_SECRET was auto-generated; startup logs a warning if so.
    _session_secret_is_ephemeral: bool = PrivateAttr(default=False)

    @model_validator(mode="after")
    def _apply_defaults(self) -> "Settings":
        if self.DB_URL:
            self.MONGO_URI = self.DB_URL
        if not self.DB_NAME:
            self.DB_NAME = _DB_NAME_DEFAULTS.get(self.ENV, f"script_executor_{self.ENV}")
        if not self.LOG_ARCHIVE_DIR:
            self.LOG_ARCHIVE_DIR = str(Path(self.LOG_DIR) / "archive")
        if not self.SESSION_SECRET:
            # Ephemeral dev fallback so the app boots without configuration.
            # Tokens signed with this value do not survive a restart.
            self.SESSION_SECRET = secrets.token_urlsafe(48)
            self._session_secret_is_ephemeral = True
        return self

    @property
    def session_secret_is_ephemeral(self) -> bool:
        return self._session_secret_is_ephemeral

    @property
    def google_configured(self) -> bool:
        return bool(self.GOOGLE_CLIENT_ID and self.GOOGLE_CLIENT_SECRET)

    @property
    def github_configured(self) -> bool:
        return bool(self.GITHUB_CLIENT_ID and self.GITHUB_CLIENT_SECRET)

    @property
    def admin_usernames_lower(self) -> frozenset[str]:
        names = {part.strip().lower() for part in self.ADMIN_USERNAMES.split(",") if part.strip()}
        return frozenset(names)

    @property
    def onboarder_usernames_lower(self) -> frozenset[str]:
        names = {part.strip().lower() for part in self.ONBOARDER_USERNAMES.split(",") if part.strip()}
        return frozenset(names)


settings = Settings()
