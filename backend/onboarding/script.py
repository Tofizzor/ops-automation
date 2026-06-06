"""Secure artifact storage for script onboarding (Plan 5.1)."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tarfile
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from uuid import uuid4

from config.settings import settings

_SCRIPT_EXTENSIONS = {".py", ".ps1", ".sh", ".pl", ".bat", ".cmd"}
_ARCHIVE_SUFFIXES = (".zip", ".tar", ".tgz", ".tar.gz", ".tar.bz2")
_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class StoredScriptArtifacts:
    """Result of writing a script onboarding artifact bundle."""

    script_id: str
    version: str
    script_dir: str
    script_name: str
    config_path: str
    manifest_path: str
    operating_system: str
    files: list[str]
    checksums: dict[str, str]


def _safe_segment(value: str, *, field_name: str) -> str:
    cleaned = _SAFE_SEGMENT.sub("-", (value or "").strip()).strip("-._")
    if not cleaned:
        raise ValueError(f"{field_name} must contain at least one safe character")
    return cleaned


def _safe_upload_name(filename: str) -> str:
    raw = (filename or "").strip()
    if not raw:
        raise ValueError("Uploaded file must include a filename")
    name = raw.replace("\\", "/").split("/")[-1].strip()
    if name in {"", ".", ".."}:
        raise ValueError("Invalid uploaded filename")
    return _safe_segment(name, field_name="filename")


def _is_archive(filename: str) -> bool:
    lower = filename.lower()
    return any(lower.endswith(suffix) for suffix in _ARCHIVE_SUFFIXES)


def _ensure_within(root: Path, candidate: Path) -> None:
    try:
        candidate.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError("Unsafe path outside artifact root") from exc


def _safe_relative_path(path_text: str) -> Path:
    if "\\" in path_text:
        raise ValueError("Archive paths must use forward slashes")
    relative = PurePosixPath(path_text)
    if relative.is_absolute():
        raise ValueError("Archive contains an absolute path")
    if any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError("Archive contains a path traversal sequence")
    return Path(*relative.parts)


def _extract_zip(archive_path: Path, target_dir: Path) -> list[str]:
    extracted: list[str] = []
    with zipfile.ZipFile(archive_path) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            relative = _safe_relative_path(info.filename)
            destination = (target_dir / relative).resolve()
            _ensure_within(target_dir, destination)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info, "r") as src, destination.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            extracted.append(relative.as_posix())
    return sorted(extracted)


def _extract_tar(archive_path: Path, target_dir: Path) -> list[str]:
    extracted: list[str] = []
    with tarfile.open(archive_path, "r:*") as archive:
        for member in archive.getmembers():
            if member.isdir():
                continue
            if member.issym() or member.islnk():
                raise ValueError("Archive symlinks and hardlinks are not allowed")
            if not member.isfile():
                continue
            relative = _safe_relative_path(member.name)
            destination = (target_dir / relative).resolve()
            _ensure_within(target_dir, destination)
            destination.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            if source is None:
                raise ValueError("Failed to read archive member")
            with source, destination.open("wb") as dst:
                shutil.copyfileobj(source, dst)
            extracted.append(relative.as_posix())
    return sorted(extracted)


def _select_entry_script(*, extracted_files: list[str], explicit_entry_script: str | None) -> str:
    if explicit_entry_script:
        requested = _safe_relative_path(explicit_entry_script).as_posix()
        if requested not in extracted_files:
            raise ValueError(f"Entry script {requested!r} was not found in archive")
        return requested

    candidates = [name for name in extracted_files if Path(name).suffix.lower() in _SCRIPT_EXTENSIONS]
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise ValueError("Archive does not contain a supported entry script")
    raise ValueError(
        "Archive contains multiple script candidates; provide entry_script to disambiguate"
    )


def generate_script_id(*, team: str, script_name: str) -> str:
    """Generate a stable-looking script id for onboarding."""
    team_stub = _safe_segment(team.lower(), field_name="team")
    script_stub = _safe_segment(Path(script_name).stem.lower(), field_name="script_name")
    return f"{team_stub}-{script_stub}-{uuid4().hex[:8]}"


def generate_version() -> str:
    """Generate a timestamp version id."""
    return datetime.now(timezone.utc).strftime("v%Y%m%d%H%M%S")


def _hash_files(target_dir: Path) -> dict[str, str]:
    checksums: dict[str, str] = {}
    for file_path in sorted(target_dir.rglob("*")):
        if not file_path.is_file():
            continue
        if file_path.name == "manifest.json":
            continue
        relative = file_path.relative_to(target_dir).as_posix()
        digest = hashlib.sha256(file_path.read_bytes()).hexdigest()
        checksums[relative] = digest
    return checksums


def store_script_artifacts(
    *,
    env: str,
    team: str,
    script_filename: str,
    script_bytes: bytes,
    config_bytes: bytes,
    operating_system: str = "any",
    entry_script: str | None = None,
    script_id: str | None = None,
    version: str | None = None,
) -> StoredScriptArtifacts:
    """Persist onboarding artifacts under {ARTIFACT_ROOT}/{env}/{team}/{script_id}/{version}."""
    env_segment = _safe_segment(env, field_name="env")
    team_segment = _safe_segment(team, field_name="team")

    normalized_upload_name = _safe_upload_name(script_filename)
    resolved_script_id = script_id or generate_script_id(team=team_segment, script_name=normalized_upload_name)
    resolved_version = version or generate_version()

    artifact_root = Path(settings.ARTIFACT_ROOT).expanduser().resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)

    target_dir = (artifact_root / env_segment / team_segment / resolved_script_id / resolved_version).resolve()
    _ensure_within(artifact_root, target_dir)

    extracted_files: list[str]
    selected_entry_script: str
    created_dir = False
    try:
        target_dir.mkdir(parents=True, exist_ok=False)
        created_dir = True

        if _is_archive(normalized_upload_name):
            archive_path = target_dir / normalized_upload_name
            archive_path.write_bytes(script_bytes)
            if normalized_upload_name.lower().endswith(".zip"):
                extracted_files = _extract_zip(archive_path, target_dir)
            else:
                extracted_files = _extract_tar(archive_path, target_dir)
            archive_path.unlink(missing_ok=True)
            selected_entry_script = _select_entry_script(
                extracted_files=extracted_files,
                explicit_entry_script=entry_script,
            )
        else:
            script_path = target_dir / normalized_upload_name
            script_path.write_bytes(script_bytes)
            selected_entry_script = normalized_upload_name
            extracted_files = [selected_entry_script]

        config_path = target_dir / "config.yaml"
        config_path.write_bytes(config_bytes)
        extracted_files = sorted(set(extracted_files + ["config.yaml"]))

        checksums = _hash_files(target_dir)
        manifest = {
            "script_id": resolved_script_id,
            "version": resolved_version,
            "entry_script": selected_entry_script,
            "operating_system": operating_system or "any",
            "files": sorted(checksums.keys()),
            "checksums": checksums,
            "generated_time": datetime.now(timezone.utc).isoformat(),
        }
        manifest_path = target_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    except Exception:
        if created_dir:
            shutil.rmtree(target_dir, ignore_errors=True)
        raise

    return StoredScriptArtifacts(
        script_id=resolved_script_id,
        version=resolved_version,
        script_dir=str(target_dir),
        script_name=selected_entry_script,
        config_path=str(config_path),
        manifest_path=str(manifest_path),
        operating_system=operating_system or "any",
        files=manifest["files"],
        checksums=checksums,
    )