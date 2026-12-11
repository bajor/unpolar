"""Module registry loading, path ownership verification (OWN-01), and registry field diffs."""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .git_ops import (
    list_index_files,
    match_glob,
    normalize_rel_path,
    read_staged_blobs_batch,
    run_git,
)

REGISTRY_FILENAME = "modules.yaml"
MODULE_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")
VALID_KINDS = frozenset({"feature", "platform", "shared", "perf", "tool", "docs"})
VALID_LANGUAGES = frozenset({"swift", "typescript", "python"})
VALID_RELEASES = frozenset({"R1", "R2"})
VALID_TIERS = frozenset({"Free"})


class OwnerKind(Enum):
    """Distinct ownership classification for a repository path."""

    MODULE = "module"
    ROOT = "root"


@dataclass(frozen=True)
class ModuleEntry:
    """Immutable module record parsed from the module registry."""

    id: str
    path: str
    kind: str
    languages: tuple[str, ...]
    depends_on: tuple[str, ...]
    requirements: tuple[str, ...]
    release: str
    device_perf: bool


@dataclass(frozen=True)
class ModuleRegistry:
    """Immutable top-level module registry."""

    schema: int
    target_tier: str
    target_release: str
    root_set: tuple[str, ...]
    modules: tuple[ModuleEntry, ...]


@dataclass(frozen=True)
class OwnershipClassification:
    """Ownership result for one normalized repository-relative path."""

    path: str
    owner_kind: OwnerKind
    module_id: str | None
    is_root_set: bool


def _validate_module_path(raw: Any, label: str) -> tuple[str | None, str | None]:
    if not isinstance(raw, str) or not raw.strip():
        return None, f"OWN-01: {label}: path must be a non-empty string"
    stripped = raw.strip()
    if stripped.startswith("/") or stripped.endswith("/") or "\\" in stripped:
        return None, f"OWN-01: {label}: path '{stripped}' must be a clean relative POSIX path"
    parts = PurePosixPath(stripped).parts
    if not parts or any(part in ("", ".", "..") for part in parts):
        return None, f"OWN-01: {label}: path '{stripped}' contains invalid traversal segment"
    return "/".join(parts), None


def _parse_str_list(raw: Any, field: str, label: str) -> tuple[tuple[str, ...] | None, str | None]:
    if not isinstance(raw, list) or not all(isinstance(v, str) and v.strip() for v in raw):
        return None, f"OWN-01: {label}: '{field}' must be a list of non-empty strings"
    return tuple(v.strip() for v in raw), None


def _validate_languages(raw: Any, label: str) -> tuple[tuple[str, ...] | None, list[str]]:
    langs, err = _parse_str_list(raw, "languages", label)
    if err or langs is None:
        return None, [err] if err else []
    bad = [lang for lang in langs if lang not in VALID_LANGUAGES]
    return (None, [f"OWN-01: {label}: unsupported languages {bad}"]) if bad else (langs, [])


def _validate_module_scalars(
    raw: dict[str, Any],
    label: str,
) -> tuple[tuple[str, str, bool] | None, list[str]]:
    errors: list[str] = []
    kind, release, device_perf = raw.get("kind"), raw.get("release"), raw.get("device_perf")
    if not isinstance(kind, str) or kind not in VALID_KINDS:
        errors.append(f"OWN-01: {label}: invalid kind '{kind}'")
    if not isinstance(release, str) or release not in VALID_RELEASES:
        errors.append(f"OWN-01: {label}: invalid release '{release}'")
    if not isinstance(device_perf, bool):
        errors.append(f"OWN-01: {label}: 'device_perf' must be a boolean")
    if errors:
        return None, errors
    assert isinstance(kind, str) and isinstance(release, str) and isinstance(device_perf, bool)
    return (kind, release, device_perf), []


