"""Audit timeline helpers and record assembly for intent executions (Plan 3.1)."""

from __future__ import annotations

import getpass
import json
import platform
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from models.audit import (
    AuditTimeline,
    CommandInfo,
    CommandInfoParam,
    IntentAuditRecord,
    OutputPayload,
)
from models.intents import IntentResolved
from models.params import IntentParamConfig, form_parameter_definitions
from ws.protocol import now_iso


def _func_type_for_script(script_name: str) -> str:
    suffix = Path(script_name).suffix.lower()
    mapping = {
        ".py": "python",
        ".ps1": "powershell",
        ".bat": "cmd",
        ".cmd": "cmd",
        ".sh": "bash",
        ".pl": "perl",
    }
    return mapping.get(suffix, "script")


def _runtime_user() -> str:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001
        return "system"


def start_timeline() -> AuditTimeline:
    """Begin an audit timeline at intent receive time."""
    now = now_iso()
    return AuditTimeline(intent_receive_time=now, last_upd_time=now)


def stamp_invoke(timeline: AuditTimeline) -> None:
    now = now_iso()
    timeline.cmd_invoke_time = now
    timeline.last_upd_time = now


def stamp_complete(timeline: AuditTimeline) -> None:
    now = now_iso()
    timeline.cmd_completed_time = now
    timeline.last_upd_time = now


def _command_info_params(config: IntentParamConfig | None) -> list[CommandInfoParam]:
    if config is None:
        return []
    return [CommandInfoParam(**item) for item in form_parameter_definitions(config)]


@dataclass
class AuditContext:
    """Mutable audit state carried through a single action_execute run."""

    run_id: str
    timeline: AuditTimeline
    intent: IntentResolved
    validated_params: dict[str, Any] = field(default_factory=dict)
    config: IntentParamConfig | None = None
    arguments: list[str] | None = None
    # Caller identity (Plan 4.1). Defaults preserve pre-auth behaviour ("system").
    requestor: str = "system"
    requestor_name: str = "system"


def build_audit_record(
    ctx: AuditContext,
    *,
    exit_code: int,
    stdout: str,
    stderr: str,
    error_message: str | None = None,
) -> IntentAuditRecord:
    """Assemble the final intent_audit document from execution context and output."""
    stamp_complete(ctx.timeline)

    if error_message and not stderr:
        stderr = error_message

    combined = stdout
    if stderr:
        if combined and not combined.endswith("\n"):
            combined += "\n"
        combined += stderr

    command_status = "success" if exit_code == 0 and not error_message else "error"

    params_dict = dict(ctx.validated_params)
    params_str = json.dumps(params_dict, sort_keys=True) if params_dict else None

    return IntentAuditRecord(
        ulid=ctx.run_id,
        intent_id=ctx.intent.intent_id,
        script_id=ctx.intent.script_id,
        operating_system=ctx.intent.operating_system,
        requestor=ctx.requestor,
        requestor_name=ctx.requestor_name,
        intent=ctx.intent.intent_name,
        intent_desc=ctx.intent.intent_desc,
        category=ctx.intent.category,
        subcategory=ctx.intent.subcategory,
        platform=platform.system(),
        audit_timeline=ctx.timeline,
        command_info=CommandInfo(
            script_name=ctx.intent.script_name,
            script_dir=ctx.intent.script_dir,
            script_timeout=ctx.intent.max_run_time,
            runtime_user=_runtime_user(),
            func_type=_func_type_for_script(ctx.intent.script_name),
            params=_command_info_params(ctx.config),
        ),
        command_status=command_status,
        command_to_run=" ".join(ctx.arguments or []),
        params_dict=params_dict,
        params_str=params_str,
        output_payload=OutputPayload(
            status_code=exit_code,
            error_message=stderr or None,
            output_message=stdout if stdout else combined,
            output_message_format="text",
        ),
    )


def output_files_from_audit(doc: dict) -> tuple[str, str]:
    """Return stdout and stderr text for download packaging."""
    output = doc.get("output_payload") or {}
    return output.get("output_message") or "", output.get("error_message") or ""
