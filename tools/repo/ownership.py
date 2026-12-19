"""Module registry loading, path ownership verification (OWN-01), and registry field diffs."""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .docs_check import DOCS_02_REL, extract_defined_reqs
from .git_ops import (
    list_index_modes,
    list_repo_files,
    match_glob,
    normalize_rel_path,
    read_staged_blobs_batch,
)

REGISTRY_FILENAME = "modules.yaml"
MODULE_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")
SITE_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")
VALID_KINDS = frozenset({"feature", "platform", "shared", "perf", "tool", "docs"})
VALID_LANGUAGES = frozenset({"swift", "typescript", "python"})
VALID_RELEASES = frozenset({"R1", "R2", "R3"})
VALID_TIERS = frozenset({"Free"})
ALLOWED_TOP_KEYS = frozenset({"schema", "target_tier", "target_release", "root_set", "modules"})
ALLOWED_MODULE_KEYS = frozenset(
    {
        "id",
        "path",
        "kind",
        "languages",
        "depends_on",
        "extra_inputs",
        "requirements",
        "release",
        "device_perf",
        "sites",
    }
)
ALLOWED_SITE_KEYS = frozenset({"id", "release"})
SYMLINK_GIT_MODE = "120000"


class OwnerKind(Enum):
    """Distinct ownership classification for a repository path."""

    MODULE = "module"
    ROOT = "root"


@dataclass(frozen=True)
class SiteEntry:
    """Immutable bundled site plugin declaration inside content-filtering."""

    id: str
    release: str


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
    extra_inputs: tuple[str, ...] = ()
    sites: tuple[SiteEntry, ...] = ()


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
    segments = stripped.split("/")
    if not segments or any(part in ("", ".", "..") for part in segments):
        return None, f"OWN-01: {label}: path '{stripped}' contains invalid traversal segment"
    return "/".join(segments), None


def _validate_clean_pattern(raw: str, field: str, label: str) -> str | None:
    if raw.startswith("/") or raw.endswith("/") or "\\" in raw:
        return f"OWN-01: {label}: {field} pattern '{raw}' must be a clean relative POSIX pattern"
    segments = raw.split("/")
    if not segments or any(part in ("", ".", "..") for part in segments):
        return f"OWN-01: {label}: {field} pattern '{raw}' contains invalid traversal segment"
    return None


def _parse_str_list(raw: Any, field: str, label: str) -> tuple[tuple[str, ...] | None, str | None]:
    if not isinstance(raw, list) or not all(isinstance(v, str) and v.strip() for v in raw):
        return None, f"OWN-01: {label}: '{field}' must be a list of non-empty strings"
    items = tuple(v.strip() for v in raw)
    seen: set[str] = set()
    for item in items:
        if item in seen:
            return None, f"OWN-01: {label}: duplicate '{field}' entry '{item}'"
        seen.add(item)
    return items, None


def _parse_pattern_list(
    raw: Any,
    field: str,
    label: str,
    *,
    required: bool,
) -> tuple[tuple[str, ...], list[str]]:
    if raw is None and not required:
        return (), []
    items, err = _parse_str_list(raw, field, label)
    if err or items is None:
        return (), [err] if err else []
    if required and not items:
        return (), [f"OWN-01: {label}: '{field}' must be non-empty"]
    pat_errs = [e for item in items if (e := _validate_clean_pattern(item, field, label)) is not None]
    return (() if pat_errs else items), pat_errs


def _validate_languages(raw: Any, label: str) -> tuple[tuple[str, ...] | None, list[str]]:
    langs, err = _parse_str_list(raw, "languages", label)
    if err or langs is None:
        return None, [err] if err else []
    bad = [lang for lang in langs if lang not in VALID_LANGUAGES]
    return (None, [f"OWN-01: {label}: unsupported languages {bad}"]) if bad else (langs, [])


