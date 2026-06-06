"""Minimal admin gate until full RBAC (Plan 4.3).

TODO(4.3): Replace ``is_admin`` / ``require_admin`` with ``backend.auth.rbac``
using the roles collection and per-user role assignments.
"""

from __future__ import annotations

from fastapi import HTTPException

from config.settings import settings
from models.user import PublicUser


def is_admin(user: PublicUser) -> bool:
    """True when the user is listed in ADMIN_USERNAMES (comma-separated emails)."""
    if not user.authenticated:
        return False
    return user.user_name.lower() in settings.admin_usernames_lower


def require_admin(user: PublicUser) -> None:
    """Raise 403 when the caller is not a configured admin."""
    if not is_admin(user):
        raise HTTPException(
            status_code=403,
            detail="Admin access required (RBAC enforcement arrives in Plan 4.3)",
        )
