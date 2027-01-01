"""Safari Web Extension bundle, PERF-04 byte-cap, manifest (B2/B4), and dependency (A1) verification (Task 019)."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

from .git_ops import list_index_files, read_staged_blobs_batch

BUDGETS_REL = Path("perf/budgets.yaml")
PACKAGE_JSON_REL = Path("package.json")
PNPM_LOCK_REL = Path("pnpm-lock.yaml")
PNPM_WORKSPACE_REL = Path("pnpm-workspace.yaml")
WEB_EXT_DIR_REL = Path("platform/web-extension")
WEB_EXT_DIST_REL = WEB_EXT_DIR_REL / "dist"
FIXTURE_WEB_EXT_DIST_REL = Path("build/web-extension-fixture")
FIXTURE_CATALOG_REL = WEB_EXT_DIR_REL / "test/fixtures/fixture-catalog.json"
FIXTURE_MANIFEST_REL = WEB_EXT_DIR_REL / "test/fixtures/manifest.fixture.json"
WEB_EXT_REPORT_REL = Path("build/web-extension")
BUILD_SCRIPT_REL = Path("tools/repo/web_extension_build.mjs")

FIXTURE_LOOPBACK_HOST = "127.0.0.1"
FIXTURE_LOOPBACK_PORT = 41973
FIXTURE_HOST_PERMISSION = f"http://{FIXTURE_LOOPBACK_HOST}/*"
FIXTURE_CANARY_SCRIPT = "fixture-canary.js"
FIXTURE_LOOPBACK_PATTERN_RE = re.compile(r"^http://127\.0\.0\.1/\*$")
FIXTURE_LEAK_HOST_RE = re.compile(r"(?:127\.0\.0\.1|localhost|0\.0\.0\.0|^http://)", re.IGNORECASE)
FIXTURE_RESOURCE_NAMES: frozenset[str] = frozenset(
    {
        FIXTURE_CANARY_SCRIPT,
        "fixture-catalog.json",
        "manifest.fixture.json",
    }
)
FIXTURE_CANARY_FORBIDDEN_PAGE_READ_RE = re.compile(
    r"\b(?:textContent|innerText|innerHTML|outerHTML|querySelector|querySelectorAll"
    r"|getElementById|getElementsBy\w+|cookie|sendNativeMessage"
    r"|runtime\.(?:sendMessage|connect|connectNative))\b"
)


class FixtureRouteMode(Enum):
    """Manifest and resource validation mode for production/Release vs Debug/Test fixture bundles."""

    RELEASE = "release"
    FIXTURE_TEST = "fixture-test"


REQUIRED_MANIFEST_PERMISSIONS: tuple[str, ...] = ("nativeMessaging", "scripting", "storage", "tabs")
REQUIRED_OPTIONAL_HOST_PERMISSIONS: tuple[str, ...] = ("https://*/*",)
REQUIRED_ENTRY_SCRIPTS: tuple[str, ...] = ("background.js", "popup.js", "content.js", "content-imported.js")
REQUIRED_LOCALE_CODES: tuple[str, ...] = ("en", "pl")
MSG_PLACEHOLDER_RE = re.compile(r"__MSG_([A-Za-z0-9_@]+)__")
HTML_LOCAL_REF_RE = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
REMOTE_URL_RE = re.compile(r"""(?:https?://|//)[^\s"'<>)]+""", re.IGNORECASE)
DYNAMIC_LOAD_RE = re.compile(
    r"\b(?:importScripts|fetch|XMLHttpRequest|WebSocket|sendBeacon|eval)\s*\("
    r"|\bnew\s+Function\b"
    r"|\bscripting\s*\.\s*executeScript\b"
    r"|\bimport\s*\("
    r"|\bURL\s*\.\s*createObjectURL\b"
)
UNPINNED_VERSION_RE = re.compile(r"^(?:[\^~*<>]|latest\b|next\b|workspace:(?!\*$))", re.IGNORECASE)

FORBIDDEN_WORKSPACE_PACKAGES: dict[str, str] = {
    "react": "UI/component framework",
    "react-dom": "UI/component framework",
    "vue": "UI/component framework",
    "svelte": "UI/component framework",
    "solid-js": "UI/component framework",
    "preact": "UI/component framework",
    "@angular/core": "UI/component framework",
    "lit": "UI/component framework",
    "alpinejs": "UI/component framework",
    "jquery": "UI/component framework",
    "puppeteer": "scraper",
    "playwright": "scraper",
    "@playwright/test": "scraper",
    "cheerio": "scraper",
    "jsdom": "scraper",
    "selenium-webdriver": "scraper",
    "crawlee": "scraper",
    "axios": "scraper/HTTP client",
    "@huggingface/transformers": "model client",
    "@xenova/transformers": "model client",
    "onnxruntime-web": "model client",
    "onnxruntime-node": "model client",
    "@tensorflow/tfjs": "model client",
    "openai": "model client",
    "@anthropic-ai/sdk": "model client",
    "langchain": "model client",
}


@dataclass(frozen=True)
class WebExtensionCheckResult:
    """Structured result for PERF-04, B2, B4, and A1 web-extension verification."""

    errors: tuple[str, ...]
    summary: str
    report_path: Path | None = None

    @property
    def ok(self) -> bool:
        """Return True when zero errors were recorded."""
        return not self.errors


def _read_text(root: Path, rel_path: str, *, staged: bool) -> str | None:
    if staged:
        raw = read_staged_blobs_batch(root, [rel_path]).get(rel_path)
        return raw.decode("utf-8", errors="replace") if raw is not None else None
    target = root / rel_path
    return target.read_text(encoding="utf-8", errors="replace") if target.is_file() else None


def _load_catalog_doc(root: Path, *, staged: bool = False) -> tuple[dict[str, Any] | None, list[str]]:
    raw = _read_text(root, "shared/contracts/sites/catalog.json", staged=staged)
    if raw is None:
        return {"schema": 1, "sites": []}, []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"SITE-01: shared/contracts/sites/catalog.json invalid JSON ({exc})"]
    if not isinstance(parsed, dict) or not isinstance(parsed.get("sites"), list):
        return None, ["SITE-01: shared/contracts/sites/catalog.json must be an object with a 'sites' list"]
    return parsed, []


