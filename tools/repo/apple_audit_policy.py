"""Authoritative static audit constants for Apple binary, signing, and entitlement verification (Task 018)."""

from __future__ import annotations

import plistlib
import re
from pathlib import Path
from typing import Any

FORBIDDEN_SIGNING_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("concrete DEVELOPMENT_TEAM", re.compile(r'DEVELOPMENT_TEAM\s*[:=]\s*"?[A-Z0-9]{10}"?')),
    (
        "private Apple signing identity",
        re.compile(r"Apple (?:Development|Distribution):\s*[^\"'\n]+"),
    ),
    (
        "private iPhone/Mac certificate",
        re.compile(r"(?:iPhone|Mac|3rd Party Mac) (?:Developer|Distribution):\s*[^\"'\n]+"),
    ),
    (
        "provisioning profile specifier",
        re.compile(r'PROVISIONING_PROFILE_SPECIFIER\s*[:=]\s*"?[A-Za-z0-9._-]+"?'),
    ),
)

FORBIDDEN_LINK_MARKERS: tuple[str, ...] = (
    "StoreKit.framework",
    "CloudKit.framework",
    "/Network.framework",
)

IOS_FORBIDDEN_LINK_MARKERS: tuple[str, ...] = (
    "Metal.framework",
    "MetalKit.framework",
    "MetalPerformanceShaders.framework",
)

FORBIDDEN_SYMBOL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("NSURLSession symbol", re.compile(r"\b_?OBJC_CLASS_\$_NSURLSession\b")),
    ("CKContainer symbol", re.compile(r"\b_?OBJC_CLASS_\$_CKContainer\b")),
    ("StoreKit symbol", re.compile(r"\b_?SKPaymentQueue\b|\$s8StoreKit")),
    ("NWConnection symbol", re.compile(r"\b_?nw_connection_create\b")),
)

FORBIDDEN_LLAMA_SYMBOL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "llama.cpp C API symbol (BUILD-01/REL-01)",
        re.compile(r"(?:^|[\s:])_?llama_(?:model|context|decode|batch|vocab|tokenize|backend)\w*\b"),
    ),
)

MACOS_DEBUG_ALLOWED_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "com.apple.security.app-sandbox",
        "com.apple.security.application-groups",
        "com.apple.security.get-task-allow",
        "com.apple.security.temporary-exception.files.absolute-path.read-only",
        "com.apple.security.temporary-exception.mach-lookup.global-name",
    }
)
MACOS_DEBUG_ALLOWED_MACH_EXCEPTIONS: frozenset[str] = frozenset(
    {
        "com.apple.testmanagerd",
        "com.apple.dt.testmanagerd.runner",
        "com.apple.coresymbolicationd",
    }
)
MACOS_RELEASE_ALLOWED_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "com.apple.security.app-sandbox",
        "com.apple.security.application-groups",
        "com.apple.security.get-task-allow",
    }
)
IOS_MACHO_ALLOWED_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "application-identifier",
        "com.apple.security.application-groups",
        "keychain-access-groups",
        "get-task-allow",
    }
)
MACOS_SOURCE_PLISTS: tuple[str, ...] = (
    "platform/apple/macos/App/Info.plist",
    "platform/apple/macos/Extension/Info.plist",
    "platform/apple/macos/InferenceXPC/Info.plist",
)
DEVICE_ONLY_PERF_BENCHMARKS: tuple[str, ...] = (
    "LaunchIdleSmokeBenchmarks/testApplicationLaunchSmokeMetric",
    "LaunchIdleSmokeBenchmarks/testApplicationWarmLaunchSmokeMetric",
    "LaunchIdleSmokeBenchmarks/testApplicationIdleMemorySmokeMetric",
)
DEVICE_ONLY_IOS_TESTS: tuple[str, ...] = (
    *DEVICE_ONLY_PERF_BENCHMARKS,
    "UnpolarIOSSafariFixtureRouteTests/testSafariLoadsInertFixtureContentScriptAcrossRepeatedRuns",
    "UnpolarIOSSafariFixtureRouteTests/testSafariNativeBridgeRoundTripAndOriginMismatchWithAppClosed",
    "UnpolarIOSSafariLifecycleTests/testB1PopupPermissionsAndBadgeOnIPadOS",
    "UnpolarIOSSafariLifecycleTests/testB2ConcurrentNativeMessagesAndWindowIdsOnIPadOS",
    "UnpolarIOSSafariLifecycleTests/testB4CachedBackgroundNewTabOnIPadOS",
    "UnpolarIOSSafariLifecycleTests/testB5ReturnToSafariFromAppOnIPadOS",
    "UnpolarIOSSafariLifecycleTests/testB6CanaryBehaviorWithContainingAppClosedOnIPadOS",
)
DEVICE_ONLY_MACOS_TESTS: tuple[str, ...] = (
    *DEVICE_ONLY_PERF_BENCHMARKS,
    "UnpolarMacOSSafariFixtureRouteTests/testSafariLoadsInertFixtureContentScriptAcrossRepeatedRuns",
    "UnpolarMacOSSafariFixtureRouteTests/testSafariNativeBridgeRoundTripAndOriginMismatchWithAppClosed",
    "UnpolarMacOSSafariLifecycleTests/testB1PopupPermissionsAndBadgeOnMacOS",
    "UnpolarMacOSSafariLifecycleTests/testB2ConcurrentNativeMessagesAndWindowIdsOnMacOS",
    "UnpolarMacOSSafariLifecycleTests/testB3SideBySideFocusAndStaleBatchOnMacOS",
    "UnpolarMacOSSafariLifecycleTests/testB4CachedBackgroundNewTabOnMacOS",
    "UnpolarMacOSSafariLifecycleTests/testB6CanaryBehaviorWithContainingAppClosedOnMacOS",
)


