"""Source-quality gates: FMT-01, LINT-01, SIZE-01, PERF-05, DEV-01, and PURE-01 (Task 010)."""

from __future__ import annotations

import argparse
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .git_ops import list_diff_paths, list_index_modes, list_repo_files, read_staged_blobs_batch
from .ownership import load_module_registry
from .source_lexers import (
    GitAttributeRule,
    is_vendored_or_generated,
    lex_swift,
    lex_ts_js,
    load_gitattributes,
    parse_python_source,
)

MAX_HANDWRITTEN_LINES = 1000
SWIFT_FORMAT_CONFIG = ".swift-format"
SWIFTLINT_CONFIG = ".swiftlint.yml"
PRETTIER_CONFIG = ".prettierrc.json"
ESLINT_CONFIG = "eslint.config.mjs"
PACKAGE_JSON_FILE = "package.json"
PYPROJECT_FILE = "pyproject.toml"
SYMLINK_MODE = "120000"

PY_EXTS = frozenset({".py"})
SWIFT_EXTS = frozenset({".swift"})
TS_JS_EXTS = frozenset({".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs"})

PY_SUPPRESSION_RE = re.compile(
    r"#\s*(?:(?:ruff\s*:\s*)?noqa|type\s*:\s*ignore|pyright\s*:\s*ignore)\b",
    re.IGNORECASE,
)
SWIFT_SUPPRESSION_RE = re.compile(r"\b(?:swiftlint\s*:\s*disable|swift-format-ignore)\b", re.IGNORECASE)
TS_SUPPRESSION_RE = re.compile(
    r"(?:\beslint-disable(?:-next-line|-line)?\b|@ts-(?:ignore|expect-error|nocheck)\b)",
    re.IGNORECASE,
)

SWIFT_MODEL_DATA_RE = re.compile(
    r"\bData\s*\(\s*contentsOf\s*:(?:[^()]|\([^()]*\))*(?:\([^()]*)?(?:model|gguf|weight|tokenizer|artifact|bundled)",
    re.IGNORECASE,
)
SWIFT_ANY_DATA_CONTENTS_RE = re.compile(r"\bData\s*\(\s*contentsOf\s*:")
SWIFT_UNBOUNDED_CACHE_RE = re.compile(
    r"\b(?:var|let)\s+[A-Za-z0-9_]*[Cc]ache[A-Za-z0-9_]*\s*"
    r"(?::\s*(?:\[[^\]]+\]|Array\s*<|Dictionary\s*<|Set\s*<|NSCache\s*<)"
    r"|=\s*(?:\[:\]|\[\]|\[[^\]]+\]\s*\(|Array\s*(?:<[^>]+>)?\s*\(|Dictionary\s*(?:<[^>]+>)?\s*\("
    r"|Set\s*(?:<[^>]+>)?\s*\(|NSCache\s*(?:<[^>]+>)?\s*\())"
)
SWIFT_TIMER_RE = re.compile(r"\b(?:Timer\s*(?:\.|\()|DispatchSource\s*\.\s*makeTimerSource\b)")
WAL_RE = re.compile(r"\bSQLITE_OPEN_WAL\b|journal_mode\s*=\s*WAL", re.IGNORECASE)
METRICKIT_RE = re.compile(r"\bMetricKit\b")
APP_PREFS_RE = re.compile(r"App-Prefs:", re.IGNORECASE)

TS_SEND_NATIVE_RE = re.compile(r"\bsendNativeMessage\b")
TS_SCROLL_LISTENER_RE = re.compile(r"""(?:\baddEventListener\s*\(\s*["'`]scroll["'`]|\bonscroll\s*=)""")
TS_UNBOUNDED_CACHE_RE = re.compile(
    r"\b(?:(?:const|let|var)\s+|(?:(?:public|private|protected|readonly|static)\s+)+)"
    r"[A-Za-z0-9_]*[Cc]ache[A-Za-z0-9_]*\s*(?::[^=;]+)?=\s*"
    r"(?:new\s+(?:Map|Set)\s*(?:<[^>]+>)?\s*\(|\{\s*\})"
)
TS_INTERVAL_RE = re.compile(r"\bsetInterval\s*\(")
REVEAL_LRU_REL_PATH = "platform/web-extension/src/background/revealLru.ts"


def _storage_area_pattern(area: str) -> re.Pattern[str]:
    return re.compile(
        rf"(?:\b(?:browser|chrome)\s*\.\s*storage\s*(?:\.\s*{area}\b|\[\s*['\"`]{area}['\"`]\s*\])"
        rf"|\{{[^}}]*\b{area}\b[^}}]*\}}\s*=\s*(?:browser|chrome)\s*\.\s*storage\b)"
    )


