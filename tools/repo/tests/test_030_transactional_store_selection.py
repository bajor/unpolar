"""Native behavioral and architecture tests for task 030 (A1-A3, qualification, and seeded deviations, @task-030)."""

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
REQUIRED_FLOOR_ROWS = frozenset({"floor-ipad", "floor-mac"})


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
        "import FilterSettingsAdapters\n"
        "import FilterSettingsDomain\n"
        "import Foundation\n"
        "import SharedContracts\n\n"
        "let args = CommandLine.arguments\n"
        'let mode = args.count > 1 ? args[1] : "b1"\n'
        "let container = URL(fileURLWithPath: args[2], isDirectory: true)\n"
        "let count = args.count > 3 ? (Int(args[3]) ?? 20) : 20\n"
        "let store = UserPreferencesFileStore(containerURL: container)\n"
        'if mode == "b1" {\n'
        "    var committed: [Int64] = []\n"
        "    var torn = 0\n"
        "    for _ in 0..<count {\n"
        "        let res = store.update(role: .extensionHandler, maxRetries: 64) { current throws(FilterSettingsStoreError) in\n"
        "            let nextRev = (current?.preferencesRevision ?? 0) + 1\n"
        "            return try UserPreferencesRecord(\n"
        "                preferencesRevision: nextRev,\n"
        "                globalFilteringEnabled: (nextRev % 2) == 1,\n"
        "                siteChoices: []\n"
        "            )\n"
        "        }\n"
        "        if case .success(let rec) = res { committed.append(rec.preferencesRevision) }\n"
        "        if case .failure = store.read() { torn += 1 }\n"
        "    }\n"
        '    let revs = committed.map(String.init).joined(separator: ",")\n'
        '    print("RESULT:\\(getpid()):\\(torn):\\(revs)")\n'
        '} else if mode == "b2" {\n'
        "    let r1 = try UserPreferencesRecord(preferencesRevision: 1, globalFilteringEnabled: true, siteChoices: [])\n"
        "    _ = try store.write(r1, expectedRevision: 0, role: .containingApp).get()\n"
        "    let r2 = try UserPreferencesRecord(preferencesRevision: 2, globalFilteringEnabled: false, siteChoices: [])\n"
        "    let ack = store.write(r2, expectedRevision: 1, role: .extensionHandler)\n"
        "    let reopened = UserPreferencesFileStore(containerURL: container).read()\n"
        "    switch (ack, reopened) {\n"
        "    case (.success(let committed), .success(.present(let persisted))) where committed == persisted:\n"
        '        print("B2_OK:\\(persisted.preferencesRevision)")\n'
        "    default:\n"
        '        print("B2_FAIL")\n'
        "        exit(2)\n"
        "    }\n"
        '} else if mode == "b2-sigkill" {\n'
        "    for _ in 0..<200 {\n"
        "        _ = store.update(role: .extensionHandler, maxRetries: 64) { current throws(FilterSettingsStoreError) in\n"
        "            let nextRev = (current?.preferencesRevision ?? 0) + 1\n"
        "            return try UserPreferencesRecord(\n"
        "                preferencesRevision: nextRev,\n"
        "                globalFilteringEnabled: (nextRev % 2) == 1,\n"
        "                siteChoices: []\n"
        "            )\n"
        "        }\n"
        "    }\n"
        '} else if mode == "b2-reopen" {\n'
        "    switch store.read() {\n"
        "    case .success(.present(let rec)) where rec.preferencesRevision >= 1:\n"
        '        print("B2_REOPEN_OK:\\(rec.preferencesRevision):fds=\\(UserPreferencesFileStore.openFileDescriptorCount(inside: container))")\n'
        "    default:\n"
        '        print("B2_REOPEN_FAIL")\n'
        "        exit(4)\n"
        "    }\n"
        '} else if mode == "b4" {\n'
        '    let unavail = UserPreferencesFileStore { .unavailable(reason: "not_provisioned") }\n'
        "    let r1 = try UserPreferencesRecord(preferencesRevision: 1, globalFilteringEnabled: true, siteChoices: [])\n"
        "    let res = unavail.write(r1, expectedRevision: 0, role: .containingApp)\n"
        "    if case .failure(.unavailable) = res {\n"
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


