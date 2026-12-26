"""Native behavioral, architecture, and seeded-deviation tests for task 031 (B1-B5, A1-A3, @task-031)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tools.repo.import_graph import check_import_graph
from tools.repo.privacy_check import (
    audit_private_container,
    check_privacy,
)
from tools.repo.source_quality import check_source_quality
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

QUAL_JSON = REPO_ROOT / "docs" / "protected-app-group-storage-qualification.json"
QUAL_MD = REPO_ROOT / "docs" / "protected-app-group-storage-qualification.md"
RAW_SECRET_PATTERNS = (
    re.compile(r"\b00008\d{3}-[0-9A-Fa-f]{16}\b"),
    re.compile(r"/Users/[^/\s]+"),
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
)


def _copy_protected_storage_package(dst: Path) -> None:
    """Build a minimal SwiftPM workspace containing SharedContracts, stores, and AppGroupStore."""
    shutil.copytree(REPO_ROOT / "shared/contracts/swift/Sources", dst / "shared/contracts/swift/Sources")
    shutil.copytree(REPO_ROOT / "features/consent/swift/Domain", dst / "features/consent/swift/Domain")
    shutil.copytree(REPO_ROOT / "features/consent/swift/Adapters", dst / "features/consent/swift/Adapters")
    shutil.copytree(REPO_ROOT / "features/consent/swift/Composition", dst / "features/consent/swift/Composition")
    shutil.copytree(REPO_ROOT / "features/filter-settings/swift/Domain", dst / "features/filter-settings/swift/Domain")
    shutil.copytree(
        REPO_ROOT / "features/filter-settings/swift/Adapters", dst / "features/filter-settings/swift/Adapters"
    )
    shutil.copytree(REPO_ROOT / "platform/apple/shared/store", dst / "platform/apple/shared/store")
    (dst / "worker").mkdir(parents=True)
    (dst / "Package.swift").write_text(
        "// swift-tools-version: 6.2\n"
        "import PackageDescription\n\n"
        "let package = Package(\n"
        '    name: "ProtectedStorageProbe",\n'
        "    platforms: [.macOS(.v26)],\n"
        "    targets: [\n"
        '        .target(name: "SharedContracts", path: "shared/contracts/swift/Sources"),\n'
        '        .target(name: "ConsentDomain", dependencies: ["SharedContracts"],'
        ' path: "features/consent/swift/Domain"),\n'
        '        .target(name: "ConsentAdapters", dependencies: ["ConsentDomain", "SharedContracts"],'
        ' path: "features/consent/swift/Adapters"),\n'
        '        .target(name: "ConsentComposition", dependencies: ["ConsentDomain", "ConsentAdapters", "SharedContracts"],'
        ' path: "features/consent/swift/Composition"),\n'
        '        .target(name: "FilterSettingsDomain", dependencies: ["SharedContracts"],'
        ' path: "features/filter-settings/swift/Domain"),\n'
        '        .target(name: "FilterSettingsAdapters", dependencies: ["FilterSettingsDomain", "SharedContracts"],'
        ' path: "features/filter-settings/swift/Adapters"),\n'
        '        .target(name: "AppGroupStoreAdapter", path: "platform/apple/shared/store"),\n'
        "        .executableTarget(\n"
        '            name: "ProtectedWorker",\n'
        '            dependencies: ["SharedContracts", "ConsentDomain", "ConsentAdapters", "ConsentComposition",'
        ' "FilterSettingsDomain", "FilterSettingsAdapters", "AppGroupStoreAdapter"],\n'
        '            path: "worker"\n'
        "        ),\n"
        "    ]\n"
        ")\n",
        encoding="utf-8",
    )
    (dst / "worker/main.swift").write_text(
        "import AppGroupStoreAdapter\n"
        "import ConsentAdapters\n"
        "import ConsentDomain\n"
        "import FilterSettingsAdapters\n"
        "import FilterSettingsDomain\n"
        "import Foundation\n"
        "import SharedContracts\n\n"
        "let args = CommandLine.arguments\n"
        'let mode = args.count > 1 ? args[1] : "ext-write"\n'
        "let container = URL(fileURLWithPath: args[2], isDirectory: true)\n"
        "let privateDir = args.count > 3 ? URL(fileURLWithPath: args[3], isDirectory: true) : nil\n"
        'let digest = try SHA256Digest("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")\n'
        'let syntheticDomain = "synthetic-031-secret.example"\n'
        'let syntheticVersion = "r1-synthetic-031-v1"\n\n'
        "let appGroup = AppGroupStore { .available(container) }\n"
        "let consentStore = ConsentFileStore(containerURL: container)\n"
        "let filterStore = FilterRevisionFileStore(containerURL: container)\n\n"
        'if mode == "ext-write" {\n'
        "    guard case .success = appGroup.prepareLayout() else { exit(2) }\n"
        "    let consent = try ConsentRecord(\n"
        "        consentRevision: 1, decision: .accepted, documentVersion: syntheticVersion,\n"
        '        documentDigest: digest, recordedAtUtc: "2026-12-26T16:00:00Z", appVersion: "0.1.0"\n'
        "    )\n"
        "    _ = try consentStore.write(consent, expectedRevision: 0, role: .extensionHandler).get()\n"
        "    let filter = try StoredDomainFilter(\n"
        '        filterId: try FilterId("flt-031"), domain: try RegistrableDomain(syntheticDomain),\n'
        '        active: true, questionIds: [try QuestionId("q-031")]\n'
        "    )\n"
        "    let rev = try FilterRevisionRecord(filterRevision: 1, filters: [filter])\n"
        "    _ = try filterStore.write(rev, expectedRevision: 0, role: .extensionHandler).get()\n"
        "    let marker = RuntimeCrashMarker(\n"
        '        pid: getpid(), bootSessionId: "mac-worker-031", phase: .decode, startedAtEpochMs: 1_700_000_000_000\n'
        "    )\n"
        "    guard case .success = appGroup.writeCrashMarker(marker) else { exit(3) }\n"
        '    print("EXT_WRITE_OK:pid=\\(getpid())")\n'
        '} else if mode == "app-read-audit" {\n'
        "    guard\n"
        "        case .success(.present(let consent)) = consentStore.read(),\n"
        "        case .success(.present(let filters)) = filterStore.read(),\n"
        "        case .success(let marker?) = appGroup.readCrashMarker(),\n"
        "        case .success(let audit) = appGroup.inspectLayout(),\n"
        "        case .success(let sensStage) = appGroup.inspectLiveStagingTempFile(in: .sensitive),\n"
        "        case .success(let rtStage) = appGroup.inspectLiveStagingTempFile(in: .runtimeState)\n"
        "    else { exit(4) }\n"
        "    let rulesOK = audit.passesPlatformRules(sensitiveStaging: sensStage, runtimeStaging: rtStage)\n"
        "    let dataOK = consent.consentRevision == 1 && filters.filters.count == 1 && marker.pid != getpid()\n"
        "    guard rulesOK && dataOK else {\n"
        '        print("APP_AUDIT_FAIL:rules=\\(rulesOK):backup=\\(audit.allExcludedFromBackup):stageBackup=\\(sensStage.isExcludedFromBackup && rtStage.isExcludedFromBackup)")\n'
        "        exit(5)\n"
        "    }\n"
        '    print("APP_AUDIT_OK:pid=\\(getpid()):markerPid=\\(marker.pid):backup=\\(audit.allExcludedFromBackup):claimsIOS=\\(audit.claimsIOSProtectionOnMacOS)")\n'
        '} else if mode == "b4-boundaries" {\n'
        "    guard let priv = privateDir else { exit(6) }\n"
        "    let unavailGroup = AppGroupStore { .unavailable(.containerNotProvisioned) }\n"
        "    let marker = RuntimeCrashMarker(\n"
        '        pid: getpid(), bootSessionId: "mac-b4", phase: .load, startedAtEpochMs: 1_700_000_000_000\n'
        "    )\n"
        "    let unavailRes = unavailGroup.writeCrashMarker(marker)\n"
        '    let lockedRoot = container.appendingPathComponent("locked-031", isDirectory: true)\n'
        '    let lockedSens = lockedRoot.appendingPathComponent("Sensitive", isDirectory: true)\n'
        "    try FileManager.default.createDirectory(at: lockedSens, withIntermediateDirectories: true)\n"
        "    try FileManager.default.setAttributes([.posixPermissions: 0o000], ofItemAtPath: lockedSens.path)\n"
        "    defer { try? FileManager.default.setAttributes([.posixPermissions: 0o700], ofItemAtPath: lockedSens.path) }\n"
        "    let lockedFilter = try StoredDomainFilter(\n"
        '        filterId: try FilterId("flt-031-secret"), domain: try RegistrableDomain(syntheticDomain),\n'
        '        active: true, questionIds: [try QuestionId("q-031-secret")]\n'
        "    )\n"
        "    let lockedRecord = try FilterRevisionRecord(filterRevision: 1, filters: [lockedFilter])\n"
        "    let lockedRes = FilterRevisionFileStore(containerURL: lockedRoot).write(lockedRecord, expectedRevision: 0, role: .extensionHandler)\n"
        '    let unavailFilterRes = FilterRevisionFileStore { .unavailable(reason: "container_missing") }.write(lockedRecord, expectedRevision: 0, role: .containingApp)\n'
        '    var diag = ""\n'
        '    if case .failure(let e) = lockedRes { diag += e.description + " " }\n'
        '    if case .failure(let e) = unavailFilterRes { diag += e.description + " " }\n'
        "    let lockedGroupRes = AppGroupStore { .available(lockedRoot) }.prepareLayout()\n"
        "    let appGroupNeverClaimsLockedOnMac: Bool\n"
        "    if case .error(.ioFailure) = lockedGroupRes { appGroupNeverClaimsLockedOnMac = true } else { appGroupNeverClaimsLockedOnMac = false }\n"
        "    let filterNeverClaimsLockedOnMac: Bool\n"
        "    if case .failure(.ioFailure) = lockedRes { filterNeverClaimsLockedOnMac = true } else { filterNeverClaimsLockedOnMac = false }\n"
        "    let violations = AppGroupStore.auditPrivateContainer(directories: [priv])\n"
        '    let clean = !diag.contains(syntheticDomain) && !diag.contains("flt-031-secret")\n'
        "    if unavailRes == .unavailable(.containerNotProvisioned),\n"
        "        filterNeverClaimsLockedOnMac,\n"
        "        appGroupNeverClaimsLockedOnMac,\n"
        "        case .failure(.unavailable) = unavailFilterRes,\n"
        "        violations.isEmpty, clean\n"
        "    {\n"
        '        print("B4_OK:diag=\\(diag)")\n'
        "    } else {\n"
        '        print("B4_FAIL:violations=\\(violations):clean=\\(clean)")\n'
        "        exit(7)\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )


def _build_worker(pkg_dir: Path) -> Path:
    proc = subprocess.run(
        ["swift", "build", "--product", "ProtectedWorker"],
        cwd=pkg_dir,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"ProtectedWorker build failed:\n{proc.stdout}\n{proc.stderr}")
    bin_proc = subprocess.run(
        ["swift", "build", "--show-bin-path"],
        cwd=pkg_dir,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=True,
    )
    return Path(bin_proc.stdout.strip()) / "ProtectedWorker"


def validate_protected_storage_qualification(payload: dict[str, Any]) -> None:
    """Validate task 031 qualification evidence covers floor-mobile and floor-mac honestly."""
    rows = payload.get("device_coverage")
    if not isinstance(rows, list) or not rows:
        raise ValueError("device_coverage must be a non-empty list")
    by_id = {row["row_id"]: row for row in rows}
    if "floor-ipad" not in by_id or "floor-mac" not in by_id:
        raise ValueError("device_coverage must record both floor-ipad and floor-mac")
    ipad = by_id["floor-ipad"]
    if ipad.get("status") != "observed" or ipad.get("distinct_app_and_ext_pids") is not True:
        raise ValueError("floor-ipad must record real observed app + .appex evidence")
    if ipad.get("all_sensitive_complete_ios") is not True or ipad.get("all_runtime_after_first_unlock_ios") is not True:
        raise ValueError("floor-ipad must verify NSFileProtectionComplete and CompleteUntilFirstUserAuthentication")
    if ipad.get("all_excluded_from_backup") is not True or ipad.get("zero_sqlite_sidecars") is not True:
        raise ValueError("floor-ipad must verify backup exclusion and zero SQLite sidecars")

    mac = by_id["floor-mac"]
    if mac.get("status") not in ("observed", "observed_signed_host_and_workers"):
        raise ValueError(f"floor-mac has invalid status {mac.get('status')!r}")
    if mac.get("claims_ios_protection_on_macos") is not False:
        raise ValueError("floor-mac must never claim iOS protection classes")
    if mac.get("all_excluded_from_backup") is not True or mac.get("zero_sqlite_sidecars") is not True:
        raise ValueError("floor-mac must verify backup exclusion and zero SQLite sidecars")


class Task031ProtectedAppGroupStorageTests(unittest.TestCase):
    """@task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-consent-20261226-02 @entry-filter-settings-20261226-02 @entry-model-management-20261226-02 @entry-platform-apple-20261226-02 architecture checks (A1-A3) and seeded deviations."""

    def test_a1_priv03_rejects_fixture_store_in_app_private_container(self) -> None:
        """@task-031 @REQ-SENSITIVE-BY-DEFAULT A1: PRIV-03 passes clean tree and fails naming a fixture store in the app's private container."""
        errors, _ = check_privacy(REPO_ROOT)
        self.assertEqual(errors, [], errors)

        with tempfile.TemporaryDirectory(prefix="unpolar-031-a1-priv-") as tmp:
            priv_root = Path(tmp) / "AppPrivateContainer"
            docs_dir = priv_root / "Documents"
            docs_dir.mkdir(parents=True)
            leaked = docs_dir / "user-preferences.v1.r00000000000000000001.json"
            leaked.write_text('{"schemaVersion":1}\n', encoding="utf-8")

            priv_errors = audit_private_container(priv_root)
            self.assertTrue(priv_errors, "PRIV-03 failed to catch sensitive store placed in private container")
            self.assertTrue(
                any(
                    "user-preferences.v1.r00000000000000000001.json" in err and "UserPreferences" in err
                    for err in priv_errors
                ),
                priv_errors,
            )

            # Seeded adapter writing to .documentDirectory instead of App Group must fail PRIV-03 naming the file.
            fixture_repo = Path(tmp) / "repo"
            bad_adapter = fixture_repo / "features/consent/swift/Adapters/BadPrivateStore.swift"
            bad_adapter.parent.mkdir(parents=True)
            bad_adapter.write_text(
                "import Foundation\n"
                "struct BadPrivateStore {\n"
                "    func url() -> URL? { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first }\n"
                "}\n",
                encoding="utf-8",
            )
            src_errors, _ = check_privacy(fixture_repo)
            self.assertTrue(
                any("BadPrivateStore.swift" in err and ".documentDirectory" in err for err in src_errors),
                src_errors,
            )

    def test_a2_pure01_dep01_and_priv03_keep_protection_and_backup_apis_in_adapters_only(self) -> None:
        """@task-031 @REQ-SENSITIVE-BY-DEFAULT A2: PURE-01, DEP-01, and PRIV-03 confine file protection and backup APIs strictly to adapter targets."""
        graph_report = check_import_graph(REPO_ROOT)
        self.assertEqual(graph_report.errors, (), graph_report.errors)

        with tempfile.TemporaryDirectory(prefix="unpolar-031-a2-") as tmp:
            fixture = Path(tmp) / "repo"
            # Seeded violation 1: Domain file calling isExcludedFromBackup -> fails PURE-01 and PRIV-03.
            bad_domain = fixture / "features/consent/swift/Domain/LeakedProtection.swift"
            bad_domain.parent.mkdir(parents=True)
            bad_domain.write_text(
                "struct LeakedProtection {\n"
                "    func bad() { let flag = isExcludedFromBackup; _ = FileProtectionType.complete; _ = flag }\n"
                "}\n",
                encoding="utf-8",
            )
            # Seeded violation 2: UI file calling FileProtectionType -> fails PRIV-03 (A2).
            bad_ui = fixture / "platform/apple/shared/UI/LeakedUIProtection.swift"
            bad_ui.parent.mkdir(parents=True)
            bad_ui.write_text(
                "struct LeakedUIProtection {\n"
                "    func bad() { _ = FileProtectionType.completeUntilFirstUserAuthentication }\n"
                "}\n",
                encoding="utf-8",
            )
            p_errs, _ = check_privacy(fixture)
            self.assertTrue(any("LeakedProtection.swift" in err for err in p_errs), p_errs)
            self.assertTrue(any("LeakedUIProtection.swift" in err for err in p_errs), p_errs)

            # Confirm PURE-01 specifically rejects isExcludedFromBackup/FileProtectionType in Domain/.
            _git(fixture, "init", "-b", "main")
            shutil.copy2(REPO_ROOT / "modules.yaml", fixture / "modules.yaml")
            _git(fixture, "add", ".")
            sq = check_source_quality(fixture)
            self.assertTrue(any("PURE-01" in err and "isExcludedFromBackup" in err for err in sq.errors), sq.errors)
            self.assertTrue(any("PURE-01" in err and "FileProtectionType" in err for err in sq.errors), sq.errors)

    def test_b5_non_printable_sensitive_types_and_seeded_custom_string_convertible_fails(self) -> None:
        """@task-031 @REQ-SENSITIVE-BY-DEFAULT B5: Sensitive types omit CustomStringConvertible, Logger interpolation is rejected, and seeded conformance fails."""
        # Portable seeded deviation #3: adding CustomStringConvertible to ConsentRecord fails PRIV-03,
        # and interpolating a sensitive record into Logger fails PRIV-03.
        with tempfile.TemporaryDirectory(prefix="unpolar-031-b5-") as tmp:
            fixture = Path(tmp) / "repo"
            bad_domain = fixture / "features/consent/swift/Domain/ConsentRecord.swift"
            bad_domain.parent.mkdir(parents=True)
            bad_domain.write_text(
                (REPO_ROOT / "features/consent/swift/Domain/ConsentRecord.swift").read_text(encoding="utf-8")
                + '\nextension ConsentRecord: CustomStringConvertible {\n    public var description: String { "leak" }\n}\n',
                encoding="utf-8",
            )
            bad_logger = fixture / "platform/apple/shared/Composition/BadLogger.swift"
            bad_logger.parent.mkdir(parents=True)
            bad_logger.write_text(
                "import ConsentDomain\n"
                "import os\n"
                "func logRecord(_ record: ConsentRecord) {\n"
                '    Logger().info("\\(record)")\n'
                "}\n",
                encoding="utf-8",
            )
            bad_alias = fixture / "platform/apple/shared/Composition/BadAliasConformance.swift"
            bad_alias.parent.mkdir(parents=True, exist_ok=True)
            bad_alias.write_text(
                "import ConsentComposition\n"
                'extension ConsentStoreComposition.Record: CustomStringConvertible { public var description: String { "leak" } }\n',
                encoding="utf-8",
            )
            errs, _ = check_privacy(fixture)
            self.assertTrue(any("ConsentRecord" in err and "CustomStringConvertible" in err for err in errs), errs)
            self.assertTrue(
                any("ConsentStoreComposition.Record" in err and "CustomStringConvertible" in err for err in errs), errs
            )
            self.assertTrue(any("BadLogger.swift" in err and "Logger" in err for err in errs), errs)

            # On macOS, verify SwiftLint rejects both direct and Composition-typealias CustomStringConvertible,
            # AND Swift compiler rejects Logger, plain string interpolation, and pattern-bound interpolation.
            if sys.platform == "darwin" and shutil.which("swiftlint") is not None and shutil.which("swift") is not None:
                for bad_swift in (bad_domain, bad_alias):
                    lint_proc = subprocess.run(
                        [
                            "swiftlint",
                            "lint",
                            "--strict",
                            "--no-cache",
                            "--config",
                            str(REPO_ROOT / ".swiftlint.yml"),
                            str(bad_swift),
                        ],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    lint_output = lint_proc.stdout + lint_proc.stderr
                    self.assertNotEqual(
                        lint_proc.returncode,
                        0,
                        f"SwiftLint failed to reject seeded CustomStringConvertible in {bad_swift.name}",
                    )
                    self.assertIn(
                        "priv03_no_sensitive_printable_conformance",
                        lint_output,
                        f"SwiftLint failed for an unexpected reason on {bad_swift.name}:\n{lint_output}",
                    )

                compile_dir = Path(tmp) / "logger-compile-probe"
                _copy_protected_storage_package(compile_dir)
                # Positive control: verify unmodified ProtectedWorker compiles cleanly before running negative probes.
                pos_proc = subprocess.run(
                    ["swift", "build", "--product", "ProtectedWorker"],
                    cwd=compile_dir,
                    capture_output=True,
                    text=True,
                    env=_clean_env(),
                    check=False,
                )
                self.assertEqual(
                    pos_proc.returncode,
                    0,
                    f"Positive control build failed before B5 negative probes:\n{pos_proc.stdout}\n{pos_proc.stderr}",
                )

                negative_snippets = (
                    (
                        "logger-interpolation",
                        "import ConsentDomain\nimport SharedContracts\nimport os\n"
                        'let digest = try SHA256Digest("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")\n'
                        'let rec = try ConsentRecord(consentRevision: 1, decision: .accepted, documentVersion: "v1",'
                        ' documentDigest: digest, recordedAtUtc: "2026-12-26T00:00:00Z", appVersion: "0.1.0")\n'
                        'let logger = Logger(subsystem: "app.unpolar", category: "test")\n'
                        'logger.info("\\(rec)")\n',
                        ("OSLogInterpolation", "CustomStringConvertible", "appendInterpolation"),
                    ),
                    (
                        "domain-only-interpolation",
                        "import ConsentDomain\nimport SharedContracts\n"
                        'let digest = try SHA256Digest("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")\n'
                        'let rec = try ConsentRecord(consentRevision: 1, decision: .accepted, documentVersion: "v1",'
                        ' documentDigest: digest, recordedAtUtc: "2026-12-26T00:00:00Z", appVersion: "0.1.0")\n'
                        '_ = "leak: \\(rec)"\n',
                        ("ambiguous use of 'appendInterpolation'",),
                    ),
                    (
                        "composition-typealias-interpolation",
                        "import ConsentComposition\nimport SharedContracts\n"
                        'let digest = try SHA256Digest("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")\n'
                        "let alias: ConsentStoreComposition.Record = try ConsentStoreComposition.Record("
                        'consentRevision: 1, decision: .accepted, documentVersion: "v1",'
                        ' documentDigest: digest, recordedAtUtc: "2026-12-26T00:00:00Z", appVersion: "0.1.0")\n'
                        '_ = "leak: \\(alias)"\n',
                        ("ambiguous use of 'appendInterpolation'",),
                    ),
                    (
                        "pattern-bound-interpolation",
                        "import ConsentComposition\nimport Foundation\n"
                        'let store = ConsentStoreComposition.makeStore { .available(URL(fileURLWithPath: "/tmp")) }\n'
                        'if case .success(.present(let bound)) = store.read() { _ = "leak: \\(bound)" }\n',
                        ("ambiguous use of 'appendInterpolation'",),
                    ),
                )
                for label, snippet, expected_tokens in negative_snippets:
                    (compile_dir / "worker/main.swift").write_text(snippet, encoding="utf-8")
                    compile_proc = subprocess.run(
                        ["swift", "build", "--product", "ProtectedWorker"],
                        cwd=compile_dir,
                        capture_output=True,
                        text=True,
                        env=_clean_env(),
                        check=False,
                    )
                    compile_output = compile_proc.stdout + compile_proc.stderr
                    self.assertNotEqual(
                        compile_proc.returncode,
                        0,
                        f"{label} of sensitive ConsentRecord unexpectedly compiled!\n{compile_output}",
                    )
                    self.assertTrue(
                        any(tok in compile_output for tok in expected_tokens),
                        f"{label} failed for an unexpected reason (expected one of {expected_tokens}):\n{compile_output}",
                    )

    def test_cross_process_protected_storage_and_seeded_deviations_fail_as_specified(self) -> None:
        """@task-031 @REQ-SENSITIVE-BY-DEFAULT B1/B3/B4/A3: Cross-process storage passes unmodified and seeded backup/fallback deviations fail."""
        # Portable check across Linux + macOS: AppGroupStore defines Sensitive/ + RuntimeState/ + protection classes.
        store_src = (REPO_ROOT / "platform/apple/shared/store/AppGroupStore.swift").read_text(encoding="utf-8")
        self.assertIn('case sensitive = "Sensitive"', store_src)
        self.assertIn('case runtimeState = "RuntimeState"', store_src)
        self.assertIn("FileProtectionType.complete", store_src)
        self.assertIn("FileProtectionType.completeUntilFirstUserAuthentication", store_src)
        self.assertIn("isExcludedFromBackup = true", store_src)

        if sys.platform != "darwin" or shutil.which("swift") is None:
            return

        tm_base: str | None = None
        if sys.platform == "darwin":
            cache_base = Path.home() / ".cache" / "unpolar-031-tests"
            try:
                cache_base.mkdir(parents=True, exist_ok=True)
                tm_base = str(cache_base)
            except OSError:
                tm_base = None
        with tempfile.TemporaryDirectory(prefix="unpolar-031-seeded-", dir=tm_base) as tmp:
            tmp_path = Path(tmp)

            # 1. Baseline 2-process B1 + B3 + B4 + A3 on unmodified code.
            base_pkg = tmp_path / "base"
            _copy_protected_storage_package(base_pkg)
            base_worker = _build_worker(base_pkg)

            container = tmp_path / "app-group"
            priv_dir = tmp_path / "private-container"
            container.mkdir()
            priv_dir.mkdir()

            ext_write = subprocess.run(
                [str(base_worker), "ext-write", str(container)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(ext_write.returncode, 0, ext_write.stdout + ext_write.stderr)
            self.assertIn("EXT_WRITE_OK:", ext_write.stdout)

            app_audit = subprocess.run(
                [str(base_worker), "app-read-audit", str(container)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(app_audit.returncode, 0, app_audit.stdout + app_audit.stderr)
            self.assertIn("APP_AUDIT_OK:", app_audit.stdout)
            self.assertIn("backup=true:claimsIOS=false", app_audit.stdout)

            # Confirm real macOS Time Machine exclusion flag via `tmutil isexcluded` on Sensitive/ and RuntimeState/
            # (non-tautological: container parent is [Included] while Sensitive/ and RuntimeState/ are [Excluded]).
            if shutil.which("tmutil") is not None:
                if tm_base is not None:
                    parent_tm = subprocess.run(
                        ["tmutil", "isexcluded", str(container)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(parent_tm.returncode, 0, parent_tm.stderr)
                    self.assertIn(
                        "[Included]",
                        parent_tm.stdout,
                        f"Expected unexcluded parent dir for non-tautological tmutil check, got: {parent_tm.stdout}",
                    )
                for sub in ("Sensitive", "RuntimeState"):
                    tm_proc = subprocess.run(
                        ["tmutil", "isexcluded", str(container / sub)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(tm_proc.returncode, 0, tm_proc.stderr)
                    self.assertIn(
                        "[Excluded]", tm_proc.stdout, f"tmutil did not report {sub} as excluded: {tm_proc.stdout}"
                    )

            b4_ok = subprocess.run(
                [str(base_worker), "b4-boundaries", str(container), str(priv_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(b4_ok.returncode, 0, b4_ok.stdout + b4_ok.stderr)
            self.assertIn("B4_OK:", b4_ok.stdout)
            self.assertNotIn("synthetic-031-secret.example", b4_ok.stdout)

            # 2a. Seeded deviation #1 (AppGroupStore): Omit backup exclusion -> B2/B3 audit fails.
            dev_backup_pkg = tmp_path / "dev-backup"
            _copy_protected_storage_package(dev_backup_pkg)
            store_file = dev_backup_pkg / "platform/apple/shared/store/AppGroupStore.swift"
            orig_store = store_file.read_text(encoding="utf-8")
            mutated_store = orig_store.replace(
                "values.isExcludedFromBackup = true", "values.isExcludedFromBackup = false"
            )
            self.assertNotEqual(orig_store, mutated_store)
            store_file.write_text(mutated_store, encoding="utf-8")
            dev_backup_worker = _build_worker(dev_backup_pkg)
            dev_backup_dir = tmp_path / "app-group-dev-backup"
            dev_backup_dir.mkdir()
            self.assertEqual(
                subprocess.run(
                    [str(dev_backup_worker), "ext-write", str(dev_backup_dir)],
                    capture_output=True,
                    text=True,
                    check=False,
                ).returncode,
                0,
            )
            backup_fail = subprocess.run(
                [str(dev_backup_worker), "app-read-audit", str(dev_backup_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(backup_fail.returncode, 0, "Seeded missing backup exclusion unexpectedly passed audit")

            # 2b. Seeded deviation #1 (feature adapter Sensitive/ writer): Omit backup exclusion in
            # FilterSettingsAtomicFileIO while keeping AppGroupStore intact -> B2/B3 audit fails on Sensitive/.
            dev_feat_pkg = tmp_path / "dev-backup-feature"
            _copy_protected_storage_package(dev_feat_pkg)
            feat_io_file = dev_feat_pkg / "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift"
            orig_feat_io = feat_io_file.read_text(encoding="utf-8")
            mutated_feat_io = orig_feat_io.replace(
                "values.isExcludedFromBackup = true", "values.isExcludedFromBackup = false"
            )
            self.assertNotEqual(orig_feat_io, mutated_feat_io)
            feat_io_file.write_text(mutated_feat_io, encoding="utf-8")
            dev_feat_worker = _build_worker(dev_feat_pkg)
            dev_feat_dir = tmp_path / "app-group-dev-feat-backup"
            dev_feat_dir.mkdir()
            self.assertEqual(
                subprocess.run(
                    [str(dev_feat_worker), "ext-write", str(dev_feat_dir)],
                    capture_output=True,
                    text=True,
                    check=False,
                ).returncode,
                0,
            )
            feat_backup_fail = subprocess.run(
                [str(dev_feat_worker), "app-read-audit", str(dev_feat_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(
                feat_backup_fail.returncode,
                0,
                f"Seeded feature-adapter missing backup exclusion unexpectedly passed audit: "
                f"{feat_backup_fail.stdout}{feat_backup_fail.stderr}",
            )

            # 2c. Seeded attribute-after-write regression in FilterSettingsAtomicFileIO -> PRIV-03 fails.
            order_fixture = tmp_path / "order-fixture"
            order_adapter = order_fixture / "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift"
            order_adapter.parent.mkdir(parents=True)
            order_adapter.write_text(
                "func writeTempFileAndSync() {\n"
                "    _ = Darwin.write(0, nil, 0)\n"
                '    _ = applyFileAttributes(at: URL(fileURLWithPath: "/tmp/x"))\n'
                "}\n",
                encoding="utf-8",
            )
            order_errs, _ = check_privacy(order_fixture)
            self.assertTrue(
                any("BEFORE writing payload bytes" in e for e in order_errs),
                f"Expected PRIV-03 to catch attributes-after-write ordering regression, got: {order_errs}",
            )

            # 3. Seeded deviation #2: Fall back to private container when group is missing -> B4 fails.
            dev_fallback_pkg = tmp_path / "dev-fallback"
            _copy_protected_storage_package(dev_fallback_pkg)
            fb_store_file = (
                dev_fallback_pkg / "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift"
            )
            orig_fb = fb_store_file.read_text(encoding="utf-8")
            mutated_fb = orig_fb.replace(
                "        guard case .available(let root) = locationProvider() else {\n"
                "            return .failure(unavailableError())\n"
                "        }",
                "        let root: URL\n"
                "        if case .available(let resolved) = locationProvider() { root = resolved }\n"
                f'        else {{ root = URL(fileURLWithPath: "{priv_dir.as_posix()}", isDirectory: true) }}',
            )
            self.assertNotEqual(orig_fb, mutated_fb)
            fb_store_file.write_text(mutated_fb, encoding="utf-8")
            dev_fallback_worker = _build_worker(dev_fallback_pkg)
            b4_fail = subprocess.run(
                [str(dev_fallback_worker), "b4-boundaries", str(container), str(priv_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(b4_fail.returncode, 0, "Seeded private-container fallback unexpectedly passed B4")
            self.assertTrue(
                audit_private_container(priv_dir),
                "PRIV-03 private-container audit should also catch the seeded fallback write",
            )

    def test_qualification_artifacts_valid_and_privacy_safe(self) -> None:
        """@task-031 @REQ-SENSITIVE-BY-DEFAULT A3: Qualification artifacts record floor-mobile & floor-mac cleanly without raw secrets or synthetic text."""
        payload = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        validate_protected_storage_qualification(payload)
        md_text = QUAL_MD.read_text(encoding="utf-8")
        self.assertIn("`floor-ipad`", md_text)
        self.assertIn("`floor-mac`", md_text)
        for path in (QUAL_JSON, QUAL_MD):
            content = path.read_text(encoding="utf-8")
            self.assertNotIn("synthetic-031-secret.example", content)
            for pattern in RAW_SECRET_PATTERNS:
                self.assertIsNone(pattern.search(content), f"Sensitive token leaked in {path.name}")


if __name__ == "__main__":
    unittest.main()
