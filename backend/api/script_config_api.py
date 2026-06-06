"""REST endpoints for script onboarding uploads (Plan 5.1)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from auth.rbac import require_onboarder
from auth.session import require_user
from config.settings import settings
from db.repositories.intents_repo import upsert_script_onboarding_document
from db.repositories.onboarding_approvals_repo import create_onboarding_review_stub
from intents.config import intent_config_to_yaml_bytes, parse_intent_config_json
from models.intents import ActionType, IntentDoc, ScriptDoc
from models.team import Region
from models.user import PublicUser
from onboarding.script import generate_script_id, store_script_artifacts

router = APIRouter(prefix="/api/scripts", tags=["onboarding"])


class ScriptOnboardResponse(BaseModel):
    script_id: str
    version: str
    intent_id: str
    intent_name: str
    team: str
    region: Region
    action_type: ActionType
    artifact_dir: str
    manifest_path: str
    approval_request: dict


def _require_onboarder(user: PublicUser) -> None:
    require_onboarder(user)


_DEFAULT_CONFIG_JSON = (
    '{"positional_params":[],"parameters":{},"form_parameters":[],'
    '"param_env_defaults":{"dev":{},"uat":{},"prod":{}}}'
)


@router.post("/onboard", response_model=ScriptOnboardResponse)
async def onboard_script(
    team: str = Form(..., min_length=1),
    region: Region = Form(...),
    action_type: ActionType = Form(ActionType.DISPLAY),
    script_file: UploadFile = File(...),
    config_json: str = Form(default=_DEFAULT_CONFIG_JSON),
    env: str = Form(default=settings.ENV),
    entry_script: str | None = Form(default=None),
    intent_id: str | None = Form(default=None),
    intent_name: str | None = Form(default=None),
    category: str = Form(default="Onboarded"),
    subcategory: str = Form(default="General"),
    intent_desc: str = Form(default=""),
    script_description: str = Form(default=""),
    operating_system: str = Form(default="any"),
    max_run_time: int = Form(default=60),
    approval_timeout: int = Form(default=300),
    user: PublicUser = Depends(require_user),
) -> ScriptOnboardResponse:
    """Upload script, build config.yaml from structured fields, persist artifacts, and create metadata."""
    _require_onboarder(user)

    script_bytes = await script_file.read()
    if not script_bytes:
        raise HTTPException(status_code=400, detail="script_file is empty")

    try:
        parsed_config = parse_intent_config_json(config_json, source="onboarding form")
        preview_script_id = generate_script_id(
            team=team.strip(),
            script_name=script_file.filename or "script",
        )
        resolved_intent_id = (intent_id or parsed_config.intent_id or preview_script_id).strip()
        if not resolved_intent_id:
            raise ValueError("intent_id resolved to an empty value")

        stored_config = parsed_config.model_copy(
            update={
                "intent_id": resolved_intent_id,
                "script_id": preview_script_id,
            }
        )
        config_bytes = intent_config_to_yaml_bytes(stored_config)
        artifacts = store_script_artifacts(
            env=env,
            team=team,
            script_filename=script_file.filename or "",
            script_bytes=script_bytes,
            config_bytes=config_bytes,
            operating_system=operating_system,
            entry_script=entry_script,
            script_id=preview_script_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    resolved_intent_name = (
        intent_name
        or Path(artifacts.script_name).stem.replace("-", " ").replace("_", " ").title()
    ).strip()
    if not resolved_intent_name:
        resolved_intent_name = resolved_intent_id

    resolved_form_parameters = stored_config.form_parameters or list(stored_config.parameters.keys())
    script_doc = ScriptDoc(
        script_name=artifacts.script_name,
        script_location=artifacts.script_dir,
        description=script_description.strip(),
        output_format="text",
        max_run_time=max_run_time,
        approval_timeout=approval_timeout,
        positional_params=stored_config.positional_params,
        parameters=stored_config.parameters,
        operating_system=operating_system,
    )
    intent_doc = IntentDoc(
        intent_id=resolved_intent_id,
        category=category.strip() or "Onboarded",
        subcategory=subcategory.strip() or "General",
        intent_name=resolved_intent_name,
        intent_desc=intent_desc.strip(),
        form_parameters=resolved_form_parameters,
        param_env_defaults=stored_config.param_env_defaults,
    )

    username = user.user_name
    user_full_name = user.full_name or user.user_name
    await upsert_script_onboarding_document(
        script_id=artifacts.script_id,
        script=script_doc,
        intent=intent_doc,
        team=team.strip(),
        region=region,
        version=artifacts.version,
        action_type=action_type,
        username=username,
        user_full_name=user_full_name,
    )
    approval_stub = await create_onboarding_review_stub(
        script_id=artifacts.script_id,
        version=artifacts.version,
        team=team.strip(),
        region=region,
        action_type=action_type,
        username=username,
        user_full_name=user_full_name,
    )

    return ScriptOnboardResponse(
        script_id=artifacts.script_id,
        version=artifacts.version,
        intent_id=resolved_intent_id,
        intent_name=resolved_intent_name,
        team=team.strip(),
        region=region,
        action_type=action_type,
        artifact_dir=artifacts.script_dir,
        manifest_path=artifacts.manifest_path,
        approval_request=approval_stub,
    )