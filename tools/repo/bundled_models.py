"""Bundled default model lockfile validation, digest-verified fetching, and MODEL-02 archive auditing (Task 071a)."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from .licenses import (
    BUNDLED_MODELS_LOCK_REL as BUNDLED_MODELS_LOCK_STR,
)
from .licenses import (
    LICENSES_FILENAME,
    LicenseInputKind,
    LicenseStatus,
    load_licenses_register,
)
from .perf_validators import MIB_BYTES

BUNDLED_MODELS_LOCK_REL = Path(BUNDLED_MODELS_LOCK_STR)
DEFAULT_STAGED_DIR_REL = Path("build/bundled-models")
DEFAULT_CACHE_DIR = Path.home() / ".cache" / "unpolar" / "bundled-models"
CACHE_DIR_ENV = "UNPOLAR_MODEL_CACHE_DIR"

HEX_64_RE = re.compile(r"\A[0-9a-f]{64}\Z")
HTTPS_URL_RE = re.compile(r"\Ahttps://[^\s]+\Z")
LOOPBACK_HTTP_RE = re.compile(r"\Ahttp://(?:127\.0\.0\.1|localhost)(?::\d+)?/[^\s]+\Z")

PLATFORM_CAP_MIB: dict[str, int] = {
    "ios": 572,
    "macos": 858,
}
EXPECTED_PROFILE_PLATFORMS: dict[str, str] = {
    "ios-decision": "ios",
    "macos-decision": "macos",
}
REQUIRED_PROFILES: frozenset[str] = frozenset(EXPECTED_PROFILE_PLATFORMS)
ALLOWED_FILE_ROLES: frozenset[str] = frozenset(
    {
        "model",
        "tokenizer",
        "tokenizer_config",
        "calibration",
        "basal_config",
        "chat_template",
        "release_manifest",
        "provenance",
        "derivation_record",
    }
)
BASE_REQUIRED_ROLES: frozenset[str] = frozenset(
    {
        "model",
        "tokenizer",
        "tokenizer_config",
        "calibration",
        "basal_config",
        "chat_template",
        "release_manifest",
        "provenance",
    }
)


class BundledModelPlatform(Enum):
    """Supported R1 Apple model bundle platforms."""

    IOS = "ios"
    MACOS = "macos"


@dataclass(frozen=True)
class BundledModelFileSpec:
    """One digest-pinned file belonging to a platform bundled-default profile."""

    path: str
    role: str
    url: str
    bytes: int
    sha256: str


@dataclass(frozen=True)
class BundledModelProfileSpec:
    """Locked platform default model profile from the bundled-models lockfile."""

    model_id: str
    profile: str
    platform: BundledModelPlatform
    release_kind: str
    license_id: str
    tokenizer_id: str
    revision: str
    vocab_revision: str
    cap_mib: int
    model_filename: str
    tuple_sha256: str
    manifest_filename: str
    provenance_filename: str
    derivation_record_filename: str | None
    files: tuple[BundledModelFileSpec, ...]

    @property
    def cap_bytes(self) -> int:
        return self.cap_mib * MIB_BYTES

    @property
    def model_file(self) -> BundledModelFileSpec:
        for item in self.files:
            if item.role == "model":
                return item
        raise ValueError(f"Profile '{self.profile}' missing model file")


@dataclass(frozen=True)
class BundledModelsLock:
    """Validated root bundled-models lock descriptor."""

    schema: int
    contract_version: int
    profiles: tuple[BundledModelProfileSpec, ...]

    def by_profile(self) -> dict[str, BundledModelProfileSpec]:
        return {spec.profile: spec for spec in self.profiles}

    def by_platform(self) -> dict[BundledModelPlatform, BundledModelProfileSpec]:
        return {spec.platform: spec for spec in self.profiles}


@dataclass(frozen=True)
class ProfileFetchSummary:
    """Structured fetch/stage verification summary for one profile."""

    profile: str
    platform: str
    model_id: str
    staged_dir: str
    model_filename: str
    model_bytes: int
    model_mib: float
    cap_mib: int
    files_verified: int
    cache_hits: int
    downloaded: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile": self.profile,
            "platform": self.platform,
            "model_id": self.model_id,
            "staged_dir": self.staged_dir,
            "model_filename": self.model_filename,
            "model_bytes": self.model_bytes,
            "model_mib": round(self.model_mib, 2),
            "cap_mib": self.cap_mib,
            "files_verified": self.files_verified,
            "cache_hits": self.cache_hits,
            "downloaded": self.downloaded,
        }


def sha256_file(path: Path) -> tuple[int, str]:
    """Stream-compute (byte_count, lowercase_hex_sha256) for path."""
    hasher = hashlib.sha256()
    total = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
            total += len(chunk)
    return total, hasher.hexdigest()


def _is_safe_filename(name: str) -> bool:
    return bool(name) and "/" not in name and "\\" not in name and name not in (".", "..")


def _parse_file_spec(
    raw: Any,
    *,
    owner: str,
    allow_loopback_http: bool,
) -> tuple[BundledModelFileSpec | None, list[str]]:
    if not isinstance(raw, dict):
        return None, [f"MODEL-01: {owner} must be an object"]
    errors: list[str] = []
    path_val = str(raw.get("path", "")).strip()
    role = str(raw.get("role", "")).strip()
    url = str(raw.get("url", "")).strip()
    sha256 = str(raw.get("sha256", "")).strip()
    size_val = raw.get("bytes")

    if not _is_safe_filename(path_val):
        errors.append(f"MODEL-01: {owner}.path '{path_val}' must be a single safe filename")
    if role not in ALLOWED_FILE_ROLES:
        errors.append(f"MODEL-01: {owner}.role '{role}' is invalid")
    url_ok = bool(HTTPS_URL_RE.match(url)) or (allow_loopback_http and bool(LOOPBACK_HTTP_RE.match(url)))
    if not url_ok:
        errors.append(f"MODEL-01: {owner}.url '{url}' must be an https:// URL")
    if isinstance(size_val, bool) or not isinstance(size_val, int) or size_val <= 0:
        errors.append(f"MODEL-01: {owner}.bytes must be a positive integer")
    if not HEX_64_RE.match(sha256):
        errors.append(f"MODEL-01: {owner}.sha256 must be 64 lowercase hex characters")
    if path_val.endswith(".sig"):
        errors.append(f"REL-01: {owner} R1 bundled defaults must not require R2 signature file '{path_val}'")

    if errors or not isinstance(size_val, int):
        return None, errors
    return BundledModelFileSpec(path=path_val, role=role, url=url, bytes=size_val, sha256=sha256), []


def _parse_profile_spec(
    raw: Any,
    *,
    index: int,
    allow_loopback_http: bool,
) -> tuple[BundledModelProfileSpec | None, list[str]]:
    owner = f"models[{index}]"
    if not isinstance(raw, dict):
        return None, [f"MODEL-01: {owner} must be an object"]
    errors: list[str] = []
    model_id = str(raw.get("id", "")).strip()
    profile = str(raw.get("profile", "")).strip()
    platform_raw = str(raw.get("platform", "")).strip()
    release_kind = str(raw.get("release_kind", "")).strip()
    license_id = str(raw.get("license_id", model_id)).strip()
    tokenizer_id = str(raw.get("tokenizer_id", "")).strip()
    revision = str(raw.get("revision", "")).strip()
    vocab_rev = str(raw.get("vocab_revision", "")).strip()
    cap_mib = raw.get("cap_mib")
    model_filename = str(raw.get("model_filename", "")).strip()
    tuple_sha256 = str(raw.get("tuple_sha256", "")).strip()
    manifest_filename = str(raw.get("manifest_filename", "")).strip()
    provenance_filename = str(raw.get("provenance_filename", "")).strip()
    deriv_raw = raw.get("derivation_record_filename")
    derivation_filename = str(deriv_raw).strip() if isinstance(deriv_raw, str) and deriv_raw.strip() else None

    platform: BundledModelPlatform | None = None
    try:
        platform = BundledModelPlatform(platform_raw)
    except ValueError:
        errors.append(f"MODEL-01: {owner}.platform '{platform_raw}' must be 'ios' or 'macos'")
    expected_platform = EXPECTED_PROFILE_PLATFORMS.get(profile)
    if profile and expected_platform is None:
        errors.append(
            f"MODEL-01: {owner} unsupported R1 profile '{profile}' (expected one of {sorted(EXPECTED_PROFILE_PLATFORMS)})"
        )
    elif expected_platform is not None and platform is not None and platform.value != expected_platform:
        errors.append(
            f"MODEL-01: {owner} profile '{profile}' must declare platform '{expected_platform}' (got '{platform.value}')"
        )
    for field_name, val in (
        ("id", model_id),
        ("profile", profile),
        ("license_id", license_id),
        ("tokenizer_id", tokenizer_id),
        ("revision", revision),
        ("vocab_revision", vocab_rev),
        ("model_filename", model_filename),
        ("manifest_filename", manifest_filename),
        ("provenance_filename", provenance_filename),
    ):
        if not val:
            errors.append(f"MODEL-01: {owner} missing required '{field_name}'")
    if release_kind != "bundled-default":
        errors.append(f"MODEL-01: {owner}.release_kind must be 'bundled-default' (got '{release_kind}')")
    if not HEX_64_RE.match(tuple_sha256):
        errors.append(f"MODEL-01: {owner}.tuple_sha256 must be 64 lowercase hex characters")
    if isinstance(cap_mib, bool) or not isinstance(cap_mib, int) or cap_mib <= 0:
        errors.append(f"MODEL-01: {owner}.cap_mib must be a positive integer")
    elif platform is not None and cap_mib > PLATFORM_CAP_MIB[platform.value]:
        errors.append(
            f"MODEL-01: {owner}.cap_mib ({cap_mib} MiB) exceeds R1 {platform.value} cap "
            f"({PLATFORM_CAP_MIB[platform.value]} MiB)"
        )

    raw_files = raw.get("files")
    parsed_files: list[BundledModelFileSpec] = []
    seen_paths: set[str] = set()
    if not isinstance(raw_files, list) or not raw_files:
        errors.append(f"MODEL-01: {owner}.files must be a non-empty list")
    else:
        for file_idx, raw_file in enumerate(raw_files):
            spec, f_errs = _parse_file_spec(
                raw_file,
                owner=f"{owner}.files[{file_idx}]",
                allow_loopback_http=allow_loopback_http,
            )
            errors.extend(f_errs)
            if spec is not None:
                if spec.path in seen_paths:
                    errors.append(f"MODEL-01: {owner} has duplicate file path '{spec.path}'")
                else:
                    seen_paths.add(spec.path)
                    parsed_files.append(spec)

    if parsed_files and platform is not None and isinstance(cap_mib, int) and cap_mib > 0:
        roles = {item.role for item in parsed_files}
        required_roles = set(BASE_REQUIRED_ROLES)
        if platform is BundledModelPlatform.IOS:
            required_roles.add("derivation_record")
            if derivation_filename is None:
                errors.append(f"MODEL-01: {owner} ios profile must declare 'derivation_record_filename'")
        missing_roles = sorted(required_roles - roles)
        if missing_roles:
            errors.append(f"MODEL-01: {owner} missing required file roles: {missing_roles}")
        model_files = [item for item in parsed_files if item.role == "model"]
        if len(model_files) != 1:
            errors.append(f"MODEL-01: {owner} must declare exactly one role='model' GGUF file")
        else:
            mf = model_files[0]
            if mf.path != model_filename or not mf.path.endswith(".gguf"):
                errors.append(f"MODEL-01: {owner} model file '{mf.path}' must match model_filename '{model_filename}'")
            if mf.bytes > cap_mib * MIB_BYTES:
                errors.append(
                    f"MODEL-01: {owner} model '{mf.path}' ({mf.bytes / MIB_BYTES:.2f} MiB) exceeds cap ({cap_mib} MiB)"
                )
        role_bindings: list[tuple[str, str, str | None]] = [
            ("release_manifest", "manifest_filename", manifest_filename),
            ("provenance", "provenance_filename", provenance_filename),
        ]
        if platform is BundledModelPlatform.IOS:
            role_bindings.append(("derivation_record", "derivation_record_filename", derivation_filename))
        for role_name, field_name, expected_name in role_bindings:
            matches = [item for item in parsed_files if item.role == role_name]
            if len(matches) != 1:
                errors.append(f"MODEL-01: {owner} must declare exactly one role='{role_name}' file")
            elif expected_name and matches[0].path != expected_name:
                errors.append(
                    f"MODEL-01: {owner} {role_name} file '{matches[0].path}' must match {field_name} '{expected_name}'"
                )

    if errors or platform is None or not isinstance(cap_mib, int):
        return None, errors
    return (
        BundledModelProfileSpec(
            model_id=model_id,
            profile=profile,
            platform=platform,
            release_kind=release_kind,
            license_id=license_id,
            tokenizer_id=tokenizer_id,
            revision=revision,
            vocab_revision=vocab_rev,
            cap_mib=cap_mib,
            model_filename=model_filename,
            tuple_sha256=tuple_sha256,
            manifest_filename=manifest_filename,
            provenance_filename=provenance_filename,
            derivation_record_filename=derivation_filename,
            files=tuple(parsed_files),
        ),
        [],
    )


def load_bundled_models_lock(
    lock_path: Path,
    *,
    allow_loopback_http: bool = False,
) -> tuple[BundledModelsLock | None, list[str]]:
    """Load and strictly validate the bundled-models lockfile."""
    if not lock_path.is_file():
        return None, [f"MODEL-01: bundled model lockfile missing at '{lock_path}'"]
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"MODEL-01: failed to parse '{lock_path}' ({exc})"]
    if not isinstance(data, dict):
        return None, [f"MODEL-01: '{lock_path}' root must be a JSON object"]

    errors: list[str] = []
    schema = data.get("schema")
    contract_version = data.get("contract_version")
    if schema != 1:
        errors.append(f"MODEL-01: '{lock_path}' must declare 'schema': 1")
    if isinstance(contract_version, bool) or not isinstance(contract_version, int) or contract_version < 1:
        errors.append(f"MODEL-01: '{lock_path}' must declare a positive integer 'contract_version'")

    raw_models = data.get("models")
    profiles: list[BundledModelProfileSpec] = []
    seen_profiles: set[str] = set()
    if not isinstance(raw_models, list) or not raw_models:
        errors.append(f"MODEL-01: '{lock_path}' must declare a non-empty 'models' list")
    else:
        for idx, item in enumerate(raw_models):
            spec, item_errs = _parse_profile_spec(item, index=idx, allow_loopback_http=allow_loopback_http)
            errors.extend(item_errs)
            if spec is not None:
                if spec.profile in seen_profiles:
                    errors.append(f"MODEL-01: duplicate profile '{spec.profile}' in '{lock_path}'")
                else:
                    seen_profiles.add(spec.profile)
                    profiles.append(spec)

    missing_profiles = sorted(REQUIRED_PROFILES - seen_profiles)
    if missing_profiles:
        errors.append(f"MODEL-01: '{lock_path}' missing required R1 platform profiles: {missing_profiles}")

    if errors or not isinstance(contract_version, int):
        return None, errors
    return BundledModelsLock(schema=1, contract_version=contract_version, profiles=tuple(profiles)), []


def verify_lock_licenses(root: Path, profiles: tuple[BundledModelProfileSpec, ...]) -> list[str]:
    """Verify every locked model and tokenizer has an approved, shipped LIC-01 entry in the license register."""
    entries, lic_errors = load_licenses_register(root)
    if lic_errors:
        return lic_errors
    by_id = {entry.entry_id: entry for entry in entries}
    errors: list[str] = []
    for spec in profiles:
        if spec.license_id == spec.tokenizer_id:
            errors.append(
                f"LIC-01: profile '{spec.profile}' must declare distinct model and tokenizer "
                f"entries in {LICENSES_FILENAME} (both set to '{spec.license_id}')"
            )
        for label, entry_id, expected_rev, expected_kind in (
            ("model", spec.license_id, spec.revision, LicenseInputKind.MODEL),
            ("tokenizer", spec.tokenizer_id, spec.vocab_revision, LicenseInputKind.TOKENIZER),
        ):
            entry = by_id.get(entry_id)
            if entry is None:
                errors.append(
                    f"LIC-01: bundled {label} '{entry_id}' (profile '{spec.profile}') "
                    f"has no entry in {LICENSES_FILENAME}"
                )
                continue
            if entry.kind is not expected_kind:
                errors.append(
                    f"LIC-01: bundled {label} '{entry_id}' (profile '{spec.profile}') has kind "
                    f"'{entry.kind.value}' in {LICENSES_FILENAME} (must be '{expected_kind.value}')"
                )
            if entry.status is not LicenseStatus.APPROVED:
                errors.append(
                    f"LIC-01: bundled {label} '{entry_id}' (profile '{spec.profile}') has status "
                    f"'{entry.status.value}' in {LICENSES_FILENAME} (must be 'approved')"
                )
            if not entry.shipped:
                errors.append(
                    f"LIC-01: bundled {label} '{entry_id}' (profile '{spec.profile}') must set 'shipped: true'"
                )
            if entry.revision != expected_rev:
                errors.append(
                    f"LIC-01: bundled {label} '{entry_id}' revision '{expected_rev}' disagrees with "
                    f"{LICENSES_FILENAME} revision '{entry.revision or 'missing'}'"
                )
    return errors


def _copy_clonefile_atomic(src: Path, dst: Path) -> None:
    """Copy a file using APFS clonefile when on the same volume, falling back to plain copy, atomically."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_str = tempfile.mkstemp(prefix=f".{dst.name}.tmp.", dir=dst.parent)
    os.close(fd)
    tmp_path = Path(tmp_str)
    try:
        copied = False
        if sys.platform == "darwin":
            tmp_path.unlink(missing_ok=True)
            proc = subprocess.run(
                ["cp", "-c", str(src), str(tmp_path)],
                capture_output=True,
                check=False,
            )
            copied = proc.returncode == 0 and tmp_path.is_file()
        if not copied:
            shutil.copyfile(src, tmp_path)
        os.replace(tmp_path, dst)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _download_and_verify_to_cache(
    file_spec: BundledModelFileSpec,
    *,
    cache_dir: Path,
    check_only: bool,
) -> tuple[Path | None, bool, str | None]:
    """Ensure a file is present and SHA-256-verified in the content-addressed cache."""
    cache_path = cache_dir / "sha256" / file_spec.sha256[:2] / file_spec.sha256
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = cache_dir / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    lock_file = cache_dir / ".fetch.lock"
    with lock_file.open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        if cache_path.is_file():
            actual_bytes, actual_sha = sha256_file(cache_path)
            if actual_bytes != file_spec.bytes or actual_sha != file_spec.sha256:
                return (
                    None,
                    False,
                    f"MODEL-01: cached artifact '{file_spec.path}' at '{cache_path}' failed integrity check "
                    f"(expected {file_spec.bytes} B / {file_spec.sha256}, "
                    f"got {actual_bytes} B / {actual_sha})",
                )
            if (cache_path.stat().st_mode & 0o777) != 0o644:
                os.chmod(cache_path, 0o644)
            return cache_path, True, None

        if check_only:
            return None, False, f"MODEL-01: missing cached artifact '{file_spec.path}' ({file_spec.sha256})"

        fd, tmp_str = tempfile.mkstemp(prefix=f"{file_spec.path}.", dir=tmp_dir)
        os.close(fd)
        tmp_path = Path(tmp_str)
        try:
            req = urllib.request.Request(file_spec.url, headers={"User-Agent": "unpolar-fetch-artifact/1"})
            hasher = hashlib.sha256()
            total = 0
            with urllib.request.urlopen(req, timeout=300) as resp, tmp_path.open("wb") as out_fh:
                while True:
                    chunk = resp.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > file_spec.bytes:
                        tmp_path.unlink(missing_ok=True)
                        return (
                            None,
                            False,
                            f"MODEL-01: downloaded '{file_spec.path}' from '{file_spec.url}' exceeded locked size "
                            f"({file_spec.bytes} B); aborted before writing oversized response",
                        )
                    out_fh.write(chunk)
                    hasher.update(chunk)
            actual_sha = hasher.hexdigest()
            if total != file_spec.bytes or actual_sha != file_spec.sha256:
                tmp_path.unlink(missing_ok=True)
                return (
                    None,
                    False,
                    f"MODEL-01: downloaded '{file_spec.path}' from '{file_spec.url}' failed SHA-256 verification "
                    f"(expected {file_spec.bytes} B / {file_spec.sha256}, got {total} B / {actual_sha})",
                )
            os.chmod(tmp_path, 0o644)
            os.replace(tmp_path, cache_path)
            return cache_path, False, None
        except OSError as exc:
            tmp_path.unlink(missing_ok=True)
            return None, False, f"MODEL-01: failed downloading '{file_spec.path}' from '{file_spec.url}': {exc}"


