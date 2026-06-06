"""Pydantic models for the scripts_and_intents collection."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, field_validator

from models.params import ParamDefinition
from models.team import Region


class ActionType(str, Enum):
    """Intent execution semantics from project_plan.md."""

    DISPLAY = "display"
    MODIFY = "modify"
    MODIFY_CRITICAL = "modify-critical"


class ScriptDoc(BaseModel):
    """The ``script`` sub-document in scripts_and_intents."""

    script_name: str
    script_location: str
    description: str = ""
    enabled: bool = True
    function_type: str = "script"
    output_format: str = "text"
    max_run_time: int = 60
    approval_timeout: int = 300
    positional_params: list[str] = Field(default_factory=list)
    parameters: dict[str, ParamDefinition] = Field(default_factory=dict)
    user_category: str = ""
    operating_system: str = "any"
    manual_response_time: int | None = None
    is_default_script: bool = False

    @field_validator("parameters", mode="before")
    @classmethod
    def _normalize_parameters(cls, value: object) -> object:
        if not isinstance(value, dict):
            return {}
        normalized: dict[str, object] = {}
        for key, raw in value.items():
            if isinstance(raw, dict) and "param_name" not in raw:
                normalized[key] = {**raw, "param_name": key}
            else:
                normalized[key] = raw
        return normalized


class IntentDoc(BaseModel):
    """One entry inside the ``intents`` sub-document."""

    intent_id: str
    category: str = "Uncategorized"
    subcategory: str = "General"
    intent_name: str
    intent_desc: str = ""
    form_parameters: list[str] = Field(default_factory=list)
    param_env_defaults: dict[str, dict] = Field(default_factory=dict)
    manual_response_time: int | None = None


class IntentDocumentMeta(BaseModel):
    """Top-level scripts_and_intents metadata fields."""

    script_id: str
    team: str | None = None
    region: Region | None = None
    version: str | None = None
    action_type: ActionType = ActionType.DISPLAY
    current_status: str = "active"
    deploy_status: str = "local/dev"
    created_time: str | None = None
    last_update_time: str | None = None
    username: str = "system"
    user_full_name: str = "System"


class ScriptAndIntentsDocument(IntentDocumentMeta):
    """Complete scripts_and_intents document shape used by this slice."""

    script: ScriptDoc
    intents: dict[str, IntentDoc] = Field(default_factory=dict)


class IntentResolved(BaseModel):
    """Flat view returned by the repository and consumed by runtime/UI paths."""

    script_id: str
    team: str | None = None
    region: Region | None = None
    version: str | None = None
    action_type: ActionType = ActionType.DISPLAY
    intent_id: str
    intent_name: str
    category: str
    subcategory: str
    intent_desc: str
    form_parameters: list[str] = Field(default_factory=list)
    param_env_defaults: dict[str, dict] = Field(default_factory=dict)
    script_name: str
    script_dir: str
    operating_system: str
    max_run_time: int
    approval_timeout: int
    enabled: bool
    parameters: list[dict] = Field(default_factory=list)
