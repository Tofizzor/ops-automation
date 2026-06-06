"""Async repository for the user_info collection (Plan 4.1).

Identity is keyed on ``user_name`` (the provider email when available). Logging
in refreshes the profile (``user_info`` + ``user_source``) but never touches
``user_teams`` / ``user_favorites`` — new users keep their empty, view-only
stance until an admin assigns membership in a later slice.
"""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorCollection

from db.client import get_database
from models.team import Region
from models.user import UserDoc, UserProfileInfo, UserTeamEntry
from ws.protocol import now_iso

COLLECTION = "user_info"

_indexes_ready = False


def _collection() -> AsyncIOMotorCollection:
    return get_database()[COLLECTION]


async def ensure_indexes() -> None:
    """Create the unique index on user_name (idempotent, once per process)."""
    global _indexes_ready
    if _indexes_ready:
        return
    await _collection().create_index("user_name", unique=True)
    _indexes_ready = True


async def get_user(user_name: str) -> UserDoc | None:
    """Fetch a user by their canonical user_name, or None if not found."""
    doc = await _collection().find_one({"user_name": user_name}, {"_id": 0})
    if doc is None:
        return None
    return UserDoc(**doc)


async def upsert_user(
    user_name: str,
    user_source: str,
    profile: UserProfileInfo,
) -> UserDoc:
    """Create the user on first login or refresh their profile on subsequent logins.

    Returns the up-to-date stored document. ``user_teams`` / ``user_favorites``
    are only initialised on insert and are preserved across logins.
    """
    now = now_iso()
    await _collection().update_one(
        {"user_name": user_name},
        {
            "$set": {
                "user_source": user_source,
                "user_info": profile.model_dump(),
                "last_update_time": now,
            },
            "$setOnInsert": {
                "user_name": user_name,
                "user_teams": [],
                "user_favorites": [],
                "created_time": now,
            },
        },
        upsert=True,
    )
    stored = await get_user(user_name)
    # stored cannot be None immediately after an upsert, but guard for type checkers.
    return stored if stored is not None else UserDoc(user_name=user_name, user_source=user_source, user_info=profile)


async def add_user_team(user_name: str, team: str, region: Region) -> UserTeamEntry:
    """Append a team membership if not already present."""
    existing = await get_user(user_name)
    if existing is None:
        raise ValueError(f"Unknown user: {user_name!r}")

    entry = UserTeamEntry(team=team, region=region)
    for item in existing.user_teams:
        if item.team == team and item.region == region:
            return entry

    await _collection().update_one(
        {"user_name": user_name},
        {
            "$push": {"user_teams": entry.model_dump()},
            "$set": {"last_update_time": now_iso()},
        },
    )
    return entry


async def remove_user_team(user_name: str, team: str, region: Region) -> bool:
    """Remove a team membership. Returns True when a row was updated."""
    result = await _collection().update_one(
        {"user_name": user_name},
        {
            "$pull": {"user_teams": {"team": team, "region": region.value}},
            "$set": {"last_update_time": now_iso()},
        },
    )
    return result.modified_count > 0