def load_perf_04_caps(
    root: Path,
    *,
    staged: bool = False,
    site_ids: tuple[str, ...] = (),
) -> tuple[dict[str, int] | None, list[str]]:
    """Load PERF-04 script bundle byte caps from perf/budgets.yaml via PyYAML."""
    raw = _read_text(root, BUDGETS_REL.as_posix(), staged=staged)
    if raw is None:
        return None, [f"PERF-04: missing '{BUDGETS_REL.as_posix()}'"]
    try:
        parsed = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return None, [f"PERF-04: failed to parse '{BUDGETS_REL.as_posix()}' ({exc})"]
    if not isinstance(parsed, dict):
        return None, [f"PERF-04: '{BUDGETS_REL.as_posix()}' must be a YAML mapping"]
    caps_raw = parsed.get("extension_bundle_bytes")
    if not isinstance(caps_raw, dict):
        return None, [f"PERF-04: '{BUDGETS_REL.as_posix()}' is missing 'extension_bundle_bytes' caps"]

    required_entries = (*REQUIRED_ENTRY_SCRIPTS, *(f"content-{site_id}.js" for site_id in site_ids))
    caps: dict[str, int] = {}
    errors: list[str] = []
    for entry in required_entries:
        val = caps_raw.get(entry)
        if not isinstance(val, int) or isinstance(val, bool) or val <= 0:
            errors.append(f"PERF-04: extension_bundle_bytes.{entry} must be a positive integer byte cap")
        else:
            caps[entry] = val
    return (caps, []) if not errors else (None, errors)