def _verify_staged_release_manifest(spec: BundledModelProfileSpec, profile_dir: Path) -> list[str]:
    manifest_path = profile_dir / spec.manifest_filename
    if not manifest_path.is_file():
        return [f"MODEL-01: staged profile '{spec.profile}' missing manifest '{spec.manifest_filename}'"]
    try:
        doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"MODEL-01: failed to parse staged manifest '{manifest_path}': {exc}"]
    if not isinstance(doc, dict):
        return [f"MODEL-01: staged manifest '{spec.manifest_filename}' must be a JSON object"]

    errors: list[str] = []
    if doc.get("schema") != 1 or doc.get("kind") != "release":
        errors.append(f"MODEL-01: '{spec.manifest_filename}' must declare schema=1 and kind='release'")
    if doc.get("release_kind") != "bundled-default" or doc.get("audience") != "public":
        errors.append(f"MODEL-01: '{spec.manifest_filename}' must be release_kind='bundled-default', audience='public'")
    if doc.get("trained_filters") != []:
        errors.append(f"REL-01: '{spec.manifest_filename}' must declare empty trained_filters=[] in R1")

    profiles = doc.get("profiles")
    if not isinstance(profiles, list) or len(profiles) != 1 or not isinstance(profiles[0], dict):
        errors.append(f"MODEL-01: '{spec.manifest_filename}' must declare exactly one platform profile entry")
    else:
        entry = profiles[0]
        if entry.get("profile") != spec.profile:
            errors.append(f"MODEL-01: '{spec.manifest_filename}' profile '{entry.get('profile')}' != '{spec.profile}'")
        if entry.get("tuple_sha256") != spec.tuple_sha256:
            errors.append(
                f"MODEL-01: '{spec.manifest_filename}' tuple_sha256 '{entry.get('tuple_sha256')}' "
                f"!= locked '{spec.tuple_sha256}'"
            )
        if entry.get("model_path") != spec.model_filename:
            errors.append(
                f"MODEL-01: '{spec.manifest_filename}' model_path '{entry.get('model_path')}' "
                f"!= locked '{spec.model_filename}'"
            )
        if entry.get("provenance_path") != spec.provenance_filename:
            errors.append(
                f"MODEL-01: '{spec.manifest_filename}' provenance_path '{entry.get('provenance_path')}' "
                f"!= locked '{spec.provenance_filename}'"
            )

    blobs = doc.get("blobs")
    if not isinstance(blobs, list) or not blobs:
        errors.append(f"MODEL-01: '{spec.manifest_filename}' missing non-empty blobs[]")
    else:
        files_by_path = {item.path: item for item in spec.files}
        seen_blob_paths: set[str] = set()
        for blob in blobs:
            if not isinstance(blob, dict):
                continue
            b_path = str(blob.get("path", "")).strip()
            seen_blob_paths.add(b_path)
            locked = files_by_path.get(b_path)
            if locked is None:
                errors.append(f"MODEL-01: '{spec.manifest_filename}' references unpinned blob '{b_path}'")
                continue
            if blob.get("bytes") != locked.bytes or blob.get("sha256") != locked.sha256:
                errors.append(
                    f"MODEL-01: '{spec.manifest_filename}' blob '{b_path}' disagrees with bundled-models.lock.json"
                )
        for required_blob in (spec.model_filename, spec.provenance_filename):
            if required_blob not in seen_blob_paths:
                errors.append(f"MODEL-01: '{spec.manifest_filename}' blobs[] missing required entry '{required_blob}'")
    return errors