def _parse_module_entry(raw: Any, idx: int) -> tuple[ModuleEntry | None, list[str]]:
    label = f"{REGISTRY_FILENAME}:modules[{idx}]"
    if not isinstance(raw, dict):
        return None, [f"OWN-01: {label}: entry must be a YAML mapping"]

    mod_id = raw.get("id")
    valid_id = isinstance(mod_id, str) and bool(MODULE_ID_RE.match(mod_id))
    label = f"{REGISTRY_FILENAME}:modules.{mod_id}" if valid_id else label
    errors = [] if valid_id else [f"OWN-01: {label}: invalid module id '{mod_id}'"]

    mod_path, path_err = _validate_module_path(raw.get("path"), label)
    langs, lang_errs = _validate_languages(raw.get("languages"), label)
    deps, dep_err = _parse_str_list(raw.get("depends_on"), "depends_on", label)
    reqs, req_err = _parse_str_list(raw.get("requirements"), "requirements", label)
    scalars, scalar_errs = _validate_module_scalars(raw, label)
    errors.extend(err for err in (path_err, dep_err, req_err) if err)
    errors.extend(lang_errs)
    errors.extend(scalar_errs)

    if errors or not isinstance(mod_id, str) or mod_path is None or scalars is None:
        return None, errors
    assert langs is not None and deps is not None and reqs is not None
    kind, release, device_perf = scalars
    return ModuleEntry(mod_id, mod_path, kind, langs, deps, reqs, release, device_perf), []


def _overlap_error(first: ModuleEntry, second: ModuleEntry) -> str | None:
    first_cf, second_cf = first.path.casefold(), second.path.casefold()
    if first_cf == second_cf:
        return f"OWN-01: path '{first.path}' is claimed by multiple modules: {first.id}, {second.id}"
    if second_cf.startswith(first_cf + "/"):
        return f"OWN-01: path '{second.path}' is claimed by multiple modules: {first.id}, {second.id}"
    if first_cf.startswith(second_cf + "/"):
        return f"OWN-01: path '{first.path}' is claimed by multiple modules: {second.id}, {first.id}"
    return None


