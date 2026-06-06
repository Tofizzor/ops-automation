"""Seed intent registry (Plan 1.2).

Maps intent_id -> metadata dict.  The client sends only an intent_id;
the server resolves script_dir and script_name here — the client never
learns or supplies a file-system path.
"""

from pathlib import Path

# Repo root: backend/intents/registry.py -> parents[2] is the repo root.
_REPO_ROOT = Path(__file__).resolve().parents[2]

_REGISTRY: dict[str, dict] = {
    "hello-py": {
        "script_dir": str(_REPO_ROOT / "samples"),
        "script_name": "hello.py",
        "language": "python",
        "max_run_time": 60,
    },
    "hello-ps1": {
        "script_dir": str(_REPO_ROOT / "samples"),
        "script_name": "hello.ps1",
        "language": "powershell",
        "max_run_time": 60,
    },
}


def get_intent(intent_id: str) -> dict | None:
    """Return intent metadata for *intent_id*, or None if unknown."""
    return _REGISTRY.get(intent_id)


def list_intents() -> list[str]:
    """Return all registered intent IDs."""
    return list(_REGISTRY.keys())
