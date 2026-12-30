#!/usr/bin/env python3
"""Verify R1 scope boundaries, read-only architecture lock, and core invariants in unpolar."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

LOCK_FILENAME = "architecture.lock.json"
TARGET_ARCH_DIR = "docs/architecture"
MODULES_YAML = "modules.yaml"
FORBIDDEN_SITES_PREFIX = "features/content-filtering/sites"
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")

EXCLUDED_DIR_PREFIXES: tuple[str, ...] = (
    ".git/",
    ".venv/",
    ".build/",
    ".swiftpm/",
    "node_modules/",
    "build/",
    "docs/",
    ".agents/",
    ".claude/",
    ".entire/",
    ".github/",
    ".githooks/",
    "tools/repo/",
)
LINT_EXCLUDED_DIR_PREFIXES: tuple[str, ...] = (
    ".git/",
    ".venv/",
    ".build/",
    ".swiftpm/",
    "node_modules/",
    "build/",
    "docs/",
    ".agents/skills/",
    ".claude/",
    ".entire/",
)

C_STYLE_CODE_EXTS: frozenset[str] = frozenset(
    {".swift", ".m", ".mm", ".h", ".c", ".cpp", ".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs"}
)
APP_CODE_EXTS: frozenset[str] = frozenset({".swift", ".m", ".mm", ".h", ".c", ".cpp"})
TS_JS_EXTS: frozenset[str] = frozenset({".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs"})
MANIFEST_EXTS: frozenset[str] = frozenset(
    {".entitlements", ".plist", ".json", ".yml", ".yaml", ".xcconfig", ".pbxproj"}
)
PIN_MANIFEST_NAMES: frozenset[str] = frozenset({"package.json", "pnpm-lock.yaml", "Package.swift", "Package.resolved"})
FORBIDDEN_R1_MODULE_IDS: frozenset[str] = frozenset({"feedback-collection", "device-sync", "training-export"})
TEST_DIR_SEGMENTS: frozenset[str] = frozenset({"tests", "test", "__tests__"})
TEST_FILE_SUFFIXES: tuple[str, ...] = (
    "tests.swift",
    ".test.ts",
    ".test.tsx",
    ".spec.ts",
    ".spec.tsx",
    ".test.js",
    ".spec.js",
)


@dataclass(frozen=True)
class ScopeRule:
    """One lexical R1 boundary rule applied to tracked first-party files."""

    rule_id: str
    label: str
    pattern: re.Pattern[str]
    exts: frozenset[str] | None = None


R1_FORBIDDEN_GLOBAL_RULES: tuple[ScopeRule, ...] = (
    ScopeRule(
        rule_id="R1-SCOPE/CloudKit",
        label="CloudKit (ADR-0063)",
        pattern=re.compile(r"\bCloudKit\b|com\.apple\.developer\.icloud-(?:services|container-identifiers)"),
    ),
    ScopeRule(
        rule_id="R1-SCOPE/CKContainer",
        label="CKContainer (ADR-0063)",
        pattern=re.compile(r"\bCKContainer\b"),
    ),
    ScopeRule(
        rule_id="R1-SCOPE/StoreKit",
        label="StoreKit (ADR-0058)",
        pattern=re.compile(r"\bStoreKit\b"),
    ),
    ScopeRule(
        rule_id="R1-SCOPE/NLTagger",
        label="NLTagger in app code (ADR-0055)",
        pattern=re.compile(r"\bNLTagger\b"),
        exts=APP_CODE_EXTS,
    ),
    ScopeRule(
        rule_id="R1-SCOPE/<all_urls>",
        label="<all_urls> broad host permission (SITE-01)",
        pattern=re.compile(r"<all_urls>"),
    ),
    ScopeRule(
        rule_id="R1-SCOPE/App-Prefs",
        label="App-Prefs: private URL",
        pattern=re.compile(r"App-Prefs:", re.IGNORECASE),
    ),
    ScopeRule(
        rule_id="R1-SCOPE/SQLITE_OPEN_WAL",
        label="SQLITE_OPEN_WAL (ADR-0064; R1 uses atomic revision files)",
        pattern=re.compile(r"\bSQLITE_OPEN_WAL\b|journal_mode\s*=\s*WAL", re.IGNORECASE),
    ),
)

R1_FORBIDDEN_APPEX_RULES: tuple[ScopeRule, ...] = (
    ScopeRule(
        rule_id="R1-SCOPE/MetricKit-appex",
        label="MetricKit in .appex / extension target (ADR-0064)",
        pattern=re.compile(r"\bMetricKit\b"),
    ),
)

DEV_01_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ProcessInfo.physicalMemory", re.compile(r"\.physicalMemory\b")),
    ("os_proc_available_memory", re.compile(r"\bos_proc_available_memory\b")),
    (
        "sysctl device/chip/RAM probe",
        re.compile(
            r"\b(?:hw\.(?:machine|model|memsize|chip|product)|machdep\.cpu\.brand_string"
            r"|HW_MEMSIZE|HW_MODEL|HW_MACHINE)\b"
        ),
    ),
    ("utsname", re.compile(r"\butsname\b")),
    ("UIDevice.model", re.compile(r"\bUIDevice\.current\.(?:localized)?[Mm]odel\b")),
    ("navigator.deviceMemory", re.compile(r"\bnavigator\.deviceMemory\b")),
)

C_TOKEN_RE = re.compile(
    r"(?P<line_comment>//[^\n]*)"
    r"|(?P<block_comment>/\*[\s\S]*?\*/)"
    r'|(?P<string>"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`)'
)
PROB_TERM = r"(?:\b\w*prob(?:ability|abilities|s)?\b|\bhiding_?sum\b|\bhide_?prob\b)"
THRESH_TERM = r"\b\w*threshold\w*\b"
# ponytail: Line-oriented FILTER-01 pre-push guard; SwiftLint/ESLint AST rules in 010 cover multi-line expressions.
CMP_OP = r"(?:>=|<=|==|!=|(?<![-=])>(?!=)|<(?!=))"
GENERIC_TYPE_ARG_RE = re.compile(r"(\b[A-Z]\w*)<(?:(?![&|]{2})[^<>;=])*>")
GENERIC_TYPE_PARAM_RE = re.compile(r"(\w)<[A-Z]\w*(?:\s*:\s*[\w.]+)?(?:\s*,\s*[A-Z]\w*(?:\s*:\s*[\w.]+)?)*>")
FILTER_CMP_RE = re.compile(
    rf"(?:{PROB_TERM}[^\n;]*{CMP_OP}[^\n;]*{THRESH_TERM}"
    rf"|{THRESH_TERM}[^\n;]*{CMP_OP}[^\n;]*{PROB_TERM})",
    re.IGNORECASE,
)
COVERS_FUNC_RE = re.compile(r"\bfunc\s+covers\s*\(")
ENTIRE_URI_RE = re.compile(r"entire://", re.IGNORECASE)
PY_SUPPRESSION_RE = re.compile(r"#\s*(?:noqa|type:\s*ignore|pyright:\s*ignore)\b", re.IGNORECASE)
SWIFT_SUPPRESSION_RE = re.compile(r"\bswiftlint:disable\b", re.IGNORECASE)
ESLINT_SUPPRESSION_RE = re.compile(r"\beslint-disable(?:-next-line|-line)?\b", re.IGNORECASE)


def _run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)


def _list_repo_entries(repo_root: Path) -> list[str]:
    """List tracked and untracked non-ignored paths including symlinks."""
    proc = _run_cmd(
        cmd=["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=repo_root,
    )
    if proc.returncode == 0:
        candidates = [item for item in proc.stdout.split("\x00") if item]
        return sorted(rel for rel in set(candidates) if (repo_root / rel).exists() or (repo_root / rel).is_symlink())
    return sorted(
        path.relative_to(repo_root).as_posix()
        for path in repo_root.rglob("*")
        if (path.is_file() or path.is_symlink()) and ".git" not in path.parts
    )


def _list_repo_files(repo_root: Path) -> list[str]:
    return [
        rel
        for rel in _list_repo_entries(repo_root=repo_root)
        if (repo_root / rel).is_file() and not (repo_root / rel).is_symlink()
    ]


def _strip_c_comments(text: str) -> tuple[str, list[tuple[int, str]]]:
    """Return (code_without_comments_preserving_lines, [(lineno, comment_text), ...])."""
    comments: list[tuple[int, str]] = []

    def _replace(match: re.Match[str]) -> str:
        if match.lastgroup == "string":
            return match.group(0)
        lineno = text.count("\n", 0, match.start()) + 1
        token = match.group(0)
        comments.append((lineno, token))
        return "\n" * token.count("\n")

    return C_TOKEN_RE.sub(_replace, text), comments


def _is_excluded(rel_path: str, prefixes: tuple[str, ...]) -> bool:
    return any(rel_path.startswith(prefix) for prefix in prefixes)


def _is_first_party_target(rel_path: str) -> bool:
    if _is_excluded(rel_path, EXCLUDED_DIR_PREFIXES):
        return False
    suffix = Path(rel_path).suffix.lower()
    return suffix in C_STYLE_CODE_EXTS or suffix in MANIFEST_EXTS or suffix == ".py"


@dataclass(frozen=True)
class ProjectYmlTargets:
    """Parsed application and app-extension source roots from XcodeGen project.yml."""

    appex_sources: tuple[str, ...]
    app_sources: tuple[str, ...]
    unparsed_appex_targets: tuple[str, ...]


INVALID_YAML_PATH_CHARS = frozenset("{}[]:*")


def _normalize_yaml_source_path(raw: str) -> str | None:
    cleaned = raw.strip().strip("\"'")
    if not cleaned or any(ch in INVALID_YAML_PATH_CHARS for ch in cleaned):
        return None
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    cleaned = cleaned.rstrip("/")
    return cleaned or None


def _parse_inline_yaml_sources(rhs: str) -> tuple[list[str], bool]:
    if not rhs.startswith("["):
        norm = _normalize_yaml_source_path(rhs)
        return ([norm], True) if norm is not None else ([], False)
    if not rhs.endswith("]"):
        return [], False
    inner = rhs[1:-1].strip()
    if not inner:
        return [], False
    norms = [_normalize_yaml_source_path(raw) for raw in inner.split(",")]
    if any(norm is None for norm in norms):
        return [], False
    return [norm for norm in norms if norm is not None], True


def _parse_block_source_line(
    indent: int,
    stripped: str,
    target: dict[str, Any],
) -> None:
    list_indent: int | None = target["source_list_indent"]
    if list_indent is None:
        list_indent = indent
        target["source_list_indent"] = list_indent
    if indent == list_indent and stripped.startswith("-"):
        rest = stripped[1:].strip()
        if not rest:
            return
        value = rest.split(":", 1)[1].strip() if rest.startswith("path:") else rest
        norm = _normalize_yaml_source_path(value)
        if norm is None:
            target["invalid"] = True
        else:
            target["sources"].append(norm)
        return
    if indent == list_indent + 2 and stripped.startswith("path:"):
        norm = _normalize_yaml_source_path(stripped.split(":", 1)[1].strip())
        if norm is None:
            target["invalid"] = True
        else:
            target["sources"].append(norm)


def _finalize_target_block(
    target: dict[str, Any] | None,
    appex_sources: list[str],
    app_sources: list[str],
    unparsed_appex: list[str],
) -> None:
    if target is None:
        return
    target_type = target["type"]
    sources: list[str] = target["sources"]
    if target_type == "app-extension":
        if target["invalid"] or not sources:
            unparsed_appex.append(target["name"])
        else:
            appex_sources.extend(sources)
    elif target_type == "application" and not target["invalid"]:
        app_sources.extend(sources)


def _extract_project_yml_targets(repo_root: Path) -> ProjectYmlTargets:
    """Parse `type: app-extension` and `type: application` targets from project.yml (stdlib only)."""
    project_yml = repo_root / "project.yml"
    if not project_yml.is_file():
        return ProjectYmlTargets(appex_sources=(), app_sources=(), unparsed_appex_targets=())
    # ponytail: Parses XcodeGen target `sources` directly; once task 017 adds root Package.swift
    # dependencies, extend this parser to resolve SwiftPM package products linked by app-extension targets.
    return _collect_project_yml_targets(project_yml.read_text(encoding="utf-8", errors="replace"))


def _step_target_field(
    indent: int,
    stripped: str,
    key_indent: int,
    in_sources: bool,
    target: dict[str, Any],
) -> bool:
    if indent > key_indent:
        if in_sources:
            _parse_block_source_line(indent, stripped, target)
        return in_sources
    if indent != key_indent:
        return False
    if stripped.startswith("type:"):
        target["type"] = stripped.split(":", 1)[1].strip().strip("\"'")
        return False
    if not stripped.startswith("sources:"):
        return False
    rhs = stripped.split(":", 1)[1].strip()
    if not rhs:
        target["source_list_indent"] = None
        return True
    parsed, ok = _parse_inline_yaml_sources(rhs)
    if ok:
        target["sources"].extend(parsed)
    else:
        target["invalid"] = True
    return False


def _extract_target_section_lines(text: str) -> list[tuple[int, str]]:
    lines: list[tuple[int, str]] = []
    in_targets = False
    for raw_line in text.splitlines():
        clean = raw_line.split("#", 1)[0].rstrip()
        if not clean.strip():
            continue
        indent = len(clean) - len(clean.lstrip())
        stripped = clean.strip()
        if indent == 0:
            in_targets = stripped == "targets:"
            continue
        if in_targets:
            lines.append((indent, stripped))
    return lines


def _new_target_block(name: str) -> dict[str, Any]:
    return {"name": name, "type": "", "sources": [], "invalid": False, "source_list_indent": None}


def _start_target_block(stripped: str, unparsed_appex: list[str]) -> dict[str, Any] | None:
    name, rhs = stripped.split(":", 1)
    target_name = name.strip().strip("\"'")
    if rhs.strip():
        if "app-extension" in rhs:
            unparsed_appex.append(target_name)
        return None
    return _new_target_block(target_name)


def _collect_project_yml_targets(text: str) -> ProjectYmlTargets:
    appex_sources: list[str] = []
    app_sources: list[str] = []
    unparsed_appex: list[str] = []
    section = _extract_target_section_lines(text)
    if not section:
        return ProjectYmlTargets(appex_sources=(), app_sources=(), unparsed_appex_targets=())
    target_indent = section[0][0]
    key_indent: int | None = None
    in_sources = False
    current: dict[str, Any] | None = None

    for indent, stripped in section:
        if indent == target_indent and ":" in stripped:
            _finalize_target_block(current, appex_sources, app_sources, unparsed_appex)
            current = _start_target_block(stripped, unparsed_appex)
            key_indent, in_sources = None, False
            continue
        if current is None:
            continue
        key_indent = indent if key_indent is None else key_indent
        in_sources = _step_target_field(indent, stripped, key_indent, in_sources, current)

    _finalize_target_block(current, appex_sources, app_sources, unparsed_appex)
    return ProjectYmlTargets(
        appex_sources=tuple(appex_sources),
        app_sources=tuple(app_sources),
        unparsed_appex_targets=tuple(unparsed_appex),
    )


def _matches_prefix(rel_path: str, prefixes: tuple[str, ...]) -> bool:
    return any(rel_path == prefix or rel_path.startswith(f"{prefix}/") for prefix in prefixes)


def _is_appex_path(
    rel_path: str,
    appex_source_prefixes: tuple[str, ...] = (),
    app_source_prefixes: tuple[str, ...] = (),
) -> bool:
    if _matches_prefix(rel_path=rel_path, prefixes=appex_source_prefixes):
        return True
    if _matches_prefix(rel_path=rel_path, prefixes=app_source_prefixes):
        return False
    parts = PurePosixPath(rel_path).parts
    lowered_parts = [part.lower() for part in parts]
    if any(part.endswith(".appex") for part in lowered_parts):
        return True
    if appex_source_prefixes:
        return False
    dir_parts = lowered_parts[:-1]
    if rel_path.startswith("platform/apple/") and any(
        "extension" in part and part != "extensions" for part in dir_parts[2:]
    ):
        return True
    lowered_name = lowered_parts[-1] if lowered_parts else ""
    return any(marker in lowered_name for marker in ("safariwebextension", "webextensionhandler", "extensionhandler"))


def _is_test_source(rel_path: str) -> bool:
    parts = [part.lower() for part in PurePosixPath(rel_path).parts]
    if any(part in TEST_DIR_SEGMENTS for part in parts):
        return True
    name = parts[-1] if parts else ""
    return any(name.endswith(suffix) for suffix in TEST_FILE_SUFFIXES)


def _parse_modules_yaml_summary(path: Path) -> tuple[str | None, str | None, list[dict[str, Any]]]:
    """Parse minimal R1 scope fields from modules.yaml using stdlib only."""
    target_tier: str | None = None
    target_release: str | None = None
    modules: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    in_languages_list = False

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = raw_line.split("#", 1)[0].strip()
        if not stripped:
            continue
        if stripped.startswith("target_tier:"):
            target_tier = stripped.split(":", 1)[1].strip().strip("\"'")
            in_languages_list = False
        elif stripped.startswith("target_release:"):
            target_release = stripped.split(":", 1)[1].strip().strip("\"'")
            in_languages_list = False
        elif stripped.startswith("- id:"):
            current = {"id": stripped.split(":", 1)[1].strip().strip("\"'"), "release": "", "languages": []}
            modules.append(current)
            in_languages_list = False
        elif current is not None:
            in_languages_list = _update_module_entry(current, stripped, in_languages_list)
    return target_tier, target_release, modules


def _update_module_entry(current: dict[str, Any], stripped: str, in_languages_list: bool) -> bool:
    if stripped.startswith("release:"):
        current["release"] = stripped.split(":", 1)[1].strip().strip("\"'")
        return False
    if stripped.startswith("languages:"):
        rhs = stripped.split(":", 1)[1].strip()
        if rhs.startswith("[") and rhs.endswith("]"):
            inner = rhs[1:-1].strip()
            current["languages"] = [item.strip().strip("\"'") for item in inner.split(",") if item.strip()]
            return False
        return rhs == ""
    if in_languages_list and stripped.startswith("- "):
        current["languages"].append(stripped[2:].strip().strip("\"'"))
        return True
    return False


def _check_modules_yaml(repo_root: Path) -> tuple[list[str], bool]:
    modules_path = repo_root / MODULES_YAML
    if not modules_path.is_file():
        return [], False
    tier, release, modules = _parse_modules_yaml_summary(modules_path)
    errors: list[str] = []
    if tier and tier != "Free":
        errors.append(f"R1-SCOPE ({MODULES_YAML}): target_tier is '{tier}', expected 'Free' in R1")
    if release and release != "R1":
        errors.append(f"R1-SCOPE ({MODULES_YAML}): target_release is '{release}', expected 'R1'")
    for mod in modules:
        if mod["id"] in FORBIDDEN_R1_MODULE_IDS and mod["release"] == "R1":
            errors.append(f"R1-SCOPE ({MODULES_YAML}): forbidden R2 module '{mod['id']}' marked release R1")
    has_languages = any(bool(mod["languages"]) for mod in modules)
    return errors, has_languages


def _scan_text_rules(rel_path: str, text: str, rules: tuple[ScopeRule, ...]) -> list[str]:
    suffix = Path(rel_path).suffix.lower()
    applicable = [rule for rule in rules if rule.exts is None or suffix in rule.exts]
    if not applicable:
        return []
    scan_text = _strip_c_comments(text)[0] if suffix in C_STYLE_CODE_EXTS else text
    return [
        f"{rule.rule_id}: {rel_path}:{lineno}: forbidden {rule.label}"
        for lineno, line in enumerate(scan_text.splitlines(), start=1)
        for rule in applicable
        if rule.pattern.search(line)
    ]


def _scan_entire_uri_lines(rel_path: str, text: str) -> list[str]:
    return [
        f"R1-SCOPE/ADR-0068: {rel_path}:{lineno}: forbidden 'entire://' pin (use immutable HTTPS GitHub Release URL)"
        for lineno, line in enumerate(text.splitlines(), start=1)
        if ENTIRE_URI_RE.search(line)
    ]


def _check_entire_pins(repo_root: Path, files: list[str]) -> list[str]:
    errors: list[str] = []
    for rel_path in files:
        if _is_excluded(rel_path, EXCLUDED_DIR_PREFIXES):
            continue
        if PurePosixPath(rel_path).name not in PIN_MANIFEST_NAMES:
            continue
        text = (repo_root / rel_path).read_text(encoding="utf-8", errors="replace")
        errors.extend(_scan_entire_uri_lines(rel_path=rel_path, text=text))
    return errors


def check_doctor(repo_root: Path) -> list[str]:
    """Verify git, Python runtime, and required repository files."""
    errors: list[str] = []
    if shutil.which("git") is None:
        errors.append("missing required tool `git` in PATH")
    if not repo_root.is_dir():
        return [*errors, f"repository root does not exist: `{repo_root}`"]
    for rel in (LOCK_FILENAME, TARGET_ARCH_DIR, MODULES_YAML, "tools/repo/__main__.py"):
        if not (repo_root / rel).exists():
            errors.append(f"missing required path `{rel}` under `{repo_root}`")
    return errors


def _scan_first_party_r1_files(
    repo_root: Path,
    files: list[str],
    yml_targets: ProjectYmlTargets,
) -> tuple[list[str], int, int]:
    errors: list[str] = []
    code_count = 0
    appex_count = 0
    for rel_path in files:
        if not _is_first_party_target(rel_path):
            continue
        if Path(rel_path).suffix.lower() in C_STYLE_CODE_EXTS:
            code_count += 1
        text = (repo_root / rel_path).read_text(encoding="utf-8", errors="replace")
        errors.extend(_scan_text_rules(rel_path=rel_path, text=text, rules=R1_FORBIDDEN_GLOBAL_RULES))
        if _is_appex_path(
            rel_path=rel_path,
            appex_source_prefixes=yml_targets.appex_sources,
            app_source_prefixes=yml_targets.app_sources,
        ):
            appex_count += 1
            errors.extend(_scan_text_rules(rel_path=rel_path, text=text, rules=R1_FORBIDDEN_APPEX_RULES))
    return errors, code_count, appex_count


def _forbidden_sites_errors(entries: list[str]) -> list[str]:
    return [
        f"R1-SCOPE/ADR-0068: {rel_path}: forbidden local site plugin under "
        f"{FORBIDDEN_SITES_PREFIX}/ (bundled plugins live in github.com/bajor/unpolar-sites)"
        for rel_path in entries
        if rel_path == FORBIDDEN_SITES_PREFIX or rel_path.startswith(f"{FORBIDDEN_SITES_PREFIX}/")
    ]


def _check_r1_optional_host_permissions(repo_root: Path) -> list[str]:
    """Enforce ADR-0098: production manifest must declare exact optional_host_permissions ['https://*/*']."""
    manifest_path = repo_root / "platform/web-extension/manifest.json"
    if not manifest_path.is_file():
        return []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"R1-SCOPE/optional_host_permissions: invalid JSON in platform/web-extension/manifest.json ({exc})"]
    if not isinstance(manifest, dict) or manifest.get("optional_host_permissions") != ["https://*/*"]:
        return [
            "R1-SCOPE/optional_host_permissions: platform/web-extension/manifest.json must declare "
            "exact optional_host_permissions ['https://*/*'] (ADR-0098)"
        ]
    return []


def check_r1_scope(repo_root: Path) -> tuple[list[str], list[str]]:
    """Verify R1 scope rules and return (errors, info_notes)."""
    entries = _list_repo_entries(repo_root=repo_root)
    files = [rel for rel in entries if (repo_root / rel).is_file() and not (repo_root / rel).is_symlink()]
    errors, has_module_languages = _check_modules_yaml(repo_root=repo_root)
    errors.extend(_check_r1_optional_host_permissions(repo_root=repo_root))
    errors.extend(_forbidden_sites_errors(entries))
    errors.extend(_check_entire_pins(repo_root=repo_root, files=files))

    yml_targets = _extract_project_yml_targets(repo_root=repo_root)
    errors.extend(
        f"R1-SCOPE/project-yml: unparsed app-extension target '{name}' has no resolvable sources"
        for name in yml_targets.unparsed_appex_targets
    )
    scan_errors, code_count, appex_count = _scan_first_party_r1_files(
        repo_root=repo_root, files=files, yml_targets=yml_targets
    )
    errors.extend(scan_errors)
    info: list[str] = []
    if not has_module_languages and code_count == 0:
        info.append("not-yet-initialized: modules.yaml R1 code targets (pre-008)")
    if appex_count == 0 and not yml_targets.appex_sources and not yml_targets.unparsed_appex_targets:
        info.append("not-yet-initialized: .appex targets (pre-018)")
    return errors, info


def _compute_tree_sha256(files: dict[str, str]) -> str:
    digest = hashlib.sha256()
    for rel_path in sorted(files):
        digest.update(f"{rel_path}\0{files[rel_path]}\n".encode())
    return digest.hexdigest()


def _check_arch_lock_stdlib(repo_root: Path) -> list[str]:
    """Pure-stdlib fallback verification of architecture.lock.json vs docs/architecture/."""
    lock_path = repo_root / LOCK_FILENAME
    if not lock_path.is_file():
        return [f"ARCH-LOCK: {LOCK_FILENAME} is missing"]
    try:
        lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"ARCH-LOCK: {LOCK_FILENAME} is invalid JSON ({exc})"]
    if not isinstance(lock_data, dict):
        return [f"ARCH-LOCK: {LOCK_FILENAME} root must be a JSON object"]

    errors = _validate_lock_metadata(lock_data)
    if errors:
        return errors
    expected = {entry["path"]: entry["sha256"] for entry in lock_data["files"]}
    target_root = repo_root / TARGET_ARCH_DIR
    if not target_root.is_dir():
        return [f"ARCH-LOCK: {TARGET_ARCH_DIR}/ directory is missing"]
    actual = {
        path.relative_to(target_root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(target_root.rglob("*"))
        if path.is_file()
    }
    return _diff_arch_hashes(expected=expected, actual=actual)


def _validate_lock_metadata(lock_data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    commit = lock_data.get("commit", "")
    if not isinstance(commit, str) or not SHA40_RE.match(commit):
        errors.append(f"ARCH-LOCK: {LOCK_FILENAME} commit must be a 40-char lowercase hex SHA")
    if lock_data.get("target_dir") != TARGET_ARCH_DIR:
        errors.append(f"ARCH-LOCK: {LOCK_FILENAME} target_dir must be '{TARGET_ARCH_DIR}'")
    files = lock_data.get("files")
    if not isinstance(files, list) or not files:
        return [*errors, f"ARCH-LOCK: {LOCK_FILENAME} files must be a non-empty list"]
    expected = {
        entry["path"]: entry["sha256"]
        for entry in files
        if isinstance(entry, dict) and "path" in entry and "sha256" in entry
    }
    if lock_data.get("file_count") != len(expected):
        errors.append(f"ARCH-LOCK: {LOCK_FILENAME} file_count does not match len(files)")
    if lock_data.get("tree_sha256") != _compute_tree_sha256(expected):
        errors.append(f"ARCH-LOCK: {LOCK_FILENAME} tree_sha256 does not match files manifest")
    return errors


def _diff_arch_hashes(expected: dict[str, str], actual: dict[str, str]) -> list[str]:
    errors = [
        f"ARCH-LOCK: {TARGET_ARCH_DIR}/{missing} is missing (out of sync with {LOCK_FILENAME})"
        for missing in sorted(set(expected) - set(actual))
    ]
    errors.extend(
        f"ARCH-LOCK: {TARGET_ARCH_DIR}/{extra} is unexpected (read-only snapshot edited)"
        for extra in sorted(set(actual) - set(expected))
    )
    errors.extend(
        f"ARCH-LOCK: {TARGET_ARCH_DIR}/{common} differs from {LOCK_FILENAME} (do not edit directly)"
        for common in sorted(set(expected) & set(actual))
        if actual[common] != expected[common]
    )
    return errors


def _select_tools_python(repo_root: Path) -> str:
    for candidate in (
        repo_root / ".venv/bin/python",
        Path(__file__).resolve().parents[4] / ".venv/bin/python",
    ):
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def check_arch_lock(repo_root: Path) -> list[str]:
    """Verify docs/architecture/ matches architecture.lock.json via tools/repo sync-architecture --check."""
    tools_entry = repo_root / "tools/repo"
    if not (tools_entry / "__main__.py").is_file():
        return _check_arch_lock_stdlib(repo_root=repo_root)
    python_bin = _select_tools_python(repo_root=repo_root)
    proc = _run_cmd(
        cmd=[python_bin, "tools/repo", "--root", str(repo_root), "sync-architecture", "--check"],
        cwd=repo_root,
    )
    if proc.returncode == 0:
        return []
    combined = "\n".join(part.strip() for part in (proc.stdout, proc.stderr) if part.strip())
    if "ModuleNotFoundError: No module named 'yaml'" in combined:
        return _check_arch_lock_stdlib(repo_root=repo_root)
    lines = [line.strip() for line in combined.splitlines() if line.strip()]
    return [f"ARCH-LOCK: {line}" for line in lines] or ["ARCH-LOCK: tools/repo sync-architecture --check failed"]


def _filter_gate_covers_lines(rel_path: str, stripped_code: str) -> set[int]:
    if PurePosixPath(rel_path).name != "FilterGate.swift":
        return set()
    allowed: set[int] = set()
    in_covers = False
    seen_open_brace = False
    depth = 0
    for lineno, line in enumerate(stripped_code.splitlines(), start=1):
        if not in_covers and COVERS_FUNC_RE.search(line):
            in_covers = True
            seen_open_brace = False
            depth = 0
        if not in_covers:
            continue
        allowed.add(lineno)
        depth += line.count("{") - line.count("}")
        if "{" in line:
            seen_open_brace = True
        if seen_open_brace and depth <= 0:
            in_covers = False
    return allowed


def _strip_generic_angle_brackets(line: str) -> str:
    cleaned = line
    for _ in range(3):
        updated = GENERIC_TYPE_ARG_RE.sub(r"\1", cleaned)
        updated = GENERIC_TYPE_PARAM_RE.sub(r"\1", updated)
        if updated == cleaned:
            break
        cleaned = updated
    return cleaned


def _check_filter_01_file(rel_path: str, stripped_code: str) -> list[str]:
    if _is_test_source(rel_path):
        return []
    allowed = _filter_gate_covers_lines(rel_path=rel_path, stripped_code=stripped_code)
    return [
        f"FILTER-01: {rel_path}:{lineno}: probability vs. threshold comparison outside FilterGate.covers"
        for lineno, line in enumerate(stripped_code.splitlines(), start=1)
        if lineno not in allowed and FILTER_CMP_RE.search(_strip_generic_angle_brackets(line))
    ]


def _check_dev_01_file(rel_path: str, stripped_code: str) -> list[str]:
    if rel_path.startswith("perf/"):
        return []
    return [
        f"DEV-01: {rel_path}:{lineno}: device model/chip/RAM inspection ({label}) outside perf/"
        for lineno, line in enumerate(stripped_code.splitlines(), start=1)
        for label, pattern in DEV_01_RULES
        if pattern.search(line)
    ]


def _check_python_lint_01(rel_path: str, text: str) -> list[str]:
    errors: list[str] = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError):
        return _check_python_lint_01_fallback(rel_path=rel_path, text=text)
    for tok in tokens:
        if tok.type != tokenize.COMMENT:
            continue
        match = PY_SUPPRESSION_RE.search(tok.string)
        if match:
            errors.append(
                f"LINT-01: {rel_path}:{tok.start[0]}: forbidden inline suppression '{match.group(0).strip()}'"
            )
    return errors


def _check_python_lint_01_fallback(rel_path: str, text: str) -> list[str]:
    errors: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        match = PY_SUPPRESSION_RE.search(line)
        if match:
            errors.append(f"LINT-01: {rel_path}:{lineno}: forbidden inline suppression '{match.group(0).strip()}'")
    return errors


def _check_c_style_lint_01(
    rel_path: str,
    comments: list[tuple[int, str]],
    pattern: re.Pattern[str],
) -> list[str]:
    errors: list[str] = []
    for lineno, comment in comments:
        match = pattern.search(comment)
        if match:
            errors.append(f"LINT-01: {rel_path}:{lineno}: forbidden inline suppression '{match.group(0)}'")
    return errors


def check_guards(repo_root: Path) -> list[str]:
    """Enforce FILTER-01, DEV-01, and LINT-01 across first-party source files."""
    files = _list_repo_files(repo_root=repo_root)
    errors: list[str] = []
    for rel_path in files:
        if _is_excluded(rel_path, LINT_EXCLUDED_DIR_PREFIXES):
            continue
        suffix = Path(rel_path).suffix.lower()
        if suffix not in C_STYLE_CODE_EXTS and suffix != ".py":
            continue
        text = (repo_root / rel_path).read_text(encoding="utf-8", errors="replace")
        if suffix == ".py":
            errors.extend(_check_python_lint_01(rel_path=rel_path, text=text))
            continue
        stripped_code, comments = _strip_c_comments(text)
        if not _is_excluded(rel_path, EXCLUDED_DIR_PREFIXES):
            errors.extend(_check_filter_01_file(rel_path=rel_path, stripped_code=stripped_code))
            errors.extend(_check_dev_01_file(rel_path=rel_path, stripped_code=stripped_code))
        if suffix == ".swift":
            errors.extend(_check_c_style_lint_01(rel_path=rel_path, comments=comments, pattern=SWIFT_SUPPRESSION_RE))
        elif suffix in TS_JS_EXTS:
            errors.extend(_check_c_style_lint_01(rel_path=rel_path, comments=comments, pattern=ESLINT_SUPPRESSION_RE))
    return errors


def _format_evidence_markdown(payload: dict[str, Any], results: dict[str, list[str]]) -> str:
    lines = [
        "# verify-r1-boundaries evidence (unpolar)",
        "",
        f"- Product HEAD: `{payload['repo_head']}`",
        f"- Generated UTC: `{payload['generated_at_utc']}`",
        f"- Total errors: `{payload['total_errors']}`",
        "",
    ]
    for name, errs in results.items():
        lines.append(f"- `{name}`: **{'OK' if not errs else 'FAIL'}** ({len(errs)} errors)")
        lines.extend(f"  - {err}" for err in errs)
    return "\n".join(lines) + "\n"


def write_evidence(
    evidence_dir: Path,
    repo_root: Path,
    results: dict[str, list[str]],
    info_notes: dict[str, list[str]],
) -> None:
    """Write machine-readable report.json and human-readable summary.md evidence."""
    evidence_dir.mkdir(parents=True, exist_ok=True)
    head = _run_cmd(cmd=["git", "rev-parse", "--short", "HEAD"], cwd=repo_root).stdout.strip() or "unknown"
    payload: dict[str, Any] = {
        "generated_at_utc": dt.datetime.now(dt.UTC).isoformat(),
        "repo_root": str(repo_root),
        "repo_head": head,
        "total_errors": sum(len(errs) for errs in results.values()),
        "checks": {
            name: {
                "status": "OK" if not errs else "FAIL",
                "error_count": len(errs),
                "errors": errs,
                "info": info_notes.get(name, []),
            }
            for name, errs in results.items()
        },
    }
    (evidence_dir / "report.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (evidence_dir / "summary.md").write_text(
        _format_evidence_markdown(payload=payload, results=results), encoding="utf-8"
    )


def _run_suite(suite: str, repo_root: Path) -> tuple[list[str], list[str]]:
    if suite == "doctor":
        return check_doctor(repo_root=repo_root), []
    if suite == "r1-scope":
        return check_r1_scope(repo_root=repo_root)
    if suite == "arch-lock":
        return check_arch_lock(repo_root=repo_root), []
    return check_guards(repo_root=repo_root), []


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=("doctor", "r1-scope", "arch-lock", "guards", "all"),
        help="Verification check to run",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[4],
        help="Path to github.com/bajor/unpolar checkout",
    )
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=None,
        help="Directory to write report.json and summary.md evidence",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    repo_root = args.repo_root.resolve()
    suites = ("doctor", "r1-scope", "arch-lock", "guards") if args.command == "all" else (args.command,)
    results: dict[str, list[str]] = {}
    info_notes: dict[str, list[str]] = {}
    for suite in suites:
        errs, notes = _run_suite(suite=suite, repo_root=repo_root)
        results[suite] = errs
        info_notes[suite] = notes
        for note in notes:
            print(f"[{suite}] INFO: {note}")
        print(f"[{suite}] {'OK' if not errs else 'FAIL'} (errors={len(errs)})")
        for err in errs:
            print(f"  ERROR: {err}")
    if args.evidence_dir is not None:
        write_evidence(
            evidence_dir=args.evidence_dir.resolve(),
            repo_root=repo_root,
            results=results,
            info_notes=info_notes,
        )
    total = sum(len(errs) for errs in results.values())
    print(f"Overall: {'PASS' if total == 0 else 'FAIL'} (total_errors={total})")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