def check_workspace_dependencies(root: Path, *, staged: bool = False) -> list[str]:
    """Verify A1: every workspace dependency is exact-pinned in pnpm-lock.yaml with zero forbidden categories."""
    pkg_text = _read_text(root, PACKAGE_JSON_REL.as_posix(), staged=staged)
    lock_text = _read_text(root, PNPM_LOCK_REL.as_posix(), staged=staged)
    ws_text = _read_text(root, PNPM_WORKSPACE_REL.as_posix(), staged=staged)

    errors: list[str] = []
    if pkg_text is None:
        return [f"PKG-01: missing root '{PACKAGE_JSON_REL.as_posix()}'"]
    if lock_text is None:
        return [f"PKG-01: missing root '{PNPM_LOCK_REL.as_posix()}'"]
    if ws_text is None:
        return [f"PKG-01: missing root '{PNPM_WORKSPACE_REL.as_posix()}'"]

    try:
        root_pkg = json.loads(pkg_text)
    except json.JSONDecodeError as exc:
        return [f"PKG-01: invalid JSON in '{PACKAGE_JSON_REL.as_posix()}' ({exc})"]
    try:
        lock_doc = yaml.safe_load(lock_text)
    except yaml.YAMLError as exc:
        return [f"PKG-01: invalid YAML in '{PNPM_LOCK_REL.as_posix()}' ({exc})"]
    try:
        ws_doc = yaml.safe_load(ws_text)
    except yaml.YAMLError as exc:
        return [f"PKG-01: invalid YAML in '{PNPM_WORKSPACE_REL.as_posix()}' ({exc})"]

    if not isinstance(root_pkg, dict) or not isinstance(lock_doc, dict) or not isinstance(ws_doc, dict):
        return ["PKG-01: package.json, pnpm-lock.yaml, and pnpm-workspace.yaml must parse as mappings"]

    importers = lock_doc.get("importers")
    if not isinstance(importers, dict):
        return [f"PKG-01: '{PNPM_LOCK_REL.as_posix()}' is missing 'importers' mapping"]

    ws_paths = [str(p).strip().strip("/") for p in (ws_doc.get("packages") or []) if str(p).strip()]
    pkg_docs: list[tuple[str, str, dict[str, Any]]] = [(".", PACKAGE_JSON_REL.as_posix(), root_pkg)]
    for ws_rel in ws_paths:
        rel_pkg = f"{ws_rel}/package.json"
        raw = _read_text(root, rel_pkg, staged=staged)
        if raw is None:
            errors.append(f"PKG-01: workspace package missing '{rel_pkg}'")
            continue
        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"PKG-01: invalid JSON in '{rel_pkg}' ({exc})")
            continue
        if isinstance(loaded, dict):
            pkg_docs.append((ws_rel, rel_pkg, loaded))

    for importer_key, rel_pkg, pkg_doc in pkg_docs:
        locked_imp = importers.get(importer_key)
        if not isinstance(locked_imp, dict):
            errors.append(f"PKG-01: '{rel_pkg}' importer '{importer_key}' is missing from '{PNPM_LOCK_REL.as_posix()}'")
            continue
        for section in ("dependencies", "devDependencies", "optionalDependencies"):
            deps = pkg_doc.get(section)
            if not isinstance(deps, dict):
                continue
            locked_sec = locked_imp.get(section) if isinstance(locked_imp.get(section), dict) else {}
            for dep_name, raw_spec in sorted(deps.items()):
                name = str(dep_name).strip()
                spec = str(raw_spec).strip()
                norm = name.lower()
                if norm in FORBIDDEN_WORKSPACE_PACKAGES:
                    errors.append(
                        f"REL-01: {rel_pkg}: forbidden workspace dependency '{name}' "
                        f"({FORBIDDEN_WORKSPACE_PACKAGES[norm]} not allowed in R1 extension workspace)"
                    )
                if UNPINNED_VERSION_RE.match(spec):
                    errors.append(
                        f"PKG-01: {rel_pkg}: dependency '{name}' must use an exact version pin (got '{spec}')"
                    )
                if name not in locked_sec:
                    errors.append(
                        f"PKG-01: {rel_pkg}: dependency '{name}' is not pinned in '{PNPM_LOCK_REL.as_posix()}'"
                    )
                elif isinstance(locked_sec[name], dict) and str(locked_sec[name].get("specifier", "")) != spec:
                    errors.append(
                        f"PKG-01: {rel_pkg}: dependency '{name}' specifier '{spec}' differs from "
                        f"'{PNPM_LOCK_REL.as_posix()}' ('{locked_sec[name].get('specifier')}')"
                    )

    # Also scan locked transitive package keys for forbidden UI/scraper/model-client packages.
    locked_pkgs = lock_doc.get("packages")
    if isinstance(locked_pkgs, dict):
        for pkg_key in sorted(locked_pkgs):
            key_str = str(pkg_key)
            pkg_name = key_str.rsplit("@", 1)[0] if "@" in key_str[1:] else key_str
            if pkg_name.lower() in FORBIDDEN_WORKSPACE_PACKAGES:
                errors.append(
                    f"REL-01: {PNPM_LOCK_REL.as_posix()}: forbidden dependency '{pkg_name}' "
                    f"({FORBIDDEN_WORKSPACE_PACKAGES[pkg_name.lower()]}) present in lockfile"
                )
    return errors


def _validate_release_hosts_and_scripts(
    manifest: dict[str, Any],
    declared: set[str],
    label: str,
    *,
    catalog_doc: dict[str, Any] | None = None,
) -> list[str]:
    errors: list[str] = []
    allowed_hosts: set[str] | None = None
    expected_scripts: set[str] | None = None
    if catalog_doc is not None:
        sites = catalog_doc.get("sites") or ()
        allowed_hosts = {
            str(match["pattern"])
            for site in sites
            if isinstance(site, dict)
            for match in site.get("matches") or ()
            if isinstance(match, dict) and isinstance(match.get("pattern"), str)
        }
        expected_scripts = {
            f"content-{site['siteId']}.js"
            for site in sites
            if isinstance(site, dict) and isinstance(site.get("siteId"), str)
        }

    is_empty_catalog = allowed_hosts is not None and not allowed_hosts

    if "host_permissions" in manifest:
        raw_hosts = manifest.get("host_permissions")
        host_items = raw_hosts if isinstance(raw_hosts, list) else [raw_hosts]
        for host in host_items:
            host_str = str(host)
            if host_str == "<all_urls>" or host_str in ("*://*/*", "https://*/*", "http://*/*"):
                errors.append(f"SITE-01: {label}: forbidden broad host permission '{host_str}'")
            elif FIXTURE_LEAK_HOST_RE.search(host_str):
                errors.append(f"SITE-01/REL-01: {label}: leaked fixture host permission '{host_str}' in Release")
            elif is_empty_catalog:
                errors.append(
                    f"SITE-01: {label}: empty-catalog manifest must not declare host_permissions '{host_str}'"
                )
            elif allowed_hosts is not None and host_str not in allowed_hosts:
                errors.append(f"SITE-01: {label}: undeclared host permission '{host_str}' outside site catalog")
            elif not host_str.startswith("https://"):
                errors.append(f"SITE-01: {label}: non-https host permission '{host_str}' forbidden in Release")
        if not host_items:
            errors.append(f"SITE-01: {label}: empty host_permissions list is invalid")
    elif allowed_hosts:
        errors.append(f"SITE-01: {label}: populated catalog manifest missing required host_permissions")

    if "content_scripts" in manifest:
        raw_scripts = manifest.get("content_scripts")
        script_items = raw_scripts if isinstance(raw_scripts, list) else [raw_scripts]
        seen_scripts: set[str] = set()
        for entry in script_items:
            if not isinstance(entry, dict):
                errors.append(f"SITE-01: {label}: content_scripts entry must be an object")
                continue
            for match_pat in entry.get("matches") or ():
                pat_str = str(match_pat)
                if FIXTURE_LEAK_HOST_RE.search(pat_str) or pat_str == "<all_urls>":
                    errors.append(
                        f"SITE-01/REL-01: {label}: leaked fixture content_scripts match '{pat_str}' in Release"
                    )
                elif allowed_hosts is not None and pat_str not in allowed_hosts:
                    errors.append(f"SITE-01: {label}: content_scripts match '{pat_str}' outside site catalog")
                elif not pat_str.startswith("https://"):
                    errors.append(f"SITE-01: {label}: non-https content_scripts match '{pat_str}' forbidden in Release")
            for js_file in entry.get("js") or ():
                js_str = str(js_file).strip()
                if js_str in FIXTURE_RESOURCE_NAMES or "fixture" in js_str.lower():
                    errors.append(f"SITE-01/REL-01: {label}: leaked fixture script resource '{js_str}' in Release")
                elif not js_str or js_str.startswith("/") or ".." in js_str.split("/") or REMOTE_URL_RE.match(js_str):
                    errors.append(f"SITE-01: {label}: invalid content_scripts js entry '{js_str}'")
                else:
                    declared.add(js_str)
                    seen_scripts.add(js_str)
        if is_empty_catalog:
            errors.append(f"SITE-01: {label}: empty-catalog manifest must not declare site content_scripts")
        elif expected_scripts is not None and seen_scripts != expected_scripts:
            errors.append(
                f"SITE-01: {label}: content_scripts js entries {sorted(seen_scripts)} differ from "
                f"catalog entries {sorted(expected_scripts)}"
            )
    elif expected_scripts:
        errors.append(f"SITE-01: {label}: populated catalog manifest missing required content_scripts")
    return errors


