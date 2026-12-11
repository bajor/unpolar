"""Read-only architecture snapshot sync and GEN-01 verification (ADR-0067)."""

from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import tarfile
from pathlib import Path, PurePosixPath
from typing import Any

from .git_ops import run_git
from .markdown_utils import (
    EXTERNAL_LINK_RE,
    FORBIDDEN_LINK_RE,
    MD_LINK_RE,
    resolve_relative_posix,
    strip_markdown_code,
)

LOCK_FILENAME = "architecture.lock.json"
DEFAULT_REPOSITORY_URL = "https://github.com/bajor/unpolar-architecture.git"
SOURCE_DIR = "docs"
TARGET_DIR = "docs/architecture"
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_tree_sha256(files: dict[str, str]) -> str:
    """Compute a deterministic SHA-256 digest over sorted path -> file_sha256 pairs."""
    digest = hashlib.sha256()
    for rel_path in sorted(files):
        digest.update(f"{rel_path}\0{files[rel_path]}\n".encode())
    return digest.hexdigest()


def _extract_archive_docs(source_repo: Path, commit: str) -> dict[str, bytes]:
    proc = run_git(source_repo, ["archive", "--format=tar", commit, "--", SOURCE_DIR])
    extracted: dict[str, bytes] = {}
    prefix = f"{SOURCE_DIR}/"
    with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:") as archive:
        for member in archive.getmembers():
            member_name = member.name.lstrip("./")
            if not member.isfile() or not member_name.startswith(prefix):
                continue
            file_obj = archive.extractfile(member)
            if file_obj is not None:
                extracted[member_name[len(prefix):]] = file_obj.read()
    return extracted


def _extract_external_targets_from_doc(rel_path: str, blob: bytes) -> set[str]:
    candidates: set[str] = set()
    src_dir = PurePosixPath(SOURCE_DIR) / PurePosixPath(rel_path).parent
    for line in strip_markdown_code(blob.decode("utf-8", errors="replace"), strip_inline=True):
        for match in MD_LINK_RE.finditer(line):
            target = match.group(1)
            if target.startswith("#") or EXTERNAL_LINK_RE.match(target) or FORBIDDEN_LINK_RE.match(target):
                continue
            rel_part = target.split("#", 1)[0].rstrip("/")
            if not rel_part:
                continue
            resolved = resolve_relative_posix(src_dir, rel_part)
            if resolved is None:
                continue
            norm = resolved.as_posix()
            if norm != SOURCE_DIR and not norm.startswith(f"{SOURCE_DIR}/"):
                candidates.add(norm)
    return candidates


def _collect_upstream_external_targets(
    source_repo: Path,
    commit: str,
    docs_blobs: dict[str, bytes],
) -> list[str]:
    """Record upstream repo-root paths linked from docs/ that exist at the pinned commit."""
    candidates: set[str] = set()
    for rel_path, blob in sorted(docs_blobs.items()):
        if rel_path.endswith(".md"):
            candidates.update(_extract_external_targets_from_doc(rel_path, blob))
    return sorted(
        norm
        for norm in candidates
        if run_git(source_repo, ["cat-file", "-e", f"{commit}:{norm}"], check=False).returncode == 0
    )


def _write_snapshot_files(target_root: Path, docs_blobs: dict[str, bytes]) -> dict[str, str]:
    if target_root.exists():
        shutil.rmtree(target_root)
    target_root.mkdir(parents=True, exist_ok=True)
    file_hashes: dict[str, str] = {}
    for rel_path in sorted(docs_blobs):
        dest = target_root / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        blob = docs_blobs[rel_path]
        dest.write_bytes(blob)
        file_hashes[rel_path] = _sha256_bytes(blob)
    return file_hashes


def sync_architecture(
    root: Path,
    *,
    source_repo: Path,
    ref: str = "HEAD",
    repository_url: str = DEFAULT_REPOSITORY_URL,
) -> dict[str, Any]:
    """Copy docs/ at pinned commit into docs/architecture/ and write architecture.lock.json."""
    commit = run_git(source_repo, ["rev-parse", f"{ref}^{{commit}}"]).stdout.decode("utf-8").strip()
    if not SHA40_RE.match(commit):
        raise ValueError(f"GEN-01: resolved ref '{ref}' is not a 40-char commit SHA: {commit}")

    docs_blobs = _extract_archive_docs(source_repo, commit)
    if not docs_blobs:
        raise ValueError(f"GEN-01: no files found under '{SOURCE_DIR}/' at commit {commit}")

    file_hashes = _write_snapshot_files(root / TARGET_DIR, docs_blobs)
    lock_data: dict[str, Any] = {
        "schema_version": 1,
        "repository": repository_url,
        "commit": commit,
        "source_dir": SOURCE_DIR,
        "target_dir": TARGET_DIR,
        "file_count": len(file_hashes),
        "tree_sha256": compute_tree_sha256(file_hashes),
        "upstream_external_targets": _collect_upstream_external_targets(
            source_repo, commit, docs_blobs
        ),
        "files": [
            {"path": rel_path, "sha256": file_hashes[rel_path]}
            for rel_path in sorted(file_hashes)
        ],
    }
    (root / LOCK_FILENAME).write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")
    return lock_data


