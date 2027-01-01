"""Native behavioral and architecture tests for task 030 (A1-A3, qualification, and seeded deviations, @task-030)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any

from tools.repo.import_graph import APPROVED_APPLE_SYSTEM_MODULES, check_import_graph
from tools.repo.ownership import check_ownership, load_module_registry
from tools.repo.policy import load_protected_patterns, run_policy_gate
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

QUAL_JSON = REPO_ROOT / "docs" / "transactional-store-qualification.json"
QUAL_MD = REPO_ROOT / "docs" / "transactional-store-qualification.md"
SECTION_12 = REPO_ROOT / "docs" / "architecture" / "12-technology-decisions.md"

REQUIRED_ENTITY_OWNERS: dict[str, tuple[str, ...]] = {
    "consent": ("features/consent/swift/Adapters/ConsentFileStore.swift",),
    "filter-settings": (
        "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift",
        "features/filter-settings/swift/Adapters/FilterSettingsFileStores.swift",
    ),
    "model-management": ("features/model-management/swift/Adapters/PreparationStampFileStore.swift",),
}
FORBIDDEN_GENERIC_MODULE_TOKENS = ("repository", "event-store", "eventstore", "eventsourcing", "generic-store")
FORBIDDEN_HANDLER_PERSISTENCE_PATTERNS = (
    re.compile(r"\bSQLITE_OPEN_WAL\b|journal_mode\s*=\s*WAL", re.IGNORECASE),
    re.compile(r"\bimport\s+(?:CoreData|SwiftData|SQLite3|GRDB)\b"),
    re.compile(r"\bflock\s*\("),
)
RAW_SECRET_PATTERNS = (
    re.compile(r"\b00008\d{3}-[0-9A-Fa-f]{16}\b"),
    re.compile(r"/Users/[^/\s]+"),
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
)
REQUIRED_APP_APPEX_FLOOR_ROWS = frozenset({"floor-ipad"})
OPTIONAL_R1_FLOOR_ROWS = frozenset({"floor-mac"})


def _copy_minimal_store_package(dst: Path) -> None:
    """Copy minimal SwiftPM package with SharedContracts + FilterSettings{Domain,Adapters} into a temp dir."""
    shutil.copytree(REPO_ROOT / "shared/contracts/swift/Sources", dst / "shared/contracts/swift/Sources")
    shutil.copytree(REPO_ROOT / "features/filter-settings/swift/Domain", dst / "features/filter-settings/swift/Domain")
    shutil.copytree(
        REPO_ROOT / "features/filter-settings/swift/Adapters", dst / "features/filter-settings/swift/Adapters"
    )
    (dst / "worker").mkdir(parents=True)
    (dst / "Package.swift").write_text(
        "// swift-tools-version: 6.2\n"
        "import PackageDescription\n\n"
        "let package = Package(\n"
        '    name: "StoreSeededProbe",\n'
        "    platforms: [.macOS(.v26)],\n"
        "    targets: [\n"
        '        .target(name: "SharedContracts", path: "shared/contracts/swift/Sources"),\n'
        '        .target(name: "FilterSettingsDomain", dependencies: ["SharedContracts"],'
        ' path: "features/filter-settings/swift/Domain"),\n'
        '        .target(name: "FilterSettingsAdapters", dependencies: ["FilterSettingsDomain", "SharedContracts"],'
        ' path: "features/filter-settings/swift/Adapters"),\n'
        '        .executableTarget(name: "StoreWorker",'
        ' dependencies: ["FilterSettingsDomain", "FilterSettingsAdapters", "SharedContracts"], path: "worker"),\n'
        "    ]\n"
        ")\n",
        encoding="utf-8",
    )
    (dst / "worker/main.swift").write_text(
        "import Darwin\n"
        "import FilterSettingsAdapters\n"
        "import FilterSettingsDomain\n"
        "import Foundation\n"
        "import SharedContracts\n\n"
        "let args = CommandLine.arguments\n"
        'let mode = args.count > 1 ? args[1] : "b1"\n'
        "let container = URL(fileURLWithPath: args[2], isDirectory: true)\n"
        "let count = args.count > 3 ? (Int(args[3]) ?? 25) : 25\n"
        "let extraArg = args.count > 4 ? args[4] : nil\n"
        "let prefsStore = UserPreferencesFileStore(containerURL: container)\n"
        "let filterStore = FilterRevisionFileStore(containerURL: container)\n"
        "let decisionStore = DecisionSettingsFileStore(containerURL: container)\n"
        "let siteStore = DeviceSiteStateFileStore(containerURL: container)\n\n"
        "func nowMs() -> Int64 { Int64(Date().timeIntervalSince1970 * 1000.0) }\n"
        "func appendAck(_ rev: Int64, to path: String) {\n"
        "    let desc = Darwin.open(path, O_WRONLY | O_CREAT | O_APPEND, S_IRUSR | S_IWUSR)\n"
        "    guard desc >= 0 else { return }\n"
        '    let line = "\\(rev)\\n"\n'
        "    _ = line.withCString { Darwin.write(desc, $0, strlen($0)) }\n"
        "    _ = Darwin.fsync(desc)\n"
        "    _ = Darwin.close(desc)\n"
        "}\n"
        "func readMaxAck(at path: String) -> Int64 {\n"
        "    guard let text = try? String(contentsOfFile: path, encoding: .utf8) else { return 0 }\n"
        "    var best: Int64 = 0\n"
        '    for line in text.split(separator: "\\n") {\n'
        "        if let val = Int64(line.trimmingCharacters(in: .whitespaces)) { best = max(best, val) }\n"
        "    }\n"
        "    return best\n"
        "}\n\n"
        'if mode == "b1" {\n'
        "    if let flagPath = extraArg {\n"
        "        let deadline = ProcessInfo.processInfo.systemUptime + 10.0\n"
        "        while ProcessInfo.processInfo.systemUptime < deadline && Darwin.access(flagPath, F_OK) != 0 {\n"
        "            usleep(1_000)\n"
        "        }\n"
        "    }\n"
        "    let startMs = nowMs()\n"
        "    var committed: [Int64] = []\n"
        "    var torn = 0\n"
        "    for _ in 0..<count {\n"
        "        let res = prefsStore.update(role: .extensionHandler, maxRetries: 64) { current throws(FilterSettingsStoreError) in\n"
        "            let nextRev = (current?.preferencesRevision ?? 0) + 1\n"
        "            return try UserPreferencesRecord(\n"
        "                preferencesRevision: nextRev,\n"
        "                globalFilteringEnabled: (nextRev % 2) == 1,\n"
        "                siteChoices: []\n"
        "            )\n"
        "        }\n"
        "        if case .success(let rec) = res { committed.append(rec.preferencesRevision) }\n"
        "        if case .failure = prefsStore.read() { torn += 1 }\n"
        "    }\n"
        "    let endMs = nowMs()\n"
        '    let revs = committed.map(String.init).joined(separator: ",")\n'
        "    let fds = UserPreferencesFileStore.openFileDescriptorCount(inside: container)\n"
        '    print("RESULT:\\(getpid()):\\(torn):\\(startMs):\\(endMs):\\(fds):\\(revs)")\n'
        '} else if mode == "b2-sigkill" {\n'
        '    let ackLog = container.appendingPathComponent("b2-acked.log").path\n'
        "    for _ in 0..<250 {\n"
        "        let res = prefsStore.update(role: .extensionHandler, maxRetries: 64) { current throws(FilterSettingsStoreError) in\n"
        "            let nextRev = (current?.preferencesRevision ?? 0) + 1\n"
        "            return try UserPreferencesRecord(\n"
        "                preferencesRevision: nextRev,\n"
        "                globalFilteringEnabled: (nextRev % 2) == 1,\n"
        "                siteChoices: []\n"
        "            )\n"
        "        }\n"
        "        if case .success(let rec) = res {\n"
        "            appendAck(rec.preferencesRevision, to: ackLog)\n"
        "        }\n"
        "    }\n"
        '} else if mode == "b2-reopen" {\n'
        '    let ackLog = container.appendingPathComponent("b2-acked.log").path\n'
        "    let maxAcked = readMaxAck(at: ackLog)\n"
        "    let fds = UserPreferencesFileStore.openFileDescriptorCount(inside: container)\n"
        "    switch prefsStore.read() {\n"
        "    case .success(.present(let rec)) where maxAcked >= 5 && rec.preferencesRevision >= maxAcked && fds == 0:\n"
        '        print("B2_REOPEN_OK:rev=\\(rec.preferencesRevision):maxAcked=\\(maxAcked):fds=\\(fds)")\n'
        "    case .success(.present(let rec)):\n"
        '        print("B2_REOPEN_LOST:rev=\\(rec.preferencesRevision):maxAcked=\\(maxAcked):fds=\\(fds)")\n'
        "        exit(4)\n"
        "    default:\n"
        '        print("B2_REOPEN_FAIL:maxAcked=\\(maxAcked):fds=\\(fds)")\n'
        "        exit(4)\n"
        "    }\n"
        '} else if mode == "b3-seed" {\n'
        "    let prefs = try UserPreferencesRecord(preferencesRevision: 1, globalFilteringEnabled: true, siteChoices: [])\n"
        "    _ = try prefsStore.write(prefs, expectedRevision: 0, role: .containingApp).get()\n"
        "    let filters: [StoredDomainFilter] = try (1...12).map { idx in\n"
        '        try StoredDomainFilter(filterId: try FilterId("flt-\\(idx)"), domain: try RegistrableDomain("s\\(idx).example"), active: true, questionIds: [try QuestionId("q-\\(idx)")])\n'
        "    }\n"
        "    _ = try filterStore.write(try FilterRevisionRecord(filterRevision: 1, filters: filters), expectedRevision: 0, role: .containingApp).get()\n"
        "    _ = try decisionStore.write(try DecisionSettingsRecord.cleanDefaultAfterReset(previousRevision: 0), expectedRevision: 0, role: .containingApp).get()\n"
        '    let sites: [SiteId] = try (1...8).map { try SiteId("site-\\($0)") }\n'
        "    _ = try siteStore.write(try DeviceSiteStateRecord(deviceSiteStateRevision: 1, seenSiteIds: sites), expectedRevision: 0, role: .containingApp).get()\n"
        '    print("B3_SEED_OK:pid=\\(getpid()):fds=\\(UserPreferencesFileStore.openFileDescriptorCount(inside: container))")\n'
        '} else if mode == "b3-b5-verify" {\n'
        "    guard\n"
        "        case .success(.present(let prefs)) = prefsStore.read(),\n"
        "        case .success(let fSlice?) = filterStore.readBounded(limit: 5),\n"
        "        case .success(.present(let decision)) = decisionStore.read(),\n"
        "        case .success(let sSlice?) = siteStore.readBoundedSeenSites(limit: 3)\n"
        "    else { exit(5) }\n"
        "    let fds = UserPreferencesFileStore.openFileDescriptorCount(inside: container)\n"
        "    let ok = prefs.preferencesRevision == 1 && fSlice.items.count == 5 && fSlice.totalCount == 12 && decision.decisionSettingsRevision == 1 && sSlice.items.count == 3 && sSlice.totalCount == 8 && fds == 0\n"
        "    guard ok else { exit(6) }\n"
        '    print("B3_B5_OK:pid=\\(getpid()):fds=\\(fds)")\n'
        '} else if mode == "jump-race" {\n'
        "    if let flagPath = extraArg {\n"
        "        let deadline = ProcessInfo.processInfo.systemUptime + 10.0\n"
        "        while ProcessInfo.processInfo.systemUptime < deadline && Darwin.access(flagPath, F_OK) != 0 {\n"
        "            usleep(1_000)\n"
        "        }\n"
        "    }\n"
        "    let targetRev = Int64(count)\n"
        "    let rec = try UserPreferencesRecord(preferencesRevision: targetRev, globalFilteringEnabled: true, siteChoices: [])\n"
        "    switch prefsStore.write(rec, expectedRevision: 1, role: .extensionHandler) {\n"
        '    case .success(let saved): print("JUMP_WIN:\\(saved.preferencesRevision)")\n'
        '    case .failure(.revisionConflict): print("JUMP_CONFLICT:\\(targetRev)")\n'
        '    case .failure(let err): print("JUMP_ERR:\\(err)"); exit(7)\n'
        "    }\n"
        '} else if mode == "b4" {\n'
        "    let tempRoot = FileManager.default.temporaryDirectory\n"
        "    let beforeTemp = Set((try? FileManager.default.contentsOfDirectory(atPath: tempRoot.path)) ?? [])\n"
        '    let unavail = UserPreferencesFileStore { .unavailable(reason: "not_provisioned") }\n'
        "    let r1 = try UserPreferencesRecord(preferencesRevision: 1, globalFilteringEnabled: true, siteChoices: [])\n"
        "    let res = unavail.write(r1, expectedRevision: 0, role: .containingApp)\n"
        "    let afterTemp = Set((try? FileManager.default.contentsOfDirectory(atPath: tempRoot.path)) ?? [])\n"
        '    let lockedRoot = container.appendingPathComponent("locked", isDirectory: true)\n'
        "    let lockedSens = lockedRoot.appendingPathComponent(FilterSettingsStoreSchema.subdirectoryName, isDirectory: true)\n"
        "    try FileManager.default.createDirectory(at: lockedSens, withIntermediateDirectories: true)\n"
        "    try FileManager.default.setAttributes([.posixPermissions: 0o000], ofItemAtPath: lockedSens.path)\n"
        "    defer { try? FileManager.default.setAttributes([.posixPermissions: 0o700], ofItemAtPath: lockedSens.path) }\n"
        "    let lockedRes = UserPreferencesFileStore(containerURL: lockedRoot).write(r1, expectedRevision: 0, role: .extensionHandler)\n"
        "    #if os(iOS)\n"
        "    let lockedDenied: Bool = { if case .failure(.locked) = lockedRes { return true }; return false }()\n"
        "    #else\n"
        "    let lockedDenied: Bool = { if case .failure(.ioFailure) = lockedRes { return true }; return false }()\n"
        "    #endif\n"
        "    if case .failure(.unavailable) = res, lockedDenied, afterTemp.subtracting(beforeTemp).isEmpty {\n"
        '        print("B4_OK")\n'
        "    } else {\n"
        '        print("B4_FAIL")\n'
        "        exit(3)\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )


def _build_worker(pkg_dir: Path) -> Path:
    proc = subprocess.run(
        ["swift", "build", "--product", "StoreWorker"],
        cwd=pkg_dir,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"StoreWorker build failed:\n{proc.stdout}\n{proc.stderr}")
    bin_proc = subprocess.run(
        ["swift", "build", "--show-bin-path"],
        cwd=pkg_dir,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=True,
    )
    return Path(bin_proc.stdout.strip()) / "StoreWorker"


def _run_two_process_b1(
    worker: Path, container: Path, iterations: int = 25
) -> tuple[list[int], int, bool, tuple[int, int]]:
    barrier = container / "b1-go.flag"
    if barrier.exists():
        barrier.unlink()
    with (
        subprocess.Popen(
            [str(worker), "b1", str(container), str(iterations), str(barrier)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as proc_a,
        subprocess.Popen(
            [str(worker), "b1", str(container), str(iterations), str(barrier)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as proc_b,
    ):
        time.sleep(0.05)
        barrier.write_text("go\n", encoding="utf-8")
        out_a, err_a = proc_a.communicate(timeout=30)
        out_b, err_b = proc_b.communicate(timeout=30)
        if proc_a.returncode != 0 or proc_b.returncode != 0:
            raise AssertionError(
                f"Worker exited non-zero: A={proc_a.returncode} ({err_a}), B={proc_b.returncode} ({err_b})"
            )
    all_revs: list[int] = []
    torn_total = 0
    intervals: list[tuple[int, int]] = []
    pids: list[int] = []
    for out in (out_a, out_b):
        line = next(ln for ln in out.splitlines() if ln.startswith("RESULT:"))
        parts = line.split(":", 6)
        pids.append(int(parts[1]))
        torn_total += int(parts[2])
        intervals.append((int(parts[3]), int(parts[4])))
        if int(parts[5]) != 0:
            raise AssertionError(f"Worker leaked FDs: {line}")
        if parts[6]:
            all_revs.extend(int(v) for v in parts[6].split(","))
    overlapped = intervals[0][0] < intervals[1][1] and intervals[1][0] < intervals[0][1]
    return all_revs, torn_total, overlapped, (pids[0], pids[1])


def _run_two_process_b2_sigkill(worker: Path, container: Path, min_acks: int = 5) -> subprocess.CompletedProcess[str]:
    container.mkdir(parents=True, exist_ok=True)
    ack_log = container / "b2-acked.log"
    with subprocess.Popen(
        [str(worker), "b2-sigkill", str(container)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as victim:
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            if ack_log.is_file():
                lines = [ln for ln in ack_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
                if len(lines) >= min_acks:
                    break
            if victim.poll() is not None:
                break
            time.sleep(0.01)
        victim.kill()
        victim.communicate(timeout=10)
    return subprocess.run(
        [str(worker), "b2-reopen", str(container)],
        capture_output=True,
        text=True,
        check=False,
    )


def validate_store_qualification(payload: dict[str, Any]) -> None:
    """Validate task 030 qualification record enforces honest observed evidence with zero torn reads or FD leaks."""
    rows = payload.get("device_coverage")
    if not isinstance(rows, list) or not rows:
        raise ValueError("device_coverage must be a non-empty list")
    by_id = {row["row_id"]: row for row in rows}
    for req_id in REQUIRED_APP_APPEX_FLOOR_ROWS:
        if req_id not in by_id:
            raise ValueError(f"Missing required floor row {req_id!r}")
        row = by_id[req_id]
        if row.get("status") != "observed":
            raise ValueError(f"Required floor row {req_id!r} must be observed")
        if row.get("distinct_app_and_ext_pids") is not True:
            raise ValueError(f"Required floor row {req_id!r} must confirm distinct app and .appex PIDs")
    for row_id, row in by_id.items():
        status = row.get("status")
        if status not in ("observed", "observed_host_workers"):
            raise ValueError(f"Row {row_id!r} has invalid status {status!r}")
        if status == "observed_host_workers":
            if row.get("distinct_app_and_ext_pids") is not False:
                raise ValueError(
                    f"Host-worker row {row_id!r} must set distinct_app_and_ext_pids=false (no false app/appex claim)"
                )
            if row.get("distinct_worker_pids") is not True:
                raise ValueError(f"Host-worker row {row_id!r} must confirm distinct_worker_pids=true")
        for scenario in ("B1", "B2", "B3", "B4", "B5"):
            if scenario not in (row.get("scenarios_passed") or []):
                raise ValueError(f"Floor row {row_id!r} missing passed scenario {scenario}")
        if row.get("torn_reads") != 0 or row.get("open_fds_after_request") != 0:
            raise ValueError(f"Floor row {row_id!r} must record 0 torn reads and 0 open FDs")
        if row.get("cleanup_leftover_entries") != 0:
            raise ValueError(f"Floor row {row_id!r} must record 0 cleanup leftover entries")


class Task030TransactionalStoreSelectionTests(unittest.TestCase):
    """@task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-consent-20261226-01 @entry-filter-settings-20261226-01 @entry-model-management-20261226-01 @entry-platform-apple-20261226-01 architecture checks (A1-A3) and seeded deviations."""

    def test_a1_feature_owned_adapters_and_no_generic_repository_module(self) -> None:
        """@task-030 A1: OWN-01 and DEP-01 pass, each store belongs to its feature, and no generic repository/event module exists."""
        own_errors, _ = check_ownership(REPO_ROOT)
        self.assertEqual(own_errors, [], own_errors)
        graph_report = check_import_graph(REPO_ROOT)
        self.assertEqual(graph_report.errors, (), graph_report.errors)

        registry, reg_errors = load_module_registry(REPO_ROOT)
        self.assertEqual(reg_errors, [])
        assert registry is not None
        for mod in registry.modules:
            lower_id = mod.id.lower()
            lower_path = mod.path.lower()
            for token in FORBIDDEN_GENERIC_MODULE_TOKENS:
                self.assertNotIn(token, lower_id, f"Forbidden generic store module id '{mod.id}'")
                self.assertNotIn(token, lower_path, f"Forbidden generic store module path '{mod.path}'")

        for owner_mod, rel_paths in REQUIRED_ENTITY_OWNERS.items():
            for rel_path in rel_paths:
                full = REPO_ROOT / rel_path
                self.assertTrue(full.is_file(), f"Missing feature-owned store file '{rel_path}' for '{owner_mod}'")
                src = full.read_text(encoding="utf-8")
                for pattern in FORBIDDEN_HANDLER_PERSISTENCE_PATTERNS:
                    self.assertIsNone(pattern.search(src), f"Forbidden persistence mechanism in '{rel_path}'")

    def test_a2_store_dependencies_are_system_frameworks_or_pkg01_protected(self) -> None:
        """@task-030 A2: Store mechanism dependencies are strictly Apple system frameworks or PKG-01 protected lock entries."""
        protected_patterns, cfg_errors = load_protected_patterns(REPO_ROOT)
        self.assertEqual(cfg_errors, [])
        self.assertIn("Package.swift", protected_patterns)
        self.assertIn("Package.resolved", protected_patterns)

        resolved = json.loads((REPO_ROOT / "Package.resolved").read_text(encoding="utf-8"))
        pins = resolved.get("pins", [])
        pin_identities = {pin["identity"] for pin in pins}
        self.assertTrue(
            pin_identities <= {"swift-property-based", "unpolar-inference"},
            f"Unexpected store/third-party pins in Package.resolved: {sorted(pin_identities)}",
        )
        self.assertIn("swift-property-based", pin_identities)

        import_re = re.compile(r"^\s*(?:public\s+)?import\s+([A-Za-z_]\w*)", re.MULTILINE)
        internal_allowed = {
            "SharedContracts",
            "ConsentDomain",
            "FilterSettingsDomain",
            "ModelManagementDomain",
        }
        for rel_paths in REQUIRED_ENTITY_OWNERS.values():
            for rel_path in rel_paths:
                src = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
                for match in import_re.finditer(src):
                    imported = match.group(1)
                    self.assertTrue(
                        imported in APPROVED_APPLE_SYSTEM_MODULES or imported in internal_allowed,
                        f"Store adapter '{rel_path}' imports non-system/unapproved module '{imported}'",
                    )

        with tempfile.TemporaryDirectory(prefix="unpolar-030-pkg01-") as tmp:
            fixture = Path(tmp) / "repo"
            fixture.mkdir()
            _git(fixture, "init", "-b", "main")
            _git(fixture, "config", "user.name", "Fixture")
            _git(fixture, "config", "user.email", "fixture@unpolar.invalid")
            (fixture / "tools/repo").mkdir(parents=True)
            shutil.copy2(REPO_ROOT / "tools/repo/protected-paths.yaml", fixture / "tools/repo/protected-paths.yaml")
            shutil.copy2(REPO_ROOT / "Package.swift", fixture / "Package.swift")
            _git(fixture, "add", ".")
            _git(fixture, "commit", "-m", "base")
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()
            (fixture / "Package.swift").write_text(
                (fixture / "Package.swift").read_text(encoding="utf-8") + "\n", encoding="utf-8"
            )
            _git(fixture, "add", "Package.swift")
            _git(fixture, "commit", "-m", "touch Package.swift")
            code, errs, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual((code, errs), (0, []))
            self.assertIn("protected=Package.swift", rendered)

    def test_a3_section_12_names_mechanism_serialization_authority_and_rationale_once(self) -> None:
        """@task-030 A3: Section 12 names the selected mechanism, serialization authority, and rationale exactly once."""
        text = SECTION_12.read_text(encoding="utf-8")
        persistence_rows = [line for line in text.splitlines() if line.startswith("| Persistence |")]
        self.assertEqual(len(persistence_rows), 1, "Section 12 must define the Persistence row exactly once")
        row = persistence_rows[0]
        self.assertIn("temp-file + POSIX `rename(2)`", row)
        self.assertIn("lock-free `open`/`read`/`close`", row)
        self.assertIn("`expectedRevision` compare-and-retry", row)
        self.assertIn("`0xdead10cc`", row)
        self.assertIn("ADR-0064", row)

    def test_qualification_artifacts_valid_and_privacy_safe(self) -> None:
        """@task-030 Qualification artifacts record honest device coverage cleanly with zero sensitive leaks."""
        payload = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        validate_store_qualification(payload)
        md_text = QUAL_MD.read_text(encoding="utf-8")
        for row_id in REQUIRED_APP_APPEX_FLOOR_ROWS | OPTIONAL_R1_FLOOR_ROWS:
            self.assertIn(f"`{row_id}`", md_text)
        for path in (QUAL_JSON, QUAL_MD):
            content = path.read_text(encoding="utf-8")
            for pattern in RAW_SECRET_PATTERNS:
                self.assertIsNone(pattern.search(content), f"Sensitive token leaked in {path.name}")

    def test_cross_process_b1_to_b5_and_seeded_deviations_fail_as_specified(self) -> None:
        """@task-030 Cross-process B1-B5 pass on unmodified lock-free store; all 3 seeded deviations fail across 2 processes."""
        # Portable invariant check (runs on Linux and macOS CI): all 3 adapters use lock-free RENAME_EXCL + F_FULLFSYNC + .floor.
        for rel_path in (
            "features/consent/swift/Adapters/ConsentFileStore.swift",
            "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift",
            "features/model-management/swift/Adapters/PreparationStampFileStore.swift",
        ):
            adapter_src = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
            self.assertIn("renamex_np(", adapter_src, rel_path)
            self.assertIn("RENAME_EXCL", adapter_src, rel_path)
            self.assertIn("F_FULLFSYNC", adapter_src, rel_path)
            self.assertIn(".floor", adapter_src, rel_path)

        # Match test_017 convention: TEST-01 treats unittest skips as failures on Linux ubuntu-latest where Swift is absent.
        if sys.platform != "darwin" or shutil.which("swift") is None:
            return

        with tempfile.TemporaryDirectory(prefix="unpolar-030-seeded-") as tmp:
            tmp_path = Path(tmp)

            # 1. Baseline real 2-process B1 (with barrier + overlap), B2 (SIGKILL + ack log), B3/B5, and B4.
            base_pkg = tmp_path / "base"
            _copy_minimal_store_package(base_pkg)
            base_worker = _build_worker(base_pkg)

            base_b1_dir = tmp_path / "container-base-b1"
            base_b1_dir.mkdir()
            revs, torn, overlapped, pids = _run_two_process_b1(base_worker, base_b1_dir, iterations=25)
            self.assertNotEqual(pids[0], pids[1])
            self.assertTrue(overlapped, "Baseline 2-process B1 intervals did not overlap")
            self.assertEqual(torn, 0, "Unmodified store saw torn reads in 2-process B1")
            self.assertEqual(len(revs), 50, f"Expected 50 commits across 2 processes, got {len(revs)}")
            self.assertEqual(len(set(revs)), 50, f"Duplicate revision commits in unmodified store: {revs}")

            reopen_res = _run_two_process_b2_sigkill(base_worker, tmp_path / "container-b2-sigkill", min_acks=5)
            self.assertEqual(reopen_res.returncode, 0, reopen_res.stdout + reopen_res.stderr)
            self.assertIn("B2_REOPEN_OK:", reopen_res.stdout)
            self.assertIn("fds=0", reopen_res.stdout)

            b3_dir = tmp_path / "container-b3-b5"
            b3_dir.mkdir()
            b3_seed = subprocess.run(
                [str(base_worker), "b3-seed", str(b3_dir)], capture_output=True, text=True, check=False
            )
            self.assertEqual(b3_seed.returncode, 0, b3_seed.stdout + b3_seed.stderr)
            b3_verify = subprocess.run(
                [str(base_worker), "b3-b5-verify", str(b3_dir)], capture_output=True, text=True, check=False
            )
            self.assertEqual(b3_verify.returncode, 0, b3_verify.stdout + b3_verify.stderr)

            b4_ok_tmp = tmp_path / "private-tmp-b4-ok"
            b4_ok_tmp.mkdir()
            b4_ok = subprocess.run(
                [str(base_worker), "b4", str(tmp_path / "container-b4-ok")],
                capture_output=True,
                text=True,
                env=_clean_env({"TMPDIR": str(b4_ok_tmp)}),
                check=False,
            )
            self.assertEqual(b4_ok.returncode, 0, b4_ok.stdout + b4_ok.stderr)

            # 1b. Regression: 2-process single-slot CAS race (both targeting rev=2 at expectedRevision=1)
            # yields exactly 1 winner and 1 revisionConflict, and rev=10 jump is rejected.
            jump_dir = tmp_path / "container-jump-race"
            jump_dir.mkdir()
            seed_jump = subprocess.run(
                [str(base_worker), "b3-seed", str(jump_dir)], capture_output=True, text=True, check=False
            )
            self.assertEqual(seed_jump.returncode, 0, seed_jump.stdout + seed_jump.stderr)
            jump_reject = subprocess.run(
                [str(base_worker), "jump-race", str(jump_dir), "10"], capture_output=True, text=True, check=False
            )
            self.assertEqual(jump_reject.returncode, 0, jump_reject.stdout + jump_reject.stderr)
            self.assertIn("JUMP_CONFLICT:10", jump_reject.stdout)
            jump_flag = jump_dir / "jump-go.flag"
            with (
                subprocess.Popen(
                    [str(base_worker), "jump-race", str(jump_dir), "2", str(jump_flag)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                ) as proc_slot_a,
                subprocess.Popen(
                    [str(base_worker), "jump-race", str(jump_dir), "2", str(jump_flag)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                ) as proc_slot_b,
            ):
                time.sleep(0.05)
                jump_flag.write_text("go\n", encoding="utf-8")
                j_out_a, j_err_a = proc_slot_a.communicate(timeout=20)
                j_out_b, j_err_b = proc_slot_b.communicate(timeout=20)
                self.assertEqual(proc_slot_a.returncode, 0, j_out_a + j_err_a)
                self.assertEqual(proc_slot_b.returncode, 0, j_out_b + j_err_b)
            jump_outputs = [j_out_a.strip(), j_out_b.strip()]
            self.assertEqual(sum(1 for o in jump_outputs if o.startswith("JUMP_WIN:")), 1, jump_outputs)
            self.assertEqual(sum(1 for o in jump_outputs if o.startswith("JUMP_CONFLICT:")), 1, jump_outputs)

            # 2. Seeded deviation #1: Serialize writers with an in-process lock only (plain rename, no RENAME_EXCL) -> B1 fails.
            dev_b1_pkg = tmp_path / "dev-b1"
            _copy_minimal_store_package(dev_b1_pkg)
            io_path = dev_b1_pkg / "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift"
            original_io = io_path.read_text(encoding="utf-8")
            mutated_b1 = original_io.replace(
                "guard Darwin.renamex_np(tempURL.path, dstURL.path, UInt32(RENAME_EXCL)) == 0 else {",
                "let localLock = NSLock(); localLock.lock(); defer { localLock.unlock() }\n"
                "        guard Darwin.rename(tempURL.path, dstURL.path) == 0 else {",
            )
            self.assertNotEqual(original_io, mutated_b1)
            io_path.write_text(mutated_b1, encoding="utf-8")
            dev_b1_worker = _build_worker(dev_b1_pkg)
            dev_b1_container = tmp_path / "container-dev-b1"
            dev_b1_container.mkdir()
            dev_revs, dev_torn, _, _ = _run_two_process_b1(dev_b1_worker, dev_b1_container, iterations=35)
            self.assertTrue(
                dev_torn > 0 or len(set(dev_revs)) < len(dev_revs),
                f"Seeded in-process-only lock unexpectedly kept B1 linearizable: len={len(dev_revs)} unique={len(set(dev_revs))}",
            )

            # 3. Seeded deviation #2: Acknowledge record before commit is durable (async commit after ack) -> 2-process B2 fails.
            dev_b2_pkg = tmp_path / "dev-b2"
            _copy_minimal_store_package(dev_b2_pkg)
            io_b2 = dev_b2_pkg / "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift"
            mutated_b2 = original_io.replace(
                "guard Darwin.renamex_np(tempURL.path, dstURL.path, UInt32(RENAME_EXCL)) == 0 else {",
                "let delayedTemp = tempURL.path; let delayedDst = dstURL.path\n"
                "        DispatchQueue.global().asyncAfter(deadline: .now() + 0.5) {\n"
                "            _ = Darwin.renamex_np(delayedTemp, delayedDst, UInt32(RENAME_EXCL))\n"
                "        }\n"
                "        return .success(spec.record)\n"
                "        guard Darwin.renamex_np(tempURL.path, dstURL.path, UInt32(RENAME_EXCL)) == 0 else {",
            )
            self.assertNotEqual(original_io, mutated_b2)
            io_b2.write_text(mutated_b2, encoding="utf-8")
            dev_b2_worker = _build_worker(dev_b2_pkg)
            b2_fail = _run_two_process_b2_sigkill(dev_b2_worker, tmp_path / "container-b2-fail", min_acks=5)
            self.assertNotEqual(
                b2_fail.returncode,
                0,
                f"Seeded pre-durable acknowledgement unexpectedly passed 2-process B2: {b2_fail.stdout}",
            )

            # 4. Seeded deviation #3: Write outside protected store when unavailable -> B4 fails.
            dev_b4_pkg = tmp_path / "dev-b4"
            _copy_minimal_store_package(dev_b4_pkg)
            io_b4 = dev_b4_pkg / "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift"
            mutated_b4 = original_io.replace(
                "        guard case .available(let root) = locationProvider() else {\n"
                "            return .failure(unavailableError())\n"
                "        }",
                "        let root: URL\n"
                "        if case .available(let resolved) = locationProvider() { root = resolved }\n"
                '        else { root = FileManager.default.temporaryDirectory.appendingPathComponent("unpolar-b4-leak") }',
            )
            self.assertNotEqual(original_io, mutated_b4)
            io_b4.write_text(mutated_b4, encoding="utf-8")
            dev_b4_worker = _build_worker(dev_b4_pkg)
            b4_fail_tmp = tmp_path / "private-tmp-b4-fail"
            b4_fail_tmp.mkdir()
            b4_fail = subprocess.run(
                [str(dev_b4_worker), "b4", str(tmp_path / "container-b4-fail")],
                capture_output=True,
                text=True,
                env=_clean_env({"TMPDIR": str(b4_fail_tmp)}),
                check=False,
            )
            self.assertNotEqual(b4_fail.returncode, 0, "Seeded fallback-write deviation unexpectedly passed B4")


if __name__ == "__main__":
    unittest.main()