def _validate_fixture_hosts_and_scripts(
    manifest: dict[str, Any],
    declared: set[str],
    label: str,
) -> list[str]:
    errors: list[str] = []
    raw_hosts = manifest.get("host_permissions")
    if not isinstance(raw_hosts, list) or not raw_hosts:
        errors.append(f"SITE-01: {label}: fixture test manifest must declare loopback host_permissions")
        return errors
    allowed_hosts: list[str] = []
    for raw in raw_hosts:
        host_str = str(raw)
        if host_str == "<all_urls>":
            errors.append(f"SITE-01: {label}: fixture test manifest must not request '<all_urls>'")
            continue
        if FIXTURE_LOOPBACK_PATTERN_RE.match(host_str) is None:
            errors.append(
                f"SITE-01: {label}: fixture test manifest requests disallowed host '{host_str}' "
                f"(only isolated loopback '{FIXTURE_HOST_PERMISSION}' without a port is valid in WebExtension manifests)"
            )
            continue
        allowed_hosts.append(host_str)

    raw_scripts = manifest.get("content_scripts")
    if not isinstance(raw_scripts, list) or not raw_scripts or not isinstance(raw_scripts[0], dict):
        errors.append(f"SITE-01: {label}: fixture test manifest must declare a fixture content_scripts entry")
        return errors
    cs_entry = raw_scripts[0]
    cs_matches = cs_entry.get("matches")
    if not isinstance(cs_matches, list) or not cs_matches or any(str(m) not in allowed_hosts for m in cs_matches):
        errors.append(
            f"SITE-01: {label}: fixture content_scripts.matches must match only declared loopback host_permissions "
            f"(got {cs_matches!r})"
        )
    cs_js = cs_entry.get("js")
    if cs_js != ["content.js", FIXTURE_CANARY_SCRIPT]:
        errors.append(
            f"SITE-01: {label}: fixture content_scripts.js must equal ['content.js', '{FIXTURE_CANARY_SCRIPT}'] "
            f"(got {cs_js!r})"
        )
    else:
        declared.add(FIXTURE_CANARY_SCRIPT)
    for extra in raw_scripts[1:]:
        if not isinstance(extra, dict):
            errors.append(f"SITE-01: {label}: malformed extra fixture content_scripts entry")
            continue
        ex_matches = extra.get("matches")
        ex_js = extra.get("js")
        if (
            not isinstance(ex_matches, list)
            or len(ex_matches) != 1
            or not isinstance(ex_js, list)
            or len(ex_js) != 1
            or not isinstance(ex_matches[0], str)
            or not isinstance(ex_js[0], str)
        ):
            errors.append(f"SITE-01: {label}: invalid extra fixture content_scripts entry {extra!r}")
            continue
        script_name = ex_js[0]
        if not (script_name.startswith("content-") and script_name.endswith(".js")):
            errors.append(f"SITE-01: {label}: unexpected fixture script '{script_name}'")
            continue
        site_id = script_name[len("content-") : -len(".js")]
        expected_match = f"http://{FIXTURE_LOOPBACK_HOST}/fixture-045a/{site_id}/*"
        if ex_matches[0] != expected_match:
            errors.append(
                f"SITE-01: {label}: fixture site script '{script_name}' must match '{expected_match}' "
                f"(got {ex_matches[0]!r})"
            )
        else:
            declared.add(script_name)
    return errors