def _render_bundled_model_manifest(spec: BundledModelProfileSpec) -> str:
    mf = spec.model_file
    payload: dict[str, Any] = {
        "schema": 1,
        "status": "bundled",
        "profile": spec.profile,
        "platform": spec.platform.value,
        "model_id": spec.model_id,
        "tuple_sha256": spec.tuple_sha256,
        "cap_mib": spec.cap_mib,
        "release_manifest": spec.manifest_filename,
        "provenance": spec.provenance_filename,
        "weights": [
            {
                "path": mf.path,
                "bytes": mf.bytes,
                "sha256": mf.sha256,
            }
        ],
        "resources": [
            {"path": item.path, "role": item.role, "bytes": item.bytes, "sha256": item.sha256}
            for item in sorted(spec.files, key=lambda f: f.path)
        ],
    }
    if spec.derivation_record_filename is not None:
        payload["derivation_record"] = spec.derivation_record_filename
    return json.dumps(payload, indent=2) + "\n"


def resolve_cache_dir(explicit: Path | None = None) -> Path:
    """Resolve the content-addressed bundled-model cache directory (using apple-dev external volume when available)."""
    if explicit is not None:
        return explicit.expanduser().resolve()
    env_override = os.environ.get(CACHE_DIR_ENV, "").strip()
    if env_override:
        return Path(env_override).expanduser().resolve()
    if sys.platform == "darwin" and shutil.which("apple-dev") is not None:
        proc = subprocess.run(["apple-dev", "paths"], capture_output=True, text=True, timeout=15, check=False)
        if proc.returncode == 0:
            try:
                paths = json.loads(proc.stdout)
                dev_root = paths.get("APPLE_DEV_ROOT")
                if isinstance(dev_root, str) and dev_root.strip():
                    return Path(dev_root) / "cache" / "unpolar-bundled-models"
            except json.JSONDecodeError:
                pass
    return DEFAULT_CACHE_DIR


