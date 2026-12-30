"""Commercial-use license register validation (LIC-01) and Acknowledgements generator (GEN-01, Task 011)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

from .git_ops import list_index_files, read_staged_blobs_batch
from .governance import list_locked_packages, normalize_package_name
from .psl import BUNDLED_PSL_REL

LICENSES_FILENAME = "licenses.yaml"
DEFAULT_ACKNOWLEDGEMENTS_REL = "platform/apple/shared/legal/ACKNOWLEDGEMENTS.md"
TOOLCHAIN_CONFIG_REL = "tools/repo/toolchain.json"
SKILLS_LOCK_REL = "skills.lock.json"
PACKAGE_RESOLVED_REL = "Package.resolved"
PACKAGE_JSON_REL = "package.json"
BUNDLED_MODELS_LOCK_REL = "perf/bundled-models.lock.json"
ADOPTED_APPLE_TOOLCHAIN_KEYS: tuple[str, ...] = ("swift_format", "swiftlint", "xcodegen")
HTTPS_URL_RE = re.compile(r"^https://[^\s]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class LicenseStatus(Enum):
    """Allowed commercial-use register statuses (section 14)."""

    APPROVED = "approved"
    CONDITIONAL = "conditional"
    EXCLUDED = "excluded"


class LicenseInputKind(Enum):
    """Supported categories of registered external or adopted inputs."""

    TOOL = "tool"
    PACKAGE = "package"
    SKILL = "skill"
    ASSET = "asset"
    MODEL = "model"
    RUNTIME = "runtime"
    TOKENIZER = "tokenizer"
    DATASET = "dataset"


class CommercialUseBasis(Enum):
    """Explicit commercial-use approval grounds (section 14; license + URL alone never qualifies)."""

    PUBLISHED_PERMISSIVE_LICENSE_CHECKED = "published_permissive_license_checked"
    FIRST_PARTY_APACHE_2_0 = "first_party_apache_2_0"
    PROJECT_DERIVED_FROM_APPROVED_PARENT = "project_derived_from_approved_parent"
    PUBLIC_DOMAIN_DEDICATION_CHECKED = "public_domain_dedication_checked"
    COMMISSIONED_RIGHTS_ASSIGNED = "commissioned_rights_assigned"
    UNMODIFIED_EXTERNAL_TOOL_RUNTIME = "unmodified_external_tool_runtime"


class LicenseCheckMode(Enum):
    """Validation modes for tools/repo check-licenses."""

    STANDARD = "standard"
    RELEASE = "release"


@dataclass(frozen=True)
class CommercialUseReview:
    """Recorded commercial-use review evidence for an approved input."""

    verified_date: str
    basis: CommercialUseBasis
    source_document: str
    notes: str


@dataclass(frozen=True)
class LicenseEntry:
    """Typed, validated entry from root licenses.yaml."""

    entry_id: str
    kind: LicenseInputKind
    scope: str
    source: str
    license_id: str
    status: LicenseStatus
    shipped: bool
    package: str | None
    tool_key: str | None
    lockfile: str | None
    version: str | None
    tag: str | None
    revision: str | None
    review: CommercialUseReview | None
    uses: tuple[str, ...]
    notices: tuple[str, ...]
    notice_text: str | None
    reason: str | None


@dataclass(frozen=True)
class AdoptedInput:
    """One adopted tool, package, skill, or asset discovered from repository lockfiles."""

    origin: str
    identifier: str
    lookup_keys: tuple[str, ...]
    expected_version: str | None = None
    expected_revision: str | None = None
    expected_notice_file: str | None = None


def _read_text(root: Path, rel_path: str, *, staged: bool, index_files: set[str] | None = None) -> str | None:
    if staged:
        if index_files is not None and rel_path not in index_files:
            return None
        raw = read_staged_blobs_batch(root, [rel_path]).get(rel_path)
        return raw.decode("utf-8", errors="replace") if raw is not None else None
    target = root / rel_path
    if not target.is_file():
        return None
    return target.read_text(encoding="utf-8", errors="replace")


def _file_exists(root: Path, rel_path: str, *, staged: bool, index_files: set[str] | None = None) -> bool:
    if staged:
        files = index_files if index_files is not None else list_index_files(root)
        return rel_path in files
    return (root / rel_path).is_file()


def _normalize_id(value: str) -> str:
    return normalize_package_name(value)


def _is_valid_date(raw: str) -> bool:
    if not DATE_RE.match(raw):
        return False
    try:
        datetime.strptime(raw, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _is_notice_file_reference(notice: str) -> bool:
    stripped = notice.strip()
    if stripped in ("LICENSE", "NOTICE"):
        return True
    return "/" in stripped or stripped.endswith((".txt", ".md"))


def _parse_review(entry_id: str, raw_review: Any) -> tuple[CommercialUseReview | None, list[str]]:
    if not isinstance(raw_review, dict):
        return None, [
            f"LIC-01: licenses.yaml entry '{entry_id}' cannot be approved for commercial use without "
            "a 'commercial_use_review' record (a license field and public URL alone do not establish approval)"
        ]
    errors: list[str] = []
    verified_date = _parse_optional_str(raw_review.get("verified_date")) or ""
    if not _is_valid_date(verified_date):
        errors.append(
            f"LIC-01: licenses.yaml entry '{entry_id}' commercial_use_review.verified_date must be YYYY-MM-DD"
        )
    raw_basis = _parse_optional_str(raw_review.get("basis")) or ""
    basis: CommercialUseBasis | None = None
    try:
        basis = CommercialUseBasis(raw_basis)
    except ValueError:
        allowed = ", ".join(item.value for item in CommercialUseBasis)
        errors.append(
            f"LIC-01: licenses.yaml entry '{entry_id}' commercial_use_review.basis '{raw_basis}' "
            f"is invalid (expected one of: {allowed})"
        )
    source_document = _parse_optional_str(raw_review.get("source_document")) or ""
    if not source_document or "entire://" in source_document.lower():
        errors.append(
            f"LIC-01: licenses.yaml entry '{entry_id}' commercial_use_review.source_document must name "
            "the checked license, notice, or legal review source"
        )
    notes = _parse_optional_str(raw_review.get("notes")) or ""
    if not notes:
        errors.append(f"LIC-01: licenses.yaml entry '{entry_id}' commercial_use_review.notes must be non-empty")
    if errors or basis is None:
        return None, errors
    return CommercialUseReview(verified_date, basis, source_document, notes), []


def _parse_str_tuple(raw: Any) -> tuple[str, ...]:
    if not isinstance(raw, list):
        return ()
    return tuple(str(item).strip() for item in raw if isinstance(item, str) and item.strip())


def _parse_optional_str(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def _validate_approved_fields(
    root: Path,
    entry_id: str,
    raw: dict[str, Any],
    *,
    staged: bool,
    index_files: set[str] | None,
) -> tuple[CommercialUseReview | None, tuple[str, ...], str | None, list[str]]:
    errors: list[str] = []
    review, review_errs = _parse_review(entry_id, raw.get("commercial_use_review"))
    errors.extend(review_errs)
    if not any(_parse_optional_str(raw.get(field)) for field in ("version", "tag", "revision")):
        errors.append(
            f"LIC-01: licenses.yaml approved entry '{entry_id}' must record an immutable 'version', 'tag', or 'revision'"
        )
    notices = _parse_str_tuple(raw.get("notices"))
    if not notices:
        errors.append(f"LIC-01: licenses.yaml approved entry '{entry_id}' must list at least one entry in 'notices'")
    notice_text = _parse_optional_str(raw.get("notice_text"))
    has_file_notice = False
    for notice in notices:
        if _is_notice_file_reference(notice):
            has_file_notice = True
            if not _file_exists(root, notice, staged=staged, index_files=index_files):
                errors.append(f"LIC-01: licenses.yaml entry '{entry_id}' references missing notice file '{notice}'")
    if notices and not has_file_notice and notice_text is None:
        errors.append(
            f"LIC-01: licenses.yaml approved entry '{entry_id}' must reference a repo notice file or set 'notice_text'"
        )
    return review, notices, notice_text, errors


def _parse_entry(
    root: Path,
    raw: Any,
    index: int,
    *,
    staged: bool,
    index_files: set[str] | None,
) -> tuple[LicenseEntry | None, list[str]]:
    if not isinstance(raw, dict):
        return None, [f"LIC-01: licenses.yaml inputs[{index}] must be a YAML mapping"]
    entry_id = _parse_optional_str(raw.get("id"))
    if entry_id is None:
        return None, [f"LIC-01: licenses.yaml inputs[{index}] is missing required 'id'"]
    errors: list[str] = []
    kind: LicenseInputKind | None = None
    raw_kind = _parse_optional_str(raw.get("kind")) or ""
    try:
        kind = LicenseInputKind(raw_kind)
    except ValueError:
        errors.append(f"LIC-01: licenses.yaml entry '{entry_id}' has invalid or missing kind '{raw_kind}'")
    scope = _parse_optional_str(raw.get("scope")) or ""
    if not scope:
        errors.append(f"LIC-01: licenses.yaml entry '{entry_id}' is missing required 'scope'")
    source = _parse_optional_str(raw.get("source")) or ""
    if not HTTPS_URL_RE.match(source):
        errors.append(f"LIC-01: licenses.yaml entry '{entry_id}' source must be an https:// URL (found '{source}')")
    license_id = _parse_optional_str(raw.get("license")) or ""
    if not license_id:
        errors.append(f"LIC-01: licenses.yaml entry '{entry_id}' is missing required 'license'")
    raw_status = _parse_optional_str(raw.get("status"))
    status: LicenseStatus | None = None
    if raw_status is None:
        errors.append(
            f"LIC-01: licenses.yaml entry '{entry_id}' is missing required 'status' "
            "(a license field and public URL alone do not establish commercial-use approval)"
        )
    else:
        try:
            status = LicenseStatus(raw_status)
        except ValueError:
            errors.append(
                f"LIC-01: licenses.yaml entry '{entry_id}' has unknown status '{raw_status}' "
                "(allowed: approved, conditional, excluded)"
            )
    shipped_raw = raw.get("shipped", False)
    if not isinstance(shipped_raw, bool):
        errors.append(f"LIC-01: licenses.yaml entry '{entry_id}' field 'shipped' must be a boolean")
        shipped_raw = False
    review: CommercialUseReview | None = None
    notices = _parse_str_tuple(raw.get("notices"))
    notice_text = _parse_optional_str(raw.get("notice_text"))
    reason = _parse_optional_str(raw.get("reason"))
    if status is LicenseStatus.APPROVED:
        review, notices, notice_text, approved_errs = _validate_approved_fields(
            root, entry_id, raw, staged=staged, index_files=index_files
        )
        errors.extend(approved_errs)
    elif status in (LicenseStatus.EXCLUDED, LicenseStatus.CONDITIONAL) and reason is None:
        errors.append(f"LIC-01: licenses.yaml {status.value} entry '{entry_id}' must explain why in 'reason'")
    if errors or kind is None or status is None:
        return None, errors
    return (
        LicenseEntry(
            entry_id=entry_id,
            kind=kind,
            scope=scope,
            source=source,
            license_id=license_id,
            status=status,
            shipped=shipped_raw,
            package=_parse_optional_str(raw.get("package")),
            tool_key=_parse_optional_str(raw.get("tool_key")),
            lockfile=_parse_optional_str(raw.get("lockfile")),
            version=_parse_optional_str(raw.get("version")),
            tag=_parse_optional_str(raw.get("tag")),
            revision=_parse_optional_str(raw.get("revision")),
            review=review,
            uses=_parse_str_tuple(raw.get("uses")),
            notices=notices,
            notice_text=notice_text,
            reason=reason,
        ),
        [],
    )


def load_licenses_register(
    root: Path,
    *,
    staged: bool = False,
) -> tuple[list[LicenseEntry], list[str]]:
    """Load and validate root licenses.yaml using PyYAML."""
    index_files = list_index_files(root) if staged else None
    text = _read_text(root, LICENSES_FILENAME, staged=staged, index_files=index_files)
    if text is None:
        return [], [f"LIC-01: {LICENSES_FILENAME} is missing at repository root"]
    try:
        loaded: Any = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return [], [f"LIC-01: {LICENSES_FILENAME} failed to parse ({exc})"]
    if not isinstance(loaded, dict):
        return [], [f"LIC-01: {LICENSES_FILENAME} root must be a YAML mapping"]
    if loaded.get("schema") != 1:
        return [], [f"LIC-01: {LICENSES_FILENAME} must declare 'schema: 1'"]
    raw_inputs = loaded.get("inputs")
    if not isinstance(raw_inputs, list) or not raw_inputs:
        return [], [f"LIC-01: {LICENSES_FILENAME} must declare a non-empty 'inputs' list"]

    entries: list[LicenseEntry] = []
    errors: list[str] = []
    seen_ids: set[str] = set()
    for idx, raw_item in enumerate(raw_inputs):
        raw_id = raw_item.get("id") if isinstance(raw_item, dict) else None
        if isinstance(raw_id, str) and raw_id.strip():
            norm_id = _normalize_id(raw_id)
            if norm_id in seen_ids:
                errors.append(f"LIC-01: {LICENSES_FILENAME} has duplicate entry id '{raw_id.strip()}'")
                continue
            seen_ids.add(norm_id)
        entry, entry_errs = _parse_entry(root, raw_item, idx, staged=staged, index_files=index_files)
        errors.extend(entry_errs)
        if entry is not None:
            entries.append(entry)
    return entries, errors


def _discover_uv_inputs(root: Path, *, staged: bool) -> tuple[list[AdoptedInput], list[str]]:
    packages, lock_errors = list_locked_packages(root, staged=staged)
    if lock_errors:
        return [], [f"LIC-01: {err}" for err in lock_errors]
    return [
        AdoptedInput(
            origin="uv.lock",
            identifier=name,
            lookup_keys=(_normalize_id(name),),
            expected_version=version or None,
        )
        for name, version in packages
    ], []


def _discover_toolchain_inputs(
    root: Path,
    *,
    staged: bool,
    index_files: set[str] | None,
) -> tuple[list[AdoptedInput], list[str]]:
    text = _read_text(root, TOOLCHAIN_CONFIG_REL, staged=staged, index_files=index_files)
    if text is None:
        return [], []
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return [], [f"LIC-01: {TOOLCHAIN_CONFIG_REL} failed to parse ({exc})"]
    if not isinstance(data, dict):
        return [], [f"LIC-01: {TOOLCHAIN_CONFIG_REL} must be a JSON object"]

    discovered: list[AdoptedInput] = []
    pinned = data.get("pinned_check_tools", {})
    if isinstance(pinned, dict):
        for tool_key, spec in sorted(pinned.items()):
            if not isinstance(spec, dict):
                continue
            key_str = str(tool_key).strip()
            discovered.append(
                AdoptedInput(
                    origin=TOOLCHAIN_CONFIG_REL,
                    identifier=key_str,
                    lookup_keys=(key_str, _normalize_id(key_str)),
                    expected_version=_parse_optional_str(spec.get("exact")),
                    expected_revision=_parse_optional_str(spec.get("commit")),
                )
            )
    apple_tools = data.get("apple", {})
    if isinstance(apple_tools, dict):
        for tool_key in ADOPTED_APPLE_TOOLCHAIN_KEYS:
            spec = apple_tools.get(tool_key)
            if not isinstance(spec, dict):
                continue
            discovered.append(
                AdoptedInput(
                    origin=TOOLCHAIN_CONFIG_REL,
                    identifier=tool_key,
                    lookup_keys=(tool_key, _normalize_id(tool_key)),
                    expected_version=_parse_optional_str(spec.get("verified")),
                )
            )
    return discovered, []


def _discover_skills_inputs(
    root: Path,
    *,
    staged: bool,
    index_files: set[str] | None,
) -> tuple[list[AdoptedInput], list[str]]:
    text = _read_text(root, SKILLS_LOCK_REL, staged=staged, index_files=index_files)
    if text is None:
        return [], []
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return [], [f"LIC-01: {SKILLS_LOCK_REL} failed to parse ({exc})"]
    if not isinstance(data, dict):
        return [], [f"LIC-01: {SKILLS_LOCK_REL} must be a JSON object"]

    discovered: list[AdoptedInput] = []
    source = data.get("source")
    if isinstance(source, dict):
        repo_url = _parse_optional_str(source.get("repository"))
        commit = _parse_optional_str(source.get("commit"))
        if repo_url:
            discovered.append(
                AdoptedInput(
                    origin=SKILLS_LOCK_REL,
                    identifier="bajor-generic-skills",
                    lookup_keys=("bajor-generic-skills", repo_url.rstrip("/")),
                    expected_revision=commit,
                )
            )
    notices = data.get("notices")
    if isinstance(notices, dict):
        dest = str(notices.get("destination", ".agents/LICENSES")).strip().rstrip("/")
        files = notices.get("files", [])
        if isinstance(files, list):
            for item in files:
                rel_name = item.get("path") if isinstance(item, dict) else None
                if not isinstance(rel_name, str) or not rel_name.strip():
                    continue
                notice_rel = f"{dest}/{rel_name.strip()}"
                discovered.append(
                    AdoptedInput(
                        origin=SKILLS_LOCK_REL,
                        identifier=notice_rel,
                        lookup_keys=(notice_rel,),
                        expected_notice_file=notice_rel,
                    )
                )
    return discovered, []


def _discover_optional_lock_inputs(
    root: Path,
    *,
    staged: bool,
    index_files: set[str] | None,
) -> tuple[list[AdoptedInput], list[str]]:
    discovered: list[AdoptedInput] = []
    errors: list[str] = []

    resolved_text = _read_text(root, PACKAGE_RESOLVED_REL, staged=staged, index_files=index_files)
    if resolved_text is not None:
        try:
            resolved = json.loads(resolved_text)
        except json.JSONDecodeError as exc:
            errors.append(f"LIC-01: {PACKAGE_RESOLVED_REL} failed to parse ({exc})")
        else:
            pins = resolved.get("pins", []) if isinstance(resolved, dict) else []
            for pin in pins if isinstance(pins, list) else []:
                if not isinstance(pin, dict):
                    continue
                identity = _parse_optional_str(pin.get("identity"))
                state = pin.get("state") if isinstance(pin.get("state"), dict) else {}
                if identity:
                    discovered.append(
                        AdoptedInput(
                            origin=PACKAGE_RESOLVED_REL,
                            identifier=identity,
                            lookup_keys=(identity, _normalize_id(identity)),
                            expected_revision=_parse_optional_str(state.get("revision")),
                        )
                    )

    pkg_text = _read_text(root, PACKAGE_JSON_REL, staged=staged, index_files=index_files)
    if pkg_text is not None:
        try:
            pkg_data = json.loads(pkg_text)
        except json.JSONDecodeError as exc:
            errors.append(f"LIC-01: {PACKAGE_JSON_REL} failed to parse ({exc})")
        else:
            if isinstance(pkg_data, dict):
                for section in ("dependencies", "devDependencies"):
                    deps = pkg_data.get(section)
                    if not isinstance(deps, dict):
                        continue
                    for dep_name in sorted(deps):
                        discovered.append(
                            AdoptedInput(
                                origin=PACKAGE_JSON_REL,
                                identifier=str(dep_name),
                                lookup_keys=(str(dep_name), _normalize_id(str(dep_name))),
                            )
                        )

    models_text = _read_text(root, BUNDLED_MODELS_LOCK_REL, staged=staged, index_files=index_files)
    if models_text is not None:
        try:
            models_data = json.loads(models_text)
        except json.JSONDecodeError as exc:
            errors.append(f"LIC-01: {BUNDLED_MODELS_LOCK_REL} failed to parse ({exc})")
        else:
            models = models_data.get("models", []) if isinstance(models_data, dict) else []
            for model in models if isinstance(models, list) else []:
                if not isinstance(model, dict):
                    continue
                model_id = _parse_optional_str(model.get("license_id")) or _parse_optional_str(model.get("id"))
                if model_id:
                    discovered.append(
                        AdoptedInput(
                            origin=BUNDLED_MODELS_LOCK_REL,
                            identifier=model_id,
                            lookup_keys=(model_id, _normalize_id(model_id)),
                            expected_revision=_parse_optional_str(model.get("revision")),
                        )
                    )
                tokenizer_id = _parse_optional_str(model.get("tokenizer_id"))
                if tokenizer_id:
                    discovered.append(
                        AdoptedInput(
                            origin=BUNDLED_MODELS_LOCK_REL,
                            identifier=tokenizer_id,
                            lookup_keys=(tokenizer_id, _normalize_id(tokenizer_id)),
                            expected_revision=_parse_optional_str(model.get("vocab_revision")),
                        )
                    )

    psl_rel = BUNDLED_PSL_REL.as_posix()
    if _file_exists(root, psl_rel, staged=staged, index_files=index_files):
        discovered.append(
            AdoptedInput(
                origin=psl_rel,
                identifier="public-suffix-list",
                lookup_keys=("public-suffix-list", "https://github.com/publicsuffix/list"),
            )
        )
    return discovered, errors


def _build_lookup_index(entries: list[LicenseEntry]) -> tuple[dict[str, LicenseEntry], dict[str, LicenseEntry]]:
    by_key: dict[str, LicenseEntry] = {}
    by_notice: dict[str, LicenseEntry] = {}
    for entry in entries:
        keys = {entry.entry_id, _normalize_id(entry.entry_id), entry.source.rstrip("/")}
        if entry.package:
            keys.add(entry.package)
            keys.add(_normalize_id(entry.package))
        if entry.tool_key:
            keys.add(entry.tool_key)
            keys.add(_normalize_id(entry.tool_key))
        for key in keys:
            by_key[key] = entry
        for notice in entry.notices:
            by_notice[notice] = entry
    return by_key, by_notice


def _verify_adopted_input(
    item: AdoptedInput,
    by_key: dict[str, LicenseEntry],
    by_notice: dict[str, LicenseEntry],
) -> list[str]:
    entry: LicenseEntry | None = None
    if item.expected_notice_file is not None:
        entry = by_notice.get(item.expected_notice_file)
    else:
        for key in item.lookup_keys:
            if key in by_key:
                entry = by_key[key]
                break
    if entry is None:
        return [f"LIC-01: {item.origin}: adopted input '{item.identifier}' has no entry in {LICENSES_FILENAME}"]
    if entry.status is not LicenseStatus.APPROVED:
        return [
            f"LIC-01: {item.origin}: adopted input '{item.identifier}' is '{entry.status.value}' "
            f"in {LICENSES_FILENAME} (entry '{entry.entry_id}'); only 'approved' inputs are permitted"
        ]
    errors: list[str] = []
    if item.expected_version and entry.version != item.expected_version:
        errors.append(
            f"LIC-01: {item.origin}: input '{item.identifier}' version '{item.expected_version}' "
            f"differs from {LICENSES_FILENAME} entry '{entry.entry_id}' version '{entry.version or 'missing'}'"
        )
    if item.expected_revision and entry.revision != item.expected_revision:
        errors.append(
            f"LIC-01: {item.origin}: input '{item.identifier}' revision '{item.expected_revision}' "
            f"differs from {LICENSES_FILENAME} entry '{entry.entry_id}' revision '{entry.revision or 'missing'}'"
        )
    return errors


def _check_release_payload_licenses(
    payload: Path | None,
    by_key: dict[str, LicenseEntry],
) -> list[str]:
    if payload is None or not payload.is_dir():
        return ["LIC-01: MODE=release requires an existing PAYLOAD directory containing release-manifest.json"]
    manifest_path = payload / "release-manifest.json"
    if not manifest_path.is_file():
        return [f"LIC-01: release payload missing '{manifest_path.as_posix()}'"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"LIC-01: release-manifest.json failed to parse ({exc})"]
    if not isinstance(manifest, dict):
        return ["LIC-01: release-manifest.json must be a JSON object"]
    bundled_models = manifest.get("bundled_models", [])
    if not isinstance(bundled_models, list):
        return ["LIC-01: release-manifest.json 'bundled_models' must be a JSON array"]
    errors: list[str] = []
    for model in bundled_models:
        if not isinstance(model, dict):
            continue
        model_id = _parse_optional_str(model.get("id"))
        if not model_id:
            continue
        entry = by_key.get(model_id) or by_key.get(_normalize_id(model_id))
        if entry is None or entry.status is not LicenseStatus.APPROVED:
            status_label = entry.status.value if entry is not None else "missing"
            errors.append(
                f"LIC-01: release-manifest.json bundled model '{model_id}' must be 'approved' "
                f"in {LICENSES_FILENAME} (found: {status_label})"
            )
    return errors


def _evaluate_licenses(
    root: Path,
    *,
    staged: bool = False,
    mode: LicenseCheckMode = LicenseCheckMode.STANDARD,
    payload: Path | None = None,
) -> tuple[list[LicenseEntry], list[str], dict[str, int]]:
    index_files = list_index_files(root) if staged else None
    entries, errors = load_licenses_register(root, staged=staged)
    by_key, by_notice = _build_lookup_index(entries)

    adopted: list[AdoptedInput] = []
    for discover_fn in (
        lambda: _discover_uv_inputs(root, staged=staged),
        lambda: _discover_toolchain_inputs(root, staged=staged, index_files=index_files),
        lambda: _discover_skills_inputs(root, staged=staged, index_files=index_files),
        lambda: _discover_optional_lock_inputs(root, staged=staged, index_files=index_files),
    ):
        found, disc_errs = discover_fn()
        adopted.extend(found)
        errors.extend(disc_errs)

    for item in adopted:
        errors.extend(_verify_adopted_input(item, by_key, by_notice))

    if mode is LicenseCheckMode.RELEASE:
        errors.extend(_check_release_payload_licenses(payload, by_key))

    approved_count = sum(1 for item in entries if item.status is LicenseStatus.APPROVED)
    return (
        entries,
        errors,
        {
            "entries": len(entries),
            "approved": approved_count,
            "adopted_checked": len(adopted),
        },
    )


def check_licenses(
    root: Path,
    *,
    staged: bool = False,
    mode: LicenseCheckMode = LicenseCheckMode.STANDARD,
    payload: Path | None = None,
) -> tuple[list[str], dict[str, int]]:
    """Validate licenses.yaml and verify every locked/adopted input is approved (LIC-01)."""
    _, errors, stats = _evaluate_licenses(root, staged=staged, mode=mode, payload=payload)
    return errors, stats


def _format_blockquote(text: str) -> list[str]:
    lines: list[str] = []
    for raw_line in text.strip().splitlines():
        stripped = raw_line.rstrip()
        lines.append(f"> {stripped}" if stripped else ">")
    return lines


def _render_entry_section(
    root: Path,
    entry: LicenseEntry,
    *,
    staged: bool,
    index_files: set[str] | None,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    rev_parts = [
        f"{label} `{val}`"
        for label, val in (("version", entry.version), ("tag", entry.tag), ("revision", entry.revision))
        if val
    ]
    lines: list[str] = [
        f"### {entry.entry_id}",
        "",
        f"- **License:** `{entry.license_id}`",
        f"- **Kind / Scope:** `{entry.kind.value}` / `{entry.scope}`",
        f"- **Source:** <{entry.source}>",
        f"- **Pinned revision:** {', '.join(rev_parts)}",
    ]
    if entry.uses:
        lines.append(f"- **Use:** {'; '.join(entry.uses)}")
    if entry.review is not None:
        lines.append(
            f"- **Commercial-use review:** `{entry.review.basis.value}` "
            f"(verified `{entry.review.verified_date}`, source: `{entry.review.source_document}`)"
        )

    notice_blocks: list[str] = []
    for notice in entry.notices:
        if _is_notice_file_reference(notice):
            if notice == "LICENSE":
                notice_blocks.append("First-party Apache License, Version 2.0 (see repository root `LICENSE`).")
                continue
            content = _read_text(root, notice, staged=staged, index_files=index_files)
            if content is None or not content.strip():
                errors.append(
                    f"GEN-01: acknowledgements failed for '{entry.entry_id}': missing or empty notice file '{notice}'"
                )
                continue
            notice_blocks.append(f"Notice file `{notice}`:\n\n" + "\n".join(_format_blockquote(content)))
        elif entry.notice_text:
            notice_blocks.append(f"Notice ({notice}):\n\n" + "\n".join(_format_blockquote(entry.notice_text)))
        else:
            errors.append(f"GEN-01: acknowledgements failed for '{entry.entry_id}': unattributed notice '{notice}'")

    if not notice_blocks:
        errors.append(f"GEN-01: acknowledgements failed for '{entry.entry_id}': no attribution notices rendered")
    else:
        lines.append("")
        for block in notice_blocks:
            lines.append(block)
            lines.append("")
    return lines, errors


def render_acknowledgements(
    root: Path,
    *,
    staged: bool = False,
) -> tuple[str | None, list[str], int]:
    """Deterministically render Acknowledgements Markdown from licenses.yaml and lockfiles."""
    entries, errors, _ = _evaluate_licenses(root, staged=staged)
    if errors:
        return None, errors, 0

    index_files = list_index_files(root) if staged else None

    approved = sorted((e for e in entries if e.status is LicenseStatus.APPROVED), key=lambda item: item.entry_id)
    shipped = [e for e in approved if e.shipped]
    tooling = [e for e in approved if not e.shipped]

    lines: list[str] = [
        "# Acknowledgements",
        "",
        "<!-- Generated by `tools/repo gen-acknowledgements` from root `licenses.yaml` and lockfiles (GEN-01, LIC-01). Do not edit manually. -->",
        "",
        "## First-Party License",
        "",
        "unpolar first-party source code and documentation are licensed under the Apache License, Version 2.0 (see repository root `LICENSE`).",
        "",
        "## Shipped App and Runtime Dependencies",
        "",
    ]
    render_errors: list[str] = []
    if not shipped:
        lines.extend(
            [
                "No third-party runtime packages, models, or Public Suffix List snapshots are bundled yet at this R1 bootstrap stage (extended by tasks `037`, `071a`, and `072a` for `@unpolar/sites`, `pico-t`, stock `pico`, and `DecisionKit`).",
                "",
            ]
        )
    else:
        for entry in shipped:
            sec_lines, sec_errs = _render_entry_section(root, entry, staged=staged, index_files=index_files)
            render_errors.extend(sec_errs)
            lines.extend(sec_lines)

    lines.extend(["## Adopted Tooling and Vendored Skills", ""])
    for entry in tooling:
        sec_lines, sec_errs = _render_entry_section(root, entry, staged=staged, index_files=index_files)
        render_errors.extend(sec_errs)
        lines.extend(sec_lines)

    if render_errors:
        return None, render_errors, 0
    return "\n".join(lines).rstrip() + "\n", [], len(approved)


def generate_acknowledgements(
    root: Path,
    *,
    check: bool = False,
    staged: bool = False,
    output: Path | None = None,
) -> tuple[list[str], dict[str, int]]:
    """Generate or verify the Acknowledgements artifact (GEN-01, LIC-01)."""
    rendered, errors, approved_count = render_acknowledgements(root, staged=staged)
    if errors or rendered is None:
        return errors, {}

    out_rel = DEFAULT_ACKNOWLEDGEMENTS_REL
    out_path = output if output is not None else (root / out_rel)
    if output is not None:
        try:
            out_rel = output.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            out_rel = output.as_posix()

    if check:
        index_files = list_index_files(root) if staged else None
        existing = (
            _read_text(root, out_rel, staged=True, index_files=index_files)
            if staged and output is None
            else (out_path.read_text(encoding="utf-8", errors="replace") if out_path.is_file() else None)
        )
        if existing is None:
            return [f"GEN-01: {out_rel} is missing; run 'tools/repo gen-acknowledgements'"], {}
        if existing != rendered:
            return [
                f"GEN-01: {out_rel} is out of date with {LICENSES_FILENAME} and lockfiles; "
                "run 'tools/repo gen-acknowledgements'"
            ], {}
        return [], {"approved_entries": approved_count}

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8", newline="\n")
    return [], {"approved_entries": approved_count}


def configure_check_licenses_parser(parser: argparse.ArgumentParser) -> None:
    """Attach CLI arguments for tools/repo check-licenses (LIC-01)."""
    parser.add_argument("--staged", action="store_true", help="Validate staged git index blobs")
    parser.add_argument(
        "--mode",
        choices=[m.value for m in LicenseCheckMode],
        default=LicenseCheckMode.STANDARD.value,
        help="Validation mode (default: standard)",
    )
    parser.add_argument("--payload", type=Path, default=None, help="Release payload directory for --mode release")


def run_check_licenses_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute tools/repo check-licenses (LIC-01)."""
    payload = None if args.payload is None else (args.payload if args.payload.is_absolute() else root / args.payload)
    errors, stats = check_licenses(
        root,
        staged=args.staged,
        mode=LicenseCheckMode(args.mode),
        payload=payload,
    )
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    print(
        f"LIC-01: OK (entries={stats['entries']}, approved={stats['approved']}, "
        f"adopted_checked={stats['adopted_checked']})"
    )
    return 0


def configure_gen_acknowledgements_parser(parser: argparse.ArgumentParser) -> None:
    """Attach CLI arguments for tools/repo gen-acknowledgements (GEN-01)."""
    parser.add_argument("--check", action="store_true", help="Verify generated Acknowledgements without writing")
    parser.add_argument("--staged", action="store_true", help="Read licenses.yaml and notices from git index")
    parser.add_argument("--output", type=Path, default=None, help="Override output file path")


def run_gen_acknowledgements_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute tools/repo gen-acknowledgements (GEN-01, LIC-01)."""
    output = None if args.output is None else (args.output if args.output.is_absolute() else root / args.output)
    errors, stats = generate_acknowledgements(
        root,
        check=args.check,
        staged=args.staged,
        output=output,
    )
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    verb = "OK" if args.check else "generated"
    print(f"GEN-01: Acknowledgements {verb} (approved_entries={stats['approved_entries']})")
    return 0
