"""Dev entrypoint — prefers backend/.venv so dependencies (motor, etc.) are available."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent


def _venv_python() -> Path | None:
    if sys.platform == "win32":
        candidate = _BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
    else:
        candidate = _BACKEND_DIR / ".venv" / "bin" / "python"
    return candidate if candidate.is_file() else None


def _reexec_with_venv_if_needed() -> None:
    venv_python = _venv_python()
    if venv_python is None:
        return
    if Path(sys.executable).resolve() == venv_python.resolve():
        return
    raise SystemExit(
        subprocess.call([str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]])
    )


if __name__ == "__main__":
    _reexec_with_venv_if_needed()
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