def fetch_bundled_models(
    root: Path,
    *,
    lock_path: Path | None = None,
    profile: str = "all",
    cache_dir: Path | None = None,
    out_dir: Path | None = None,
    check_only: bool = False,
    allow_loopback_http: bool = False,
) -> tuple[tuple[ProfileFetchSummary, ...], list[str]]:
    """Fetch, SHA-256 verify, LIC-01 check, and stage pinned platform default models."""
    resolved_lock = lock_path or (root / BUNDLED_MODELS_LOCK_REL)
    lock, lock_errors = load_bundled_models_lock(resolved_lock, allow_loopback_http=allow_loopback_http)
    if lock_errors or lock is None:
        return (), lock_errors

    if profile == "all":
        selected = lock.profiles
    else:
        by_prof = lock.by_profile()
        if profile not in by_prof:
            return (), [f"MODEL-01: unknown profile '{profile}' (expected one of: all, {', '.join(sorted(by_prof))})"]
        selected = (by_prof[profile],)

    lic_errors = verify_lock_licenses(root, selected)
    if lic_errors:
        return (), lic_errors

    resolved_cache = resolve_cache_dir(cache_dir)
    resolved_out = (out_dir or (root / DEFAULT_STAGED_DIR_REL)).resolve()
    summaries: list[ProfileFetchSummary] = []
    errors: list[str] = []

    for spec in selected:
        profile_dir = resolved_out / spec.profile
        profile_dir.mkdir(parents=True, exist_ok=True)
        cache_hits = 0
        downloaded = 0
        profile_failed = False

        for file_spec in spec.files:
            staged_target = profile_dir / file_spec.path
            if check_only and staged_target.is_file():
                actual_bytes, actual_sha = sha256_file(staged_target)
                if actual_bytes != file_spec.bytes or actual_sha != file_spec.sha256:
                    errors.append(
                        f"MODEL-01: staged '{spec.profile}/{file_spec.path}' failed SHA-256 verification "
                        f"(expected {file_spec.bytes} B / {file_spec.sha256}, got {actual_bytes} B / {actual_sha})"
                    )
                    profile_failed = True
                    continue
                cache_hits += 1
                continue

            cached_path, was_hit, dl_err = _download_and_verify_to_cache(
                file_spec,
                cache_dir=resolved_cache,
                check_only=check_only,
            )
            if dl_err or cached_path is None:
                errors.append(dl_err or f"MODEL-01: failed to fetch '{file_spec.path}'")
                profile_failed = True
                continue
            if was_hit:
                cache_hits += 1
            else:
                downloaded += 1

            needs_stage = True
            if staged_target.is_file() and staged_target.stat().st_size == file_spec.bytes:
                _, staged_sha = sha256_file(staged_target)
                needs_stage = staged_sha != file_spec.sha256
            if needs_stage:
                _copy_clonefile_atomic(cached_path, staged_target)

        if profile_failed:
            continue

        manifest_errs = _verify_staged_release_manifest(spec, profile_dir)
        if manifest_errs:
            errors.extend(manifest_errs)
            continue

        manifest_text = _render_bundled_model_manifest(spec)
        manifest_dest = profile_dir / "BundledModelManifest.json"
        if not manifest_dest.is_file() or manifest_dest.read_text(encoding="utf-8") != manifest_text:
            manifest_dest.write_text(manifest_text, encoding="utf-8")

        mf = spec.model_file
        summaries.append(
            ProfileFetchSummary(
                profile=spec.profile,
                platform=spec.platform.value,
                model_id=spec.model_id,
                staged_dir=str(profile_dir),
                model_filename=mf.path,
                model_bytes=mf.bytes,
                model_mib=mf.bytes / MIB_BYTES,
                cap_mib=spec.cap_mib,
                files_verified=len(spec.files),
                cache_hits=cache_hits,
                downloaded=downloaded,
            )
        )

    return tuple(summaries), errors


