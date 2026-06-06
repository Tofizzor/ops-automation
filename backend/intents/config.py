"""Load and validate intent YAML parameter configs (Plan 2.2)."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from models.params import IntentParamConfig, form_parameter_definitions

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SAMPLES_DIR = _REPO_ROOT / "samples"

# Explicit mappings for sample intents; future slices may resolve from onboarded metadata.
_CONFIG_BY_INTENT: dict[str, Path] = {
    "hello-py": _SAMPLES_DIR / "hello.yaml",
}


def _config_path_for_intent(intent_id: str) -> Path | None:
    explicit = _CONFIG_BY_INTENT.get(intent_id)
    if explicit is not None:
        return explicit

    by_id = _SAMPLES_DIR / f"{intent_id}.yaml"
    if by_id.is_file():
        return by_id

    stem = intent_id.rsplit("-", 1)[0] if "-" in intent_id else intent_id
    by_stem = _SAMPLES_DIR / f"{stem}.yaml"
    if by_stem.is_file():
        return by_stem

    return None


def parse_intent_config_dict(raw: object, *, source: str = "<inline>") -> IntentParamConfig:
    """Parse and validate a mapping into an IntentParamConfig."""
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid intent config at {source}: expected a mapping")
    try:
        return IntentParamConfig(**raw)
    except Exception as exc:
        raise ValueError(f"Invalid intent config at {source}: {exc}") from exc


def parse_intent_config_yaml(raw_yaml: str, *, source: str = "<inline>") -> IntentParamConfig:
    """Parse and validate a YAML payload into an IntentParamConfig."""
    raw = yaml.safe_load(raw_yaml)
    return parse_intent_config_dict(raw, source=source)


def parse_intent_config_json(raw_json: str, *, source: str = "<json>") -> IntentParamConfig:
    """Parse and validate a JSON payload from the onboarding UI."""
    try:
        raw = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid intent config JSON at {source}: {exc}") from exc
    return parse_intent_config_dict(raw, source=source)


def intent_config_to_yaml_bytes(config: IntentParamConfig) -> bytes:
    """Serialize a validated config to UTF-8 YAML for artifact storage."""
    payload = config.model_dump(mode="json", exclude_none=True)
    text = yaml.dump(
        payload,
        default_flow_style=False,
        sort_keys=False,
        allow_unicode=True,
    )
    return text.encode("utf-8")


def parse_intent_config_bytes(raw_bytes: bytes, *, source: str = "<upload>") -> IntentParamConfig:
    """Decode UTF-8 YAML bytes and validate them."""
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Invalid YAML config at {source}: must be UTF-8 text") from exc
    return parse_intent_config_yaml(text, source=source)


def load_intent_config(intent_id: str) -> IntentParamConfig | None:
    """Load and validate the YAML config for *intent_id*, or None if missing."""
    path = _config_path_for_intent(intent_id)
    if path is None or not path.is_file():
        return None

    with path.open(encoding="utf-8") as handle:
        return parse_intent_config_yaml(handle.read(), source=str(path))


def get_form_parameters(intent_id: str) -> list[dict]:
    """Return ordered form parameter definitions for the UI, or an empty list."""
    config = load_intent_config(intent_id)
    if config is None:
        return []
    return form_parameter_definitions(config)