def _collect_manifest_declared_resources(
    manifest: dict[str, Any],
    label: str,
    *,
    mode: FixtureRouteMode = FixtureRouteMode.RELEASE,
    catalog_doc: dict[str, Any] | None = None,
) -> tuple[set[str], list[str]]:
    declared: set[str] = {"manifest.json", *REQUIRED_ENTRY_SCRIPTS}
    errors: list[str] = []

    if manifest.get("manifest_version") != 3:
        errors.append(f"SITE-01: {label}: manifest_version must be 3")
    if manifest.get("default_locale") != "en":
        errors.append(f"SITE-01: {label}: default_locale must be 'en'")
    if list(manifest.get("permissions") or []) != list(REQUIRED_MANIFEST_PERMISSIONS):
        errors.append(
            f"SITE-01: {label}: permissions must equal {list(REQUIRED_MANIFEST_PERMISSIONS)} "
            f"(got {manifest.get('permissions')!r})"
        )
    if mode is FixtureRouteMode.RELEASE:
        if list(manifest.get("optional_host_permissions") or []) != list(REQUIRED_OPTIONAL_HOST_PERMISSIONS):
            errors.append(
                f"SITE-01/SITE-02: {label}: optional_host_permissions must equal "
                f"{list(REQUIRED_OPTIONAL_HOST_PERMISSIONS)} (ADR-0098; got {manifest.get('optional_host_permissions')!r})"
            )
        errors.extend(_validate_release_hosts_and_scripts(manifest, declared, label, catalog_doc=catalog_doc))
    else:
        if "optional_host_permissions" in manifest:
            errors.append(f"SITE-01: {label}: fixture manifest must not declare optional_host_permissions")
        errors.extend(_validate_fixture_hosts_and_scripts(manifest, declared, label))

    bg = manifest.get("background")
    if bg != {"scripts": ["background.js"], "persistent": False}:
        errors.append(
            f"SITE-01: {label}: background must be {{'scripts': ['background.js'], 'persistent': False}} (got {bg!r})"
        )

    def _collect_icon_map(field: str, mapping: Any) -> None:
        if not isinstance(mapping, dict) or not mapping:
            errors.append(f"SITE-01: {label}: manifest must declare non-empty '{field}'")
            return
        for size_key, icon_rel in sorted(mapping.items()):
            if not isinstance(icon_rel, str) or not icon_rel.strip():
                errors.append(f"SITE-01: {label}: {field}.{size_key} must be a non-empty relative path")
            else:
                declared.add(icon_rel.strip())

    _collect_icon_map("icons", manifest.get("icons"))

    action = manifest.get("action")
    if not isinstance(action, dict):
        errors.append(f"SITE-01: {label}: manifest must declare 'action'")
    else:
        popup = action.get("default_popup")
        if popup != "popup.html":
            errors.append(f"SITE-01: {label}: action.default_popup must be 'popup.html' (got {popup!r})")
        else:
            declared.add("popup.html")
        _collect_icon_map("action.default_icon", action.get("default_icon"))

    for code in REQUIRED_LOCALE_CODES:
        declared.add(f"_locales/{code}/messages.json")
    return declared, errors


def _audit_locales_and_html(
    ext_dir: Path,
    manifest: dict[str, Any],
    declared: set[str],
    label: str,
) -> list[str]:
    errors: list[str] = []
    manifest_text = json.dumps(manifest)
    referenced_msgs = set(MSG_PLACEHOLDER_RE.findall(manifest_text))

    locale_keys: dict[str, set[str]] = {}
    for code in REQUIRED_LOCALE_CODES:
        loc_rel = f"_locales/{code}/messages.json"
        loc_path = ext_dir / loc_rel
        if not loc_path.is_file():
            errors.append(f"SITE-01: {label}: missing required localization '{loc_rel}'")
            continue
        try:
            loc_doc = json.loads(loc_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"SITE-01: {label}: invalid JSON in '{loc_rel}' ({exc})")
            continue
        if not isinstance(loc_doc, dict) or not loc_doc:
            errors.append(f"SITE-01: {label}: '{loc_rel}' must be a non-empty JSON object")
            continue
        keys: set[str] = set()
        for key, entry in loc_doc.items():
            if not isinstance(entry, dict) or not isinstance(entry.get("message"), str) or not entry["message"].strip():
                errors.append(f"SITE-01: {label}: '{loc_rel}' key '{key}' missing non-empty message")
            else:
                keys.add(str(key))
        locale_keys[code] = keys
        missing_msgs = sorted(referenced_msgs - keys)
        if missing_msgs:
            errors.append(f"SITE-01: {label}: '{loc_rel}' missing manifest __MSG__ keys: {missing_msgs}")

    if len(locale_keys) == len(REQUIRED_LOCALE_CODES) and locale_keys["en"] != locale_keys["pl"]:
        errors.append(
            f"SITE-01: {label}: _locales/en and _locales/pl keys diverge "
            f"(en-only={sorted(locale_keys['en'] - locale_keys['pl'])}, "
            f"pl-only={sorted(locale_keys['pl'] - locale_keys['en'])})"
        )

    popup_html = ext_dir / "popup.html"
    if popup_html.is_file():
        html_text = popup_html.read_text(encoding="utf-8", errors="replace")
        for ref in HTML_LOCAL_REF_RE.findall(html_text):
            if REMOTE_URL_RE.match(ref) or ref.startswith(("data:", "javascript:")):
                errors.append(f"SITE-01: {label}/popup.html: forbidden remote or inline resource reference '{ref}'")
            else:
                declared.add(ref.lstrip("./"))
        if "<script" in html_text.lower() and re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html_text, re.IGNORECASE):
            errors.append(f"SITE-01: {label}/popup.html: inline <script> tag is forbidden in MV3")
    return errors


