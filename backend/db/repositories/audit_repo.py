"""Async repository for the intent_audit collection (Plan 3.1)."""

from motor.motor_asyncio import AsyncIOMotorCollection

from db.client import get_database
from models.audit import IntentAuditRecord, IntentAuditSummary

COLLECTION = "intent_audit"


def _collection() -> AsyncIOMotorCollection:
    return get_database()[COLLECTION]


async def insert_audit(record: IntentAuditRecord) -> str:
    """Persist a completed audit record. Returns the ulid (run_id)."""
    doc = record.model_dump(exclude_none=True)
    await _collection().insert_one(doc)
    return record.ulid


async def get_audit(audit_id: str) -> dict | None:
    """Fetch an audit document by ulid / run_id."""
    return await _collection().find_one({"ulid": audit_id}, {"_id": 0})


async def list_recent(limit: int = 20) -> list[IntentAuditSummary]:
    """Return recent audit summaries, newest first."""
    capped = max(1, min(limit, 100))
    summaries: list[IntentAuditSummary] = []
    cursor = _collection().find(
        {},
        {
            "_id": 0,
            "ulid": 1,
            "intent_id": 1,
            "script_id": 1,
            "command_status": 1,
            "requestor_name": 1,
            "audit_timeline.intent_receive_time": 1,
            "audit_timeline.cmd_completed_time": 1,
            "output_payload.status_code": 1,
        },
    ).sort("audit_timeline.cmd_completed_time", -1).limit(capped)

    async for doc in cursor:
        timeline = doc.get("audit_timeline") or {}
        output = doc.get("output_payload") or {}
        summaries.append(
            IntentAuditSummary(
                ulid=doc["ulid"],
                intent_id=doc.get("intent_id", ""),
                script_id=doc.get("script_id", ""),
                command_status=doc.get("command_status", "unknown"),
                intent_receive_time=timeline.get("intent_receive_time"),
                cmd_completed_time=timeline.get("cmd_completed_time"),
                requestor_name=doc.get("requestor_name", "system"),
                exit_code=output.get("status_code"),
            )
        )
    return summaries
