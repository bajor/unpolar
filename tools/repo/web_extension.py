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
WEB_EXT_REPORT_REL = Path("build/web-extension")
BUILD_SCRIPT_REL = Path("tools/repo/web_extension_build.mjs")

REQUIRED_MANIFEST_PERMISSIONS: tuple[str, ...] = ("nativeMessaging", "storage", "tabs")
REQUIRED_ENTRY_SCRIPTS: tuple[str, ...] = ("background.js", "popup.js", "content.js")
REQUIRED_LOCALE_CODES: tuple[str, ...] = ("en", "pl")
MSG_PLACEHOLDER_RE = re.compile(r"__MSG_([A-Za-z0-9_@]+)__")
HTML_LOCAL_REF_RE = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
REMOTE_URL_RE = re.compile(r"""(?:https?://|//)[^\s"'<>)]+""", re.IGNORECASE)
DYNAMIC_LOAD_RE = re.compile(
    r"\b(?:importScripts|fetch|XMLHttpRequest|WebSocket|sendBeacon|eval)\s*\(|\bnew\s+Function\b"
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


def load_perf_04_caps(root: Path, *, staged: bool = False) -> tuple[dict[str, int] | None, list[str]]:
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

    caps: dict[str, int] = {}
    errors: list[str] = []
    for entry in REQUIRED_ENTRY_SCRIPTS:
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


def _collect_manifest_declared_resources(manifest: dict[str, Any], label: str) -> tuple[set[str], list[str]]:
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
    if "host_permissions" in manifest:
        errors.append(f"SITE-01: {label}: empty-catalog manifest must not declare host_permissions")
    if "optional_host_permissions" in manifest:
        errors.append(f"SITE-01: {label}: R1 manifest must not declare optional_host_permissions (ADR-0064)")
    if "content_scripts" in manifest:
        errors.append(f"SITE-01: {label}: empty-catalog manifest must not declare site content_scripts")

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


def audit_built_extension_dir(
    ext_dir: Path,
    *,
    label: str = "platform/web-extension/dist",
    ignore_files: frozenset[str] = frozenset(),
    ignore_prefixes: tuple[str, ...] = (),
) -> list[str]:
    """Verify B2 & B4 over a built or signed extension resource directory."""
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

    declared, errors = _collect_manifest_declared_resources(manifest, label)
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
    if undeclared:
        errors.append(f"SITE-01: {label}: undeclared file(s) present in extension bundle: {undeclared}")

    for rel in sorted(actual_files):
        if not rel.endswith((".js", ".html", ".css", ".json")):
            continue
        text = (ext_dir / rel).read_text(encoding="utf-8", errors="replace")
        if rel.endswith((".js", ".html")):
            for match in REMOTE_URL_RE.finditer(text):
                errors.append(f"SITE-01: {label}/{rel}: forbidden remote URL '{match.group(0)}'")
        if rel.endswith(".js"):
            dyn = DYNAMIC_LOAD_RE.search(text)
            if dyn is not None:
                errors.append(f"SITE-01: {label}/{rel}: forbidden runtime download/eval call '{dyn.group(0)}'")
    return errors


IOS_APPEX_NON_WEB_FILES: frozenset[str] = frozenset(
    {
        "Info.plist",
        "PkgInfo",
        "PrivacyInfo.xcprivacy",
        "UnpolarSafariExtension",
        "UnpolarSafariExtension.debug.dylib",
        "UnpolarSafariExtension.entitlements",
        "__preview.dylib",
        "embedded.mobileprovision",
    }
)
IOS_APPEX_NON_WEB_PREFIXES: tuple[str, ...] = ("_CodeSignature/", "SC_Info/")
MACOS_APPEX_NON_WEB_FILES: frozenset[str] = frozenset({"PrivacyInfo.xcprivacy"})


def audit_apple_appex_web_extension(ext_bundle: Path, *, platform: str, label: str) -> list[str]:
    """Audit built web-extension resources embedded inside a signed iOS or macOS .appex bundle."""
    if platform == "macos":
        return audit_built_extension_dir(
            ext_bundle / "Contents" / "Resources",
            label=f"{label}/Contents/Resources",
            ignore_files=MACOS_APPEX_NON_WEB_FILES,
        )
    return audit_built_extension_dir(
        ext_bundle,
        label=label,
        ignore_files=IOS_APPEX_NON_WEB_FILES,
        ignore_prefixes=IOS_APPEX_NON_WEB_PREFIXES,
    )


STAGED_BUILD_PREFIXES: tuple[str, ...] = (
    "platform/web-extension/",
    "shared/contracts/ts/",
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
    """Build the extension bundle, enforce PERF-04 caps, and verify B2/B4/A1 invariants."""
    errors: list[str] = []
    errors.extend(check_workspace_dependencies(root, staged=staged))
    caps, cap_errs = load_perf_04_caps(root, staged=staged)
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
            rep_path = report_dir or (staged_root / "report")
        else:
            build_root = root
            dist_path = out_dir or (root / WEB_EXT_DIST_REL)
            rep_path = report_dir or (root / WEB_EXT_REPORT_REL)

        proc = subprocess.run(
            [
                "node",
                str(build_root / BUILD_SCRIPT_REL),
                "--root",
                str(build_root),
                "--out-dir",
                str(dist_path),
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

        errors.extend(audit_built_extension_dir(dist_path, label=WEB_EXT_DIST_REL.as_posix()))
        if errors:
            return WebExtensionCheckResult(
                tuple(errors), "", None if staged and report_dir is None else size_report_file
            )

        parts = [f"{name}={entries[name]['bytes']}B/{caps[name]}B" for name in REQUIRED_ENTRY_SCRIPTS]
        return WebExtensionCheckResult(
            (),
            f"PERF-04/SITE-01: OK ({', '.join(parts)}, css=postcss, deps=pinned)",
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