def _run_two_process_b1(worker: Path, container: Path, iterations: int = 25) -> tuple[list[int], int]:
    proc_a = subprocess.Popen(
        [str(worker), "b1", str(container), str(iterations)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    proc_b = subprocess.Popen(
        [str(worker), "b1", str(container), str(iterations)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    out_a, err_a = proc_a.communicate(timeout=30)
    out_b, err_b = proc_b.communicate(timeout=30)
    if proc_a.returncode != 0 or proc_b.returncode != 0:
        raise AssertionError(
            f"Worker exited non-zero: A={proc_a.returncode} ({err_a}), B={proc_b.returncode} ({err_b})"
        )
    all_revs: list[int] = []
    torn_total = 0
    for out in (out_a, out_b):
        line = next(ln for ln in out.splitlines() if ln.startswith("RESULT:"))
        parts = line.split(":", 3)
        torn_total += int(parts[2])
        if parts[3]:
            all_revs.extend(int(v) for v in parts[3].split(","))
    return all_revs, torn_total


def validate_store_qualification(payload: dict[str, Any]) -> None:
    """Validate task 030 qualification record covers both floor devices with zero torn reads or FD leaks."""
    rows = payload.get("device_coverage")
    if not isinstance(rows, list) or not rows:
        raise ValueError("device_coverage must be a non-empty list")
    by_id = {row["row_id"]: row for row in rows}
    for req_id in REQUIRED_FLOOR_ROWS:
        if req_id not in by_id:
            raise ValueError(f"Missing required floor row {req_id!r}")
        row = by_id[req_id]
        if row.get("status") != "observed":
            raise ValueError(f"Required floor row {req_id!r} must be observed")
        for scenario in ("B1", "B2", "B3", "B4", "B5"):
            if scenario not in (row.get("scenarios_passed") or []):
                raise ValueError(f"Floor row {req_id!r} missing passed scenario {scenario}")
        if row.get("distinct_app_and_ext_pids") is not True:
            raise ValueError(f"Floor row {req_id!r} must confirm distinct app and .appex PIDs")
        if row.get("torn_reads") != 0 or row.get("open_fds_after_request") != 0:
            raise ValueError(f"Floor row {req_id!r} must record 0 torn reads and 0 open FDs")
        if row.get("cleanup_leftover_entries") != 0:
            raise ValueError(f"Floor row {req_id!r} must record 0 cleanup leftover entries")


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
        self.assertEqual([pin["identity"] for pin in pins], ["swift-property-based"])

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

        # Verify changing Package.swift is reported as protected by PKG-01 policy-gate.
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
        """@task-030 Qualification artifacts record both floor devices cleanly with zero sensitive leaks."""
        payload = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        validate_store_qualification(payload)
        md_text = QUAL_MD.read_text(encoding="utf-8")
        for row_id in REQUIRED_FLOOR_ROWS:
            self.assertIn(f"`{row_id}`", md_text)
        for path in (QUAL_JSON, QUAL_MD):
            content = path.read_text(encoding="utf-8")
            for pattern in RAW_SECRET_PATTERNS:
                self.assertIsNone(pattern.search(content), f"Sensitive token leaked in {path.name}")

    def test_seeded_deviations_b1_b2_b4_fail_as_specified(self) -> None:
        """@task-030 Seeded deviations: in-process lock only fails B1, pre-durable ack fails B2, fallback write fails B4."""
        if sys.platform != "darwin" or shutil.which("swift") is None:
            return

        with tempfile.TemporaryDirectory(prefix="unpolar-030-seeded-") as tmp:
            tmp_path = Path(tmp)

            # 1. Baseline real 2-process B1 + B2 + B4 pass on unmodified store.
            base_pkg = tmp_path / "base"
            _copy_minimal_store_package(base_pkg)
            base_worker = _build_worker(base_pkg)
            base_container = tmp_path / "container-base"
            base_container.mkdir()
            revs, torn = _run_two_process_b1(base_worker, base_container, iterations=25)
            self.assertEqual(torn, 0, "Unmodified store saw torn reads in 2-process B1")
            self.assertEqual(len(revs), 50, f"Expected 50 commits across 2 processes, got {len(revs)}")
            self.assertEqual(len(set(revs)), 50, f"Duplicate revision commits in unmodified store: {revs}")

            b2_ok = subprocess.run(
                [str(base_worker), "b2", str(tmp_path / "container-b2-ok")], capture_output=True, text=True, check=False
            )
            self.assertEqual(b2_ok.returncode, 0, b2_ok.stdout + b2_ok.stderr)

            # Real SIGKILL mid-write burst on a live macOS worker process + reopen check (B2).
            kill_container = tmp_path / "container-b2-sigkill"
            kill_container.mkdir()
            seed_b2 = subprocess.run(
                [str(base_worker), "b1", str(kill_container), "2"], capture_output=True, text=True, check=False
            )
            self.assertEqual(seed_b2.returncode, 0, seed_b2.stdout + seed_b2.stderr)
            with subprocess.Popen(
                [str(base_worker), "b2-sigkill", str(kill_container)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            ) as victim:
                import time

                time.sleep(0.08)
                victim.kill()
                victim.communicate(timeout=10)
            reopen_res = subprocess.run(
                [str(base_worker), "b2-reopen", str(kill_container)], capture_output=True, text=True, check=False
            )
            self.assertEqual(reopen_res.returncode, 0, reopen_res.stdout + reopen_res.stderr)
            self.assertIn("fds=0", reopen_res.stdout)

            b4_ok = subprocess.run(
                [str(base_worker), "b4", str(tmp_path / "container-b4-ok")], capture_output=True, text=True, check=False
            )
            self.assertEqual(b4_ok.returncode, 0, b4_ok.stdout + b4_ok.stderr)

            # 2. Seeded deviation #1: Serialize writers with an in-process lock only -> B1 fails across 2 processes.
            dev_b1_pkg = tmp_path / "dev-b1"
            _copy_minimal_store_package(dev_b1_pkg)
            io_path = dev_b1_pkg / "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift"
            original_io = io_path.read_text(encoding="utf-8")
            mutated_b1 = original_io.replace(
                '        let lockURL = sensitiveDir.appendingPathComponent(".\\(fileName).lock", isDirectory: false)\n'
                "        if let lockErr = acquireCommitLock(at: lockURL) {\n"
                "            return .failure(lockErr)\n"
                "        }\n"
                "        defer { _ = Darwin.unlink(lockURL.path) }",
                "        // Seeded deviation: in-process lock only (zero cross-process exclusion)\n"
                "        let localLock = NSLock(); localLock.lock(); defer { localLock.unlock() }",
            )
            self.assertNotEqual(original_io, mutated_b1)
            io_path.write_text(mutated_b1, encoding="utf-8")
            dev_b1_worker = _build_worker(dev_b1_pkg)
            dev_b1_container = tmp_path / "container-dev-b1"
            dev_b1_container.mkdir()
            dev_revs, dev_torn = _run_two_process_b1(dev_b1_worker, dev_b1_container, iterations=35)
            self.assertTrue(
                dev_torn > 0 or len(set(dev_revs)) < len(dev_revs),
                f"Seeded in-process-only lock unexpectedly kept B1 linearizable: len={len(dev_revs)} unique={len(set(dev_revs))}",
            )

            # 3. Seeded deviation #2: Acknowledge record before commit is durable -> B2 fails.
            dev_b2_pkg = tmp_path / "dev-b2"
            _copy_minimal_store_package(dev_b2_pkg)
            io_b2 = dev_b2_pkg / "features/filter-settings/swift/Adapters/FilterSettingsAtomicFileIO.swift"
            mutated_b2 = original_io.replace(
                "        return stageAndRename(",
                "        if spec.role == .extensionHandler { return .success(spec.record) }\n        return stageAndRename(",
            )
            self.assertNotEqual(original_io, mutated_b2)
            io_b2.write_text(mutated_b2, encoding="utf-8")
            dev_b2_worker = _build_worker(dev_b2_pkg)
            b2_fail = subprocess.run(
                [str(dev_b2_worker), "b2", str(tmp_path / "container-b2-fail")],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(b2_fail.returncode, 0, "Seeded pre-durable acknowledgement unexpectedly passed B2")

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
            b4_fail = subprocess.run(
                [str(dev_b4_worker), "b4", str(tmp_path / "container-b4-fail")],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(b4_fail.returncode, 0, "Seeded fallback-write deviation unexpectedly passed B4")


if __name__ == "__main__":
    unittest.main()
