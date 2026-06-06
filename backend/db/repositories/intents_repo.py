"""Async repository for scripts_and_intents documents."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorCollection

from db.client import get_database
from models.intents import (
    ActionType,
    IntentDoc,
    IntentResolved,
    ScriptAndIntentsDocument,
    ScriptDoc,
)
from models.team import Region
from ws.protocol import now_iso

COLLECTION = "scripts_and_intents"


def _collection() -> AsyncIOMotorCollection:
    return get_database()[COLLECTION]


def _region_from_raw(raw: object) -> Region | None:
    if not raw:
        return None
    if isinstance(raw, Region):
        return raw
    if isinstance(raw, str):
        return Region(raw)
    return None


def _action_type_from_raw(raw: object) -> ActionType:
    if isinstance(raw, ActionType):
        return raw
    if isinstance(raw, str):
        return ActionType(raw)
    return ActionType.DISPLAY


def _resolved_parameters(script: ScriptDoc, intent: IntentDoc) -> list[dict]:
    ordered_keys = intent.form_parameters or list(script.parameters.keys())
    output: list[dict] = []
    for key in ordered_keys:
        param = script.parameters.get(key)
        if param is None:
            continue
        output.append(param.model_dump())
    return output


def _resolve(doc: dict, intent_id: str) -> IntentResolved | None:
    """Build an IntentResolved from a raw Mongo document and one intent id."""
    script_raw = doc.get("script")
    intents_raw = doc.get("intents", {})
    intent_raw = intents_raw.get(intent_id)
    if not script_raw or not intent_raw:
        return None

    script = ScriptDoc(**script_raw)
    intent = IntentDoc(**intent_raw)

    return IntentResolved(
        script_id=doc.get("script_id", intent.intent_id),
        team=doc.get("team"),
        region=_region_from_raw(doc.get("region")),
        version=doc.get("version"),
        action_type=_action_type_from_raw(doc.get("action_type")),
        intent_id=intent.intent_id,
        intent_name=intent.intent_name,
        category=intent.category,
        subcategory=intent.subcategory,
        intent_desc=intent.intent_desc,
        form_parameters=list(intent.form_parameters),
        param_env_defaults=intent.param_env_defaults,
        script_name=script.script_name,
        script_dir=script.script_location,
        operating_system=script.operating_system,
        max_run_time=script.max_run_time,
        approval_timeout=script.approval_timeout,
        enabled=script.enabled,
        parameters=_resolved_parameters(script, intent),
    )


def _as_document(raw: dict) -> ScriptAndIntentsDocument:
    return ScriptAndIntentsDocument(**{k: v for k, v in raw.items() if k != "_id"})


async def get_intent(intent_id: str) -> IntentResolved | None:
    """Return one enabled intent by intent_id, or None if missing/disabled."""
    doc = await _collection().find_one({f"intents.{intent_id}.intent_id": intent_id})
    if doc is None:
        return None
    resolved = _resolve(doc, intent_id)
    if resolved and not resolved.enabled:
        return None
    return resolved


async def list_intents() -> list[IntentResolved]:
    """Return all enabled intents across all scripts_and_intents documents."""
    results: list[IntentResolved] = []
    async for raw in _collection().find({"script.enabled": True}):
        for intent_id in raw.get("intents", {}):
            resolved = _resolve(raw, intent_id)
            if resolved and resolved.enabled:
                results.append(resolved)
    return results


async def get_script_document(script_id: str) -> ScriptAndIntentsDocument | None:
    """Fetch a scripts_and_intents document by script_id."""
    raw = await _collection().find_one({"script_id": script_id})
    if raw is None:
        return None
    return _as_document(raw)


async def upsert_script_onboarding_document(
    *,
    script_id: str,
    script: ScriptDoc,
    intent: IntentDoc,
    team: str,
    region: Region,
    version: str,
    action_type: ActionType,
    username: str,
    user_full_name: str,
    current_status: str = "active",
    deploy_status: str = "local/dev",
) -> ScriptAndIntentsDocument:
    """Create/replace a scripts_and_intents document for a new onboarded script."""
    now = now_iso()
    document = ScriptAndIntentsDocument(
        script_id=script_id,
        team=team,
        region=region,
        script=script,
        intents={intent.intent_id: intent},
        version=version,
        action_type=action_type,
        current_status=current_status,
        deploy_status=deploy_status,
        created_time=now,
        last_update_time=now,
        username=username,
        user_full_name=user_full_name,
    )
    await _collection().update_one(
        {"script_id": script_id},
        {"$set": document.model_dump(mode="json")},
        upsert=True,
    )
    return document


async def upsert_intent_for_script(
    *,
    script_id: str,
    intent: IntentDoc,
    username: str,
    user_full_name: str,
    action_type: ActionType | None = None,
) -> ScriptAndIntentsDocument:
    """Create or update one intent entry in an existing script document."""
    existing = await get_script_document(script_id)
    if existing is None:
        raise ValueError(f"Unknown script_id: {script_id!r}")

    update_fields: dict[str, object] = {
        f"intents.{intent.intent_id}": intent.model_dump(mode="json"),
        "last_update_time": now_iso(),
        "username": username,
        "user_full_name": user_full_name,
    }
    if action_type is not None:
        update_fields["action_type"] = action_type.value

    await _collection().update_one({"script_id": script_id}, {"$set": update_fields})
    updated = await get_script_document(script_id)
    if updated is None:
        raise ValueError(f"Failed to read script_id after update: {script_id!r}")
    return updated


async def upsert_intent_document(
    script_id: str,
    script: ScriptDoc,
    intents: dict[str, IntentDoc],
    *,
    team: str | None = None,
    region: Region | None = None,
) -> None:
    """Backward-compatible upsert used by the dev seed script."""
    now = now_iso()
    payload: dict[str, object] = {
        "script_id": script_id,
        "script": script.model_dump(mode="json"),
        "intents": {k: v.model_dump(mode="json") for k, v in intents.items()},
        "version": "seed",
        "action_type": ActionType.DISPLAY.value,
        "current_status": "active",
        "deploy_status": "local/dev",
        "created_time": now,
        "last_update_time": now,
        "username": "system",
        "user_full_name": "System",
    }
    if team is not None:
        payload["team"] = team
    if region is not None:
        payload["region"] = region.value

    await _collection().update_one({"script_id": script_id}, {"$set": payload}, upsert=True)