TS_ALWAYS_FORBIDDEN_STORAGE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("localStorage", re.compile(r"\blocalStorage\b|['\"`]localStorage['\"`]")),
    ("sessionStorage", re.compile(r"\bsessionStorage\b|['\"`]sessionStorage['\"`]")),
    ("browser.storage.local", _storage_area_pattern("local")),
    ("browser.storage.sync", _storage_area_pattern("sync")),
)
TS_SESSION_STORAGE_RE = _storage_area_pattern("session")

DEV_01_NATIVE_CODE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ProcessInfo.physicalMemory", re.compile(r"\.\s*physicalMemory\b")),
    ("os_proc_available_memory", re.compile(r"\bos_proc_available_memory\b")),
    ("utsname", re.compile(r"\butsname\b")),
    ("UIDevice.model", re.compile(r"\bUIDevice\s*\.\s*current\s*\.\s*(?:localized)?[Mm]odel\b")),
    ("MGCopyAnswer", re.compile(r"\bMGCopyAnswer\b")),
)
DEV_01_NATIVE_STRING_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "sysctl device/chip/RAM probe",
        re.compile(
            r"\b(?:hw\.(?:machine|model|memsize|chip|product)|machdep\.cpu\.brand_string"
            r"|HW_MEMSIZE|HW_MODEL|HW_MACHINE)\b"
        ),
    ),
    ("IOPlatformExpertDevice", re.compile(r"\bIOPlatformExpertDevice\b")),
)
DEV_01_TS_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("navigator.deviceMemory", re.compile(r"\bnavigator\s*\.\s*deviceMemory\b")),
    ("navigator.hardwareConcurrency", re.compile(r"\bnavigator\s*\.\s*hardwareConcurrency\b")),
    ("navigator.userAgentData", re.compile(r"\bnavigator\s*\.\s*userAgentData\b")),
)

PURE_SWIFT_PATH_RE = re.compile(r"^(?:features/[^/]+/swift/(?:Domain|Application)/|shared/contracts/(?!swift/Tests/))")
PURE_TS_PATH_RE = re.compile(r"^(?:features/[^/]+/ts/src/(?:Domain|Application)/|shared/contracts/)")
PURE_PY_PATH_RE = re.compile(r"^features/[^/]+/python/(?:Domain|Application)/")

SWIFT_UNCHECKED_SENDABLE_RE = re.compile(r"@unchecked\s+Sendable\b")

