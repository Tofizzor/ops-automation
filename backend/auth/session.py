"""Signed session handling and caller identity (Plan 4.1).

The session is a short-lived JWT (HS256, signed with ``SESSION_SECRET``) carried
in an HttpOnly cookie. The same cookie identifies the caller for both REST
(``get_current_user``) and the WebSocket handshake (``identify_ws_user``).

Security notes:
- Cookie is HttpOnly (not readable by JS) + SameSite=Lax + Secure (in prod).
- The JWT only carries the user_name + source + issued/expiry; the live profile
  (teams, favorites) is always loaded from the database so it reflects changes.
- Any decode/lookup failure degrades to the anonymous (view-only) identity
  rather than raising, so an expired/forged cookie never 500s a request.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Request, Response, WebSocket

from auth.admin_gate import is_admin
from auth.rbac import is_onboarder
from config.settings import settings
from db.repositories.users_repo import get_user
from log.logger import get_logger
from models.user import ANONYMOUS_USER, PublicUser

logger = get_logger("auth")

SESSION_COOKIE = "session"
_ALGORITHM = "HS256"


def create_session_token(user_name: str, user_source: str) -> str:
    """Mint a signed session JWT for the given identity."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_name,
        "src": user_source,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.SESSION_TTL_HOURS)).timestamp()),
    }
    return jwt.encode(payload, settings.SESSION_SECRET, algorithm=_ALGORITHM)


def decode_session_token(token: str) -> dict | None:
    """Validate signature + expiry. Returns the claims, or None if invalid."""
    try:
        return jwt.decode(token, settings.SESSION_SECRET, algorithms=[_ALGORITHM])
    except Exception as exc:  # noqa: BLE001 - any failure => treat as no session
        logger.debug("session token rejected: %s", exc)
        return None


def set_session_cookie(response: Response, token: str) -> None:
    """Attach the session cookie to a response (HttpOnly, SameSite=Lax)."""
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=settings.SESSION_TTL_HOURS * 3600,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Remove the session cookie (logout)."""
    response.delete_cookie(
        key=SESSION_COOKIE,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


async def _user_from_token(token: str | None) -> PublicUser | None:
    """Resolve a session cookie value to a live PublicUser, or None if anonymous."""
    if not token:
        return None
    claims = decode_session_token(token)
    if not claims:
        return None
    user_name = claims.get("sub")
    if not user_name:
        return None
    try:
        doc = await get_user(user_name)
    except Exception as exc:  # noqa: BLE001 - DB hiccup must not break the request
        logger.warning("user lookup failed for %r: %s", user_name, exc)
        return None
    if doc is None:
        logger.debug("session references unknown user %r", user_name)
        return None
    public = doc.to_public()
    public = public.model_copy(update={"is_admin": is_admin(public)})
    return public.model_copy(update={"is_onboarder": is_onboarder(public)})


async def get_current_user(request: Request) -> PublicUser:
    """FastAPI dependency: the authenticated user, or the anonymous identity.

    Always returns a PublicUser so view-only callers are represented uniformly.
    Use ``require_user`` to gate routes that must reject anonymous callers.
    """
    user = await _user_from_token(request.cookies.get(SESSION_COOKIE))
    return user or ANONYMOUS_USER


async def require_user(request: Request) -> PublicUser:
    """FastAPI dependency for routes that require an authenticated user.

    Raises 401 for anonymous callers. (Reserved for protected routes in later
    slices; identity is captured now, authorization is enforced in Plan 4.3.)
    """
    from fastapi import HTTPException

    user = await get_current_user(request)
    if not user.authenticated:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


async def identify_ws_user(websocket: WebSocket) -> PublicUser:
    """Identify the user on a WebSocket handshake via the session cookie.

    Browsers include cookies for the connection's origin on the WS upgrade, so
    the same signed session is honoured here. Returns the anonymous identity
    when no valid session is present.
    """
    user = await _user_from_token(websocket.cookies.get(SESSION_COOKIE))
    return user or ANONYMOUS_USER
