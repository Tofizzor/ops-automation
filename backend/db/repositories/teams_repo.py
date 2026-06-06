"""Async repository for teams and membership requests (Plan 4.2)."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorCollection

from db.client import get_database
from db.repositories.users_repo import add_user_team, get_user, remove_user_team
from models.team import Region, TeamDoc, TeamMembershipRequestDoc, TeamSummary
from models.user import UserTeamEntry
from ws.protocol import now_iso

TEAMS_COLLECTION = "teams"
REQUESTS_COLLECTION = "team_membership_requests"

_indexes_ready = False


def _teams() -> AsyncIOMotorCollection:
    return get_database()[TEAMS_COLLECTION]


def _requests() -> AsyncIOMotorCollection:
    return get_database()[REQUESTS_COLLECTION]


async def ensure_indexes() -> None:
    """Create indexes for teams and join requests (idempotent)."""
    global _indexes_ready
    if _indexes_ready:
        return
    await _teams().create_index([("team", 1), ("region", 1)], unique=True)
    await _requests().create_index(
        [("team", 1), ("region", 1), ("user_name", 1)],
        unique=True,
    )
    await _requests().create_index("status")
    _indexes_ready = True


def _team_key(team: str, region: Region) -> dict[str, object]:
    return {"team": team, "region": region.value}


async def get_team(team: str, region: Region) -> TeamDoc | None:
    doc = await _teams().find_one(_team_key(team, region), {"_id": 0})
    if doc is None:
        return None
    return TeamDoc(**doc)


async def create_team(team: str, region: Region, *, instance: str | None = None) -> TeamDoc:
    """Insert a team. Raises ValueError if the (team, region) pair already exists."""
    existing = await get_team(team, region)
    if existing is not None:
        raise ValueError(f"Team already exists: {team!r} / {region.value}")

    doc = TeamDoc(team=team, region=region, instance=instance)
    await _teams().insert_one(doc.model_dump())
    return doc


async def list_teams() -> list[TeamSummary]:
    results: list[TeamSummary] = []
    async for raw in _teams().find({}, {"_id": 0}).sort([("team", 1), ("region", 1)]):
        doc = TeamDoc(**raw)
        results.append(TeamSummary(team=doc.team, region=doc.region, instance=doc.instance))
    return results


async def request_membership(team: str, region: Region, user_name: str) -> TeamMembershipRequestDoc:
    """Record a pending join request for the current user."""
    if await get_team(team, region) is None:
        raise ValueError(f"Unknown team: {team!r} / {region.value}")

    user = await get_user(user_name)
    if user is None:
        raise ValueError(f"Unknown user: {user_name!r}")

    for entry in user.user_teams:
        if entry.team == team and entry.region == region:
            raise ValueError("Already a member of this team")

    now = now_iso()
    request_doc = TeamMembershipRequestDoc(
        team=team,
        region=region,
        user_name=user_name,
        status="pending",
        requested_time=now,
    )
    existing = await _requests().find_one(
        {**_team_key(team, region), "user_name": user_name},
        {"_id": 0},
    )
    if existing and existing.get("status") == "pending":
        raise ValueError("Membership request already pending")

    await _requests().update_one(
        {**_team_key(team, region), "user_name": user_name},
        {"$set": request_doc.model_dump()},
        upsert=True,
    )
    return request_doc


async def list_pending_requests() -> list[TeamMembershipRequestDoc]:
    results: list[TeamMembershipRequestDoc] = []
    query = {"status": "pending"}
    async for raw in _requests().find(query, {"_id": 0}).sort("requested_time", 1):
        results.append(TeamMembershipRequestDoc(**raw))
    return results


async def add_member(team: str, region: Region, user_name: str) -> UserTeamEntry:
    """Approve membership: add team to user_teams and clear any pending request."""
    if await get_team(team, region) is None:
        raise ValueError(f"Unknown team: {team!r} / {region.value}")

    entry = await add_user_team(user_name, team, region)

    await _requests().update_one(
        {**_team_key(team, region), "user_name": user_name},
        {"$set": {"status": "approved", "resolved_time": now_iso()}},
    )
    return entry


async def remove_member(team: str, region: Region, user_name: str) -> None:
    """Remove a user from a team."""
    if await get_team(team, region) is None:
        raise ValueError(f"Unknown team: {team!r} / {region.value}")

    removed = await remove_user_team(user_name, team, region)
    if not removed:
        raise ValueError(f"User {user_name!r} is not a member of {team!r} / {region.value}")

    await _requests().delete_one({**_team_key(team, region), "user_name": user_name})