def audit_fixture_catalog(root: Path, *, staged: bool = False) -> list[str]:
    """Verify test-only fixture catalog stays isolated to 127.0.0.1:41973 and synthetic-only."""
    rel = FIXTURE_CATALOG_REL.as_posix()
    raw = _read_text(root, rel, staged=staged)
    if raw is None:
        return [f"SITE-01: missing test fixture catalog '{rel}'"]
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        return [f"SITE-01: invalid JSON in '{rel}' ({exc})"]
    if not isinstance(doc, dict):
        return [f"SITE-01: '{rel}' must be a JSON object"]
    errors: list[str] = []
    if doc.get("testOnly") is not True or doc.get("syntheticOnly") is not True:
        errors.append(f"SITE-01: '{rel}' must set testOnly=true and syntheticOnly=true")
    endpoint = doc.get("endpoint")
    if (
        not isinstance(endpoint, dict)
        or endpoint.get("scheme") != "http"
        or endpoint.get("host") != FIXTURE_LOOPBACK_HOST
        or endpoint.get("defaultPort") != FIXTURE_LOOPBACK_PORT
    ):
        errors.append(
            f"SITE-01: '{rel}' endpoint must lock scheme='http', host='{FIXTURE_LOOPBACK_HOST}', "
            f"defaultPort={FIXTURE_LOOPBACK_PORT}"
        )
    sites = doc.get("sites")
    if not isinstance(sites, list) or len(sites) != 1 or not isinstance(sites[0], dict):
        errors.append(f"SITE-01: '{rel}' must declare exactly one synthetic fixture site")
    else:
        site = sites[0]
        if site.get("matches") != [FIXTURE_HOST_PERMISSION]:
            errors.append(f"SITE-01: '{rel}' site matches must equal ['{FIXTURE_HOST_PERMISSION}']")
        if site.get("testOnly") is not True or site.get("syntheticOnly") is not True:
            errors.append(f"SITE-01: '{rel}' fixture site must declare testOnly=true and syntheticOnly=true")
    return errors


def audit_built_extension_dir(
    ext_dir: Path,
    *,
    label: str = "platform/web-extension/dist",
    ignore_files: frozenset[str] = frozenset(),
    ignore_prefixes: tuple[str, ...] = (),
    mode: FixtureRouteMode = FixtureRouteMode.RELEASE,
    catalog_doc: dict[str, Any] | None = None,
) -> list[str]:
    """Verify SITE-01/REL-01 invariants over a built or signed extension resource directory."""
    if not ext_dir.is_dir():
        return [f"SITE-01: extension resource directory missing: '{label}'"]
    manifest_path = ext_dir / "manifest.json"
    if not manifest_path.is_file():
        return [f"SITE-01: missing manifest.json in '{label}'"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"SITE-01: invalid manifest.json in '{label}' ({exc})"]
    if not isinstance(manifest, dict):
        return [f"SITE-01: manifest.json in '{label}' must be a JSON object"]

    declared, errors = _collect_manifest_declared_resources(manifest, label, mode=mode, catalog_doc=catalog_doc)
    errors.extend(_audit_locales_and_html(ext_dir, manifest, declared, label))

    actual_files = {
        rel
        for p in ext_dir.rglob("*")
        if p.is_file()
        and (rel := p.relative_to(ext_dir).as_posix()) not in ignore_files
        and not rel.startswith(ignore_prefixes)
    }
    missing = sorted(declared - actual_files)
    undeclared = sorted(actual_files - declared)
    if missing:
        errors.append(f"SITE-01: {label}: declared extension resource(s) missing: {missing}")
    for rel in undeclared:
        base_name = Path(rel).name
        if mode is FixtureRouteMode.RELEASE and (base_name in FIXTURE_RESOURCE_NAMES or "fixture" in rel.lower()):
            errors.append(f"SITE-01/REL-01: {label}: leaked fixture resource '{rel}' forbidden in Release")
        else:
            errors.append(f"SITE-01: {label}: undeclared file(s) present in extension bundle: ['{rel}']")

    effective_catalog_doc = catalog_doc
    if effective_catalog_doc is None and mode is FixtureRouteMode.FIXTURE_TEST:
        default_cat = Path(__file__).resolve().parents[2] / "shared/contracts/sites/catalog.json"
        if default_cat.is_file():
            try:
                loaded_default = json.loads(default_cat.read_text(encoding="utf-8"))
                if isinstance(loaded_default, dict):
                    effective_catalog_doc = loaded_default
            except (OSError, json.JSONDecodeError):
                pass

    allowed_patterns = [str(h) for h in (manifest.get("host_permissions") or ()) if str(h).startswith("https://")]
    allowed_patterns.extend(
        m["pattern"]
        for site in (effective_catalog_doc or {}).get("sites") or ()
        if isinstance(site, dict)
        for m in site.get("matches") or ()
        if isinstance(m, dict) and isinstance(m.get("pattern"), str) and m["pattern"].startswith("https://")
    )
    allowed_bundle_urls: set[str] = set()
    for pat in allowed_patterns:
        allowed_bundle_urls.add(pat)
        allowed_bundle_urls.add(pat.rstrip("*"))
        origin_part = pat.split("/", 3)[:3]
        if len(origin_part) == 3:
            allowed_bundle_urls.add("/".join(origin_part))

    for rel in sorted(actual_files):
        if not rel.endswith((".js", ".html", ".css", ".json")):
            continue
        text = (ext_dir / rel).read_text(encoding="utf-8", errors="replace")
        if rel.endswith((".js", ".html")):
            for match in REMOTE_URL_RE.finditer(text):
                url_str = match.group(0)
                if rel.endswith(".js") and url_str in allowed_bundle_urls:
                    continue
                errors.append(f"SITE-01: {label}/{rel}: forbidden remote URL '{url_str}'")
        if rel.endswith(".js"):
            dyn = DYNAMIC_LOAD_RE.search(text)
            if dyn is not None:
                errors.append(f"SITE-01: {label}/{rel}: forbidden runtime download/eval call '{dyn.group(0)}'")
        if mode is FixtureRouteMode.FIXTURE_TEST and rel == FIXTURE_CANARY_SCRIPT:
            read_hit = FIXTURE_CANARY_FORBIDDEN_PAGE_READ_RE.search(text)
            if read_hit is not None:
                errors.append(
                    f"SITE-01: {label}/{rel}: inert fixture canary must not read page DOM or send native messages "
                    f"(found '{read_hit.group(0)}')"
                )
    return errors