PURE_SWIFT_BANNED_IMPORTS = frozenset(
    {
        "UIKit",
        "AppKit",
        "SwiftUI",
        "SafariServices",
        "Combine",
        "CloudKit",
        "MetricKit",
        "OSLog",
        "os",
        "Darwin",
        "Dispatch",
        "Network",
        "Security",
        "CoreData",
        "SwiftData",
    }
)
PURE_SWIFT_REEXPORT_BANNED_IMPORTS = PURE_SWIFT_BANNED_IMPORTS | frozenset(
    {
        "Foundation",
        "CoreFoundation",
        "CryptoKit",
        "Metal",
        "MetalKit",
        "QuartzCore",
        "CoreGraphics",
        "CoreServices",
        "UniformTypeIdentifiers",
    }
)
PURE_SWIFT_IMPORT_RE = re.compile(
    r"(?:^|[;{}])[ \t]*(?P<attrs>(?:@[A-Za-z_]\w*(?:\([^)]*\))?\s+)*)"
    r"(?P<access>(?:public|package|internal|fileprivate|private)\s+)?import\s+"
    r"(?:(?:typealias|struct|class|enum|protocol|let|var|func|actor)\s+)?(?P<module>`?[A-Za-z_]\w*`?)",
    re.MULTILINE,
)
PURE_SWIFT_IMPURE_APIS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Date()", re.compile(r"\bDate(?:\s*\(|\s*\.\s*now\b|\s*\.\s*init\s*\()")),
    ("ContinuousClock/SuspendingClock", re.compile(r"\b(?:ContinuousClock|SuspendingClock)\b")),
    ("CFAbsoluteTimeGetCurrent/CACurrentMediaTime", re.compile(r"\b(?:CFAbsoluteTimeGetCurrent|CACurrentMediaTime)\b")),
    ("UUID()", re.compile(r"\bUUID(?:\s*\(|\s*\.\s*init\s*\()")),
    ("FileManager", re.compile(r"\bFileManager\b")),
    ("URLSession", re.compile(r"\bURLSession\b")),
    ("ProcessInfo", re.compile(r"\bProcessInfo\b")),
    ("UserDefaults", re.compile(r"\bUserDefaults\b")),
    ("NotificationCenter", re.compile(r"\bNotificationCenter\b")),
    ("DispatchQueue", re.compile(r"\bDispatchQueue\b")),
    (".random", re.compile(r"\.\s*random(?:Element)?\b|\barc4random\w*\b")),
    ("print", re.compile(r"\b(?:debugPrint|print)\b")),
    ("isExcludedFromBackup", re.compile(r"\bisExcludedFromBackup\b")),
    ("FileProtectionType/NSFileProtection", re.compile(r"\b(?:FileProtectionType|NSFileProtection\w*)\b")),
    (".protectionKey", re.compile(r"\.\s*protectionKey\b")),
)
PURE_SWIFT_MUTATION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("inout parameter", re.compile(r"\binout\b")),
    ("mutating method", re.compile(r"\bmutating\s+(?:func|get|set)\b")),
    (
        "reference type declaration (class/actor)",
        re.compile(
            r"(?:^|[;{}])[ \t]*(?:@[A-Za-z_]\w*(?:\([^)]*\))?\s+)*"
            r"(?:(?:public|package|internal|fileprivate|private|open|final|indirect|nonisolated)\s+)*"
            r"(?:class|actor)\s+[A-Za-z_]\w*\b",
            re.MULTILINE,
        ),
    ),
    ("AnyObject reference constraint", re.compile(r"\bAnyObject\b")),
    (
        "unsafe pointer API",
        re.compile(r"\b(?:Unsafe(?:Mutable)?(?:Raw|Buffer)?Pointer|Unmanaged|withUnsafeMutable\w*)\b"),
    ),
    ("mutable reference collection", re.compile(r"\b(?:NS|CF)Mutable\w+\b")),
    ("mutable static or nonisolated(unsafe) state", re.compile(r"\b(?:static\s+var|nonisolated\s*\(\s*unsafe\s*\))\b")),
)
PURE_TS_IMPURE_APIS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Date", re.compile(r"\b(?:Date\s*\.\s*now\b|new\s+Date\b)")),
    ("Math.random", re.compile(r"\bMath\s*\.\s*random\b")),
    ("crypto.randomUUID", re.compile(r"\bcrypto\s*\.\s*randomUUID\b")),
    (
        "DOM/ambient global",
        re.compile(r"\b(?:window|document|fetch|localStorage|sessionStorage|browser|chrome)\b"),
    ),
    ("timers", re.compile(r"\b(?:setTimeout|setInterval)\b")),
    ("dynamic eval", re.compile(r"\b(?:eval\s*\(|new\s+Function\b)")),
)
PURE_PY_BANNED_IMPORTS = frozenset(
    {
        "os",
        "sys",
        "subprocess",
        "pathlib",
        "io",
        "socket",
        "http",
        "urllib",
        "time",
        "datetime",
        "random",
        "secrets",
        "uuid",
        "shutil",
        "tempfile",
    }
)
PURE_PY_BANNED_CALLS = frozenset({"eval", "exec", "__import__", "open"})


@dataclass(frozen=True)
class SourceQualityReport:
    """Deterministic summary of source-quality gate execution."""

    errors: tuple[str, ...]
    files_checked: int
    python_files: int
    swift_files: int
    ts_files: int
    vendored_or_generated_skipped: int
    ts_status: str

    @property
    def ok(self) -> bool:
        """Return True when zero errors were recorded."""
        return not self.errors


def _read_candidate_files(
    root: Path,
    *,
    staged: bool,
) -> dict[str, bytes]:
    all_paths = list_repo_files(root, staged=staged)
    if staged:
        modes = list_index_modes(root)
        regular = [rel for rel in all_paths if modes.get(rel) != SYMLINK_MODE]
        return read_staged_blobs_batch(root, regular)
    blobs: dict[str, bytes] = {}
    for rel in all_paths:
        target = root / rel
        if not target.is_file() or target.is_symlink():
            continue
        blobs[rel] = target.read_bytes()
    return blobs


def _is_extension_swift_path(rel_path: str) -> bool:
    parts = [part.lower() for part in PurePosixPath(rel_path).parts]
    if any(part.endswith(".appex") for part in parts):
        return True
    if rel_path.startswith("platform/apple/") and any(
        "extension" in part and part != "extensions" for part in parts[2:-1]
    ):
        return True
    name = parts[-1] if parts else ""
    return any(tok in name for tok in ("safariwebextension", "webextensionhandler", "extensionhandler"))


