"""REST endpoints for intent onboarding management (Plan 5.1)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth.rbac import require_onboarder
from auth.session import require_user
from db.repositories.intents_repo import get_script_document, upsert_intent_for_script
from models.intents import ActionType, IntentDoc
from models.user import PublicUser

router = APIRouter(prefix="/api/intents", tags=["onboarding"])


class IntentUpsertBody(BaseModel):
    script_id: str = Field(..., min_length=1)
    intent_id: str = Field(..., min_length=1)
    intent_name: str = Field(..., min_length=1)
    category: str = "Onboarded"
    subcategory: str = "General"
    intent_desc: str = ""
    form_parameters: list[str] = Field(default_factory=list)
    param_env_defaults: dict[str, dict] = Field(default_factory=dict)
    manual_response_time: int | None = None
    action_type: ActionType | None = None


class IntentPatchBody(BaseModel):
    intent_name: str = Field(..., min_length=1)
    category: str = "Onboarded"
    subcategory: str = "General"
    intent_desc: str = ""
    form_parameters: list[str] = Field(default_factory=list)
    param_env_defaults: dict[str, dict] = Field(default_factory=dict)
    manual_response_time: int | None = None
    action_type: ActionType | None = None


class IntentUpsertResponse(BaseModel):
    script_id: str
    intent_id: str
    action_type: ActionType
    total_intents: int
    last_update_time: str | None = None


class ScriptIntentsResponse(BaseModel):
    script_id: str
    intents: dict[str, IntentDoc]
    action_type: ActionType
    team: str | None = None
    region: str | None = None
    version: str | None = None


def _require_onboarder(user: PublicUser) -> None:
    require_onboarder(user)


@router.post("", response_model=IntentUpsertResponse)
async def create_or_update_intent(
    body: IntentUpsertBody,
    user: PublicUser = Depends(require_user),
) -> IntentUpsertResponse:
    """Create or update one intent under an existing script_id."""
    _require_onboarder(user)
    intent_doc = IntentDoc(
        intent_id=body.intent_id.strip(),
        category=body.category.strip() or "Onboarded",
        subcategory=body.subcategory.strip() or "General",
        intent_name=body.intent_name.strip(),
        intent_desc=body.intent_desc.strip(),
        form_parameters=body.form_parameters,
        param_env_defaults=body.param_env_defaults,
        manual_response_time=body.manual_response_time,
    )
    try:
        updated = await upsert_intent_for_script(
            script_id=body.script_id.strip(),
            intent=intent_doc,
            username=user.user_name,
            user_full_name=user.full_name or user.user_name,
            action_type=body.action_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return IntentUpsertResponse(
        script_id=updated.script_id,
        intent_id=intent_doc.intent_id,
        action_type=updated.action_type,
        total_intents=len(updated.intents),
        last_update_time=updated.last_update_time,
    )


@router.put("/{script_id}/{intent_id}", response_model=IntentUpsertResponse)
async def update_intent(
    script_id: str,
    intent_id: str,
    body: IntentPatchBody,
    user: PublicUser = Depends(require_user),
) -> IntentUpsertResponse:
    """Dedicated update route that keeps script_id/intent_id in the URL."""
    payload = IntentUpsertBody(script_id=script_id, intent_id=intent_id, **body.model_dump())
    return await create_or_update_intent(payload, user)


@router.get("/{script_id}", response_model=ScriptIntentsResponse)
async def get_script_intents(
    script_id: str,
    user: PublicUser = Depends(require_user),
) -> ScriptIntentsResponse:
    """Fetch one scripts_and_intents document for onboarding UI feedback."""
    _require_onboarder(user)
    doc = await get_script_document(script_id.strip())
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Unknown script_id: {script_id!r}")
    return ScriptIntentsResponse(
        script_id=doc.script_id,
        intents=doc.intents,
        action_type=doc.action_type,
        team=doc.team,
        region=doc.region.value if doc.region else None,
        version=doc.version,
    )