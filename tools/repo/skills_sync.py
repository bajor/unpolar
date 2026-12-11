"""Vendored generic skills sync, SKL-01 lock verification, and GEN-01 discovery links."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import stat
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from .architecture_sync import SHA40_RE, compute_tree_sha256
from .git_ops import list_index_modes, read_staged_blobs_batch, run_git
from .ownership import load_module_registry

SKILLS_LOCK_FILENAME = "skills.lock.json"
DEFAULT_SKILLS_REPOSITORY = "https://github.com/bajor/skills"
DEFAULT_DESTINATION = ".agents/skills"
DEFAULT_NOTICES_DESTINATION = ".agents/LICENSES"
CANONICAL_SKILLS_ALIASES = frozenset(
    {
        "https://github.com/bajor/skills",
        "https://github.com/bajor/agents",
    }
)
DEFAULT_HARNESS_LINKS: dict[str, str] = {
    ".claude/skills": "../.agents/skills",
}
DEFAULT_R1_SKILLS: tuple[str, ...] = (
    "apple-build-verify",
    "apple-debug",
    "apple-performance",
    "apple-smoke-test",
    "blast-radius",
    "correct",
    "create-verification-skill",
    "maintain-verification-skill",
    "simplicity-and-reuse",
    "statechart",
    "tdd",
    "test-unit-review",
    "typescript-best-practices",
)
SOURCE_TO_NOTICE: dict[str, str] = {
    "pstack": "pstack-MIT.txt",
    "dimillian-skills": "dimillian-skills-MIT.txt",
}
SHA64_RE = re.compile(r"^[0-9a-f]{64}$")
SYMLINK_GIT_MODE = "120000"


@dataclass(frozen=True)
class ArchivedFile:
    """File bytes and POSIX mode extracted from a git archive."""

    data: bytes
    mode: int


def normalize_skills_repository_url(raw_url: str) -> str:
    """Normalize a repository URL by stripping trailing slashes and optional .git suffix."""
    cleaned = raw_url.strip().rstrip("/")
    return cleaned.removesuffix(".git")


def is_canonical_skills_repository(raw_url: str) -> bool:
    """Accept canonical github.com/bajor/skills and its github.com/bajor/agents redirect alias."""
    return normalize_skills_repository_url(raw_url) in CANONICAL_SKILLS_ALIASES


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_grouped_catalog_sha256(files: dict[str, bytes]) -> str:
    """Compute bajor/skills catalog.json grouped SHA-256 sorted by POSIX path segments."""
    digest = hashlib.sha256()
    for rel_path in sorted(files, key=PurePosixPath):
        digest.update(rel_path.encode("utf-8"))
        digest.update(b"\x00")
        digest.update(files[rel_path])
        digest.update(b"\x00")
    hex_digest = digest.hexdigest()
    return "-".join(hex_digest[i : i + 4] for i in range(0, len(hex_digest), 4))


def _is_clean_rel_path(rel_path: str) -> bool:
    if not rel_path or rel_path.startswith("/") or "\\" in rel_path:
        return False
    parts = PurePosixPath(rel_path).parts
    return bool(parts) and all(part not in ("", ".", "..") for part in parts)


def _extract_archive_tree(
    source_repo: Path,
    commit: str,
    prefix_dir: str,
) -> dict[str, ArchivedFile]:
    proc = run_git(source_repo, ["archive", "--format=tar", commit, "--", prefix_dir])
    extracted: dict[str, ArchivedFile] = {}
    prefix = f"{prefix_dir}/"
    with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:") as archive:
        for member in archive.getmembers():
            name = member.name.lstrip("./")
            if not member.isfile() or not name.startswith(prefix):
                continue
            file_obj = archive.extractfile(member)
            if file_obj is None:
                continue
            mode = 0o755 if (member.mode & 0o111) else 0o644
            extracted[name[len(prefix):]] = ArchivedFile(data=file_obj.read(), mode=mode)
    return extracted


def _fetch_remote_commit(tmp_repo: Path, repo_url: str, ref: str) -> tuple[Path, str]:
    run_git(tmp_repo, ["init", "-q"])
    run_git(tmp_repo, ["config", "http.followRedirects", "true"])
    fetch = run_git(tmp_repo, ["fetch", "--quiet", "--depth", "1", repo_url, ref], check=False)
    if fetch.returncode == 0:
        commit = run_git(tmp_repo, ["rev-parse", "FETCH_HEAD^{commit}"]).stdout.decode("utf-8").strip()
        return tmp_repo, commit
    full_repo = tmp_repo / "full"
    clone = run_git(tmp_repo, ["clone", "--quiet", repo_url, str(full_repo)], check=False)
    if clone.returncode != 0:
        err = (fetch.stderr or clone.stderr).decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"SKL-01: failed to fetch '{ref}' from '{repo_url}': {err}")
    commit = run_git(full_repo, ["rev-parse", f"{ref}^{{commit}}"]).stdout.decode("utf-8").strip()
    return full_repo, commit


def _resolve_source_checkout(source: str | None, ref: str, tmp_dir: Path) -> tuple[Path, str, str]:
    """Return (local_git_dir, resolved_40_sha, canonical_lock_repo_url)."""
    if source and Path(source).is_dir():
        local_dir = Path(source).resolve()
        commit = run_git(local_dir, ["rev-parse", f"{ref}^{{commit}}"]).stdout.decode("utf-8").strip()
        return local_dir, commit, DEFAULT_SKILLS_REPOSITORY
    repo_url = source or DEFAULT_SKILLS_REPOSITORY
    if not is_canonical_skills_repository(repo_url):
        raise ValueError(
            f"SKL-01: unsupported skills repository '{repo_url}'; "
            f"expected '{DEFAULT_SKILLS_REPOSITORY}' (or its redirect alias 'bajor/agents')"
        )
    checkout_dir, commit = _fetch_remote_commit(tmp_dir, repo_url, ref)
    return checkout_dir, commit, DEFAULT_SKILLS_REPOSITORY


def _load_upstream_catalog(source_repo: Path, commit: str) -> dict[str, dict[str, Any]]:
    raw = run_git(source_repo, ["show", f"{commit}:catalog.json"]).stdout.decode("utf-8")
    parsed: Any = json.loads(raw)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("skills"), list):
        raise TypeError("SKL-01: upstream catalog.json is malformed")
    return {
        entry["name"]: entry
        for entry in parsed["skills"]
        if isinstance(entry, dict) and isinstance(entry.get("name"), str)
    }


def _verify_skill_against_catalog(
    skill_name: str,
    skill_files: dict[str, ArchivedFile],
    catalog: dict[str, dict[str, Any]],
) -> tuple[str, set[str]]:
    entry = catalog.get(skill_name)
    if entry is None:
        raise ValueError(f"SKL-01: skill '{skill_name}' missing from upstream catalog.json")
    expected_path = f"skills/{skill_name}"
    if entry.get("path") != expected_path:
        raise ValueError(
            f"SKL-01: catalog.json path for '{skill_name}' is '{entry.get('path')}', expected '{expected_path}'"
        )
    sources = entry.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError(f"SKL-01: catalog.json entry for '{skill_name}' has no provenance sources")

    actual_catalog_sha = compute_grouped_catalog_sha256({rel: af.data for rel, af in skill_files.items()})
    if entry.get("sha256") != actual_catalog_sha:
        raise ValueError(
            f"SKL-01: skill '{skill_name}' catalog.json sha256 mismatch "
            f"(catalog={entry.get('sha256')}, actual={actual_catalog_sha})"
        )
    notices = {
        SOURCE_TO_NOTICE[src["name"]]
        for src in sources
        if isinstance(src, dict) and isinstance(src.get("name"), str) and src["name"] in SOURCE_TO_NOTICE
    }
    return actual_catalog_sha, notices


def _write_archived_files(target_dir: Path, files: dict[str, ArchivedFile]) -> dict[str, str]:
    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    hashes: dict[str, str] = {}
    for rel_path in sorted(files):
        dest = target_dir / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        archived = files[rel_path]
        dest.write_bytes(archived.data)
        os.chmod(dest, archived.mode)
        hashes[rel_path] = _sha256_bytes(archived.data)
    return hashes


def _vendor_skills_and_notices(
    root: Path,
    checkout_dir: Path,
    commit: str,
    selected: list[str],
) -> tuple[dict[str, Any], dict[str, str]]:
    catalog = _load_upstream_catalog(checkout_dir, commit)
    skills_entries: dict[str, Any] = {}
    required_notices: set[str] = set()
    for name in selected:
        skill_files = _extract_archive_tree(checkout_dir, commit, f"skills/{name}")
        if "SKILL.md" not in skill_files:
            raise ValueError(f"SKL-01: skill '{name}' missing SKILL.md under skills/{name}/")
        catalog_sha, needed_notices = _verify_skill_against_catalog(name, skill_files, catalog)
        required_notices.update(needed_notices)
        file_hashes = _write_archived_files(root / DEFAULT_DESTINATION / name, skill_files)
        skills_entries[name] = {
            "source_path": f"skills/{name}",
            "catalog_sha256": catalog_sha,
            "tree_sha256": compute_tree_sha256(file_hashes),
            "files": [{"path": rel, "sha256": file_hashes[rel]} for rel in sorted(file_hashes)],
        }
    notices_files = _extract_archive_tree(checkout_dir, commit, "LICENSES")
    missing_notices = sorted(required_notices - set(notices_files))
    if missing_notices:
        raise ValueError(f"SKL-01: missing upstream license notices: {missing_notices}")
    return skills_entries, _write_archived_files(root / DEFAULT_NOTICES_DESTINATION, notices_files)


def _resolve_requested_skills(root: Path, skill_names: list[str] | None) -> tuple[list[str], list[str]]:
    existing, errs = load_skills_lock(root)
    local_skills = (
        list(existing["local_skills"])
        if not errs and existing is not None and isinstance(existing.get("local_skills"), list)
        else []
    )
    if skill_names:
        return sorted(set(skill_names)), local_skills
    if not errs and existing is not None:
        return sorted(existing["skills"].keys()), local_skills
    return list(DEFAULT_R1_SKILLS), local_skills


def _build_lock_payload(
    canonical_repo: str,
    commit: str,
    skills_entries: dict[str, Any],
    notice_hashes: dict[str, str],
    local_skills: list[str],
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": {"repository": canonical_repo, "commit": commit},
        "destination": DEFAULT_DESTINATION,
        "harness_links": dict(DEFAULT_HARNESS_LINKS),
        "notices": {
            "destination": DEFAULT_NOTICES_DESTINATION,
            "tree_sha256": compute_tree_sha256(notice_hashes),
            "files": [{"path": rel, "sha256": notice_hashes[rel]} for rel in sorted(notice_hashes)],
        },
        "skills": skills_entries,
        "local_skills": local_skills,
    }


def sync_skills(
    root: Path,
    *,
    ref: str,
    source: str | None = None,
    skill_names: list[str] | None = None,
) -> dict[str, Any]:
    """Vendor locked generic skills from bajor/skills, verify provenance/notices, and update links."""
    selected, local_skills = _resolve_requested_skills(root, skill_names)
    with tempfile.TemporaryDirectory(prefix="unpolar-skills-sync-") as tmp:
        checkout_dir, commit, canonical_repo = _resolve_source_checkout(source, ref, Path(tmp))
        if not SHA40_RE.match(commit):
            raise ValueError(f"SKL-01: resolved ref '{ref}' is not a 40-char commit SHA: {commit}")
        skills_entries, notice_hashes = _vendor_skills_and_notices(root, checkout_dir, commit, selected)

    lock_data = _build_lock_payload(canonical_repo, commit, skills_entries, notice_hashes, local_skills)
    (root / SKILLS_LOCK_FILENAME).write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")
    link_errors, _ = sync_skill_links(root)
    if link_errors:
        raise RuntimeError("\n".join(link_errors))
    return lock_data


def _validate_manifest_files(raw_files: Any, label: str) -> tuple[dict[str, str] | None, list[str]]:
    if not isinstance(raw_files, list) or not raw_files:
        return None, [f"SKL-01: {label}: 'files' must be a non-empty list"]
    result: dict[str, str] = {}
    for item in raw_files:
        if not isinstance(item, dict):
            return None, [f"SKL-01: {label}: file manifest entry must be an object"]
        rel_path, digest = item.get("path"), item.get("sha256")
        if not isinstance(rel_path, str) or not _is_clean_rel_path(rel_path):
            return None, [f"SKL-01: {label}: invalid file path '{rel_path}'"]
        if not isinstance(digest, str) or not SHA64_RE.match(digest):
            return None, [f"SKL-01: {label}: invalid sha256 for '{rel_path}'"]
        if rel_path in result:
            return None, [f"SKL-01: {label}: duplicate file entry '{rel_path}'"]
        result[rel_path] = digest
    return result, []


def _validate_harness_links_spec(raw_links: Any) -> list[str]:
    if not isinstance(raw_links, dict) or not raw_links:
        return [f"SKL-01: {SKILLS_LOCK_FILENAME} 'harness_links' must be a non-empty object"]
    errors: list[str] = []
    for link_rel, target in raw_links.items():
        if not isinstance(link_rel, str) or not _is_clean_rel_path(link_rel):
            errors.append(f"SKL-01: {SKILLS_LOCK_FILENAME} invalid harness link '{link_rel}'")
        if not isinstance(target, str) or not target.strip() or target.startswith("/"):
            errors.append(f"SKL-01: {SKILLS_LOCK_FILENAME} invalid link target '{target}'")
    return errors


def _validate_lock_header(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("schema_version") != 1 or isinstance(data.get("schema_version"), bool):
        errors.append(f"SKL-01: {SKILLS_LOCK_FILENAME} 'schema_version' must be 1")
    source = data.get("source")
    if not isinstance(source, dict):
        errors.append(f"SKL-01: {SKILLS_LOCK_FILENAME} 'source' must be an object")
    else:
        repo, commit = source.get("repository", ""), source.get("commit", "")
        if not isinstance(repo, str) or not is_canonical_skills_repository(repo):
            errors.append(f"SKL-01: {SKILLS_LOCK_FILENAME} invalid source.repository '{repo}'")
        if not isinstance(commit, str) or not SHA40_RE.match(commit):
            errors.append(f"SKL-01: {SKILLS_LOCK_FILENAME} source.commit must be a 40-char hex SHA")
    dest = data.get("destination")
    if not isinstance(dest, str) or not _is_clean_rel_path(dest):
        errors.append(f"SKL-01: {SKILLS_LOCK_FILENAME} invalid destination '{dest}'")
    errors.extend(_validate_harness_links_spec(data.get("harness_links")))
    return errors


def _validate_skills_section(skills: Any) -> list[str]:
    if not isinstance(skills, dict) or not skills:
        return [f"SKL-01: {SKILLS_LOCK_FILENAME} 'skills' must be a non-empty object"]
    errors: list[str] = []
    for name, entry in sorted(skills.items()):
        if not isinstance(name, str) or not _is_clean_rel_path(name) or "/" in name:
            errors.append(f"SKL-01: invalid skill name '{name}'")
            continue
        if not isinstance(entry, dict):
            errors.append(f"SKL-01: skill '{name}' entry must be an object")
            continue
        tree_sha = entry.get("tree_sha256")
        if not isinstance(tree_sha, str) or not SHA64_RE.match(tree_sha):
            errors.append(f"SKL-01: skill '{name}' missing valid tree_sha256")
        _, file_errs = _validate_manifest_files(entry.get("files"), f"skill '{name}'")
        errors.extend(file_errs)
    return errors


def _parse_skills_lock_bytes(raw: bytes) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        data: Any = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, [f"SKL-01: {SKILLS_LOCK_FILENAME} is invalid JSON ({exc})"]
    if not isinstance(data, dict):
        return None, [f"SKL-01: {SKILLS_LOCK_FILENAME} root must be a JSON object"]
    errors = [*_validate_lock_header(data), *_validate_skills_section(data.get("skills"))]
    return (None, errors) if errors else (data, [])


def load_skills_lock(root: Path, *, staged: bool = False) -> tuple[dict[str, Any] | None, list[str]]:
    """Load and structurally validate skills.lock.json from git index (staged) or disk."""
    if staged:
        blobs = read_staged_blobs_batch(root, [SKILLS_LOCK_FILENAME])
        if SKILLS_LOCK_FILENAME not in blobs:
            return None, [f"SKL-01: {SKILLS_LOCK_FILENAME} is missing from the git index"]
        return _parse_skills_lock_bytes(blobs[SKILLS_LOCK_FILENAME])
    lock_path = root / SKILLS_LOCK_FILENAME
    if not lock_path.is_file():
        return None, [f"SKL-01: {SKILLS_LOCK_FILENAME} is missing"]
    return _parse_skills_lock_bytes(lock_path.read_bytes())


def _read_staged_tree_blobs(
    root: Path,
    rel_dir: str,
    index_modes: dict[str, str],
) -> tuple[dict[str, bytes] | None, str | None]:
    prefix = f"{rel_dir}/"
    matched = sorted(path for path in index_modes if path.startswith(prefix))
    if not matched:
        return None, f"directory '{rel_dir}' has no staged files"
    for path in matched:
        if index_modes[path] == SYMLINK_GIT_MODE:
            return None, f"unexpected symlink '{path[len(prefix):]}' inside '{rel_dir}'"
    blobs = read_staged_blobs_batch(root, matched)
    return {path[len(prefix):]: blobs[path] for path in matched if path in blobs}, None


def _read_worktree_blobs(root: Path, rel_dir: str) -> tuple[dict[str, bytes] | None, str | None]:
    target_dir = root / rel_dir
    if not target_dir.is_dir():
        return None, f"directory '{rel_dir}' is missing"
    files: dict[str, bytes] = {}
    for path in sorted(target_dir.rglob("*")):
        if path.is_symlink():
            return None, f"unexpected symlink '{path.relative_to(target_dir).as_posix()}' inside '{rel_dir}'"
        if path.is_file():
            files[path.relative_to(target_dir).as_posix()] = path.read_bytes()
    return files, None


def _read_tree_blobs(
    root: Path,
    rel_dir: str,
    *,
    staged: bool,
    index_modes: dict[str, str] | None,
) -> tuple[dict[str, bytes] | None, str | None]:
    if staged:
        assert index_modes is not None
        return _read_staged_tree_blobs(root, rel_dir, index_modes)
    return _read_worktree_blobs(root, rel_dir)


def _compare_locked_tree(
    label: str,
    expected_tree_sha: str,
    expected_files: dict[str, str],
    actual_blobs: dict[str, bytes],
    *,
    expected_catalog_sha: str | None = None,
) -> list[str]:
    errors: list[str] = []
    if compute_tree_sha256(expected_files) != expected_tree_sha:
        errors.append(f"SKL-01: {label}: {SKILLS_LOCK_FILENAME} tree_sha256 does not match manifest")
    actual_hashes = {rel: _sha256_bytes(blob) for rel, blob in actual_blobs.items()}
    errors.extend(
        f"SKL-01: {label}: missing file '{m}' (expected by {SKILLS_LOCK_FILENAME})"
        for m in sorted(set(expected_files) - set(actual_hashes))
    )
    errors.extend(
        f"SKL-01: {label}: unexpected file '{e}' (not in {SKILLS_LOCK_FILENAME})"
        for e in sorted(set(actual_hashes) - set(expected_files))
    )
    errors.extend(
        f"SKL-01: {label}: file '{c}' differs from {SKILLS_LOCK_FILENAME} "
        f"(do not edit vendored skills; run make skills-sync)"
        for c in sorted(set(expected_files) & set(actual_hashes))
        if actual_hashes[c] != expected_files[c]
    )
    if not errors and compute_tree_sha256(actual_hashes) != expected_tree_sha:
        errors.append(f"SKL-01: {label}: tree_sha256 mismatch against {SKILLS_LOCK_FILENAME}")
    if (
        not errors
        and expected_catalog_sha is not None
        and compute_grouped_catalog_sha256(actual_blobs) != expected_catalog_sha
    ):
        errors.append(f"SKL-01: {label}: catalog_sha256 mismatch against {SKILLS_LOCK_FILENAME}")
    return errors


def _verify_locked_notices(
    root: Path,
    lock_data: dict[str, Any],
    *,
    staged: bool,
    index_modes: dict[str, str] | None,
) -> list[str]:
    notices = lock_data.get("notices")
    if notices is None:
        return []
    if not isinstance(notices, dict):
        return [f"SKL-01: {SKILLS_LOCK_FILENAME} 'notices' must be an object"]
    dest, tree_sha = notices.get("destination"), notices.get("tree_sha256")
    if not isinstance(dest, str) or not _is_clean_rel_path(dest):
        return [f"SKL-01: {SKILLS_LOCK_FILENAME} notices.destination is invalid"]
    if not isinstance(tree_sha, str) or not SHA64_RE.match(tree_sha):
        return [f"SKL-01: {SKILLS_LOCK_FILENAME} notices.tree_sha256 is invalid"]
    expected_files, file_errs = _validate_manifest_files(notices.get("files"), "notices")
    if file_errs or expected_files is None:
        return file_errs
    actual_blobs, read_err = _read_tree_blobs(root, dest, staged=staged, index_modes=index_modes)
    if read_err or actual_blobs is None:
        return [f"SKL-01: notices: {read_err}"]
    return _compare_locked_tree("notices", tree_sha, expected_files, actual_blobs)


def _check_single_skill(
    root: Path,
    destination: str,
    name: str,
    entry: dict[str, Any],
    *,
    staged: bool,
    index_modes: dict[str, str] | None,
) -> tuple[list[str], int]:
    expected_files, file_errs = _validate_manifest_files(entry.get("files"), f"skill '{name}'")
    if file_errs or expected_files is None:
        return file_errs, 0
    actual_blobs, read_err = _read_tree_blobs(
        root, f"{destination}/{name}", staged=staged, index_modes=index_modes
    )
    if read_err or actual_blobs is None:
        return [f"SKL-01: skill '{name}': {read_err}"], len(expected_files)
    catalog_sha = entry.get("catalog_sha256")
    errs = _compare_locked_tree(
        f"skill '{name}'",
        str(entry["tree_sha256"]),
        expected_files,
        actual_blobs,
        expected_catalog_sha=catalog_sha if isinstance(catalog_sha, str) else None,
    )
    return errs, len(expected_files)


def _check_local_skill_conflicts(
    destination: str,
    skills_map: dict[str, dict[str, Any]],
    local_skills: Any,
) -> list[str]:
    if not isinstance(local_skills, list):
        return []
    vendored_paths = {f"{destination}/{name}": name for name in skills_map}
    return [
        f"SKL-01: local skill '{path}' conflicts with vendored skill '{vendored_paths[path]}'"
        for path in local_skills
        if isinstance(path, str) and path in vendored_paths
    ]


def check_skills(root: Path, *, staged: bool = False) -> tuple[list[str], dict[str, int]]:
    """Verify SKL-01: every vendored skill and notice matches skills.lock.json byte-for-byte."""
    lock_data, errors = load_skills_lock(root, staged=staged)
    if errors or lock_data is None:
        return errors, {"skills": 0, "files": 0}
    destination = str(lock_data["destination"])
    skills_map: dict[str, dict[str, Any]] = lock_data["skills"]
    index_modes = list_index_modes(root) if staged else None
    total_files = 0
    for name in sorted(skills_map):
        skill_errs, count = _check_single_skill(
            root, destination, name, skills_map[name], staged=staged, index_modes=index_modes
        )
        errors.extend(skill_errs)
        total_files += count
    errors.extend(_verify_locked_notices(root, lock_data, staged=staged, index_modes=index_modes))
    errors.extend(_check_local_skill_conflicts(destination, skills_map, lock_data.get("local_skills")))
    return errors, {"skills": len(skills_map), "files": total_files}


def expected_skill_links(root: Path, *, staged: bool = False) -> tuple[dict[str, str], list[str]]:
    """Compute expected discovery symlink map (link_rel -> target) from lock + modules.yaml."""
    lock_data, lock_errors = load_skills_lock(root, staged=staged)
    registry, reg_errors = load_module_registry(root, staged=staged)
    errors = [*lock_errors, *reg_errors]
    if errors or lock_data is None or registry is None:
        return {}, errors
    harness_links: dict[str, str] = lock_data["harness_links"]
    expected: dict[str, str] = {}
    for base in ("", *(mod.path for mod in registry.modules)):
        for link_rel, target in sorted(harness_links.items()):
            expected[f"{base}/{link_rel}" if base else link_rel] = target
    return expected, []


def _sync_one_link(root: Path, link_rel: str, target: str) -> tuple[str | None, int]:
    link_path = root / link_rel
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if link_path.is_symlink():
        if os.readlink(link_path) == target:
            return None, 0
        link_path.unlink()
        os.symlink(target, link_path)
        return None, 1
    if link_path.exists():
        msg = (
            f"GEN-01: discovery path '{link_rel}' exists and is not a symlink; "
            f"remove the duplicate copy before regenerating links"
        )
        return msg, 0
    os.symlink(target, link_path)
    return None, 1


def sync_skill_links(root: Path) -> tuple[list[str], int]:
    """Generate or refresh every expected harness discovery symlink idempotently (GEN-01)."""
    expected, errors = expected_skill_links(root, staged=False)
    if errors:
        return errors, 0
    changed = 0
    for link_rel, target in sorted(expected.items()):
        err, delta = _sync_one_link(root, link_rel, target)
        if err:
            errors.append(err)
        changed += delta
    return errors, changed


def _check_staged_skill_links(root: Path, expected: dict[str, str]) -> list[str]:
    modes = list_index_modes(root)
    blobs = read_staged_blobs_batch(root, sorted(expected))
    errors: list[str] = []
    for link_rel, expected_target in sorted(expected.items()):
        mode = modes.get(link_rel)
        if mode is None:
            errors.append(f"GEN-01: missing discovery link '{link_rel}' (expected -> '{expected_target}')")
        elif mode != SYMLINK_GIT_MODE:
            errors.append(
                f"GEN-01: discovery path '{link_rel}' has git mode {mode}, "
                f"expected symlink {SYMLINK_GIT_MODE} -> '{expected_target}'"
            )
        elif blobs.get(link_rel, b"").decode("utf-8", errors="replace") != expected_target:
            actual = blobs.get(link_rel, b"").decode("utf-8", errors="replace")
            errors.append(
                f"GEN-01: stale discovery link '{link_rel}' points to '{actual}', expected '{expected_target}'"
            )
    return errors


def _check_worktree_skill_links(root: Path, expected: dict[str, str]) -> list[str]:
    errors: list[str] = []
    root_resolved = root.resolve()
    for link_rel, expected_target in sorted(expected.items()):
        link_path = root / link_rel
        if not link_path.is_symlink():
            msg = (
                f"GEN-01: discovery path '{link_rel}' must be a symlink to '{expected_target}', "
                f"not a real file or directory"
                if link_path.exists()
                else f"GEN-01: missing discovery link '{link_rel}' (expected -> '{expected_target}')"
            )
            errors.append(msg)
            continue
        actual_target = os.readlink(link_path)
        if actual_target != expected_target:
            errors.append(
                f"GEN-01: stale discovery link '{link_rel}' points to '{actual_target}', "
                f"expected '{expected_target}'"
            )
            continue
        expected_resolved = (link_path.parent / expected_target).resolve()
        if link_path.resolve() != expected_resolved or not expected_resolved.is_relative_to(root_resolved):
            errors.append(f"GEN-01: discovery link '{link_rel}' resolves outside expected skills directory")
    return errors


def check_skill_links(root: Path, *, staged: bool = False) -> tuple[list[str], int]:
    """Verify GEN-01: all root and component harness discovery links exist and match source."""
    expected, errors = expected_skill_links(root, staged=staged)
    if errors:
        return errors, 0
    if staged:
        return _check_staged_skill_links(root, expected), len(expected)
    return _check_worktree_skill_links(root, expected), len(expected)


def is_executable_file(path: Path) -> bool:
    """Return whether path has user-execute permission set."""
    return bool(path.stat().st_mode & stat.S_IXUSR)