def _is_batching_ts_path(rel_path: str) -> bool:
    parts = [part.lower() for part in PurePosixPath(rel_path).parts]
    name = parts[-1] if parts else ""
    return "batching" in parts or "batch" in name


def _is_tooling_or_config_path(rel_path: str) -> bool:
    return rel_path == ESLINT_CONFIG or rel_path.startswith(("tools/repo/", ".agents/", ".claude/", ".codex/"))


def _resolve_ruff_bin(root: Path) -> str | None:
    for candidate in (
        root / ".venv" / "bin" / "ruff",
        Path(sys.executable).resolve().parent / "ruff",
    ):
        if candidate.is_file():
            return str(candidate)
    return shutil.which("ruff")


def _check_size_limit(rel_path: str, text: str) -> list[str]:
    line_count = len(text.splitlines())
    if line_count > MAX_HANDWRITTEN_LINES:
        return [f"SIZE-01: {rel_path}: {line_count} lines exceeds maximum of {MAX_HANDWRITTEN_LINES} lines"]
    return []


def _check_python_ast_and_comments(rel_path: str, text: str) -> list[str]:
    parsed = parse_python_source(rel_path, text)
    if parsed.syntax_error is not None:
        return [f"LINT-01: {rel_path}: malformed Python source ({parsed.syntax_error})"]

    errors: list[str] = []
    for lineno, comment in parsed.comments:
        match = PY_SUPPRESSION_RE.search(comment)
        if match is not None:
            errors.append(f"LINT-01: {rel_path}:{lineno}: forbidden inline suppression '{match.group(0).strip()}'")

    if parsed.tree is not None and PURE_PY_PATH_RE.match(rel_path):
        errors.extend(_check_pure_python_ast(rel_path, parsed.tree))
    return errors


def _check_pure_python_ast(rel_path: str, tree: ast.Module) -> list[str]:
    errors: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Global, ast.Nonlocal)):
            errors.append(f"PURE-01: {rel_path}:{node.lineno}: forbidden global/nonlocal mutation")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top in PURE_PY_BANNED_IMPORTS:
                    errors.append(f"PURE-01: {rel_path}:{node.lineno}: forbidden impure import '{top}'")
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            if top in PURE_PY_BANNED_IMPORTS:
                errors.append(f"PURE-01: {rel_path}:{node.lineno}: forbidden impure import '{top}'")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in PURE_PY_BANNED_CALLS:
                errors.append(f"PURE-01: {rel_path}:{node.lineno}: forbidden impure call '{node.func.id}'")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in (*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)):
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    errors.append(f"PURE-01: {rel_path}:{node.lineno}: forbidden mutable default argument")
    return errors


def _match_lines(text: str, pattern: re.Pattern[str]) -> list[int]:
    return [text.count("\n", 0, match.start()) + 1 for match in pattern.finditer(text)]


