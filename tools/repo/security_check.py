"""Non-network R1 security baseline gate (SEC-01, Task 011)."""

from __future__ import annotations

import argparse
import json
import plistlib
import re
import sys
from enum import Enum
from pathlib import Path, PurePosixPath

from .apple_audit_policy import FORBIDDEN_SIGNING_PATTERNS
from .git_ops import list_repo_files, read_staged_blobs_batch
from .source_lexers import lex_swift, lex_ts_js

FORBIDDEN_R1_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "com.apple.developer.icloud-container-identifiers",
        "com.apple.developer.icloud-services",
        "com.apple.developer.ubiquity-kvstore-identifier",
        "com.apple.developer.ubiquity-container-identifiers",
        "com.apple.developer.aps-environment",
        "com.apple.security.network.client",
        "com.apple.security.network.server",
    }
)
FORBIDDEN_ATS_TRUE_KEYS: frozenset[str] = frozenset(
    {
        "NSAllowsArbitraryLoads",
        "NSAllowsArbitraryLoadsInWebContent",
        "NSAllowsLocalNetworking",
        "NSExceptionAllowsInsecureHTTPLoads",
    }
)
SHIPPED_SOURCE_PREFIXES: tuple[str, ...] = ("features/", "platform/", "shared/")
SHIPPED_SOURCE_SUFFIXES: tuple[str, ...] = (".swift", ".ts", ".tsx", ".js", ".mjs")
TEST_SEGMENTS: frozenset[str] = frozenset({"Tests", "UITests", "test", "tests", "__tests__", "fixtures"})
FORBIDDEN_SOURCE_EGRESS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("URLSession", re.compile(r"\b(?:NS)?URLSession\b")),
    ("NWConnection", re.compile(r"\bNWConnection\b")),
    ("CloudKit", re.compile(r"\b(?:import\s+CloudKit|CKContainer)\b")),
    ("XMLHttpRequest", re.compile(r"\bXMLHttpRequest\b")),
    ("WebSocket", re.compile(r"\bWebSocket\b")),
    ("sendBeacon", re.compile(r"\bsendBeacon\b")),
)
PRIVATE_PREFS_SCHEME_RE = re.compile(
    r"(?:App-Prefs:|(?<![A-Za-z0-9_])(?:['\"`]\s*prefs:|prefs:(?:root=|//)))",
    re.IGNORECASE,
)
SIGNING_SCAN_SUFFIXES: tuple[str, ...] = (".entitlements", ".pbxproj")
SIGNING_SCAN_FILES: frozenset[str] = frozenset({"project.yml"})


class SecurityMode(Enum):
    """Execution modes for tools/repo check-security (SEC-01)."""

    BASELINE = "baseline"
    R1_RELEASE = "r1-release"


def _read_bytes(root: Path, rel_path: str, staged_blobs: dict[str, bytes], *, staged: bool) -> bytes | None:
    if staged:
        return staged_blobs.get(rel_path)
    target = root / rel_path
    return target.read_bytes() if target.is_file() and not target.is_symlink() else None


def _is_shipped_source(rel_path: str) -> bool:
    if not rel_path.startswith(SHIPPED_SOURCE_PREFIXES) or not rel_path.endswith(SHIPPED_SOURCE_SUFFIXES):
        return False
    parts = set(PurePosixPath(rel_path).parts)
    return not (parts & TEST_SEGMENTS)


def _check_entitlements_plist(rel_path: str, raw: bytes) -> list[str]:
    try:
        plist = plistlib.loads(raw)
    except Exception as exc:
        return [f"SEC-01: {rel_path}: invalid entitlements plist ({exc})"]
    if not isinstance(plist, dict):
        return [f"SEC-01: {rel_path}: entitlements root must be a plist dictionary"]

    errors: list[str] = []
    for key in sorted(FORBIDDEN_R1_ENTITLEMENTS):
        if key in plist and plist[key] not in (False, [], ""):
            errors.append(f"SEC-01: {rel_path}: forbidden R1 entitlement '{key}' (ADR-0063 / non-network baseline)")
    if rel_path.startswith("platform/apple/macos/") and plist.get("com.apple.security.app-sandbox") is not True:
        errors.append(f"SEC-01: {rel_path}: macOS target must enable com.apple.security.app-sandbox = true")
    return errors


def _check_info_plist(rel_path: str, raw: bytes) -> list[str]:
    try:
        plist = plistlib.loads(raw)
    except Exception as exc:
        return [f"SEC-01: {rel_path}: invalid Info.plist ({exc})"]
    if not isinstance(plist, dict):
        return [f"SEC-01: {rel_path}: Info.plist root must be a plist dictionary"]

    ats = plist.get("NSAppTransportSecurity")
    if not isinstance(ats, dict):
        return []
    errors: list[str] = []
    for key in sorted(FORBIDDEN_ATS_TRUE_KEYS):
        if ats.get(key) is True:
            errors.append(f"SEC-01: {rel_path}: forbidden ATS weakening key 'NSAppTransportSecurity.{key} = true'")
    domains = ats.get("NSExceptionDomains")
    if isinstance(domains, dict):
        for domain, cfg in sorted(domains.items()):
            if isinstance(cfg, dict) and cfg.get("NSExceptionAllowsInsecureHTTPLoads") is True:
                errors.append(f"SEC-01: {rel_path}: forbidden insecure HTTP ATS exception for domain '{domain}'")
    return errors


