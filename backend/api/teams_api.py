"""REST endpoints for teams and membership (Plan 4.2)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth.admin_gate import require_admin
from auth.session import get_current_user, require_user
from db.repositories.teams_repo import (
    add_member,
    create_team,
    list_pending_requests,
    list_teams,
    remove_member,
    request_membership,
)
from models.team import Region, TeamMembershipRequestDoc, TeamSummary
from models.user import PublicUser

router = APIRouter(prefix="/api/teams", tags=["teams"])

REGIONS = [r.value for r in Region]


class CreateTeamBody(BaseModel):
    team: str = Field(..., min_length=1)
    region: Region
    instance: str | None = None


class TeamActionBody(BaseModel):
    team: str = Field(..., min_length=1)
    region: Region


class ApproveMemberBody(TeamActionBody):
    user_name: str = Field(..., min_length=1)


@router.get("", response_model=list[TeamSummary])
async def teams_list(_user: PublicUser = Depends(get_current_user)) -> list[TeamSummary]:
    """List all teams (any authenticated or anonymous viewer may browse)."""
    return await list_teams()


@router.post("", response_model=TeamSummary)
async def teams_create(
    body: CreateTeamBody,
    user: PublicUser = Depends(require_user),
) -> TeamSummary:
    """Create a team (admin only until Plan 4.3 RBAC)."""
    require_admin(user)
    try:
        doc = await create_team(body.team.strip(), body.region, instance=body.instance)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return TeamSummary(team=doc.team, region=doc.region, instance=doc.instance)


@router.post("/request", response_model=TeamMembershipRequestDoc)
async def teams_request_join(
    body: TeamActionBody,
    user: PublicUser = Depends(require_user),
) -> TeamMembershipRequestDoc:
    """Request to join a team as the current user."""
    try:
        return await request_membership(body.team.strip(), body.region, user.user_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/requests/pending", response_model=list[TeamMembershipRequestDoc])
async def teams_pending_requests(
    user: PublicUser = Depends(require_user),
) -> list[TeamMembershipRequestDoc]:
    """List pending join requests (admin only)."""
    require_admin(user)
    return await list_pending_requests()


@router.post("/members/approve")
async def teams_approve_member(
    body: ApproveMemberBody,
    user: PublicUser = Depends(require_user),
) -> dict[str, object]:
    """Approve a user for a team (admin only)."""
    require_admin(user)
    try:
        entry = await add_member(body.team.strip(), body.region, body.user_name.strip())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "membership": entry.model_dump()}


@router.post("/members/remove")
async def teams_remove_member(
    body: ApproveMemberBody,
    user: PublicUser = Depends(require_user),
) -> dict[str, bool]:
    """Remove a user from a team (admin only)."""
    require_admin(user)
    try:
        await remove_member(body.team.strip(), body.region, body.user_name.strip())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True}


@router.get("/meta/regions")
async def teams_regions() -> dict[str, list[str]]:
    """Return valid region enum values for forms."""
    return {"regions": REGIONS}