IOS_APPEX_NON_WEB_FILES: frozenset[str] = frozenset(
    {
        "Info.plist",
        "DecisionKit_BasalRuntime.bundle/Info.plist",
        "DecisionKit_BasalRuntime.bundle/PrivacyInfo.xcprivacy",
        "PkgInfo",
        "PrivacyInfo.xcprivacy",
        "UnpolarSafariExtension",
        "UnpolarSafariExtension.debug.dylib",
        "UnpolarSafariExtension.entitlements",
        "__preview.dylib",
        "embedded.mobileprovision",
    }
)
IOS_APPEX_NON_WEB_PREFIXES: tuple[str, ...] = (
    "_CodeSignature/",
    "SC_Info/",
    "DecisionKit_BasalRuntime.bundle/_CodeSignature/",
)
MACOS_APPEX_NON_WEB_FILES: frozenset[str] = frozenset(
    {
        "DecisionKit_BasalRuntime.bundle/Contents/Info.plist",
        "DecisionKit_BasalRuntime.bundle/Contents/Resources/PrivacyInfo.xcprivacy",
        "PrivacyInfo.xcprivacy",
    }
)


def audit_apple_appex_web_extension(
    ext_bundle: Path,
    *,
    platform: str,
    label: str,
    mode: FixtureRouteMode = FixtureRouteMode.RELEASE,
    app_bundle: Path | None = None,
) -> list[str]:
    """Audit built web-extension resources embedded inside a signed iOS or macOS .appex bundle."""
    errors: list[str] = []
    effective_catalog: dict[str, Any] | None = None
    if app_bundle is not None:
        cat_file = (
            app_bundle / "Contents" / "Resources" / "catalog.json"
            if platform == "macos"
            else app_bundle / "catalog.json"
        )
        if not cat_file.is_file():
            errors.append(f"APPLE-01: missing bundled site catalog.json in {platform} Unpolar.app")
        else:
            try:
                loaded_cat = json.loads(cat_file.read_text(encoding="utf-8"))
                if isinstance(loaded_cat, dict):
                    effective_catalog = loaded_cat
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"APPLE-01: invalid bundled site catalog.json in {platform} Unpolar.app ({exc})")
    if platform == "macos":
        errors.extend(
            audit_built_extension_dir(
                ext_bundle / "Contents" / "Resources",
                label=f"{label}/Contents/Resources",
                ignore_files=MACOS_APPEX_NON_WEB_FILES,
                mode=mode,
                catalog_doc=effective_catalog,
            )
        )
        return errors
    errors.extend(
        audit_built_extension_dir(
            ext_bundle,
            label=label,
            ignore_files=IOS_APPEX_NON_WEB_FILES,
            ignore_prefixes=IOS_APPEX_NON_WEB_PREFIXES,
            mode=mode,
            catalog_doc=effective_catalog,
        )
    )
    return errors


STAGED_BUILD_PREFIXES: tuple[str, ...] = (
    "platform/web-extension/",
    "features/content-filtering/ts/",
    "shared/contracts/ts/",
    "shared/contracts/sites/",
    "shared/tokens/",
)
STAGED_BUILD_EXACT_FILES: frozenset[str] = frozenset(
    {
        BUILD_SCRIPT_REL.as_posix(),
        PACKAGE_JSON_REL.as_posix(),
        PNPM_LOCK_REL.as_posix(),
        PNPM_WORKSPACE_REL.as_posix(),
        "tsconfig.base.json",
        "tsconfig.json",
    }
)