def _parse_sites(raw: Any, mod_id: Any, label: str) -> tuple[tuple[SiteEntry, ...], list[str]]:
    if raw is None:
        return (), []
    if mod_id != "content-filtering":
        return (), [f"OWN-01: {label}: 'sites' is permitted only on module 'content-filtering'"]
    if not isinstance(raw, list):
        return (), [f"OWN-01: {label}: 'sites' must be a list of mappings"]
    sites: list[SiteEntry] = []
    seen_ids: set[str] = set()
    errors: list[str] = []
    for idx, item in enumerate(raw):
        item_label = f"{label}.sites[{idx}]"
        if not isinstance(item, dict):
            errors.append(f"OWN-01: {item_label}: site entry must be a YAML mapping")
            continue
        unknown = sorted(set(item) - ALLOWED_SITE_KEYS)
        if unknown:
            errors.append(f"OWN-01: {item_label}: unknown keys {unknown}")
        site_id, site_rel = item.get("id"), item.get("release")
        if not isinstance(site_id, str) or not SITE_ID_RE.match(site_id):
            errors.append(f"OWN-01: {item_label}: invalid site id '{site_id}'")
            continue
        if site_id in seen_ids:
            errors.append(f"OWN-01: {item_label}: duplicate site id '{site_id}'")
            continue
        if not isinstance(site_rel, str) or site_rel not in VALID_RELEASES:
            errors.append(f"OWN-01: {item_label}: invalid site release '{site_rel}'")
            continue
        seen_ids.add(site_id)
        sites.append(SiteEntry(id=site_id, release=site_rel))
    return tuple(sites), errors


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

    unknown_keys = sorted(set(raw) - ALLOWED_MODULE_KEYS)
    if unknown_keys:
        errors.append(f"OWN-01: {label}: unknown keys {unknown_keys}")

    mod_path, path_err = _validate_module_path(raw.get("path"), label)
    langs, lang_errs = _validate_languages(raw.get("languages"), label)
    deps, dep_err = _parse_str_list(raw.get("depends_on"), "depends_on", label)
    reqs, req_err = _parse_str_list(raw.get("requirements"), "requirements", label)
    extra_inputs, extra_errs = _parse_pattern_list(
        raw.get("extra_inputs"), "extra_inputs", label, required=False
    )
    sites, site_errs = _parse_sites(raw.get("sites"), mod_id, label)
    scalars, scalar_errs = _validate_module_scalars(raw, label)
    errors.extend(err for err in (path_err, dep_err, req_err) if err)
    errors.extend([*lang_errs, *extra_errs, *site_errs, *scalar_errs])

    if errors or not isinstance(mod_id, str) or mod_path is None or scalars is None:
        return None, errors
    assert langs is not None and deps is not None and reqs is not None
    kind, release, device_perf = scalars
    return (
        ModuleEntry(mod_id, mod_path, kind, langs, deps, reqs, release, device_perf, extra_inputs, sites),
        [],
    )


def _overlap_error(first: ModuleEntry, second: ModuleEntry) -> str | None:
    first_cf, second_cf = first.path.casefold(), second.path.casefold()
    if first_cf == second_cf:
        if first.path != second.path:
            return (
                f"OWN-01: path '{second.path}' is a case-folding alias of '{first.path}' "
                f"(modules: {first.id}, {second.id})"
            )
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


def validate_module_dependencies(modules: tuple[ModuleEntry, ...]) -> list[str]:
    """Ensure every depends_on reference names a declared module other than itself."""
    known_ids = {mod.id for mod in modules}
    errors: list[str] = []
    for mod in modules:
        for dep in mod.depends_on:
            if dep == mod.id:
                errors.append(f"OWN-01: {REGISTRY_FILENAME}:modules.{mod.id}: module cannot depend on itself")
            elif dep not in known_ids:
                errors.append(
                    f"OWN-01: {REGISTRY_FILENAME}:modules.{mod.id}: unknown dependency '{dep}'"
                )
    return errors


