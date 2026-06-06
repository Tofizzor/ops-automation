"""Auth / OAuth REST endpoints (Plan 4.1).

Flow (per provider): GET /api/auth/{provider}/login -> provider consent ->
GET /api/auth/{provider}/callback -> upsert user_info + set session cookie ->
redirect to the SPA. GET /api/me reports the current identity; POST
/api/auth/logout clears the session.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from auth.oauth import SUPPORTED_PROVIDERS, complete_login, enabled_providers, get_client, is_enabled
from auth.session import clear_session_cookie, create_session_token, get_current_user, set_session_cookie
from config.settings import settings
from db.repositories.users_repo import upsert_user
from log.logger import get_logger
from models.user import PublicUser, UserProfileInfo

logger = get_logger("auth")

router = APIRouter(prefix="/api", tags=["auth"])


def _client_ip(request: Request) -> str:
    """Best-effort client IP, honouring a single proxy hop via X-Forwarded-For."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


def _parse_user_agent(user_agent: str) -> tuple[str, str, bool]:
    """Lightweight User-Agent parse -> (browser, platform, from_mobile)."""
    ua = (user_agent or "").lower()

    if "edg/" in ua or "edge" in ua:
        browser = "Edge"
    elif "opr/" in ua or "opera" in ua:
        browser = "Opera"
    elif "chrome" in ua:
        browser = "Chrome"
    elif "firefox" in ua:
        browser = "Firefox"
    elif "safari" in ua:
        browser = "Safari"
    else:
        browser = "Unknown"

    if "windows" in ua:
        platform = "Windows"
    elif "android" in ua:
        platform = "Android"
    elif "iphone" in ua or "ipad" in ua:
        platform = "iOS"
    elif "mac os" in ua or "macintosh" in ua:
        platform = "macOS"
    elif "linux" in ua:
        platform = "Linux"
    else:
        platform = "Unknown"

    from_mobile = any(k in ua for k in ("mobile", "android", "iphone", "ipad"))
    return browser, platform, from_mobile


def _profile_info(request: Request, *, email: str, full_name: str, first: str, last: str) -> UserProfileInfo:
    browser, platform, from_mobile = _parse_user_agent(request.headers.get("user-agent", ""))
    return UserProfileInfo(
        user_email=email,
        user_full_name=full_name,
        user_first_name=first,
        user_last_name=last,
        user_ip_addr=_client_ip(request),
        user_browser=browser,
        user_platform=platform,
        user_from_mobile=from_mobile,
    )


def _validate_provider(provider: str) -> None:
    if provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(status_code=404, detail=f"Unknown provider: {provider!r}")
    if not is_enabled(provider):
        raise HTTPException(
            status_code=503,
            detail=f"Provider {provider!r} is not configured on this server",
        )


@router.get("/auth/providers")
async def auth_providers() -> dict[str, list[str]]:
    """List OAuth providers that are configured and available for sign-in."""
    return {"providers": enabled_providers()}


@router.get("/auth/{provider}/login")
async def auth_login(provider: str, request: Request):
    """Begin the OAuth flow by redirecting to the provider's consent screen."""
    _validate_provider(provider)
    client = get_client(provider)
    redirect_uri = f"{settings.OAUTH_REDIRECT_BASE_URL}/api/auth/{provider}/callback"
    return await client.authorize_redirect(request, redirect_uri)


@router.get("/auth/{provider}/callback")
async def auth_callback(provider: str, request: Request):
    """Handle the provider redirect: exchange code, upsert the user, set session."""
    _validate_provider(provider)

    try:
        profile = await complete_login(provider, request)
    except Exception as exc:  # noqa: BLE001 - surface a friendly error to the SPA
        logger.warning("OAuth callback failed for %s: %s", provider, exc)
        return RedirectResponse(url=f"{settings.FRONTEND_URL}?auth_error=1", status_code=302)

    if not profile.user_name:
        logger.warning("OAuth callback for %s produced no identity", provider)
        return RedirectResponse(url=f"{settings.FRONTEND_URL}?auth_error=1", status_code=302)

    info = _profile_info(
        request,
        email=profile.email,
        full_name=profile.full_name,
        first=profile.first_name,
        last=profile.last_name,
    )

    try:
        user = await upsert_user(profile.user_name, profile.user_source, info)
    except Exception as exc:  # noqa: BLE001 - DB failure => cannot establish a session
        logger.error("Failed to persist user %r: %s", profile.user_name, exc)
        return RedirectResponse(url=f"{settings.FRONTEND_URL}?auth_error=1", status_code=302)

    token = create_session_token(user.user_name, user.user_source)
    response = RedirectResponse(url=settings.FRONTEND_URL, status_code=302)
    set_session_cookie(response, token)
    logger.info("login ok: user=%s source=%s", user.user_name, user.user_source)
    return response


@router.post("/auth/logout")
async def auth_logout() -> JSONResponse:
    """Clear the session cookie."""
    response = JSONResponse({"ok": True})
    clear_session_cookie(response)
    return response


@router.get("/me", response_model=PublicUser)
async def me(user: PublicUser = Depends(get_current_user)) -> PublicUser:
    """Return the current identity (anonymous => authenticated: false)."""
    return user
