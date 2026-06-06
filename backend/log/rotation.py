"""Archive the previous log file for a given logger name at process startup.

Strategy: each logger uses a fixed filename ``{name}.log``.  When a new
process starts it moves the existing file into the archive dir with a
timestamp so the new run gets a clean file.  This is done once per
(process, logger-name) pair tracked by ``_archived_names``.
"""

from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path

_archived_names: set[str] = set()
_rotation_logger = logging.getLogger("log.rotation")


def archive_existing_log(log_dir: Path, archive_dir: Path, filename: str) -> None:
    """Move ``{log_dir}/{filename}`` to the archive dir if it exists.

    Called once per process per logger name (guard via ``_archived_names``).
    Silently skips if the file is locked by another process (Windows reload).
    """
    if filename in _archived_names:
        return
    _archived_names.add(filename)

    log_dir.mkdir(parents=True, exist_ok=True)
    archive_dir.mkdir(parents=True, exist_ok=True)

    src = log_dir / filename
    if not src.exists():
        return

    stem = Path(filename).stem
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = archive_dir / f"{stem}_{ts}.log"
    counter = 1
    while dest.exists():
        dest = archive_dir / f"{stem}_{ts}_{counter}.log"
        counter += 1

    try:
        shutil.move(str(src), str(dest))
    except OSError:
        _rotation_logger.debug(
            "Could not archive %s (file in use by another process), skipping", filename
        )