def _check_swift_source(rel_path: str, text: str) -> list[str]:
    lexed = lex_swift(text)
    errors: list[str] = []
    if lexed.syntax_error is not None:
        errors.append(f"LINT-01: {rel_path}: malformed Swift source ({lexed.syntax_error})")
    for lineno, comment in lexed.comments:
        match = SWIFT_SUPPRESSION_RE.search(comment)
        if match is not None:
            errors.append(f"LINT-01: {rel_path}:{lineno}: forbidden inline suppression '{match.group(0).strip()}'")

    if _is_tooling_or_config_path(rel_path):
        return errors

    is_appex = _is_extension_swift_path(rel_path)
    is_xpc_handler = "inferencexpc" in {p.lower() for p in PurePosixPath(rel_path).parts}
    is_model_path = rel_path.startswith("features/model-management/")
    code = lexed.code
    body = lexed.code_with_strings
    data_pattern = SWIFT_ANY_DATA_CONTENTS_RE if (is_appex or is_xpc_handler or is_model_path) else SWIFT_MODEL_DATA_RE
    for lineno in _match_lines(body, data_pattern):
        errors.append(
            f"PERF-05: {rel_path}:{lineno}: Data(contentsOf:) on model/handler path is forbidden; "
            "map model weights read-only"
        )
    for lineno in _match_lines(code, SWIFT_UNBOUNDED_CACHE_RE):
        errors.append(
            f"PERF-05: {rel_path}:{lineno}: unbounded cache collection is forbidden; "
            "use the shared bounded cache with a memory-ledger entry"
        )
    if is_appex:
        for lineno in _match_lines(code, SWIFT_TIMER_RE):
            errors.append(f"PERF-05: {rel_path}:{lineno}: Timer use in Safari extension is forbidden")
        for lineno in _match_lines(code, METRICKIT_RE):
            errors.append(f"PERF-05: {rel_path}:{lineno}: MetricKit is forbidden in .appex targets")
        for lineno in _match_lines(body, APP_PREFS_RE):
            errors.append(f"PERF-05: {rel_path}:{lineno}: private App-Prefs: URL is forbidden in .appex")
    for lineno in _match_lines(body, WAL_RE):
        errors.append(f"PERF-05: {rel_path}:{lineno}: SQLite WAL is forbidden in R1 handler paths")

    if not rel_path.startswith("perf/"):
        for label, pattern in DEV_01_NATIVE_CODE_RULES:
            for lineno in _match_lines(code, pattern):
                errors.append(
                    f"DEV-01: {rel_path}:{lineno}: forbidden device/chip/memory check '{label}' "
                    "outside perf/ (ADR-0026)"
                )
        for label, pattern in DEV_01_NATIVE_STRING_RULES:
            for lineno in _match_lines(body, pattern):
                errors.append(
                    f"DEV-01: {rel_path}:{lineno}: forbidden device/chip/memory check '{label}' "
                    "outside perf/ (ADR-0026)"
                )

    for lineno in _match_lines(code, SWIFT_UNCHECKED_SENDABLE_RE):
        errors.append(
            f"TYPE-01: {rel_path}:{lineno}: forbidden '@unchecked Sendable' "
            "(use immutable value types or explicit actor isolation)"
        )

    if PURE_SWIFT_PATH_RE.match(rel_path):
        for match in PURE_SWIFT_IMPORT_RE.finditer(lexed.code):
            mod_name = match.group("module").strip("`")
            attrs = match.group("attrs") or ""
            access = (match.group("access") or "").strip()
            lineno = lexed.code.count("\n", 0, match.start("module")) + 1
            is_reexport = "@_exported" in attrs or access == "public"
            if is_reexport and mod_name in PURE_SWIFT_REEXPORT_BANNED_IMPORTS:
                modifier = "@_exported import" if "@_exported" in attrs else "public import"
                errors.append(
                    f"PURE-01: {rel_path}:{lineno}: forbidden re-exported IO dependency '{modifier} {mod_name}'"
                )
            elif mod_name in PURE_SWIFT_BANNED_IMPORTS:
                errors.append(f"PURE-01: {rel_path}:{lineno}: forbidden impure import '{mod_name}'")
        for label, pattern in PURE_SWIFT_IMPURE_APIS:
            for lineno in _match_lines(lexed.code, pattern):
                errors.append(f"PURE-01: {rel_path}:{lineno}: forbidden impure API '{label}'")
        for label, pattern in PURE_SWIFT_MUTATION_RULES:
            for lineno in _match_lines(lexed.code, pattern):
                errors.append(f"PURE-01: {rel_path}:{lineno}: forbidden aliased mutation / non-pure subset '{label}'")
    return errors