def load_architecture_lock(root: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """Load and structurally validate architecture.lock.json."""
    lock_path = root / LOCK_FILENAME
    if not lock_path.is_file():
        return None, [f"GEN-01: {LOCK_FILENAME} is missing"]
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, [f"GEN-01: {LOCK_FILENAME} is invalid JSON ({exc})"]
    if not isinstance(data, dict):
        return None, [f"GEN-01: {LOCK_FILENAME} root must be a JSON object"]

    errors: list[str] = []
    commit = data.get("commit", "")
    if not isinstance(commit, str) or not SHA40_RE.match(commit):
        errors.append(f"GEN-01: {LOCK_FILENAME} 'commit' must be a full 40-char lowercase SHA")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        errors.append(f"GEN-01: {LOCK_FILENAME} 'files' must be a non-empty list")
    else:
        for entry in files:
            if (
                not isinstance(entry, dict)
                or not isinstance(entry.get("path"), str)
                or not isinstance(entry.get("sha256"), str)
            ):
                errors.append(f"GEN-01: {LOCK_FILENAME} 'files' entries must hold string path and sha256")
                break
    if data.get("target_dir") != TARGET_DIR:
        errors.append(f"GEN-01: {LOCK_FILENAME} 'target_dir' must be '{TARGET_DIR}'")
    return (None, errors) if errors else (data, [])


def _compare_against_source(
    source_repo: Path,
    commit: str,
    target_root: Path,
    expected_files: dict[str, str],
) -> list[str]:
    source_blobs = _extract_archive_docs(source_repo, commit)
    source_hashes = {rel: _sha256_bytes(blob) for rel, blob in source_blobs.items()}
    if source_hashes != expected_files:
        return [f"GEN-01: {LOCK_FILENAME} manifest differs from {source_repo} commit {commit}"]
    return [
        f"GEN-01: {TARGET_DIR}/{rel_path} bytes differ from pinned source commit {commit}"
        for rel_path, expected_bytes in sorted(source_blobs.items())
        if not (target_root / rel_path).is_file()
        or (target_root / rel_path).read_bytes() != expected_bytes
    ]


def _diff_tree_hashes(expected: dict[str, str], actual: dict[str, str]) -> list[str]:
    errors: list[str] = []
    for missing in sorted(set(expected) - set(actual)):
        errors.append(f"GEN-01: {TARGET_DIR}/{missing} is missing (out of sync with {LOCK_FILENAME})")
    for extra in sorted(set(actual) - set(expected)):
        errors.append(f"GEN-01: {TARGET_DIR}/{extra} is unexpected (read-only snapshot edited)")
    for common in sorted(set(expected) & set(actual)):
        if actual[common] != expected[common]:
            errors.append(
                f"GEN-01: {TARGET_DIR}/{common} differs from {LOCK_FILENAME} (do not edit directly)"
            )
    return errors


def check_architecture_sync(root: Path, *, source_repo: Path | None = None) -> list[str]:
    """Verify docs/architecture/ matches architecture.lock.json (and optional source_repo)."""
    lock_data, errors = load_architecture_lock(root)
    if errors or lock_data is None:
        return errors

    expected_files: dict[str, str] = {
        entry["path"]: entry["sha256"] for entry in lock_data["files"]
    }
    if lock_data.get("file_count") != len(expected_files):
        errors.append(f"GEN-01: {LOCK_FILENAME} file_count does not match len(files)")
    if lock_data.get("tree_sha256") != compute_tree_sha256(expected_files):
        errors.append(f"GEN-01: {LOCK_FILENAME} tree_sha256 does not match files manifest")

    target_root = root / TARGET_DIR
    if not target_root.is_dir():
        return [*errors, f"GEN-01: {TARGET_DIR}/ directory is missing"]

    actual_files = {
        path.relative_to(target_root).as_posix(): _sha256_bytes(path.read_bytes())
        for path in sorted(target_root.rglob("*"))
        if path.is_file()
    }
    errors.extend(_diff_tree_hashes(expected_files, actual_files))

    if source_repo is not None and not errors:
        errors.extend(
            _compare_against_source(source_repo, lock_data["commit"], target_root, expected_files)
        )
    return errors