def _parse_registry_header(
    loaded: dict[str, Any],
) -> tuple[tuple[int, str, str, tuple[str, ...]] | None, list[str]]:
    errors: list[str] = []
    unknown_top = sorted(set(loaded) - ALLOWED_TOP_KEYS)
    if unknown_top:
        errors.append(f"OWN-01: {REGISTRY_FILENAME}: unknown top-level keys {unknown_top}")
    schema = loaded.get("schema")
    if schema != 1 or isinstance(schema, bool):
        errors.append(f"OWN-01: {REGISTRY_FILENAME}: 'schema' must be 1")
    target_tier = loaded.get("target_tier")
    if not isinstance(target_tier, str) or target_tier not in VALID_TIERS:
        errors.append(f"OWN-01: {REGISTRY_FILENAME}: invalid target_tier '{target_tier}'")
    target_release = loaded.get("target_release")
    if not isinstance(target_release, str) or target_release not in VALID_RELEASES:
        errors.append(f"OWN-01: {REGISTRY_FILENAME}: invalid target_release '{target_release}'")
    root_set, root_errs = _parse_pattern_list(
        loaded.get("root_set"), "root_set", REGISTRY_FILENAME, required=True
    )
    errors.extend(root_errs)
    if errors or not root_set:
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


def parse_module_registry(
    raw_bytes: bytes,
    *,
    check_deps: bool = True,
) -> tuple[ModuleRegistry | None, list[str]]:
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
    if check_deps:
        errors.extend(validate_module_dependencies(mod_tuple))
    if errors or header is None:
        return None, errors
    schema, target_tier, target_release, root_set = header
    return ModuleRegistry(schema, target_tier, target_release, root_set, mod_tuple), []


def load_module_registry(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
    check_deps: bool = True,
) -> tuple[ModuleRegistry | None, list[str]]:
    """Load the module registry from the git index (when staged) or disk."""
    if staged and registry_path is None:
        blobs = read_staged_blobs_batch(root, [REGISTRY_FILENAME])
        if REGISTRY_FILENAME not in blobs:
            return None, [f"OWN-01: {REGISTRY_FILENAME} is missing from the git index"]
        return parse_module_registry(blobs[REGISTRY_FILENAME], check_deps=check_deps)
    target = registry_path or (root / REGISTRY_FILENAME)
    if not target.is_file():
        return None, [f"OWN-01: {REGISTRY_FILENAME} is missing"]
    return parse_module_registry(target.read_bytes(), check_deps=check_deps)


def _path_matches_module(rel_path: str, module_path: str) -> bool:
    return rel_path == module_path or rel_path.startswith(module_path + "/")


def _path_is_case_alias(rel_path: str, module_path: str) -> bool:
    if _path_matches_module(rel_path, module_path):
        return False
    rel_cf, mod_cf = rel_path.casefold(), module_path.casefold()
    return rel_cf == mod_cf or rel_cf.startswith(mod_cf + "/")


def find_case_alias_errors(paths: list[str]) -> list[str]:
    """Detect any pair of repository file or ancestor directory paths differing only by case."""
    seen_files: dict[str, str] = {}
    seen_dirs: dict[str, str] = {}
    reported_dirs: set[tuple[str, str]] = set()
    errors: list[str] = []
    for rel_path in paths:
        folded = rel_path.casefold()
        first = seen_files.get(folded)
        if first is not None and first != rel_path:
            errors.append(f"OWN-01: {rel_path}: case-folding alias of '{first}' (case-alias rule)")
        else:
            seen_files[folded] = rel_path
        for parent in PurePosixPath(rel_path).parents:
            parent_str = parent.as_posix()
            if parent_str in (".", ""):
                continue
            p_folded = parent_str.casefold()
            first_dir = seen_dirs.get(p_folded)
            if first_dir is not None and first_dir != parent_str:
                pair = (first_dir, parent_str)
                if pair not in reported_dirs:
                    reported_dirs.add(pair)
                    errors.append(
                        f"OWN-01: {parent_str}: case-folding alias of '{first_dir}' (case-alias rule)"
                    )
            else:
                seen_dirs[p_folded] = parent_str
    return errors


def classify_path(
    rel_path: str,
    registry: ModuleRegistry,
) -> tuple[OwnershipClassification | None, str | None]:
    """Classify one repo-relative path to its owning module or root_set (OWN-01)."""
    if rel_path.startswith("/") or "\\" in rel_path:
        return None, f"OWN-01: {rel_path}: path must be relative POSIX"
    norm = normalize_rel_path(rel_path)
    segments = norm.split("/")
    if not segments or any(part in ("", ".", "..") for part in segments):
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


