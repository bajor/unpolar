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
    "/Metal.framework",
    "/MetalKit.framework",
    "/MetalPerformanceShaders.framework",
    "/MetalPerformanceShadersGraph.framework",
)

FORBIDDEN_LLAMA_LINK_MARKERS: tuple[str, ...] = (
    "LlamaRuntime",
    "libllama",
)

FORBIDDEN_SYMBOL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("NSURLSession symbol", re.compile(r"\b_?OBJC_CLASS_\$_NSURLSession\b")),
    ("CKContainer symbol", re.compile(r"\b_?OBJC_CLASS_\$_CKContainer\b")),
    ("StoreKit symbol", re.compile(r"\b_?SKPaymentQueue\b|\$s8StoreKit")),
    ("NWConnection symbol", re.compile(r"\b_?nw_connection_create\b")),
)

IOS_FORBIDDEN_SYMBOL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ggml Metal backend symbol (PERF-08)", re.compile(r"(?:^|[\s:])_?ggml_backend_metal_\w*\b")),
)

FORBIDDEN_LLAMA_SYMBOL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "llama.cpp C API symbol (BUILD-01/REL-01)",
        re.compile(
            r"(?:^|[\s:])_?llama_(?:model|context|init|decode|encode|batch|vocab|"
            r"tokenize|detokenize|backend|memory|free|sampler|state|get_logits)\w*\b"
        ),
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
XCODE_DEBUG_TEST_FRAMEWORKS: frozenset[str] = frozenset(
    {
        "Testing.framework",
        "XCTAutomationSupport.framework",
        "XCTest.framework",
        "XCTestCore.framework",
        "XCTestSupport.framework",
        "XCUIAutomation.framework",
        "XCUnit.framework",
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
    "InertExtensionBridgeBenchmarks/testInertExtensionLoadSmokeMetric",
    "InertExtensionBridgeBenchmarks/testSyntheticBridgeRoundtripSmokeMetric",
    "InertExtensionBridgeBenchmarks/testRepeatedInertExtensionLifecycleTransitionsExploration",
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
    "UnpolarIOSSafariLifecycleTests/test045aBundledXAndInstagramOnIPadOS",
    "UnpolarIOSStoreQualificationTests/testB1ConcurrentWritesAndReadsAcrossAppAndExtensionOnIPadOS",
    "UnpolarIOSStoreQualificationTests/testB2InterruptedCommitKillAndReopenOnIPadOS",
    "UnpolarIOSStoreQualificationTests/testB3B4B5RestartUnavailableAndBoundedReadsOnIPadOS",
    "UnpolarIOSProtectedStorageTests/testB1B2CrossProcessProtectionClassesBackupExclusionAndReopenOnIPadOS",
    "UnpolarIOSProtectedStorageTests/testB4LockedAndUnavailableBoundariesWithCleanDiagnosticsOnIPadOS",
    "UnpolarIOSBundledModelTests/testB3ContainingAppAndExtensionMmapSameReadOnlyBundledModelOnIPadOS",
    "UnpolarIOSBundledModelTests/test072aPhysicalThreePIDHandlerPeakWithFilledCache",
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
    "UnpolarMacOSStoreQualificationTests/testB1ConcurrentWritesAndReadsAcrossAppAndExtensionOnMacOS",
    "UnpolarMacOSStoreQualificationTests/testB2InterruptedCommitKillAndReopenOnMacOS",
    "UnpolarMacOSStoreQualificationTests/testB3B4B5RestartUnavailableAndBoundedReadsOnMacOS",
    "UnpolarMacOSProtectedStorageTests/testB1B3CrossProcessBackupExclusionAndReopenOnMacOS",
    "UnpolarMacOSProtectedStorageTests/testB4LockedAndUnavailableBoundariesWithCleanDiagnosticsOnMacOS",
    "UnpolarMacOSBundledModelTests/testB3ContainingAppAndExtensionMmapSameReadOnlyBundledModelOnMacOS",
)


def scan_binary_links(
    binary_name: str,
    otool_stdout: str,
    *,
    forbid_metal: bool = False,
    forbid_llama: bool = False,
) -> list[str]:
    """Scan otool -L output for forbidden frameworks, iOS Metal frameworks, and post-R1 LlamaRuntime/libllama."""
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
    if forbid_llama:
        errors.extend(
            f"REL-01: {binary_name} links forbidden post-R1 llama.cpp library '{marker}'"
            for marker in FORBIDDEN_LLAMA_LINK_MARKERS
            if marker in otool_stdout
        )
    return errors


def scan_binary_symbols(
    binary_name: str,
    nm_stdout: str,
    *,
    forbid_metal: bool = False,
    forbid_llama_symbols: bool = False,
) -> list[str]:
    """Scan full nm output (external + local/private-external symbols) for forbidden runtime/API symbols."""
    patterns = list(FORBIDDEN_SYMBOL_PATTERNS)
    if forbid_metal:
        patterns.extend(IOS_FORBIDDEN_SYMBOL_PATTERNS)
    if forbid_llama_symbols:
        patterns.extend(FORBIDDEN_LLAMA_SYMBOL_PATTERNS)
    return [
        f"REL-01: {binary_name} contains forbidden symbol ({label})" for label, pat in patterns if pat.search(nm_stdout)
    ]


def inspect_signed_entitlement_output(
    bundle_name: str,
    codesign_stdout: str,
    *,
    allowed_keys: frozenset[str],
    require_sandbox: bool,
) -> list[str]:
    """Parse XML codesign entitlements and enforce allowed macOS keys, mach exceptions, and sandbox."""
    try:
        ent = plistlib.loads(codesign_stdout.encode("utf-8"))
    except (plistlib.InvalidFileException, ValueError) as exc:
        return [f"APPLE-01: failed to parse signed entitlements for {bundle_name}: {exc}"]
    if not isinstance(ent, dict):
        return [f"APPLE-01: signed entitlements for {bundle_name} is not a dict"]
    errors: list[str] = []
    unexpected = sorted(set(ent.keys()) - allowed_keys)
    if unexpected:
        errors.append(f"REL-01: {bundle_name} has disallowed signed entitlement keys: {unexpected}")
    mach_exc = ent.get("com.apple.security.temporary-exception.mach-lookup.global-name")
    if isinstance(mach_exc, list):
        bad_mach = sorted(str(s) for s in mach_exc if str(s) not in MACOS_DEBUG_ALLOWED_MACH_EXCEPTIONS)
        if bad_mach:
            errors.append(f"REL-01: {bundle_name} has disallowed mach-lookup exceptions: {bad_mach}")
    if require_sandbox and ent.get("com.apple.security.app-sandbox") is not True:
        errors.append(f"SEC-01: {bundle_name} missing com.apple.security.app-sandbox = true")
    if "com.apple.security.application-groups" not in ent:
        errors.append(f"APPLE-01: {bundle_name} missing com.apple.security.application-groups entitlement")
    return errors


def embedded_framework_binaries(
    frameworks_dir: Path,
    *,
    macos: bool,
    skip_names: frozenset[str] = frozenset(),
) -> list[Path]:
    """Discover main Mach-O binaries inside embedded *.framework bundles (excluding optional skip_names)."""
    if not frameworks_dir.is_dir():
        return []
    binaries: list[Path] = []
    for fw_bundle in sorted(frameworks_dir.glob("*.framework")):
        if fw_bundle.name in skip_names:
            continue
        name = fw_bundle.stem
        candidates = (fw_bundle / "Versions" / "A" / name, fw_bundle / name) if macos else (fw_bundle / name,)
        for candidate in candidates:
            if candidate.is_file():
                binaries.append(candidate)
                break
    return binaries


def inspect_macho_entitlement_output(
    binary_name: str,
    otool_stdout: str,
    *,
    allowed_keys: frozenset[str],
    expected_groups: list[str],
) -> list[str]:
    """Parse hex-dumped Mach-O __TEXT,__entitlements section and enforce allowed iOS entitlement keys."""
    raw = bytearray()
    for line in otool_stdout.splitlines():
        parts = line.strip().split("\t", 1)
        if len(parts) != 2:
            continue
        for tok in parts[1].split():
            if len(tok) == 2:
                raw.append(int(tok, 16))
            elif len(tok) % 2 == 0:
                raw.extend(bytes.fromhex(tok)[::-1])
    data = bytes(raw).rstrip(b"\x00")
    if not data:
        return [f"APPLE-01: {binary_name} missing embedded __TEXT,__entitlements plist"]
    try:
        ent = plistlib.loads(data)
    except (plistlib.InvalidFileException, ValueError) as exc:
        return [f"APPLE-01: failed to parse Mach-O entitlements in {binary_name}: {exc}"]
    if not isinstance(ent, dict):
        return [f"APPLE-01: Mach-O entitlements in {binary_name} is not a dict"]
    errors: list[str] = []
    unexpected = sorted(set(ent.keys()) - allowed_keys)
    if unexpected:
        errors.append(f"REL-01: {binary_name} has disallowed embedded iOS entitlement keys: {unexpected}")
    if ent.get("com.apple.security.application-groups") != expected_groups:
        errors.append(
            f"APPLE-01: {binary_name} embedded application-groups="
            f"{ent.get('com.apple.security.application-groups')!r}, expected {expected_groups!r}"
        )
    return errors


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