def validate_disjoint_module_paths(modules: tuple[ModuleEntry, ...]) -> list[str]:
    """Ensure no two modules share an ID or claim overlapping/case-aliased paths."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    for mod in modules:
        if mod.id in seen_ids:
            errors.append(f"OWN-01: duplicate module id '{mod.id}'")
        seen_ids.add(mod.id)

    for first, second in itertools.combinations(modules, 2):
        err = _overlap_error(first, second)
        if err:
            errors.append(err)
    return errors


def _parse_registry_header(
    loaded: dict[str, Any],
) -> tuple[tuple[int, str, str, tuple[str, ...]] | None, list[str]]:
    errors: list[str] = []
    schema = loaded.get("schema")
    if schema != 1 or isinstance(schema, bool):
        errors.append(f"OWN-01: {REGISTRY_FILENAME}: 'schema' must be 1")
    target_tier = loaded.get("target_tier")
    if not isinstance(target_tier, str) or target_tier not in VALID_TIERS:
        errors.append(f"OWN-01: {REGISTRY_FILENAME}: invalid target_tier '{target_tier}'")
    target_release = loaded.get("target_release")
    if not isinstance(target_release, str) or target_release not in VALID_RELEASES:
        errors.append(f"OWN-01: {REGISTRY_FILENAME}: invalid target_release '{target_release}'")
    root_set, root_err = _parse_str_list(loaded.get("root_set"), "root_set", REGISTRY_FILENAME)
    if root_err or not root_set:
        errors.append(root_err or f"OWN-01: {REGISTRY_FILENAME}: 'root_set' must be non-empty")
    if errors or root_set is None:
        return None, errors
    assert isinstance(schema, int) and isinstance(target_tier, str)
    assert isinstance(target_release, str)
    return (schema, target_tier, target_release, root_set), []


def _parse_modules_list(raw_modules: Any) -> tuple[tuple[ModuleEntry, ...], list[str]]:
    if not isinstance(raw_modules, list) or not raw_modules:
        return (), [f"OWN-01: {REGISTRY_FILENAME}: 'modules' must be a non-empty list"]
    modules: list[ModuleEntry] = []
    errors: list[str] = []
    for idx, raw_entry in enumerate(raw_modules):
        entry, entry_errors = _parse_module_entry(raw_entry, idx)
        errors.extend(entry_errors)
        if entry is not None:
            modules.append(entry)
    return tuple(modules), errors


def parse_module_registry(raw_bytes: bytes) -> tuple[ModuleRegistry | None, list[str]]:
    """Parse and validate a module registry YAML payload."""
    try:
        loaded: Any = yaml.safe_load(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        return None, [f"OWN-01: {REGISTRY_FILENAME} failed to parse ({exc})"]
    if not isinstance(loaded, dict):
        return None, [f"OWN-01: {REGISTRY_FILENAME} must be a YAML mapping"]

    header, errors = _parse_registry_header(loaded)
    mod_tuple, mod_errors = _parse_modules_list(loaded.get("modules"))
    errors.extend(mod_errors)
    errors.extend(validate_disjoint_module_paths(mod_tuple))
    if errors or header is None:
        return None, errors
    schema, target_tier, target_release, root_set = header
    return ModuleRegistry(schema, target_tier, target_release, root_set, mod_tuple), []


def load_module_registry(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
) -> tuple[ModuleRegistry | None, list[str]]:
    """Load the module registry from the git index (when staged) or disk."""
    if staged and registry_path is None:
        blobs = read_staged_blobs_batch(root, [REGISTRY_FILENAME])
        if REGISTRY_FILENAME not in blobs:
            return None, [f"OWN-01: {REGISTRY_FILENAME} is missing from the git index"]
        return parse_module_registry(blobs[REGISTRY_FILENAME])
    target = registry_path or (root / REGISTRY_FILENAME)
    if not target.is_file():
        return None, [f"OWN-01: {REGISTRY_FILENAME} is missing"]
    return parse_module_registry(target.read_bytes())


def _path_matches_module(rel_path: str, module_path: str) -> bool:
    return rel_path == module_path or rel_path.startswith(module_path + "/")


def _path_is_case_alias(rel_path: str, module_path: str) -> bool:
    if _path_matches_module(rel_path, module_path):
        return False
    rel_cf, mod_cf = rel_path.casefold(), module_path.casefold()
    return rel_cf == mod_cf or rel_cf.startswith(mod_cf + "/")


def classify_path(
    rel_path: str,
    registry: ModuleRegistry,
) -> tuple[OwnershipClassification | None, str | None]:
    """Classify one repo-relative path to its owning module or root_set (OWN-01)."""
    if rel_path.startswith("/") or "\\" in rel_path:
        return None, f"OWN-01: {rel_path}: path must be relative POSIX"
    norm = normalize_rel_path(rel_path)
    parts = PurePosixPath(norm).parts
    if not parts or any(part in ("", ".", "..") for part in parts):
        return None, f"OWN-01: {rel_path}: invalid path segment"

    claiming = [mod for mod in registry.modules if _path_matches_module(norm, mod.path)]
    if len(claiming) > 1:
        ids = ", ".join(mod.id for mod in claiming)
        return None, f"OWN-01: {norm}: path is claimed by multiple modules: {ids}"

    aliases = [mod for mod in registry.modules if _path_is_case_alias(norm, mod.path)]
    if aliases:
        mod = aliases[0]
        return None, f"OWN-01: {norm}: case-folding alias of module '{mod.id}' ('{mod.path}')"

    in_root_set = any(match_glob(norm, pat) for pat in registry.root_set)
    if len(claiming) == 1:
        return OwnershipClassification(norm, OwnerKind.MODULE, claiming[0].id, in_root_set), None
    if in_root_set:
        return OwnershipClassification(norm, OwnerKind.ROOT, None, True), None
    return None, f"OWN-01: {norm}: unowned file outside every module and root_set"


def _list_repo_files(root: Path, *, staged: bool) -> list[str]:
    files = list_index_files(root)
    if not staged:
        untracked = run_git(root, ["ls-files", "--others", "--exclude-standard", "-z"], check=False)
        if untracked.returncode == 0:
            files.update(item.decode("utf-8") for item in untracked.stdout.split(b"\x00") if item)
    return sorted(files)


def _check_symlink_boundary(root: Path, rel_path: str, module_path: str | None) -> str | None:
    candidate = root / rel_path
    if not candidate.is_symlink():
        return None
    resolved_target = candidate.resolve()
    if not resolved_target.is_relative_to(root.resolve()):
        return f"OWN-01: {rel_path}: symlink escapes repository root"
    if module_path is not None and not resolved_target.is_relative_to((root / module_path).resolve()):
        return f"OWN-01: {rel_path}: symlink escapes owning module '{module_path}'"
    return None


def _check_module_dirs(root: Path, modules: tuple[ModuleEntry, ...]) -> list[str]:
    errors: list[str] = []
    for mod in modules:
        if not (root / mod.path).is_dir():
            errors.append(f"OWN-01: module '{mod.id}' path '{mod.path}' does not exist")
            continue
        sym_err = _check_symlink_boundary(root, mod.path, None)
        if sym_err:
            errors.append(sym_err)
    return errors


def _validate_file_entry(
    root: Path,
    rel_path: str,
    registry: ModuleRegistry,
    module_by_id: dict[str, ModuleEntry],
    *,
    staged: bool,
) -> tuple[bool, str | None]:
    classification, err = classify_path(rel_path, registry)
    if err or classification is None:
        return False, err or f"OWN-01: {rel_path}: classification failed"
    is_root = classification.owner_kind is OwnerKind.ROOT
    if staged:
        return is_root, None
    mod_path = module_by_id[classification.module_id].path if classification.module_id else None
    return is_root, _check_symlink_boundary(root, rel_path, mod_path)


def check_ownership(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
) -> tuple[list[str], dict[str, int]]:
    """Verify OWN-01: disjoint module paths, valid root dirs, and single owner per file."""
    registry, errors = load_module_registry(root, staged=staged, registry_path=registry_path)
    if errors or registry is None:
        return errors, {"files_checked": 0, "modules": 0, "root_files": 0}

    files = _list_repo_files(root, staged=staged)
    module_by_id = {mod.id: mod for mod in registry.modules}
    if not staged:
        errors.extend(_check_module_dirs(root, registry.modules))

    root_files = 0
    for rel_path in files:
        is_root, file_err = _validate_file_entry(
            root, rel_path, registry, module_by_id, staged=staged
        )
        if file_err:
            errors.append(file_err)
        elif is_root:
            root_files += 1

    return errors, {"files_checked": len(files), "modules": len(registry.modules), "root_files": root_files}


def _safe_load_mapping(raw: bytes | None) -> tuple[dict[str, Any] | None, bool]:
    if raw is None:
        return {}, True
    try:
        parsed: Any = yaml.safe_load(raw.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError):
        return None, False
    return (parsed, True) if isinstance(parsed, dict) else (None, False)


def _index_modules(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    raw_modules = doc.get("modules")
    if not isinstance(raw_modules, list):
        return {}
    return {
        item["id"]: item
        for item in raw_modules
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }


def diff_protected_registry_fields(
    base_bytes: bytes | None,
    head_bytes: bytes | None,
    *,
    top_level_fields: tuple[str, ...],
    module_level_fields: tuple[str, ...],
) -> list[str]:
    """Return sorted descriptors of protected registry fields changed between revisions."""
    base_doc, base_ok = _safe_load_mapping(base_bytes)
    head_doc, head_ok = _safe_load_mapping(head_bytes)
    if not base_ok or not head_ok or base_doc is None or head_doc is None:
        return [f"{REGISTRY_FILENAME}:<unparseable>"]

    changed = [
        f"{REGISTRY_FILENAME}:{field}"
        for field in top_level_fields
        if base_doc.get(field) != head_doc.get(field)
    ]
    base_mods, head_mods = _index_modules(base_doc), _index_modules(head_doc)
    for mod_id in sorted(set(base_mods) | set(head_mods)):
        base_entry, head_entry = base_mods.get(mod_id, {}), head_mods.get(mod_id, {})
        changed.extend(
            f"{REGISTRY_FILENAME}:modules.{mod_id}.{field}"
            for field in module_level_fields
            if base_entry.get(field) != head_entry.get(field)
        )
    return changed