def _check_symlink_boundary(root: Path, rel_path: str, module_path: str | None) -> str | None:
    candidate = root / rel_path
    try:
        resolved_root = root.resolve()
        resolved_target = candidate.resolve()
    except (RuntimeError, OSError) as exc:
        return f"OWN-01: {rel_path}: symlink cannot be resolved ({exc})"
    if not resolved_target.is_relative_to(resolved_root):
        return f"OWN-01: {rel_path}: symlink escapes repository root"
    if module_path is not None and not resolved_target.is_relative_to((root / module_path).resolve()):
        return f"OWN-01: {rel_path}: symlink escapes owning module '{module_path}'"
    return None


def _resolve_posix_target(link_rel_path: str, target_raw: str) -> str | None:
    """Resolve a staged symlink target lexically inside the repo; return None if it escapes root."""
    if not target_raw or target_raw.startswith("/") or "\\" in target_raw:
        return None
    parts = list(PurePosixPath(link_rel_path).parent.parts)
    if parts == ["."]:
        parts = []
    for seg in PurePosixPath(target_raw).parts:
        if seg in ("", "."):
            continue
        if seg == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(seg)
    return "/".join(parts)


def _check_staged_symlinks(
    root: Path,
    registry: ModuleRegistry,
    module_by_id: dict[str, ModuleEntry],
) -> list[str]:
    symlink_paths = sorted(
        rel for rel, mode in list_index_modes(root).items() if mode == SYMLINK_GIT_MODE
    )
    if not symlink_paths:
        return []
    blobs = read_staged_blobs_batch(root, symlink_paths)
    errors: list[str] = []
    for rel_path in symlink_paths:
        target_raw = blobs.get(rel_path, b"").decode("utf-8", errors="replace").strip()
        resolved = _resolve_posix_target(rel_path, target_raw)
        if resolved is None:
            errors.append(f"OWN-01: {rel_path}: symlink escapes repository root")
            continue
        classification, _ = classify_path(rel_path, registry)
        if classification is not None and classification.module_id is not None:
            mod_path = module_by_id[classification.module_id].path
            if not _path_matches_module(resolved, mod_path):
                errors.append(f"OWN-01: {rel_path}: symlink escapes owning module '{mod_path}'")
    return errors


def _check_staged_module_dirs(
    root: Path,
    modules: tuple[ModuleEntry, ...],
    staged_files: list[str],
) -> list[str]:
    errors: list[str] = []
    for mod in modules:
        has_staged = any(_path_matches_module(rel, mod.path) for rel in staged_files)
        if not has_staged and not (root / mod.path).is_dir():
            errors.append(f"OWN-01: module '{mod.id}' path '{mod.path}' does not exist")
    return errors


def _validate_module_requirements(
    root: Path,
    modules: tuple[ModuleEntry, ...],
    *,
    staged: bool,
) -> list[str]:
    if not any(mod.requirements for mod in modules):
        return []
    if staged:
        blobs = read_staged_blobs_batch(root, [DOCS_02_REL])
        raw = blobs.get(DOCS_02_REL)
        docs02_text = raw.decode("utf-8", errors="replace") if raw is not None else None
    else:
        docs02_path = root / DOCS_02_REL
        docs02_text = (
            docs02_path.read_text(encoding="utf-8", errors="replace")
            if docs02_path.is_file()
            else None
        )
    if docs02_text is None:
        return [f"OWN-01: missing authoritative REQ table '{DOCS_02_REL}'"]
    defined_reqs = extract_defined_reqs(docs02_text)
    if not defined_reqs:
        return [f"OWN-01: no REQ-* rows parsed from '{DOCS_02_REL}'"]
    return [
        f"OWN-01: {REGISTRY_FILENAME}:modules.{mod.id}: unknown requirement ID '{req}' "
        f"(not defined in {DOCS_02_REL})"
        for mod in modules
        for req in mod.requirements
        if req not in defined_reqs
    ]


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

    files = list_repo_files(root, staged=staged)
    module_by_id = {mod.id: mod for mod in registry.modules}
    errors.extend(_validate_module_requirements(root, registry.modules, staged=staged))
    errors.extend(find_case_alias_errors(files))
    if staged:
        errors.extend(_check_staged_module_dirs(root, registry.modules, files))
        errors.extend(_check_staged_symlinks(root, registry, module_by_id))
    else:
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
