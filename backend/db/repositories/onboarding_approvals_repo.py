"""Stub onboarding approval writes for Plan 5.1."""

from __future__ import annotations

from uuid import uuid4

from config.settings import settings
from db.client import get_database
from models.intents import ActionType
from models.team import Region
from ws.protocol import now_iso

COLLECTION = "onboarding_approval_requests"


async def create_onboarding_review_stub(
    *,
    script_id: str,
    version: str,
    team: str,
    region: Region,
    action_type: ActionType,
    username: str,
    user_full_name: str,
) -> dict:
    """Persist a stub review record for newly onboarded scripts/intents.

    TODO(Plan 6.x/5.2): replace this auto-approval behavior with the shared
    promotion/approval workflow and real approver assignment.
    """
    created_time = now_iso()
    status = "auto_approved" if settings.ENV == "dev" else "pending_review"
    doc: dict[str, object] = {
        "request_id": str(uuid4()),
        "script_id": script_id,
        "version": version,
        "team": team,
        "region": region.value,
        "action_type": action_type.value,
        "status": status,
        "created_time": created_time,
        "requested_by": username,
        "requested_by_full_name": user_full_name,
        "review_notes": "Plan 5.1 stub entry; promotion approval flow not implemented yet.",
    }
    if status == "auto_approved":
        doc["resolved_time"] = created_time
        doc["resolved_by"] = "system"

    await get_database()[COLLECTION].insert_one(doc)
    return doc