def _materialize_staged_build_root(root: Path, staged_dir: Path) -> Path:
    """Materialize staged git-index blobs required to build the web extension."""
    staged_rels = sorted(
        rel
        for rel in list_index_files(root)
        if rel in STAGED_BUILD_EXACT_FILES or rel.startswith(STAGED_BUILD_PREFIXES)
    )
    blobs = read_staged_blobs_batch(root, staged_rels)
    for rel, raw in blobs.items():
        dst = staged_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(raw)
    node_modules = root / "node_modules"
    if node_modules.exists():
        (staged_dir / "node_modules").symlink_to(node_modules)
    return staged_dir


def build_and_check_web_extension(
    root: Path,
    *,
    out_dir: Path | None = None,
    report_dir: Path | None = None,
    staged: bool = False,
) -> WebExtensionCheckResult:
    """Build production and Debug fixture bundles, enforce PERF-04 caps, and verify SITE-01/REL-01 invariants."""
    errors: list[str] = []
    errors.extend(check_workspace_dependencies(root, staged=staged))
    errors.extend(audit_fixture_catalog(root, staged=staged))
    catalog_doc, cat_errs = _load_catalog_doc(root, staged=staged)
    errors.extend(cat_errs)
    site_ids = (
        tuple(
            str(s["siteId"]).strip()
            for s in catalog_doc["sites"]
            if isinstance(s, dict) and isinstance(s.get("siteId"), str) and str(s["siteId"]).strip()
        )
        if catalog_doc is not None
        else ()
    )
    caps, cap_errs = load_perf_04_caps(root, staged=staged, site_ids=site_ids)
    errors.extend(cap_errs)
    if errors or caps is None:
        return WebExtensionCheckResult(tuple(errors), "")

    if shutil.which("node") is None:
        return WebExtensionCheckResult(("PERF-04: missing required tool 'node' to build web extension",), "")

    with ExitStack() as stack:
        if staged:
            staged_root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="unpolar-webext-staged-")))
            build_root = _materialize_staged_build_root(root, staged_root / "repo")
            dist_path = out_dir or (staged_root / "dist")
            fix_path = staged_root / "dist-fixture"
            rep_path = report_dir or (staged_root / "report")
        else:
            build_root = root
            dist_path = out_dir or (root / WEB_EXT_DIST_REL)
            fix_path = (out_dir.parent / "dist-fixture") if out_dir is not None else (root / FIXTURE_WEB_EXT_DIST_REL)
            rep_path = report_dir or (root / WEB_EXT_REPORT_REL)

        proc = subprocess.run(
            [
                "node",
                str(build_root / BUILD_SCRIPT_REL),
                "--root",
                str(build_root),
                "--out-dir",
                str(dist_path),
                "--fixture-out-dir",
                str(fix_path),
                "--report-dir",
                str(rep_path),
                "--caps-json",
                json.dumps(caps, sort_keys=True),
            ],
            cwd=build_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            detail = "\n".join(part.strip() for part in (proc.stdout, proc.stderr) if part.strip())
            return WebExtensionCheckResult(
                (detail or f"PERF-04: web-extension build failed (exit {proc.returncode})",), ""
            )

        size_report_file = rep_path / "size-report.json"
        entries = json.loads(size_report_file.read_text(encoding="utf-8")).get("entries", {})

        errors.extend(
            audit_built_extension_dir(
                dist_path,
                label=WEB_EXT_DIST_REL.as_posix(),
                mode=FixtureRouteMode.RELEASE,
                catalog_doc=catalog_doc,
            )
        )
        errors.extend(
            audit_built_extension_dir(
                fix_path,
                label=FIXTURE_WEB_EXT_DIST_REL.as_posix(),
                mode=FixtureRouteMode.FIXTURE_TEST,
            )
        )
        if errors:
            return WebExtensionCheckResult(
                tuple(errors), "", None if staged and report_dir is None else size_report_file
            )

        reported_entries = (*REQUIRED_ENTRY_SCRIPTS, *(f"content-{sid}.js" for sid in site_ids))
        parts = [f"{name}={entries[name]['bytes']}B/{caps[name]}B" for name in reported_entries]
        return WebExtensionCheckResult(
            (),
            f"PERF-04/SITE-01: OK ({', '.join(parts)}, fixture=isolated-loopback, css=postcss, deps=pinned)",
            None if staged and report_dir is None else size_report_file,
        )


def configure_web_extension_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-web-extension`."""
    parser.add_argument("--staged", action="store_true", help="Inspect staged manifests/budgets/lockfiles")
    parser.add_argument("--out-dir", type=Path, default=None, help="Override extension bundle output directory")
    parser.add_argument("--report-dir", type=Path, default=None, help="Override metafile/size-report output directory")


def run_web_extension_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-web-extension` from CLI arguments."""
    out_dir = root / args.out_dir if args.out_dir is not None else None
    rep_dir = root / args.report_dir if args.report_dir is not None else None
    result = build_and_check_web_extension(root, out_dir=out_dir, report_dir=rep_dir, staged=args.staged)
    if not result.ok:
        for err in result.errors:
            print(err, file=sys.stderr)
        return 1
    print(result.summary)
    return 0
