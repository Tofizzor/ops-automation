"""Pydantic models for YAML-driven parameter definitions (Plan 2.2).

Field names mirror docs/db_setup.md ``parameters`` / ``form_parameters`` blocks.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ParamDefinition(BaseModel):
    """One script/intent parameter as defined in YAML or Mongo."""

    param_name: str
    param_type: str = "string"
    param_display_name: str = ""
    param_display_type: str = "text"
    param_mandatory: bool = False
    param_placeholder: str = ""
    param_default: Any = None
    param_desc: str = ""
    param_regex: str | None = None
    param_choices: list[str] | None = None
    param_max_length: int | None = None
    positional: bool = False


class IntentParamConfig(BaseModel):
    """Parsed parameter set for an intent loaded from YAML."""

    intent_id: str | None = None
    script_id: str | None = None
    positional_params: list[str] = Field(default_factory=list)
    parameters: dict[str, ParamDefinition] = Field(default_factory=dict)
    form_parameters: list[str] = Field(default_factory=list)
    param_env_defaults: dict[str, dict[str, Any]] = Field(default_factory=dict)

    @field_validator("parameters", mode="before")
    @classmethod
    def _normalize_parameters(cls, value: Any) -> dict[str, Any]:
        if not isinstance(value, dict):
            return {}
        normalized: dict[str, Any] = {}
        for key, raw in value.items():
            if isinstance(raw, dict) and "param_name" not in raw:
                raw = {**raw, "param_name": key}
            normalized[key] = raw
        return normalized


class ParamValidationError(ValueError):
    """Raised when incoming params fail validation."""

    def __init__(self, errors: list[dict[str, str]]) -> None:
        self.errors = errors
        detail = "; ".join(f"{e['param_name']}: {e['message']}" for e in errors)
        super().__init__(detail)


def _coerce_type(param_type: str, raw: Any) -> Any:
    if raw is None or raw == "":
        return None
    if param_type == "string":
        return str(raw)
    if param_type == "int":
        return int(raw)
    if param_type == "float":
        return float(raw)
    if param_type == "bool":
        if isinstance(raw, bool):
            return raw
        if isinstance(raw, str):
            lowered = raw.strip().lower()
            if lowered in {"true", "1", "yes", "on"}:
                return True
            if lowered in {"false", "0", "no", "off"}:
                return False
        return bool(raw)
    return raw


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def form_parameter_definitions(config: IntentParamConfig) -> list[dict[str, Any]]:
    """Return ordered parameter definitions for the UI form."""
    ordered_keys = config.form_parameters or list(config.parameters.keys())
    result: list[dict[str, Any]] = []
    for key in ordered_keys:
        param = config.parameters.get(key)
        if param is None:
            continue
        result.append(param.model_dump())
    return result


def validate_params(
    config: IntentParamConfig,
    raw_params: dict[str, Any] | None,
    *,
    env: str = "dev",
) -> dict[str, Any]:
    """Validate incoming params and return coerced values keyed by param_name."""
    incoming = dict(raw_params or {})
    env_defaults = config.param_env_defaults.get(env, {})
    errors: list[dict[str, str]] = []
    validated: dict[str, Any] = {}

    for key, param in config.parameters.items():
        name = param.param_name
        raw = incoming.get(name)
        if _is_empty(raw):
            raw = env_defaults.get(name, param.param_default)

        if _is_empty(raw):
            if param.param_mandatory:
                errors.append({"param_name": name, "message": "This field is required"})
            continue

        try:
            value = _coerce_type(param.param_type, raw)
        except (TypeError, ValueError):
            errors.append({"param_name": name, "message": f"Expected type {param.param_type}"})
            continue

        if isinstance(value, str) and param.param_max_length is not None:
            if len(value) > param.param_max_length:
                errors.append(
                    {
                        "param_name": name,
                        "message": f"Must be at most {param.param_max_length} characters",
                    }
                )
                continue

        if isinstance(value, str) and param.param_regex:
            if not re.fullmatch(param.param_regex, value):
                errors.append({"param_name": name, "message": "Value does not match the required pattern"})
                continue

        if param.param_choices is not None and str(value) not in param.param_choices:
            errors.append(
                {
                    "param_name": name,
                    "message": f"Must be one of: {', '.join(param.param_choices)}",
                }
            )
            continue

        validated[name] = value

    if errors:
        raise ParamValidationError(errors)

    return validated


def build_argument_list(config: IntentParamConfig, validated: dict[str, Any]) -> list[str]:
    """Build CLI arguments honoring positional order and keyword flags."""
    args: list[str] = []

    positional_order = config.positional_params or [
        key for key, param in config.parameters.items() if param.positional
    ]

    for name in positional_order:
        if name not in validated:
            continue
        args.append(str(validated[name]))

    for key in config.form_parameters or list(config.parameters.keys()):
        param = config.parameters.get(key)
        if param is None or param.positional:
            continue
        name = param.param_name
        if name not in validated:
            continue
        args.extend([f"--{name}", str(validated[name])])

    return args
