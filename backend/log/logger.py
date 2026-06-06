import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from log.rotation import archive_existing_log


def get_logger(name: str = "app") -> logging.Logger:
    """Return a logger writing to console and ``logs/{name}.log``.

    On first call for a given name the existing log file (if any) is archived
    so each server run starts with a clean file.  Subsequent calls return the
    already-configured logger unchanged.
    """
    from config.settings import settings

    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    log_dir = Path(settings.LOG_DIR)
    archive_dir = Path(settings.LOG_ARCHIVE_DIR)
    filename = f"{name}.log"

    archive_existing_log(log_dir, archive_dir, filename)

    logger.setLevel(log_level)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / filename
    file_handler = RotatingFileHandler(
        log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
