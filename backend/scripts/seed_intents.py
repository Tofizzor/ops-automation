"""Idempotently seed hello-py and hello-ps1 into scripts_and_intents (Plan 1.3).

Run manually:
    cd backend
    python scripts/seed_intents.py

Or call seed() from the app lifespan in dev (see backend/app/main.py).
"""

import asyncio
import sys
from pathlib import Path

# Allow running directly from the backend/ directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from db.repositories.intents_repo import upsert_intent_document
from log.logger import get_logger
from models.intents import IntentDoc, ScriptDoc
from models.team import Region

logger = get_logger("seed")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SAMPLES_DIR = str(_REPO_ROOT / "samples")

_SEED_DATA = [
    {
        "script_id": "hello-py",
        "script": ScriptDoc(
            script_name="hello.py",
            script_location=_SAMPLES_DIR,
            operating_system="any",
            max_run_time=60,
            enabled=True,
        ),
        "intents": {
            "hello-py": IntentDoc(
                intent_id="hello-py",
                intent_name="Hello Python",
                category="Samples",
                subcategory="Greetings",
                intent_desc="Print a greeting using the Python sample script.",
            )
        },
    },
    {
        "script_id": "hello-ps1",
        "script": ScriptDoc(
            script_name="hello.ps1",
            script_location=_SAMPLES_DIR,
            operating_system="windows",
            max_run_time=60,
            enabled=True,
        ),
        "intents": {
            "hello-ps1": IntentDoc(
                intent_id="hello-ps1",
                intent_name="Hello PowerShell",
                category="Samples",
                subcategory="Greetings",
                intent_desc="Print a greeting using the PowerShell sample script.",
            )
        },
    },
]


async def seed() -> None:
    for entry in _SEED_DATA:
        await upsert_intent_document(
            script_id=entry["script_id"],
            script=entry["script"],
            intents=entry["intents"],
            team="Samples",
            region=Region.GLOBAL,
        )
        logger.info("Seeded intent document: %s", entry["script_id"])
    logger.info("Seed complete (%d documents upserted)", len(_SEED_DATA))


if __name__ == "__main__":
    asyncio.run(seed())