def _check_ts_js_source(rel_path: str, text: str) -> list[str]:
    lexed = lex_ts_js(text)
    errors: list[str] = []
    if lexed.syntax_error is not None:
        errors.append(f"LINT-01: {rel_path}: malformed TypeScript/JavaScript source ({lexed.syntax_error})")
    for lineno, comment in lexed.comments:
        match = TS_SUPPRESSION_RE.search(comment)
        if match is not None:
            errors.append(f"LINT-01: {rel_path}:{lineno}: forbidden inline suppression '{match.group(0).strip()}'")

    if _is_tooling_or_config_path(rel_path):
        return errors

    in_batching = _is_batching_ts_path(rel_path)
    in_extension = rel_path.startswith("platform/web-extension/")
    code = lexed.code
    body = lexed.code_with_strings
    if not in_batching:
        for lineno in _match_lines(code, TS_SEND_NATIVE_RE):
            errors.append(f"PERF-05: {rel_path}:{lineno}: sendNativeMessage is forbidden outside the batching module")
    for lineno in _match_lines(body, TS_SCROLL_LISTENER_RE):
        errors.append(f"PERF-05: {rel_path}:{lineno}: scroll event listener is forbidden; use IntersectionObserver")
    for lineno in _match_lines(code, TS_UNBOUNDED_CACHE_RE):
        errors.append(f"PERF-05: {rel_path}:{lineno}: unbounded cache collection is forbidden; use a bounded cache")
    if in_extension:
        for lineno in _match_lines(code, TS_INTERVAL_RE):
            errors.append(f"PERF-05: {rel_path}:{lineno}: polling timer setInterval is forbidden in extension")

    for label, pattern in TS_ALWAYS_FORBIDDEN_STORAGE_RULES:
        for lineno in _match_lines(code, pattern):
            errors.append(f"STORAGE-01: {rel_path}:{lineno}: forbidden browser storage access '{label}'")
    if rel_path != REVEAL_LRU_REL_PATH:
        for lineno in _match_lines(code, TS_SESSION_STORAGE_RE):
            errors.append(
                f"STORAGE-01: {rel_path}:{lineno}: forbidden browser.storage.session access "
                f"(allowed only in '{REVEAL_LRU_REL_PATH}')"
            )

    if not rel_path.startswith("perf/"):
        for label, pattern in DEV_01_TS_RULES:
            for lineno in _match_lines(code, pattern):
                errors.append(
                    f"DEV-01: {rel_path}:{lineno}: forbidden device/memory probe '{label}' outside perf/ (ADR-0026)"
                )

    if PURE_TS_PATH_RE.match(rel_path):
        for label, pattern in PURE_TS_IMPURE_APIS:
            for lineno in _match_lines(lexed.code, pattern):
                errors.append(f"PURE-01: {rel_path}:{lineno}: forbidden impure API '{label}'")
    return errors


def _materialize_staged_tree(
    tmp_root: Path,
    blobs: dict[str, bytes],
    rel_paths: list[str],
    extra_configs: tuple[str, ...],
) -> None:
    for rel in (*rel_paths, *extra_configs):
        raw = blobs.get(rel)
        if raw is None:
            continue
        dest = tmp_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)


def _run_ruff_gates(
    root: Path,
    py_paths: list[str],
    *,
    staged: bool,
    blobs: dict[str, bytes],
) -> list[str]:
    if not py_paths:
        return []
    ruff_bin = _resolve_ruff_bin(root)
    if ruff_bin is None:
        return ["FMT-01: missing required tool 'ruff' (run 'make bootstrap')"]

    if staged:
        with tempfile.TemporaryDirectory(prefix="unpolar-ruff-staged-") as tmp:
            tmp_root = Path(tmp)
            _materialize_staged_tree(tmp_root, blobs, py_paths, (PYPROJECT_FILE,))
            return _exec_ruff(ruff_bin, tmp_root, py_paths, cfg_present=(tmp_root / PYPROJECT_FILE).is_file())
    return _exec_ruff(ruff_bin, root, py_paths, cfg_present=(root / PYPROJECT_FILE).is_file())


def _exec_ruff(ruff_bin: str, cwd: Path, py_paths: list[str], *, cfg_present: bool) -> list[str]:
    errors: list[str] = []
    cfg_args = ["--config", PYPROJECT_FILE] if cfg_present else []
    fmt_proc = subprocess.run(
        [ruff_bin, "format", "--check", "--no-cache", *cfg_args, *py_paths],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if fmt_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (fmt_proc.stdout, fmt_proc.stderr) if part.strip())
        errors.append(f"FMT-01: ruff format --check failed:\n{detail}")

    lint_proc = subprocess.run(
        [ruff_bin, "check", "--ignore-noqa", "--no-cache", *cfg_args, *py_paths],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if lint_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (lint_proc.stdout, lint_proc.stderr) if part.strip())
        errors.append(f"LINT-01: ruff check --ignore-noqa failed:\n{detail}")
    return errors


def _run_swift_tools_gates(
    root: Path,
    swift_paths: list[str],
    *,
    staged: bool,
    blobs: dict[str, bytes],
) -> list[str]:
    if sys.platform != "darwin":
        return ["FMT-01: Swift formatting and lint tools require macOS (darwin)"]
    if staged and not swift_paths:
        return []
    if not swift_paths:
        return ["FMT-01: no owned Swift files selected for check-fast-swift (empty selector fails closed)"]
    if shutil.which("xcrun") is None:
        return ["FMT-01: missing required tool 'xcrun' for swift-format"]
    if shutil.which("swiftlint") is None:
        return ["LINT-01: missing required tool 'swiftlint'"]

    if staged:
        with tempfile.TemporaryDirectory(prefix="unpolar-swift-staged-") as tmp:
            tmp_root = Path(tmp)
            _materialize_staged_tree(tmp_root, blobs, swift_paths, (SWIFT_FORMAT_CONFIG, SWIFTLINT_CONFIG))
            return _exec_swift_tools(tmp_root, swift_paths)
    return _exec_swift_tools(root, swift_paths)


