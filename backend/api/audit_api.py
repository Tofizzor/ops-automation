"""REST endpoints for intent execution audit (Plan 3.1)."""

from __future__ import annotations

import io
import zipfile

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response, StreamingResponse

from audit.audit import output_files_from_audit
from db.repositories.audit_repo import get_audit, list_recent
from models.audit import IntentAuditSummary

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/recent", response_model=list[IntentAuditSummary])
async def audit_recent(limit: int = Query(default=20, ge=1, le=100)) -> list[IntentAuditSummary]:
    """List recent execution audits, newest first."""
    return await list_recent(limit)


@router.get("/{audit_id}/output")
async def audit_output_download(audit_id: str) -> Response:
    """Download captured stdout/stderr for a run as a zip archive."""
    doc = await get_audit(audit_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Audit not found: {audit_id!r}")

    stdout, stderr = output_files_from_audit(doc)
    if not stdout and not stderr:
        raise HTTPException(status_code=404, detail="No output captured for this run")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("stdout.txt", stdout or "")
        archive.writestr("stderr.txt", stderr or "")
    buffer.seek(0)

    filename = f"run-{audit_id}-output.zip"
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
