"""Immutable external dependency pin verification (PIN-01, ADR-0052, ADR-0068, Task 037)."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .git_ops import read_staged_blobs_batch
from .import_graph import PACKAGE_SWIFT_REL
from .licenses import LICENSES_FILENAME, PACKAGE_RESOLVED_REL
from .web_extension import PACKAGE_JSON_REL, PNPM_LOCK_REL, PNPM_WORKSPACE_REL

SITES_PKG_NAME = "@unpolar/sites"
SITES_INSTALLED_REL = Path("node_modules/@unpolar/sites")
SITES_REPO_HTTPS = "https://github.com/bajor/unpolar-sites"
SITES_GIT_REMOTE = f"{SITES_REPO_HTTPS}.git"
DECISIONKIT_IDENTITY = "unpolar-inference"
DECISIONKIT_REPO_HTTPS = "https://github.com/bajor/unpolar-inference"
DECISIONKIT_GIT_REMOTE = f"{DECISIONKIT_REPO_HTTPS}.git"
DECISIONKIT_VERSION_RE = re.compile(r"^([1-9][0-9]*)\.([0-9]+)\.0$")
DECISIONKIT_PKG_SWIFT_EXACT_RE = re.compile(
    r'\.package\s*\(\s*url\s*:\s*"([^"]*unpolar-inference[^"]*)"\s*,\s*exact\s*:\s*"([^"]+)"\s*\)',
    re.DOTALL,
)
DECISIONKIT_PKG_SWIFT_ANY_RE = re.compile(r"\.package\s*\([^)]*unpolar-inference[^)]*\)", re.DOTALL)
SITES_TAG_RE = re.compile(r"^v([1-9][0-9]*)\.([0-9]+)\.0$")
SITES_TARBALL_URL_RE = re.compile(
    r"^https://github\.com/bajor/unpolar-sites/releases/download/"
    r"(v[1-9][0-9]*\.[0-9]+\.0)/unpolar-sites-\1\.tgz$"
)
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
SHA64_RE = re.compile(r"^[0-9a-f]{64}$")
SRI_SHA512_RE = re.compile(r"^sha512-([A-Za-z0-9+/=]{88})$")
DISALLOWED_PIN_PREFIXES: tuple[tuple[str, str], ...] = (
    ("entire://", "forbidden entire:// URI (use immutable GitHub Release HTTPS tarball)"),
    ("file:", "forbidden local file: pin (use immutable GitHub Release HTTPS tarball)"),
    ("link:", "forbidden local link: pin (use immutable GitHub Release HTTPS tarball)"),
    ("git+", "forbidden mutable git+ pin (use immutable GitHub Release HTTPS tarball)"),
    ("git://", "forbidden mutable git:// pin (use immutable GitHub Release HTTPS tarball)"),
    ("github:", "forbidden unhashed github: shorthand (use immutable GitHub Release HTTPS tarball)"),
    ("http://", "forbidden insecure http:// pin (use HTTPS GitHub Release tarball)"),
)


@dataclass(frozen=True)
class SitesPinSpec:
    """Validated @unpolar/sites pin metadata extracted from root manifests and lockfile."""

    tag: str
    version: str
    tarball_url: str
    sri_sha512: str
    commit_sha: str | None = None
    contract_version: int | None = None


@dataclass(frozen=True)
class DecisionKitPinSpec:
    """Validated DecisionKit (unpolar-inference) pin metadata from SwiftPM manifests (MODEL-08)."""

    identity: str
    tag: str
    version: str
    contract_version: int
    location: str
    revision: str


@dataclass(frozen=True)
class PinCheckResult:
    """Structured result for `tools/repo check-pins` (PIN-01, MODEL-08)."""

    errors: tuple[str, ...]
    sites_pin: SitesPinSpec | None
    summary: str
    decision_kit_pin: DecisionKitPinSpec | None = None

    @property
    def ok(self) -> bool:
        """Return True when zero PIN-01/MODEL-08 errors were recorded."""
        return not self.errors


def read_repo_text(root: Path, rel_path: str, *, staged: bool) -> str | None:
    """Read a UTF-8 text file from the git index (staged) or working tree."""
    if staged:
        raw = read_staged_blobs_batch(root, [rel_path]).get(rel_path)
        return raw.decode("utf-8", errors="replace") if raw is not None else None
    target = root / rel_path
    return target.read_text(encoding="utf-8", errors="replace") if target.is_file() else None


def _is_valid_sri_sha512(value: str) -> bool:
    match = SRI_SHA512_RE.match(value)
    if match is None:
        return False
    try:
        decoded = base64.b64decode(match.group(1), validate=True)
    except ValueError:
        return False
    return len(decoded) == 64


def _validate_tarball_url(spec: str, source_label: str) -> tuple[str | None, str | None, list[str]]:
    low = spec.lower()
    for prefix, reason in DISALLOWED_PIN_PREFIXES:
        if low.startswith(prefix) or prefix in low:
            return None, None, [f"PIN-01: {source_label}: '{SITES_PKG_NAME}' has {reason}: '{spec}'"]
    if any(marker in low for marker in ("/archive/", "/refs/heads/", "/tarball/", "#main", "#master")):
        return (
            None,
            None,
            [
                f"PIN-01: {source_label}: '{SITES_PKG_NAME}' uses a mutable branch/archive URL '{spec}'; "
                "pin an immutable vMAJOR.MINOR.0 release tarball on github.com/bajor/unpolar-sites"
            ],
        )
    match = SITES_TARBALL_URL_RE.match(spec)
    if match is None:
        return (
            None,
            None,
            [
                f"PIN-01: {source_label}: '{SITES_PKG_NAME}' specifier '{spec}' must be an immutable "
                "vMAJOR.MINOR.0 HTTPS tarball URL on github.com/bajor/unpolar-sites"
            ],
        )
    tag = match.group(1)
    return tag, tag.lstrip("v"), []


def _extract_root_sites_spec(root: Path, *, staged: bool) -> tuple[str | None, str | None, list[str]]:
    pkg_rel = PACKAGE_JSON_REL.as_posix()
    raw = read_repo_text(root, pkg_rel, staged=staged)
    if raw is None:
        return None, None, [f"PIN-01: missing root '{pkg_rel}'"]
    try:
        pkg = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, None, [f"PIN-01: invalid JSON in '{pkg_rel}' ({exc})"]
    if not isinstance(pkg, dict):
        return None, None, [f"PIN-01: '{pkg_rel}' must be a JSON object"]

    found: list[tuple[str, str]] = []
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        deps = pkg.get(section)
        if isinstance(deps, dict) and SITES_PKG_NAME in deps:
            found.append((section, str(deps[SITES_PKG_NAME]).strip()))

    if not found:
        return None, None, [f"PIN-01: '{pkg_rel}' must pin '{SITES_PKG_NAME}' to an immutable HTTPS release tarball"]
    if len(found) > 1:
        sections = ", ".join(sec for sec, _ in found)
        return None, None, [f"PIN-01: '{pkg_rel}' declares '{SITES_PKG_NAME}' in multiple sections ({sections})"]

    errors: list[str] = []
    ws_raw = read_repo_text(root, PNPM_WORKSPACE_REL.as_posix(), staged=staged)
    if ws_raw is not None:
        try:
            ws_doc = yaml.safe_load(ws_raw)
        except yaml.YAMLError:
            ws_doc = None
        if isinstance(ws_doc, dict):
            for ws_rel in ws_doc.get("packages") or ():
                sub_rel = f"{str(ws_rel).strip().strip('/')}/{PACKAGE_JSON_REL.name}"
                sub_raw = read_repo_text(root, sub_rel, staged=staged)
                if sub_raw is None:
                    continue
                try:
                    sub_pkg = json.loads(sub_raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(sub_pkg, dict):
                    continue
                for sec in ("dependencies", "devDependencies", "optionalDependencies"):
                    sub_deps = sub_pkg.get(sec)
                    if isinstance(sub_deps, dict) and SITES_PKG_NAME in sub_deps:
                        sub_spec = str(sub_deps[SITES_PKG_NAME]).strip()
                        if sub_spec != found[0][1]:
                            errors.append(
                                f"PIN-01: '{sub_rel}' pins '{SITES_PKG_NAME}' to '{sub_spec}', "
                                f"diverging from root '{pkg_rel}' ('{found[0][1]}')"
                            )
    return found[0][0], found[0][1], errors


def _validate_lockfile_pin(
    root: Path,
    *,
    section: str,
    tarball_url: str,
    expected_version: str,
    staged: bool,
) -> tuple[str | None, list[str]]:
    lock_rel = PNPM_LOCK_REL.as_posix()
    raw = read_repo_text(root, lock_rel, staged=staged)
    if raw is None:
        return None, [f"PIN-01: missing '{lock_rel}'"]
    if "entire://" in raw.lower():
        return None, [f"PIN-01: '{lock_rel}' contains forbidden entire:// reference"]
    try:
        lock = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return None, [f"PIN-01: invalid YAML in '{lock_rel}' ({exc})"]
    if not isinstance(lock, dict):
        return None, [f"PIN-01: '{lock_rel}' must be a YAML mapping"]

    errors: list[str] = []
    importers = lock.get("importers")
    root_imp = importers.get(".") if isinstance(importers, dict) else None
    sec_map = root_imp.get(section) if isinstance(root_imp, dict) else None
    imp_entry = sec_map.get(SITES_PKG_NAME) if isinstance(sec_map, dict) else None
    if not isinstance(imp_entry, dict):
        errors.append(f"PIN-01: '{lock_rel}' importers['.'].{section} is missing '{SITES_PKG_NAME}'")
    else:
        if str(imp_entry.get("specifier", "")).strip() != tarball_url:
            errors.append(
                f"PIN-01: '{lock_rel}' specifier for '{SITES_PKG_NAME}' does not match '{PACKAGE_JSON_REL.as_posix()}'"
            )
        if str(imp_entry.get("version", "")).strip() != tarball_url:
            errors.append(
                f"PIN-01: '{lock_rel}' resolved version for '{SITES_PKG_NAME}' must equal immutable URL '{tarball_url}'"
            )

    packages = lock.get("packages")
    pkg_key = f"{SITES_PKG_NAME}@{tarball_url}"
    pkg_entry = packages.get(pkg_key) if isinstance(packages, dict) else None
    if not isinstance(pkg_entry, dict):
        errors.append(f"PIN-01: '{lock_rel}' packages is missing locked tarball entry '{pkg_key}'")
        return None, errors

    resolution = pkg_entry.get("resolution")
    if not isinstance(resolution, dict):
        errors.append(f"PIN-01: '{lock_rel}' entry '{pkg_key}' is missing resolution metadata")
        return None, errors
    if str(resolution.get("tarball", "")).strip() != tarball_url:
        errors.append(f"PIN-01: '{lock_rel}' entry '{pkg_key}' resolution.tarball does not match '{tarball_url}'")
    integrity = str(resolution.get("integrity", "")).strip()
    if not _is_valid_sri_sha512(integrity):
        errors.append(
            f"PIN-01: '{lock_rel}' entry '{pkg_key}' must record a valid sha512 SRI integrity hash (got '{integrity}')"
        )
    locked_ver = str(pkg_entry.get("version", "")).strip()
    if locked_ver != expected_version:
        errors.append(
            f"PIN-01: '{lock_rel}' entry '{pkg_key}' version '{locked_ver}' differs from pinned tag version '{expected_version}'"
        )
    return (integrity if not errors else None), errors


def _validate_installed_sites_package(
    sites_pkg_dir: Path,
    *,
    expected_tag: str,
    expected_version: str,
    expected_sri: str,
    label: str,
) -> tuple[str | None, int | None, list[str]]:
    errors: list[str] = []
    if not sites_pkg_dir.is_dir():
        return (
            None,
            None,
            [
                f"PIN-01: installed '{SITES_PKG_NAME}' package missing at '{label}'; run 'pnpm install --frozen-lockfile'"
            ],
        )

    pkg_name = PACKAGE_JSON_REL.name
    pkg_path = sites_pkg_dir / pkg_name
    rel_path = sites_pkg_dir / "release.json"
    ver_path = sites_pkg_dir / "packages/contract/VERSION"
    if not pkg_path.is_file():
        errors.append(f"PIN-01: '{label}/{pkg_name}' is missing")
    else:
        try:
            pkg_doc = json.loads(pkg_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"PIN-01: '{label}/{pkg_name}' invalid JSON ({exc})")
        else:
            if pkg_doc.get("name") != SITES_PKG_NAME or pkg_doc.get("version") != expected_version:
                errors.append(
                    f"PIN-01: '{label}/{pkg_name}' reports {pkg_doc.get('name')}@{pkg_doc.get('version')}, "
                    f"expected {SITES_PKG_NAME}@{expected_version}"
                )

    if not rel_path.is_file():
        return None, None, [*errors, f"PIN-01: '{label}/release.json' is missing"]
    try:
        rel_doc = json.loads(rel_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, None, [*errors, f"PIN-01: '{label}/release.json' invalid JSON ({exc})"]
    if not isinstance(rel_doc, dict):
        return None, None, [*errors, f"PIN-01: '{label}/release.json' must be a JSON object"]

    if rel_doc.get("schema_version") != 1:
        errors.append(f"PIN-01: '{label}/release.json' schema_version must be 1")
    if rel_doc.get("tag") != expected_tag:
        errors.append(
            f"PIN-01: '{label}/release.json' tag '{rel_doc.get('tag')}' differs from pinned tag '{expected_tag}'"
        )
    commit_sha = str(rel_doc.get("commit_sha", "")).strip()
    if not SHA40_RE.match(commit_sha):
        errors.append(f"PIN-01: '{label}/release.json' has invalid commit_sha '{commit_sha}'")
    contract_ver = rel_doc.get("contract_version")
    if not isinstance(contract_ver, int) or isinstance(contract_ver, bool) or contract_ver < 1:
        errors.append(f"PIN-01: '{label}/release.json' contract_version must be a positive integer")
        contract_ver = None
    elif ver_path.is_file():
        file_ver = ver_path.read_text(encoding="utf-8").strip()
        if file_ver != str(contract_ver):
            errors.append(
                f"PIN-01: '{label}/release.json' contract_version ({contract_ver}) differs from "
                f"packages/contract/VERSION ('{file_ver}')"
            )

    if "tarball_sri_sha512" in rel_doc and str(rel_doc.get("tarball_sri_sha512", "")).strip() != expected_sri:
        errors.append(
            f"PIN-01: '{label}/release.json' tarball_sri_sha512 does not match '{PNPM_LOCK_REL.as_posix()}' integrity"
        )

    raw_plugins = rel_doc.get("plugins")
    if not isinstance(raw_plugins, list):
        errors.append(f"PIN-01: '{label}/release.json' field 'plugins' must be a list")
    else:
        for entry in raw_plugins:
            if not isinstance(entry, dict):
                errors.append(f"PIN-01: '{label}/release.json' contains malformed plugin entry")
                continue
            pid = str(entry.get("site_id") or entry.get("id") or entry.get("siteId") or "").strip()
            expected_sha = str(entry.get("manifest_sha256") or entry.get("plugin_json_sha256") or "").strip()
            manifest_rel = str(entry.get("manifest_path") or f"plugins/{pid}/plugin.json").strip()
            expected_rel = f"plugins/{pid}/plugin.json"
            if not pid or manifest_rel != expected_rel:
                errors.append(
                    f"PIN-01: '{label}/release.json' has invalid plugin manifest path '{manifest_rel}' for '{pid}'"
                )
                continue
            manifest_file = sites_pkg_dir / expected_rel
            if not manifest_file.is_file():
                errors.append(f"PIN-01: '{label}/release.json' references missing plugin manifest '{expected_rel}'")
                continue
            if expected_sha:
                actual_sha = hashlib.sha256(manifest_file.read_bytes()).hexdigest()
                if actual_sha != expected_sha:
                    errors.append(
                        f"PIN-01: '{label}/{expected_rel}' SHA-256 '{actual_sha}' differs from release.json '{expected_sha}'"
                    )
    return (commit_sha if SHA40_RE.match(commit_sha) else None), contract_ver, errors


def _parse_sha256sums(text: str, label: str) -> tuple[dict[str, str], list[str]]:
    mapping: dict[str, str] = {}
    errors: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped:
            continue
        parts = stripped.split()
        if len(parts) != 2 or not SHA64_RE.match(parts[0]):
            errors.append(f"PIN-01: {label}:{lineno}: malformed SHA256SUMS line")
            continue
        mapping[parts[1].lstrip("*")] = parts[0]
    return mapping, errors


def _validate_release_assets(
    *,
    release_json_bytes: bytes | None,
    sha256sums_text: str | None,
    expected_tag: str,
    expected_commit: str | None,
    expected_sri: str,
    label: str,
) -> list[str]:
    errors: list[str] = []
    expected_tarball = f"unpolar-sites-{expected_tag}.tgz"
    rel_doc: dict[str, Any] | None = None
    if release_json_bytes is not None:
        try:
            loaded = json.loads(release_json_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return [f"PIN-01: {label}/release.json invalid JSON ({exc})"]
        if not isinstance(loaded, dict):
            return [f"PIN-01: {label}/release.json must be a JSON object"]
        rel_doc = loaded
        if rel_doc.get("tag") != expected_tag:
            errors.append(f"PIN-01: {label}/release.json tag '{rel_doc.get('tag')}' != '{expected_tag}'")
        if expected_commit and str(rel_doc.get("commit_sha", "")).strip() != expected_commit:
            errors.append(
                f"PIN-01: {label}/release.json commit_sha '{rel_doc.get('commit_sha')}' != installed '{expected_commit}'"
            )
        if str(rel_doc.get("tarball", "")).strip() != expected_tarball:
            errors.append(f"PIN-01: {label}/release.json tarball '{rel_doc.get('tarball')}' != '{expected_tarball}'")
        if str(rel_doc.get("tarball_sri_sha512", "")).strip() != expected_sri:
            errors.append(
                f"PIN-01: {label}/release.json tarball_sri_sha512 does not match '{PNPM_LOCK_REL.as_posix()}' integrity"
            )
        tar_sha = str(rel_doc.get("tarball_sha256", "")).strip()
        if not SHA64_RE.match(tar_sha):
            errors.append(f"PIN-01: {label}/release.json has invalid tarball_sha256 '{tar_sha}'")

    if sha256sums_text is not None:
        sums, sum_errs = _parse_sha256sums(sha256sums_text, f"{label}/SHA256SUMS")
        errors.extend(sum_errs)
        if expected_tarball not in sums:
            errors.append(f"PIN-01: {label}/SHA256SUMS is missing digest for '{expected_tarball}'")
        elif rel_doc is not None and sums[expected_tarball] != str(rel_doc.get("tarball_sha256", "")).strip():
            errors.append(
                f"PIN-01: {label}/SHA256SUMS digest for '{expected_tarball}' differs from release.json tarball_sha256"
            )
        if release_json_bytes is not None:
            actual_rel_sha = hashlib.sha256(release_json_bytes).hexdigest()
            if "release.json" not in sums:
                errors.append(f"PIN-01: {label}/SHA256SUMS is missing digest for 'release.json'")
            elif sums["release.json"] != actual_rel_sha:
                errors.append(f"PIN-01: {label}/SHA256SUMS digest for 'release.json' differs from release.json bytes")
    return errors


def _verify_sites_repo_tag_on_main(
    sites_repo: Path,
    *,
    tag: str,
    expected_commit: str | None,
) -> list[str]:
    if not ((sites_repo / ".git").exists() or (sites_repo / "HEAD").is_file()):
        return [f"PIN-01: --sites-repo '{sites_repo}' is not a git repository"]
    tag_proc = subprocess.run(
        ["git", "-C", str(sites_repo), "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if tag_proc.returncode != 0:
        return [f"PIN-01: tag '{tag}' does not exist in unpolar-sites repository '{sites_repo}'"]
    tag_sha = tag_proc.stdout.strip()
    errors: list[str] = []
    if expected_commit and tag_sha != expected_commit:
        errors.append(
            f"PIN-01: unpolar-sites tag '{tag}' resolves to '{tag_sha}', differing from release.json '{expected_commit}'"
        )
    main_ref = None
    for candidate in ("refs/remotes/origin/main", "refs/heads/main"):
        chk = subprocess.run(
            ["git", "-C", str(sites_repo), "rev-parse", "--verify", "--quiet", candidate],
            capture_output=True,
            text=True,
            check=False,
        )
        if chk.returncode == 0:
            main_ref = candidate
            break
    if main_ref is None:
        errors.append(f"PIN-01: unpolar-sites repository '{sites_repo}' has no main branch to verify tag ancestry")
        return errors
    anc = subprocess.run(
        ["git", "-C", str(sites_repo), "merge-base", "--is-ancestor", tag_sha, main_ref],
        capture_output=True,
        text=True,
        check=False,
    )
    if anc.returncode != 0:
        errors.append(f"PIN-01: unpolar-sites tag '{tag}' ({tag_sha[:12]}) is not an ancestor of '{main_ref}'")
    return errors


def verify_remote_sites_release(
    *,
    tag: str,
    expected_commit: str | None,
    expected_sri: str,
    release_base_url: str | None = None,
    git_remote_url: str = SITES_GIT_REMOTE,
) -> list[str]:
    """Verify live GitHub Release release.json, SHA256SUMS, and tag ancestry on main (PIN-01)."""
    base_url = (release_base_url or f"{SITES_REPO_HTTPS}/releases/download/{tag}").rstrip("/")
    try:
        with urllib.request.urlopen(f"{base_url}/release.json", timeout=15) as resp:
            rel_bytes = resp.read()
        with urllib.request.urlopen(f"{base_url}/SHA256SUMS", timeout=15) as resp:
            sums_text = resp.read().decode("utf-8")
    except (urllib.error.URLError, OSError, UnicodeDecodeError) as exc:
        return [f"PIN-01: failed to fetch release metadata from {base_url} ({exc})"]

    errors = _validate_release_assets(
        release_json_bytes=rel_bytes,
        sha256sums_text=sums_text,
        expected_tag=tag,
        expected_commit=expected_commit,
        expected_sri=expected_sri,
        label=base_url,
    )
    with tempfile.TemporaryDirectory(prefix="unpolar-sites-pin-") as tmp:
        bare_dir = Path(tmp) / "unpolar-sites.git"
        clone_proc = subprocess.run(
            ["git", "clone", "--bare", "--filter=blob:none", git_remote_url, str(bare_dir)],
            capture_output=True,
            text=True,
            check=False,
        )
        if clone_proc.returncode != 0:
            clone_proc = subprocess.run(
                ["git", "clone", "--bare", git_remote_url, str(bare_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
        if clone_proc.returncode != 0:
            detail = (clone_proc.stderr or clone_proc.stdout).strip()
            errors.append(f"PIN-01: failed to inspect git history of '{git_remote_url}' ({detail})")
        else:
            errors.extend(_verify_sites_repo_tag_on_main(bare_dir, tag=tag, expected_commit=expected_commit))
    return errors


def _validate_decisionkit_pin(
    root: Path,
    *,
    staged: bool,
    inference_repo: Path | None = None,
    inference_release_json: Path | None = None,
    verify_remote: bool = False,
) -> tuple[DecisionKitPinSpec | None, list[str]]:
    """Validate DecisionKit (unpolar-inference) tag pin in the SwiftPM manifest and lockfile (MODEL-08, B1)."""
    resolved_raw = read_repo_text(root, PACKAGE_RESOLVED_REL, staged=staged)
    swift_raw = read_repo_text(root, PACKAGE_SWIFT_REL, staged=staged)
    if resolved_raw is None and swift_raw is None:
        return None, []
    if resolved_raw is None:
        return None, [f"MODEL-08: missing '{PACKAGE_RESOLVED_REL}' for DecisionKit pin"]

    try:
        resolved = json.loads(resolved_raw)
    except json.JSONDecodeError as exc:
        return None, [f"MODEL-08: '{PACKAGE_RESOLVED_REL}' invalid JSON ({exc})"]
    if not isinstance(resolved, dict) or not isinstance(resolved.get("pins"), list):
        return None, [f"MODEL-08: '{PACKAGE_RESOLVED_REL}' must be a JSON object with a 'pins' list"]

    dk_pins = [
        pin
        for pin in resolved["pins"]
        if isinstance(pin, dict)
        and (
            str(pin.get("identity", "")).strip().lower() in {DECISIONKIT_IDENTITY, "decisionkit"}
            or DECISIONKIT_IDENTITY in str(pin.get("location", "")).lower()
        )
    ]
    if not dk_pins:
        if swift_raw is not None and DECISIONKIT_IDENTITY in swift_raw.lower():
            return None, [f"MODEL-08: '{PACKAGE_RESOLVED_REL}' is missing DecisionKit ('{DECISIONKIT_IDENTITY}') pin"]
        return None, []
    if len(dk_pins) > 1:
        return None, [f"MODEL-08: '{PACKAGE_RESOLVED_REL}' declares multiple DecisionKit pins"]

    pin = dk_pins[0]
    identity = str(pin.get("identity", "")).strip()
    location = str(pin.get("location", "")).strip()
    state = pin.get("state") if isinstance(pin.get("state"), dict) else {}
    revision = str(state.get("revision", "")).strip()
    version = str(state.get("version") or "").strip()
    branch = str(state.get("branch") or "").strip()

    errors: list[str] = []
    if identity != DECISIONKIT_IDENTITY:
        errors.append(
            f"MODEL-08: DecisionKit pin in '{PACKAGE_RESOLVED_REL}' has identity '{identity}', "
            f"expected '{DECISIONKIT_IDENTITY}'"
        )
    if location != DECISIONKIT_GIT_REMOTE:
        errors.append(
            f"MODEL-08: DecisionKit pin '{DECISIONKIT_IDENTITY}' in '{PACKAGE_RESOLVED_REL}' must use "
            f"public HTTPS remote '{DECISIONKIT_GIT_REMOTE}' (got '{location}')"
        )
    if branch:
        errors.append(
            f"MODEL-08: DecisionKit pin '{DECISIONKIT_IDENTITY}' in '{PACKAGE_RESOLVED_REL}' uses mutable "
            f"branch '{branch}'; pin a qualified vMAJOR.MINOR.0 release tag"
        )
    if not SHA40_RE.match(revision):
        errors.append(
            f"MODEL-08: DecisionKit pin '{DECISIONKIT_IDENTITY}' in '{PACKAGE_RESOLVED_REL}' has invalid "
            f"revision '{revision}'"
        )
    ver_match = DECISIONKIT_VERSION_RE.match(version)
    if not version:
        errors.append(
            f"MODEL-08: DecisionKit pin '{DECISIONKIT_IDENTITY}' in '{PACKAGE_RESOLVED_REL}' is pinned at "
            f"untagged revision '{revision[:12] or 'missing'}' without a release tag version"
        )
    elif ver_match is None:
        errors.append(
            f"MODEL-08: DecisionKit pin '{DECISIONKIT_IDENTITY}' version '{version}' in '{PACKAGE_RESOLVED_REL}' "
            "must match qualified release tag MAJOR.MINOR.0"
        )

    if swift_raw is not None:
        if "entire://" in swift_raw.lower():
            errors.append(f"MODEL-08: '{PACKAGE_SWIFT_REL}' contains forbidden entire:// URI")
        exact_match = DECISIONKIT_PKG_SWIFT_EXACT_RE.search(swift_raw)
        if exact_match is None:
            if DECISIONKIT_PKG_SWIFT_ANY_RE.search(swift_raw):
                errors.append(
                    f"MODEL-08: '{PACKAGE_SWIFT_REL}' must pin DecisionKit ('{DECISIONKIT_IDENTITY}') "
                    'using exact: "MAJOR.MINOR.0" (not branch/revision/range)'
                )
            else:
                errors.append(f"MODEL-08: '{PACKAGE_SWIFT_REL}' is missing DecisionKit package dependency")
        else:
            swift_url = exact_match.group(1).strip()
            swift_ver = exact_match.group(2).strip()
            if swift_url != DECISIONKIT_GIT_REMOTE:
                errors.append(
                    f"MODEL-08: '{PACKAGE_SWIFT_REL}' DecisionKit URL '{swift_url}' must equal '{DECISIONKIT_GIT_REMOTE}'"
                )
            if version and swift_ver != version:
                errors.append(
                    f"MODEL-08: '{PACKAGE_SWIFT_REL}' DecisionKit exact version '{swift_ver}' differs from "
                    f"'{PACKAGE_RESOLVED_REL}' version '{version}'"
                )

    if errors or ver_match is None:
        return None, errors

    tag = f"v{version}"
    contract_ver = int(ver_match.group(1))
    spec = DecisionKitPinSpec(
        identity=identity,
        tag=tag,
        version=version,
        contract_version=contract_ver,
        location=location,
        revision=revision,
    )

    if inference_release_json is not None:
        errors.extend(_validate_decisionkit_release_json(inference_release_json, spec=spec))
    errors.extend(_validate_decisionkit_license_binding(root, spec=spec, staged=staged))
    if inference_repo is not None:
        errors.extend(_verify_decisionkit_repo_tag(inference_repo, spec=spec))
    if verify_remote and not errors:
        errors.extend(_verify_remote_decisionkit_release(spec=spec))
    return spec, errors


def _validate_decisionkit_license_binding(
    root: Path,
    *,
    spec: DecisionKitPinSpec,
    staged: bool,
) -> list[str]:
    """Verify DecisionKit tag -> commit revision binding against the pinned license ledger (MODEL-08)."""
    raw = read_repo_text(root, LICENSES_FILENAME, staged=staged)
    if raw is None:
        return [f"MODEL-08: missing '{LICENSES_FILENAME}' required to verify DecisionKit tag/revision binding"]
    try:
        doc = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return [f"MODEL-08: failed to parse '{LICENSES_FILENAME}' for DecisionKit binding ({exc})"]
    inputs = doc.get("inputs") if isinstance(doc, dict) else None
    if not isinstance(inputs, list):
        return [f"MODEL-08: '{LICENSES_FILENAME}' must define a list 'inputs' with '{DECISIONKIT_IDENTITY}' binding"]
    entry = next(
        (e for e in inputs if isinstance(e, dict) and str(e.get("id", "")).strip() == DECISIONKIT_IDENTITY),
        None,
    )
    if entry is None:
        return [f"MODEL-08: '{LICENSES_FILENAME}' is missing '{DECISIONKIT_IDENTITY}' tag/revision binding"]
    lic_tag = str(entry.get("tag", "")).strip()
    lic_rev = str(entry.get("revision", "")).strip()
    errors: list[str] = []
    if lic_tag != spec.tag:
        errors.append(
            f"MODEL-08: DecisionKit tag '{spec.tag}' in '{PACKAGE_RESOLVED_REL}' does not match "
            f"'{LICENSES_FILENAME}' tag '{lic_tag}'"
        )
    if lic_rev != spec.revision:
        errors.append(
            f"MODEL-08: DecisionKit revision '{spec.revision}' for tag '{spec.tag}' in '{PACKAGE_RESOLVED_REL}' "
            f"does not match pinned revision '{lic_rev}' in '{LICENSES_FILENAME}'"
        )
    return errors


def _validate_decisionkit_release_json(path: Path, *, spec: DecisionKitPinSpec) -> list[str]:
    if not path.is_file():
        return [f"MODEL-08: missing DecisionKit release metadata '{path}'"]
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"MODEL-08: DecisionKit release.json invalid JSON ({exc})"]
    if not isinstance(doc, dict):
        return ["MODEL-08: DecisionKit release.json must be a JSON object"]
    errors: list[str] = []
    if doc.get("tag") != spec.tag:
        errors.append(f"MODEL-08: DecisionKit release.json tag '{doc.get('tag')}' != '{spec.tag}'")
    if str(doc.get("source_commit", "")).strip() != spec.revision:
        errors.append(
            f"MODEL-08: DecisionKit release.json source_commit '{doc.get('source_commit')}' != '{spec.revision}'"
        )
    if doc.get("contract_version") != spec.contract_version:
        errors.append(
            f"MODEL-08: DecisionKit release.json contract_version '{doc.get('contract_version')}' != {spec.contract_version}"
        )
    return errors


def _verify_decisionkit_repo_tag(repo: Path, *, spec: DecisionKitPinSpec) -> list[str]:
    if not ((repo / ".git").exists() or (repo / "HEAD").is_file()):
        return [f"MODEL-08: --inference-repo '{repo}' is not a git repository"]
    tag_proc = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", f"refs/tags/{spec.tag}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if tag_proc.returncode != 0:
        return [f"MODEL-08: DecisionKit tag '{spec.tag}' does not exist in '{repo}'"]
    tag_sha = tag_proc.stdout.strip()
    errors: list[str] = []
    if tag_sha != spec.revision:
        errors.append(
            f"MODEL-08: DecisionKit tag '{spec.tag}' resolves to '{tag_sha}', differing from pinned '{spec.revision}'"
        )
    main_ref = None
    for candidate in ("refs/remotes/origin/main", "refs/heads/main"):
        chk = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", candidate],
            capture_output=True,
            text=True,
            check=False,
        )
        if chk.returncode == 0:
            main_ref = candidate
            break
    if main_ref is not None:
        anc = subprocess.run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor", tag_sha, main_ref],
            capture_output=True,
            text=True,
            check=False,
        )
        if anc.returncode != 0:
            errors.append(f"MODEL-08: DecisionKit tag '{spec.tag}' ({tag_sha[:12]}) is not an ancestor of '{main_ref}'")
    return errors


def _verify_remote_decisionkit_release(*, spec: DecisionKitPinSpec) -> list[str]:
    url = f"{DECISIONKIT_REPO_HTTPS}/releases/download/{spec.tag}/release.json"
    with tempfile.TemporaryDirectory(prefix="unpolar-dk-pin-") as tmp:
        rel_path = Path(tmp) / "release.json"
        try:
            with urllib.request.urlopen(url, timeout=15) as resp:
                rel_path.write_bytes(resp.read())
        except (urllib.error.URLError, OSError) as exc:
            return [f"MODEL-08: failed to fetch DecisionKit release.json from '{url}' ({exc})"]
        errors = _validate_decisionkit_release_json(rel_path, spec=spec)
        bare_dir = Path(tmp) / "unpolar-inference.git"
        clone_proc = subprocess.run(
            ["git", "clone", "--bare", "--filter=blob:none", DECISIONKIT_GIT_REMOTE, str(bare_dir)],
            capture_output=True,
            text=True,
            check=False,
        )
        if clone_proc.returncode != 0:
            clone_proc = subprocess.run(
                ["git", "clone", "--bare", DECISIONKIT_GIT_REMOTE, str(bare_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
        if clone_proc.returncode != 0:
            errors.append(f"MODEL-08: failed to inspect git history of '{DECISIONKIT_GIT_REMOTE}'")
        else:
            errors.extend(_verify_decisionkit_repo_tag(bare_dir, spec=spec))
        return errors


def check_pins(
    root: Path,
    *,
    staged: bool = False,
    sites_package_dir: Path | None = None,
    sites_repo: Path | None = None,
    release_json_path: Path | None = None,
    sha256sums_path: Path | None = None,
    inference_repo: Path | None = None,
    inference_release_json: Path | None = None,
    verify_remote: bool = False,
) -> PinCheckResult:
    """Verify PIN-01 and MODEL-08 external dependency pins (@unpolar/sites and DecisionKit)."""
    dk_pin, dk_errs = _validate_decisionkit_pin(
        root,
        staged=staged,
        inference_repo=inference_repo,
        inference_release_json=inference_release_json,
        verify_remote=verify_remote,
    )
    section, spec, pkg_errs = _extract_root_sites_spec(root, staged=staged)
    if pkg_errs or section is None or spec is None:
        return PinCheckResult(tuple([*pkg_errs, *dk_errs]), None, "", decision_kit_pin=dk_pin)

    tag, expected_version, url_errs = _validate_tarball_url(spec, PACKAGE_JSON_REL.as_posix())
    if url_errs or tag is None or expected_version is None:
        return PinCheckResult(tuple([*url_errs, *dk_errs]), None, "", decision_kit_pin=dk_pin)

    sri_sha512, lock_errs = _validate_lockfile_pin(
        root,
        section=section,
        tarball_url=spec,
        expected_version=expected_version,
        staged=staged,
    )
    if lock_errs or sri_sha512 is None:
        return PinCheckResult(tuple([*lock_errs, *dk_errs]), None, "", decision_kit_pin=dk_pin)

    errors: list[str] = list(dk_errs)
    installed_dir = sites_package_dir if sites_package_dir is not None else (root / SITES_INSTALLED_REL)
    installed_label = (
        installed_dir.relative_to(root).as_posix() if installed_dir.is_relative_to(root) else installed_dir.as_posix()
    )
    commit_sha: str | None = None
    contract_ver: int | None = None
    if not staged or installed_dir.is_dir():
        commit_sha, contract_ver, inst_errs = _validate_installed_sites_package(
            installed_dir,
            expected_tag=tag,
            expected_version=expected_version,
            expected_sri=sri_sha512,
            label=installed_label,
        )
        errors.extend(inst_errs)

    if release_json_path is not None or sha256sums_path is not None:
        rel_bytes = release_json_path.read_bytes() if release_json_path and release_json_path.is_file() else None
        if release_json_path is not None and rel_bytes is None:
            errors.append(f"PIN-01: missing release metadata file '{release_json_path}'")
        sums_text = (
            sha256sums_path.read_text(encoding="utf-8") if sha256sums_path and sha256sums_path.is_file() else None
        )
        if sha256sums_path is not None and sums_text is None:
            errors.append(f"PIN-01: missing SHA256SUMS file '{sha256sums_path}'")
        errors.extend(
            _validate_release_assets(
                release_json_bytes=rel_bytes,
                sha256sums_text=sums_text,
                expected_tag=tag,
                expected_commit=commit_sha,
                expected_sri=sri_sha512,
                label="release-assets",
            )
        )

    if sites_repo is not None:
        errors.extend(_verify_sites_repo_tag_on_main(sites_repo, tag=tag, expected_commit=commit_sha))

    if verify_remote and not errors:
        errors.extend(verify_remote_sites_release(tag=tag, expected_commit=commit_sha, expected_sri=sri_sha512))

    pin_spec = SitesPinSpec(
        tag=tag,
        version=expected_version,
        tarball_url=spec,
        sri_sha512=sri_sha512,
        commit_sha=commit_sha,
        contract_version=contract_ver,
    )
    if errors:
        return PinCheckResult(tuple(errors), pin_spec, "", decision_kit_pin=dk_pin)
    commit_part = f"@{commit_sha[:12]}" if commit_sha else ""
    dk_part = f", DecisionKit={dk_pin.tag}@{dk_pin.revision[:12]}" if dk_pin is not None else ""
    return PinCheckResult(
        (),
        pin_spec,
        f"PIN-01/MODEL-08: OK (@unpolar/sites={tag}{commit_part}, sri=sha512{dk_part})",
        decision_kit_pin=dk_pin,
    )


def configure_check_pins_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-pins`."""
    parser.add_argument("--staged", action="store_true", help="Inspect staged package manifest and lockfile")
    parser.add_argument("--sites-package-dir", type=Path, default=None, help="Override installed @unpolar/sites dir")
    parser.add_argument("--sites-repo", type=Path, default=None, help="Verify tag ancestry in local unpolar-sites repo")
    parser.add_argument("--release-json", type=Path, default=None, help="Verify against GitHub Release release.json")
    parser.add_argument("--sha256sums", type=Path, default=None, help="Verify against GitHub Release SHA256SUMS")
    parser.add_argument(
        "--inference-repo", type=Path, default=None, help="Verify DecisionKit tag ancestry in local unpolar-inference"
    )
    parser.add_argument(
        "--inference-release-json", type=Path, default=None, help="Verify DecisionKit against release.json"
    )
    parser.add_argument(
        "--verify-remote",
        action="store_true",
        help="Verify release metadata and main tag ancestry against GitHub over HTTPS",
    )


def run_check_pins_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-pins` from CLI arguments."""

    def _opt(raw: Path | None) -> Path | None:
        if raw is None:
            return None
        return raw if raw.is_absolute() else (root / raw)

    res = check_pins(
        root,
        staged=args.staged,
        sites_package_dir=_opt(args.sites_package_dir),
        sites_repo=_opt(args.sites_repo),
        release_json_path=_opt(args.release_json),
        sha256sums_path=_opt(args.sha256sums),
        inference_repo=_opt(args.inference_repo),
        inference_release_json=_opt(args.inference_release_json),
        verify_remote=args.verify_remote,
    )
    if not res.ok:
        for err in res.errors:
            print(err, file=sys.stderr)
        return 1
    print(res.summary)
    return 0
