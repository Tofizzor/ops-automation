"""Pydantic models for teams and team_contacts collections (Plan 4.2).

Mongo structures (docs/db_setup.md collections 6 and 8):
  teams:        { team, region, instance? }
  team_contacts: { team, region, contact, email, comments }

Join requests are stored in ``team_membership_requests`` (this slice only;
not pre-defined in db_setup.md).
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Region(str, Enum):
    """Valid team regions per project_plan.md Team onboarding."""

    APAC = "APAC"
    EMEA = "EMEA"
    AMRS = "AMRS"
    GLOBAL = "GLOBAL"


class TeamDoc(BaseModel):
    """A team row in the ``teams`` collection."""

    team: str = Field(..., min_length=1)
    region: Region
    instance: str | None = None


class TeamContactDoc(BaseModel):
    """A contact row in the ``team_contacts`` collection."""

    team: str = Field(..., min_length=1)
    region: Region
    contact: str = ""
    email: str = ""
    comments: str = ""


class TeamMembershipRequestDoc(BaseModel):
    """Pending join request (``team_membership_requests`` collection)."""

    team: str
    region: Region
    user_name: str
    status: str = "pending"
    requested_time: str | None = None


class TeamSummary(BaseModel):
    """API view of a team."""

    team: str
    region: Region
    instance: str | None = None