def _check_shipped_source(rel_path: str, raw: bytes) -> list[str]:
    text = raw.decode("utf-8", errors="replace")
    lexed = lex_swift(text) if rel_path.endswith(".swift") else lex_ts_js(text)
    if lexed.syntax_error is not None:
        return [f"SEC-01: {rel_path}: syntax error during security scan ({lexed.syntax_error})"]
    errors: list[str] = []
    if PRIVATE_PREFS_SCHEME_RE.search(lexed.code_with_strings):
        errors.append(f"SEC-01: {rel_path}: forbidden private URL scheme ('App-Prefs:' / 'prefs:')")
    for label, pattern in FORBIDDEN_SOURCE_EGRESS_PATTERNS:
        if pattern.search(lexed.code):
            errors.append(f"SEC-01: {rel_path}: forbidden R1 network/CloudKit API '{label}'")
    return errors


def _check_signing_hygiene(rel_path: str, raw: bytes) -> list[str]:
    text = raw.decode("utf-8", errors="replace")
    return [
        f"SEC-01: {rel_path}: tracked file contains forbidden signing credential ({label})"
        for label, pattern in FORBIDDEN_SIGNING_PATTERNS
        if pattern.search(text)
    ]


def _check_release_payload_security(payload: Path | None) -> list[str]:
    if payload is None or not payload.is_dir():
        return ["SEC-01: MODE=r1-release requires an existing PAYLOAD directory containing release-manifest.json"]
    manifest_path = payload / "release-manifest.json"
    if not manifest_path.is_file():
        return [f"SEC-01: release payload missing '{manifest_path.as_posix()}'"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"SEC-01: release-manifest.json failed to parse ({exc})"]
    if not isinstance(manifest, dict):
        return ["SEC-01: release-manifest.json must be a JSON object"]
    errors: list[str] = []
    for path in sorted(payload.rglob("*.entitlements")):
        if path.is_file():
            rel = path.relative_to(payload).as_posix()
            errors.extend(_check_entitlements_plist(f"payload/{rel}", path.read_bytes()))
    for path in sorted(payload.rglob("Info.plist")):
        if path.is_file():
            rel = path.relative_to(payload).as_posix()
            errors.extend(_check_info_plist(f"payload/{rel}", path.read_bytes()))
    return errors


def check_security(
    root: Path,
    *,
    staged: bool = False,
    mode: SecurityMode = SecurityMode.BASELINE,
    payload: Path | None = None,
) -> tuple[list[str], dict[str, int]]:
    """Run the R1 SEC-01 non-network baseline check over entitlements, plists, and shipped code."""
    all_paths = list_repo_files(root, staged=staged)
    if not all_paths and not staged:
        all_paths = sorted(
            p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and ".git" not in p.parts
        )

    entitlement_paths = [p for p in all_paths if p.endswith(".entitlements")]
    plist_paths = [p for p in all_paths if p.startswith("platform/") and p.endswith("Info.plist")]
    source_paths = [p for p in all_paths if _is_shipped_source(p)]
    signing_paths = [p for p in all_paths if p in SIGNING_SCAN_FILES or p.endswith(SIGNING_SCAN_SUFFIXES)]

    needed = sorted({*entitlement_paths, *plist_paths, *source_paths, *signing_paths})
    staged_blobs = read_staged_blobs_batch(root, needed) if staged else {}

    errors: list[str] = []
    for rel_path in entitlement_paths:
        raw = _read_bytes(root, rel_path, staged_blobs, staged=staged)
        if raw is not None:
            errors.extend(_check_entitlements_plist(rel_path, raw))
    for rel_path in plist_paths:
        raw = _read_bytes(root, rel_path, staged_blobs, staged=staged)
        if raw is not None:
            errors.extend(_check_info_plist(rel_path, raw))
    for rel_path in source_paths:
        raw = _read_bytes(root, rel_path, staged_blobs, staged=staged)
        if raw is not None:
            errors.extend(_check_shipped_source(rel_path, raw))
    for rel_path in signing_paths:
        raw = _read_bytes(root, rel_path, staged_blobs, staged=staged)
        if raw is not None:
            errors.extend(_check_signing_hygiene(rel_path, raw))

    if mode is SecurityMode.R1_RELEASE:
        errors.extend(_check_release_payload_security(payload))

    return errors, {
        "entitlements": len(entitlement_paths),
        "info_plists": len(plist_paths),
        "sources": len(source_paths),
        "signing_files": len(signing_paths),
    }


def configure_check_security_parser(parser: argparse.ArgumentParser) -> None:
    """Attach CLI arguments for tools/repo check-security (SEC-01)."""
    parser.add_argument("--staged", action="store_true", help="Validate staged git index blobs")
    parser.add_argument(
        "--mode",
        choices=[m.value for m in SecurityMode],
        default=SecurityMode.BASELINE.value,
        help="Security check mode (default: baseline)",
    )
    parser.add_argument("--payload", type=Path, default=None, help="Release payload directory for --mode r1-release")


def run_check_security_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute tools/repo check-security (SEC-01)."""
    payload = None if args.payload is None else (args.payload if args.payload.is_absolute() else root / args.payload)
    errors, stats = check_security(
        root,
        staged=args.staged,
        mode=SecurityMode(args.mode),
        payload=payload,
    )
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    print(
        f"SEC-01: OK (entitlements={stats['entitlements']}, info_plists={stats['info_plists']}, "
        f"sources={stats['sources']}, signing_files={stats['signing_files']})"
    )
    return 0
