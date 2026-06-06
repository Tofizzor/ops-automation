"""Pydantic models for the intent_audit collection (Plan 3.1).

Field names mirror docs/db_setup.md collection 11. Only fields populated by
this slice are required; approver and approval fields stay optional/empty.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AuditTimeline(BaseModel):
    intent_receive_time: str | None = None
    last_upd_time: str | None = None
    form_request_time: str | None = None
    intent_response_time: str | None = None
    form_response_time: str | None = None
    cmd_invoke_time: str | None = None
    cmd_completed_time: str | None = None


class CommandInfoParam(BaseModel):
    param_name: str
    param_type: str = "string"
    param_display_name: str = ""
    param_display_type: str = "text"
    param_max_length: int | None = None
    param_placeholder: str = ""
    param_mandatory: bool = False
    param_default: Any = None
    param_desc: str = ""
    param_regex: str | None = None
    param_id: str | None = None


class CommandInfo(BaseModel):
    script_name: str
    script_host: str | None = None
    script_dir: str
    positional: bool = False
    script_timeout: int | None = None
    cmd_output_format: str | None = None
    runtime_user: str = "system"
    func_type: str = "script"
    params: list[CommandInfoParam] = Field(default_factory=list)


class OutputPayload(BaseModel):
    status_code: int
    status_test: str | None = None
    error_message: str | None = None
    output_message: str = ""
    output_message_format: str = "text"


class IntentAuditRecord(BaseModel):
    """Full intent_audit document written after an execution completes."""

    ulid: str
    intent_id: str
    script_id: str
    operating_system: str = "any"
    requestor: str = "system"
    requestor_name: str = "system"
    audit_timeline: AuditTimeline
    command_info: CommandInfo
    command_status: str
    output_payload: OutputPayload
    params_dict: dict[str, Any] = Field(default_factory=dict)
    params_str: str | None = None
    intent: str | None = None
    intent_desc: str | None = None
    category: str | None = None
    subcategory: str | None = None
    team: str | None = None
    lob: str | None = None
    approval_request_reason: str | None = None
    approval_status: str | None = None
    approval_time: str | None = None
    approver: str | None = None
    approver_name: str | None = None
    audit_type: str | None = None
    command_to_run: str | None = None
    request_time: str | None = None
    request_type: str | None = None
    platform: str | None = None


class IntentAuditSummary(BaseModel):
    """Lightweight view for recent-audit listings."""

    ulid: str
    intent_id: str
    script_id: str
    command_status: str
    intent_receive_time: str | None = None
    cmd_completed_time: str | None = None
    requestor_name: str = "system"
    exit_code: int | None = None