def _exec_swift_tools(cwd: Path, swift_paths: list[str]) -> list[str]:
    errors: list[str] = []
    if not (cwd / SWIFT_FORMAT_CONFIG).is_file():
        return [f"FMT-01: missing {SWIFT_FORMAT_CONFIG}"]
    if not (cwd / SWIFTLINT_CONFIG).is_file():
        return [f"LINT-01: missing {SWIFTLINT_CONFIG}"]

    fmt_proc = subprocess.run(
        [
            "xcrun",
            "swift-format",
            "lint",
            "--strict",
            "--configuration",
            SWIFT_FORMAT_CONFIG,
            *swift_paths,
        ],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if fmt_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (fmt_proc.stdout, fmt_proc.stderr) if part.strip())
        errors.append(f"FMT-01: swift-format lint --strict failed:\n{detail}")

    lint_proc = subprocess.run(
        [
            "swiftlint",
            "lint",
            "--strict",
            "--no-cache",
            "--config",
            SWIFTLINT_CONFIG,
            *swift_paths,
        ],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if lint_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (lint_proc.stdout, lint_proc.stderr) if part.strip())
        errors.append(f"LINT-01: swiftlint lint --strict failed:\n{detail}")
    return errors


def _exec_typescript_tools(cwd: Path, prettier_bin: Path, eslint_bin: Path, ts_paths: list[str]) -> list[str]:
    errors: list[str] = []
    p_proc = subprocess.run(
        [str(prettier_bin), "--check", *ts_paths], cwd=cwd, capture_output=True, text=True, check=False
    )
    if p_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (p_proc.stdout, p_proc.stderr) if part.strip())
        errors.append(f"FMT-01: prettier --check failed:\n{detail}")

    e_proc = subprocess.run(
        [str(eslint_bin), "--no-inline-config", *ts_paths],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if e_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (e_proc.stdout, e_proc.stderr) if part.strip())
        errors.append(f"LINT-01: eslint failed:\n{detail}")
    return errors


def _run_typescript_tools_gate(
    root: Path,
    ts_paths: list[str],
    *,
    staged: bool,
    blobs: dict[str, bytes],
    ts_declared_in_registry: bool,
) -> tuple[list[str], str]:
    prettier_bin = root / "node_modules" / ".bin" / "prettier"
    eslint_bin = root / "node_modules" / ".bin" / "eslint"
    has_package_json = (PACKAGE_JSON_FILE in blobs) if staged else (root / PACKAGE_JSON_FILE).is_file()

    if not ts_declared_in_registry and not has_package_json:
        return [], "introduction_point (task 019; portable lexical/syntax/PERF-05/DEV-01 active)"

    if not has_package_json or not prettier_bin.is_file() or not eslint_bin.is_file():
        return [
            "FMT-01: TypeScript modules are declared in the module registry but locked Prettier/ESLint "
            "packages are missing (provision in task 019; never pass stubs)"
        ], "missing_toolchain"

    if not ts_paths:
        if staged:
            return [], "active"
        return ["FMT-01: TypeScript modules declared but zero TypeScript source files found"], "empty"

    if staged:
        support_paths = tuple(
            p
            for p in blobs
            if p in (PRETTIER_CONFIG, ESLINT_CONFIG, PACKAGE_JSON_FILE, "pnpm-workspace.yaml")
            or PurePosixPath(p).suffix.lower() in (*TS_JS_EXTS, ".json")
        )
        with tempfile.TemporaryDirectory(prefix="unpolar-ts-staged-") as tmp:
            tmp_root = Path(tmp)
            _materialize_staged_tree(tmp_root, blobs, ts_paths, support_paths)
            node_modules = root / "node_modules"
            if node_modules.exists():
                os.symlink(node_modules, tmp_root / "node_modules")
            return _exec_typescript_tools(tmp_root, prettier_bin, eslint_bin, ts_paths), "active"
    return _exec_typescript_tools(root, prettier_bin, eslint_bin, ts_paths), "active"


def _has_ts_module_declared(root: Path, *, staged: bool) -> tuple[bool, list[str]]:
    registry, reg_errs = load_module_registry(root, staged=staged, check_deps=False)
    if reg_errs or registry is None:
        return False, [f"FMT-01: failed to read module registry: {err}" for err in reg_errs] or [
            "FMT-01: failed to read module registry"
        ]
    return any("typescript" in mod.languages for mod in registry.modules), []


