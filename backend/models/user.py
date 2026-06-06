"""Pydantic models for the user_info collection (Plan 4.1).

Field names mirror docs/db_setup.md collection 2. Only the fields this slice
reads or writes are represented; team/role enforcement arrives in later slices.

Mongo document structure (db_setup.md collection 2):
  {
    user_name,            # canonical identity key (email when available)
    user_source,          # "google" | "github"
    user_info: {
        user_email, user_full_name, user_first_name, user_last_name,
        user_ip_addr, user_browser, user_platform, user_from_mobile
    },
    user_teams: [],       # empty for new users (no team => view-only)
    user_favorites: [],
    created_time, last_update_time
  }
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from models.team import Region


class UserTeamEntry(BaseModel):
    """Membership entry stored in ``user_teams`` (team + region)."""

    team: str
    region: Region

    @field_validator("region", mode="before")
    @classmethod
    def _coerce_region(cls, value: object) -> object:
        if isinstance(value, str):
            return Region(value.upper())
        return value


class UserProfileInfo(BaseModel):
    """The nested ``user_info`` sub-document (provider profile + request context)."""

    user_email: str = ""
    user_full_name: str = ""
    user_first_name: str = ""
    user_last_name: str = ""
    user_ip_addr: str = ""
    user_browser: str = ""
    user_platform: str = ""
    user_from_mobile: bool = False


class UserDoc(BaseModel):
    """Full user_info document as persisted in Mongo."""

    user_name: str
    user_source: str
    user_info: UserProfileInfo = Field(default_factory=UserProfileInfo)
    user_teams: list[UserTeamEntry] = Field(default_factory=list)
    user_favorites: list[str] = Field(default_factory=list)
    created_time: str | None = None
    last_update_time: str | None = None

    @field_validator("user_teams", mode="before")
    @classmethod
    def _coerce_user_teams(cls, value: object) -> object:
        if not value:
            return []
        out: list[dict[str, str]] = []
        for item in value:  # type: ignore[union-attr]
            if isinstance(item, str):
                out.append({"team": item, "region": Region.GLOBAL.value})
            elif isinstance(item, dict):
                out.append(item)
            else:
                out.append(item)
        return out

    def to_public(self, *, is_admin: bool = False, is_onboarder: bool = False) -> "PublicUser":
        return PublicUser(
            authenticated=True,
            user_name=self.user_name,
            user_source=self.user_source,
            email=self.user_info.user_email,
            full_name=self.user_info.user_full_name,
            user_teams=[entry.model_dump() for entry in self.user_teams],
            user_favorites=list(self.user_favorites),
            is_admin=is_admin,
            is_onboarder=is_onboarder,
        )


class PublicUser(BaseModel):
    """Identity view returned by GET /api/me and attached to WS connections.

    Never includes secrets — safe to serialise to the client. ``authenticated``
    is False for anonymous callers (who may view only).
    """

    authenticated: bool = True
    user_name: str
    user_source: str
    email: str = ""
    full_name: str = ""
    user_teams: list[dict[str, str]] = Field(default_factory=list)
    user_favorites: list[str] = Field(default_factory=list)
    is_admin: bool = False
    is_onboarder: bool = False


ANONYMOUS_USER = PublicUser(
    authenticated=False,
    user_name="anonymous",
    user_source="anonymous",
)