def prepare_bundled_models_for_apple(root: Path) -> tuple[BundledModelsLock | None, list[str]]:
    """Validate the bundled-models lockfile and stage verified defaults when present."""
    lock_file = root / BUNDLED_MODELS_LOCK_REL
    if not lock_file.is_file():
        return None, []
    lock, lock_errs = load_bundled_models_lock(lock_file)
    if lock_errs or lock is None:
        return None, lock_errs
    _, fetch_errs = fetch_bundled_models(root, lock_path=lock_file)
    return (None, fetch_errs) if fetch_errs else (lock, [])


def configure_fetch_artifact_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo fetch-artifact`."""
    parser.add_argument(
        "--from-lock",
        type=Path,
        required=True,
        help="Path to the bundled-models lockfile (R1 digest-pinned mode)",
    )
    parser.add_argument(
        "--profile",
        choices=["all", "ios-decision", "macos-decision"],
        default="all",
        help="Platform profile to fetch (default: all)",
    )
    parser.add_argument("--cache-dir", type=Path, default=None, help="Content-addressed cache directory")
    parser.add_argument("--out-dir", type=Path, default=None, help="Staged output root (default: build/bundled-models)")
    parser.add_argument(
        "--validate-lock-only",
        action="store_true",
        help="Validate lockfile schema, caps, and LIC-01 approval without downloading artifacts",
    )
    parser.add_argument("--check-only", action="store_true", help="Verify cached/staged artifacts without downloading")
    parser.add_argument("--json", action="store_true", help="Print structured JSON summary")


def run_fetch_artifact_cli(root: Path, args: argparse.Namespace) -> int:
    """CLI handler for `tools/repo fetch-artifact`."""
    lock_path = args.from_lock if args.from_lock.is_absolute() else (root / args.from_lock)
    if args.validate_lock_only:
        lock, errs = load_bundled_models_lock(lock_path)
        if not errs and lock is not None:
            errs = verify_lock_licenses(root, lock.profiles)
        if errs:
            for err in errs:
                print(err, file=sys.stderr)
            return 1
        assert lock is not None
        if args.json:
            print(
                json.dumps(
                    {
                        "ok": True,
                        "schema": lock.schema,
                        "contract_version": lock.contract_version,
                        "profiles": [p.profile for p in lock.profiles],
                    },
                    indent=2,
                )
            )
        else:
            print(
                f"MODEL-01/LIC-01: lockfile OK (contract_version={lock.contract_version}, "
                f"profiles={','.join(p.profile for p in lock.profiles)})"
            )
        return 0

    summaries, errors = fetch_bundled_models(
        root,
        lock_path=lock_path,
        profile=args.profile,
        cache_dir=args.cache_dir,
        out_dir=args.out_dir,
        check_only=args.check_only,
    )
    if args.json:
        print(
            json.dumps(
                {
                    "ok": not errors,
                    "profiles": [s.to_dict() for s in summaries],
                    "errors": errors,
                },
                indent=2,
            )
        )
    elif errors:
        for err in errors:
            print(err, file=sys.stderr)
    else:
        parts = [
            f"{s.profile}[{s.model_filename}={s.model_mib:.2f}/{s.cap_mib} MiB, "
            f"files={s.files_verified}, cache_hits={s.cache_hits}, downloaded={s.downloaded}]"
            for s in summaries
        ]
        print(f"MODEL-01/LIC-01: fetch-artifact OK ({', '.join(parts)})")
    return 1 if errors else 0
