"""OAuth provider configuration and profile normalization (Plan 4.1).

Wraps Authlib's Starlette client for Google (OpenID Connect) and GitHub
(OAuth2). Providers are only registered when their client id/secret are present
in settings, so unconfigured providers are simply unavailable rather than
broken. Secrets come exclusively from env/settings and are never logged.
"""

from __future__ import annotations

from authlib.integrations.starlette_client import OAuth
from pydantic import BaseModel
from starlette.requests import Request

from config.settings import settings
from log.logger import get_logger

logger = get_logger("auth")

SUPPORTED_PROVIDERS = ("google", "github")

oauth = OAuth()


class OAuthProfile(BaseModel):
    """Normalized identity returned by a provider after a successful login."""

    user_name: str
    user_source: str
    email: str = ""
    full_name: str = ""
    first_name: str = ""
    last_name: str = ""


def register_providers() -> list[str]:
    """Register configured providers with Authlib. Returns the enabled names."""
    registered: list[str] = []

    if settings.google_configured:
        oauth.register(
            name="google",
            client_id=settings.GOOGLE_CLIENT_ID,
            client_secret=settings.GOOGLE_CLIENT_SECRET,
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )
        registered.append("google")

    if settings.github_configured:
        oauth.register(
            name="github",
            client_id=settings.GITHUB_CLIENT_ID,
            client_secret=settings.GITHUB_CLIENT_SECRET,
            access_token_url="https://github.com/login/oauth/access_token",
            authorize_url="https://github.com/login/oauth/authorize",
            api_base_url="https://api.github.com/",
            client_kwargs={"scope": "read:user user:email"},
        )
        registered.append("github")

    logger.info("OAuth providers enabled: %s", registered or "none")
    return registered


def enabled_providers() -> list[str]:
    """Provider names that are currently configured and usable."""
    enabled: list[str] = []
    if settings.google_configured:
        enabled.append("google")
    if settings.github_configured:
        enabled.append("github")
    return enabled


def is_enabled(provider: str) -> bool:
    return provider in enabled_providers()


def get_client(provider: str):
    """Return the registered Authlib client for a provider, or None."""
    return oauth.create_client(provider)


def _split_name(full_name: str) -> tuple[str, str]:
    parts = (full_name or "").strip().split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def _normalize_google(info: dict) -> OAuthProfile:
    email = (info.get("email") or "").strip()
    full_name = info.get("name") or email
    first = info.get("given_name") or ""
    last = info.get("family_name") or ""
    if not first and not last:
        first, last = _split_name(full_name)
    # Email is the canonical identity; Google always returns a verified email
    # for the openid+email scope. Fall back to the subject id if absent.
    user_name = email or f"google:{info.get('sub', '')}"
    return OAuthProfile(
        user_name=user_name,
        user_source="google",
        email=email,
        full_name=full_name,
        first_name=first,
        last_name=last,
    )


def _primary_github_email(emails: list[dict]) -> str:
    verified = [e for e in emails if e.get("verified")]
    for candidate in (verified or emails):
        if candidate.get("primary"):
            return candidate.get("email", "")
    if verified:
        return verified[0].get("email", "")
    return emails[0].get("email", "") if emails else ""


def _normalize_github(gh_user: dict, email: str) -> OAuthProfile:
    login = gh_user.get("login") or ""
    full_name = gh_user.get("name") or login
    first, last = _split_name(gh_user.get("name") or "")
    user_name = email or f"github:{login}"
    return OAuthProfile(
        user_name=user_name,
        user_source="github",
        email=email,
        full_name=full_name,
        first_name=first,
        last_name=last,
    )


async def complete_login(provider: str, request: Request) -> OAuthProfile:
    """Exchange the callback code for a token and return the normalized profile.

    Authlib validates the OAuth ``state`` (and OIDC nonce for Google) against the
    transient session, providing CSRF protection for the handshake.
    """
    client = get_client(provider)
    if client is None:
        raise ValueError(f"provider not configured: {provider}")

    token = await client.authorize_access_token(request)

    if provider == "google":
        info = token.get("userinfo")
        if not info:
            info = await client.userinfo(token=token)
        return _normalize_google(dict(info))

    if provider == "github":
        resp = await client.get("user", token=token)
        gh_user = resp.json()
        email = (gh_user.get("email") or "").strip()
        if not email:
            emails_resp = await client.get("user/emails", token=token)
            try:
                email = _primary_github_email(emails_resp.json())
            except Exception as exc:  # noqa: BLE001 - email scope may be missing
                logger.warning("github email lookup failed: %s", exc)
                email = ""
        return _normalize_github(gh_user, email)

    raise ValueError(f"unsupported provider: {provider}")