def scan_binary_links(binary_name: str, otool_stdout: str, *, forbid_metal: bool = False) -> list[str]:
    """Scan otool -L output for always-forbidden frameworks and iOS-forbidden Metal frameworks."""
    errors = [
        f"REL-01: {binary_name} links forbidden framework '{marker}'"
        for marker in FORBIDDEN_LINK_MARKERS
        if marker in otool_stdout
    ]
    if forbid_metal:
        errors.extend(
            f"PERF-08: {binary_name} links forbidden iOS Metal framework '{marker}'"
            for marker in IOS_FORBIDDEN_LINK_MARKERS
            if marker in otool_stdout
        )
    return errors


def scan_binary_symbols(
    binary_name: str,
    nm_stdout: str,
    *,
    forbid_llama_symbols: bool = False,
) -> list[str]:
    """Scan nm -g (defined + undefined external symbols) for forbidden runtime/API symbols."""
    patterns = (
        (*FORBIDDEN_SYMBOL_PATTERNS, *FORBIDDEN_LLAMA_SYMBOL_PATTERNS)
        if forbid_llama_symbols
        else FORBIDDEN_SYMBOL_PATTERNS
    )
    return [
        f"REL-01: {binary_name} contains forbidden symbol ({label})" for label, pat in patterns if pat.search(nm_stdout)
    ]


def scan_private_signing_identities(text: str) -> list[str]:
    """Return labels of any concrete signing identity, Team ID, or profile specifier found in text."""
    return [label for label, pattern in FORBIDDEN_SIGNING_PATTERNS if pattern.search(text)]


def inspect_plist_values(plist_path: Path, expected: dict[str, Any]) -> list[str]:
    """Verify required keys and exact values in a built Info.plist."""
    if not plist_path.is_file():
        return [f"APPLE-01: missing built Info.plist at {plist_path}"]
    data = plistlib.loads(plist_path.read_bytes())
    errors: list[str] = []
    for key, exp_val in expected.items():
        if data.get(key) != exp_val:
            errors.append(
                f"APPLE-01: {plist_path.parent.name} Info.plist {key}={data.get(key)!r}, expected {exp_val!r}"
            )
    return errors


def scan_shared_settings_and_logs(
    root: Path,
    *,
    project_spec_rel: Path,
    pbxproj_rel: Path,
    xcodeproj_rel: Path,
    log_chunks: list[str],
) -> list[str]:
    """Scan shared Xcode project files, macOS plists, and build logs for private signing leaks."""
    errors: list[str] = []
    shared_files = [
        root / project_spec_rel,
        root / pbxproj_rel,
        *sorted((root / xcodeproj_rel / "xcshareddata" / "xcschemes").glob("*.xcscheme")),
    ]
    for path in shared_files:
        if not path.is_file():
            continue
        hits = scan_private_signing_identities(path.read_text(encoding="utf-8", errors="replace"))
        if hits:
            errors.append(f"APPLE-01 (A1): private signing identity in {path.relative_to(root).as_posix()}: {hits}")

    for mac_plist_rel in MACOS_SOURCE_PLISTS:
        plist_path = root / mac_plist_rel
        if plist_path.is_file() and "TeamIdentifierPrefix" in plist_path.read_text(encoding="utf-8", errors="replace"):
            errors.append(f"APPLE-01: source {mac_plist_rel} contains forbidden TeamIdentifierPrefix")

    for idx, chunk in enumerate(log_chunks, start=1):
        hits = scan_private_signing_identities(chunk)
        if hits:
            errors.append(f"APPLE-01 (A1): private signing identity leaked in xcodebuild log #{idx}: {hits}")
    return errors