def _is_checked_text_file(rel_path: str, raw: bytes) -> bool:
    if rel_path.startswith((".git/", ".entire/")):
        return False
    return b"\x00" not in raw


def check_source_quality(
    root: Path,
    *,
    staged: bool = False,
    base: str | None = None,
    swift_tools_only: bool = False,
) -> SourceQualityReport:
    """Run SIZE-01, FMT-01, LINT-01, PERF-05, DEV-01, and PURE-01 over owned files."""
    attr_rules: tuple[GitAttributeRule, ...] = load_gitattributes(root, staged=staged)
    blobs = _read_candidate_files(root, staged=staged)
    changed_scope: frozenset[str] | None = None
    if base and not staged:
        changed_scope = frozenset(list_diff_paths(root, base=base, head="HEAD", include_deleted=False))

    errors: list[str] = []
    py_paths: list[str] = []
    swift_paths: list[str] = []
    ts_paths: list[str] = []
    checked = 0
    skipped = 0

    for rel_path, raw in sorted(blobs.items()):
        if is_vendored_or_generated(rel_path, attr_rules):
            skipped += 1
            continue
        if not _is_checked_text_file(rel_path, raw):
            continue
        suffix = PurePosixPath(rel_path).suffix.lower()
        if changed_scope is not None and swift_tools_only and rel_path not in changed_scope:
            continue
        checked += 1
        text = raw.decode("utf-8", errors="replace")

        if suffix in PY_EXTS:
            py_paths.append(rel_path)
        elif suffix in SWIFT_EXTS:
            swift_paths.append(rel_path)
        elif suffix in TS_JS_EXTS:
            ts_paths.append(rel_path)

        if swift_tools_only:
            if suffix in SWIFT_EXTS:
                errors.extend(_check_swift_source(rel_path, text))
            continue

        errors.extend(_check_size_limit(rel_path, text))
        if suffix in PY_EXTS:
            errors.extend(_check_python_ast_and_comments(rel_path, text))
        elif suffix in SWIFT_EXTS:
            errors.extend(_check_swift_source(rel_path, text))
        elif suffix in TS_JS_EXTS:
            errors.extend(_check_ts_js_source(rel_path, text))

    if swift_tools_only:
        if swift_paths:
            errors.extend(_run_swift_tools_gates(root, swift_paths, staged=staged, blobs=blobs))
        return SourceQualityReport(
            errors=tuple(errors),
            files_checked=len(swift_paths),
            python_files=0,
            swift_files=len(swift_paths),
            ts_files=0,
            vendored_or_generated_skipped=skipped,
            ts_status="not_applicable",
        )

    errors.extend(_run_ruff_gates(root, py_paths, staged=staged, blobs=blobs))
    ts_declared, reg_errors = _has_ts_module_declared(root, staged=staged)
    errors.extend(reg_errors)
    ts_errors, ts_status = _run_typescript_tools_gate(
        root,
        [p for p in ts_paths if p != ESLINT_CONFIG],
        staged=staged,
        blobs=blobs,
        ts_declared_in_registry=ts_declared,
    )
    errors.extend(ts_errors)

    return SourceQualityReport(
        errors=tuple(errors),
        files_checked=checked,
        python_files=len(py_paths),
        swift_files=len(swift_paths),
        ts_files=len(ts_paths),
        vendored_or_generated_skipped=skipped,
        ts_status=ts_status,
    )


def configure_source_quality_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-source-quality`."""
    parser.add_argument("--staged", action="store_true", help="Inspect staged git index blobs")
    parser.add_argument("--base", default=None, help="Optional git base ref for diff-scoped Swift tool runs")
    parser.add_argument(
        "--swift-tools",
        action="store_true",
        help="Run macOS SwiftSyntax tools (xcrun swift-format + swiftlint) over owned Swift files",
    )


def run_source_quality_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-source-quality` and print deterministic summary or errors."""
    report = check_source_quality(root, staged=args.staged, base=args.base, swift_tools_only=args.swift_tools)
    if not report.ok:
        for err in report.errors:
            print(err, file=sys.stderr)
        return 1
    if args.swift_tools:
        print(f"FMT-01/LINT-01 (swift): OK (swift_files={report.swift_files})")
    else:
        print(
            "SOURCE-QUALITY: OK "
            f"(files={report.files_checked}, py={report.python_files}, "
            f"swift={report.swift_files}, ts={report.ts_files}, "
            f"excluded={report.vendored_or_generated_skipped}, ts_tooling={report.ts_status})"
        )
    return 0
