"""RBAC helpers used by onboarding routes (Plan 5.1 seam)."""

from __future__ import annotations

from fastapi import HTTPException

from config.settings import settings
from models.user import PublicUser


def is_onboarder(user: PublicUser) -> bool:
    """True when the caller may onboard scripts/intents."""
    if not user.authenticated:
        return False
    if user.is_admin:
        return True
    return user.user_name.lower() in settings.onboarder_usernames_lower


def require_onboarder(user: PublicUser) -> None:
    """Raise 403 when the caller lacks onboarding permissions."""
    if not is_onboarder(user):
        raise HTTPException(
            status_code=403,
            detail="Onboarder role required for script/intent onboarding",
        )
