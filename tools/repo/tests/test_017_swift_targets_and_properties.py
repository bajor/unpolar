"""Native behavioral and architecture tests for task 017 (B1-B5, A1-A3, @task-017)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.governance import check_open_source
from tools.repo.import_graph import check_import_graph
from tools.repo.licenses import check_licenses
from tools.repo.module_check import detect_zero_tests, run_module_check
from tools.repo.ownership import OwnerKind, classify_path, load_module_registry
from tools.repo.policy import run_policy_gate
from tools.repo.tests.test_010_source_quality_gates import _init_010_fixture, _run_make, _run_repo, _write_file
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

FIXED_SEED_RE = re.compile(r'\.fixedSeed\("([^"]+)"\)')
SHRUNK_FAILURE_RE = re.compile(r"(Failure occured with input .*\n[ \t]*\(shrunk down from .*\))")
FORBIDDEN_017_TARGET_TOKENS = ("training", "export", "cloudkit", "devicesync", "feedback", "model", "premium")


def _extract_seeded_failure(output: str) -> tuple[str | None, str | None]:
    seed_match = FIXED_SEED_RE.search(output)
    shrunk_match = SHRUNK_FAILURE_RE.search(output)
    return (
        seed_match.group(1) if seed_match is not None else None,
        shrunk_match.group(1) if shrunk_match is not None else None,
    )


def _find_local_property_based_checkout() -> Path | None:
    proc = subprocess.run(
        ["swift", "package", "show-dependencies", "--format", "json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )
    if proc.returncode == 0:
        try:
            payload = json.loads(proc.stdout)
        except json.JSONDecodeError:
            payload = {}
        for dep in payload.get("dependencies", []) or []:
            if isinstance(dep, dict) and dep.get("identity") == "swift-property-based":
                raw_path = str(dep.get("path", "")).strip()
                if raw_path and (Path(raw_path) / "Package.swift").is_file():
                    return Path(raw_path)
    candidate = REPO_ROOT / ".build/checkouts/swift-property-based"
    if (candidate / "Package.swift").is_file():
        return candidate
    return None


def _init_swiftpm_fixture(
    tmp_dir: Path,
    *,
    name: str,
    swift_settings: str,
    source_code: str,
    test_code: str,
    extra_package_dep: str = "",
    extra_test_dep: str = "",
) -> Path:
    repo = tmp_dir / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in ("LICENSE", ".gitignore", ".python-version", "pyproject.toml", "uv.lock"):
        shutil.copy2(REPO_ROOT / rel, repo / rel)

    (repo / "modules.yaml").write_text(
        "schema: 1\n"
        "target_tier: Free\n"
        "target_release: R1\n"
        "root_set:\n"
        "  - LICENSE\n"
        "  - modules.yaml\n"
        "  - Package.swift\n"
        "  - Package.resolved\n"
        "modules:\n"
        "  - id: shared-contracts\n"
        "    path: shared/contracts\n"
        "    kind: shared\n"
        "    languages: [swift]\n"
        "    depends_on: []\n"
        "    requirements: []\n"
        "    release: R1\n"
        "    device_perf: false\n",
        encoding="utf-8",
    )
    (repo / "Package.swift").write_text(
        "// swift-tools-version: 6.2\n"
        "import PackageDescription\n\n"
        f"let strictSettings: [SwiftSetting] = [{swift_settings}]\n\n"
        "let package = Package(\n"
        '    name: "FixturePkg",\n'
        "    platforms: [.macOS(.v26), .iOS(.v26)],\n"
        f"    dependencies: [{extra_package_dep}],\n"
        "    targets: [\n"
        "        .target(\n"
        '            name: "SharedContracts",\n'
        '            path: "shared/contracts/swift/Sources",\n'
        "            swiftSettings: strictSettings\n"
        "        ),\n"
        "        .testTarget(\n"
        '            name: "SharedContractsTests",\n'
        f'            dependencies: ["SharedContracts"{extra_test_dep}],\n'
        '            path: "shared/contracts/swift/Tests",\n'
        "            swiftSettings: strictSettings\n"
        "        ),\n"
        "    ]\n"
        ")\n",
        encoding="utf-8",
    )
    _write_file(repo, "shared/contracts/swift/Sources/Value.swift", source_code)
    _write_file(repo, "shared/contracts/swift/Tests/ValueTests.swift", test_code)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "chore: seed swiftpm fixture")
    return repo


class Task017SwiftTargetsAndPropertiesTests(unittest.TestCase):
    """@task-017 behavioral (B1-B5) and architecture (A1-A3) verification."""

    def test_b1_compiler_warning_fails_native_check_and_seeded_deviation(self) -> None:
        """@task-017 @entry-shared-contracts-20261220-01 B1: compiler warning fails TYPE-01 naming the file, and disabling warnings-as-errors breaks B1."""
        package_swift = (REPO_ROOT / "Package.swift").read_text(encoding="utf-8")
        self.assertIn(".swiftLanguageMode(.v6)", package_swift)
        self.assertIn(".treatAllWarnings(as: .error)", package_swift)

        if sys.platform != "darwin" or shutil.which("swift") is None:
            return

        warning_source = (
            "public struct WarningProbe: Sendable {\n"
            "    public static func compute() -> Int {\n"
            "        let unusedLocal = 42\n"
            "        return 1\n"
            "    }\n"
            "}\n"
        )
        passing_test = (
            "import SharedContracts\n"
            "import Testing\n\n"
            "@Test func probe() {\n"
            "    #expect(WarningProbe.compute() == 1)\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            strict_repo = _init_swiftpm_fixture(
                Path(tmp),
                name="strict-warning",
                swift_settings=".swiftLanguageMode(.v6), .treatAllWarnings(as: .error)",
                source_code=warning_source,
                test_code=passing_test,
            )
            strict_res = run_module_check(strict_repo, module_id="shared-contracts", language="swift")
            strict_output = "\n".join(strict_res.errors)
            self.assertTrue(strict_res.errors, "B1 must fail when a compiler warning is present")
            self.assertIn("Value.swift", strict_output)
            self.assertIn("unusedLocal", strict_output)

            # Seeded deviation #1: turning warnings-as-errors off lets the warning pass (breaking B1).
            relaxed_repo = _init_swiftpm_fixture(
                Path(tmp),
                name="relaxed-warning",
                swift_settings=".swiftLanguageMode(.v6)",
                source_code=warning_source,
                test_code=passing_test,
            )
            relaxed_res = run_module_check(relaxed_repo, module_id="shared-contracts", language="swift")
            self.assertEqual(relaxed_res.errors, (), f"Seeded deviation should pass without Werror: {relaxed_res}")

    def test_b2_pure_01_rejects_clock_read_and_reexported_io_and_seeded_deviation(self) -> None:
        """@task-017 B2: Domain reading Date() or re-exporting IO fails PURE-01 naming file and API; allowing Date() breaks B2."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp), name="fixture-017-b2")

            clock_rel = "features/consent/swift/Domain/ClockRead.swift"
            clock_file = _write_file(
                repo,
                clock_rel,
                "import Foundation\n\npublic func nowSeconds() -> Double {\n    Date().timeIntervalSince1970\n}\n",
            )
            clock_proc = _run_make(repo, "check-source-quality")
            self.assertNotEqual(clock_proc.returncode, 0, "PURE-01 must reject Date() in Domain")
            self.assertIn("PURE-01", clock_proc.stderr)
            self.assertIn(clock_rel, clock_proc.stderr)
            self.assertIn("Date()", clock_proc.stderr)
            if sys.platform == "darwin":
                swift_clock = _run_make(repo, "check-fast-swift")
                self.assertNotEqual(swift_clock.returncode, 0, "check-fast-swift must reject Date() in Domain")
                self.assertIn("PURE-01", swift_clock.stderr)
                self.assertIn(clock_rel, swift_clock.stderr)

            # Seeded deviation #2: allowing Date() in source_quality.py causes B2 to stop catching ClockRead.swift.
            sq_path = repo / "tools/repo/source_quality.py"
            orig_sq = sq_path.read_text(encoding="utf-8")
            mutated_sq = orig_sq.replace(
                '    ("Date()", re.compile(r"\\bDate(?:\\s*\\(|\\s*\\.\\s*now\\b|\\s*\\.\\s*init\\s*\\()")),\n',
                "",
            )
            self.assertNotEqual(orig_sq, mutated_sq)
            sq_path.write_text(mutated_sq, encoding="utf-8")
            try:
                relaxed_clock = _run_repo(repo, "check-source-quality")
                self.assertEqual(relaxed_clock.returncode, 0, relaxed_clock.stderr)
            finally:
                sq_path.write_text(orig_sq, encoding="utf-8")
            clock_file.unlink()

            reexport_cases = (
                (
                    "features/consent/swift/Domain/ExportedFoundation.swift",
                    "@_exported import Foundation\n\npublic struct Marker: Sendable {}\n",
                    "@_exported import Foundation",
                ),
                (
                    "features/consent/swift/Domain/PublicDarwin.swift",
                    "public import Darwin\n\npublic struct Marker: Sendable {}\n",
                    "public import Darwin",
                ),
            )
            for rel_path, content, expected_api in reexport_cases:
                with self.subTest(reexport=expected_api):
                    target = _write_file(repo, rel_path, content)
                    proc = _run_make(repo, "check-source-quality")
                    self.assertNotEqual(proc.returncode, 0, f"PURE-01 allowed {expected_api}")
                    self.assertIn("PURE-01", proc.stderr)
                    self.assertIn(rel_path, proc.stderr)
                    self.assertIn(expected_api, proc.stderr)
                    if sys.platform == "darwin":
                        swift_proc = _run_make(repo, "check-fast-swift")
                        self.assertNotEqual(swift_proc.returncode, 0, f"check-fast-swift allowed {expected_api}")
                        self.assertIn("PURE-01", swift_proc.stderr)
                        self.assertIn(rel_path, swift_proc.stderr)
                    target.unlink()

    def test_b3_pure_01_rejects_aliased_input_mutation_and_dev_01_and_unchecked_sendable(self) -> None:
        """@task-017 B3: mutating aliased inputs in Domain fails PURE-01; in-app physicalMemory fails DEV-01; unchecked Sendable fails TYPE-01."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp), name="fixture-017-b3")

            pure_cases = (
                (
                    "features/consent/swift/Domain/MutateInout.swift",
                    "public func mutateAliased(_ items: inout [Int]) {\n    items.append(1)\n}\n",
                    "inout",
                ),
                (
                    "features/consent/swift/Domain/MutatingStruct.swift",
                    "public struct Counter: Sendable {\n    private var total: Int = 0\n    public mutating func increment() {\n        total += 1\n    }\n}\n",
                    "mutating",
                ),
                (
                    "features/consent/swift/Domain/AliasedClass.swift",
                    "public final class MutableState {\n    public var count = 0\n}\n",
                    "class/actor",
                ),
                (
                    "features/consent/swift/Domain/UnsafePointerWrite.swift",
                    "public func writePtr(_ pointer: UnsafeMutablePointer<Int>) {\n    pointer.pointee = 1\n}\n",
                    "unsafe pointer",
                ),
            )
            for rel_path, content, expected_token in pure_cases:
                with self.subTest(case=rel_path):
                    target = _write_file(repo, rel_path, content)
                    proc = _run_make(repo, "check-source-quality")
                    self.assertNotEqual(proc.returncode, 0, f"PURE-01 allowed {rel_path}")
                    self.assertIn("PURE-01", proc.stderr)
                    self.assertIn(rel_path, proc.stderr)
                    self.assertIn(expected_token, proc.stderr.lower())
                    if sys.platform == "darwin":
                        swift_proc = _run_make(repo, "check-fast-swift")
                        self.assertNotEqual(swift_proc.returncode, 0, f"check-fast-swift allowed {rel_path}")
                        self.assertIn("PURE-01", swift_proc.stderr)
                    target.unlink()

            # DEV-01 in SharedContracts (outside perf/) fails both portable and Swift checks.
            dev_rel = "shared/contracts/swift/Sources/BadRamProbe.swift"
            dev_file = _write_file(
                repo,
                dev_rel,
                "import Foundation\n\npublic func mem() -> UInt64 {\n    ProcessInfo.processInfo.physicalMemory\n}\n",
            )
            dev_proc = _run_make(repo, "check-source-quality")
            self.assertNotEqual(dev_proc.returncode, 0)
            self.assertIn("DEV-01", dev_proc.stderr)
            self.assertIn(dev_rel, dev_proc.stderr)
            dev_file.unlink()

            # TYPE-01 rejects @unchecked Sendable across Swift targets.
            unchecked_rel = "platform/apple/shared/UncheckedBox.swift"
            unchecked_file = _write_file(
                repo,
                unchecked_rel,
                "public final class UncheckedBox: @unchecked Sendable {}\n",
            )
            unchecked_proc = _run_make(repo, "check-source-quality")
            self.assertNotEqual(unchecked_proc.returncode, 0)
            self.assertIn("TYPE-01", unchecked_proc.stderr)
            self.assertIn(unchecked_rel, unchecked_proc.stderr)
            unchecked_file.unlink()

    def test_b4_seeded_property_failure_replays_identical_shrunk_counterexample_and_nightly_budget(self) -> None:
        """@task-017 @entry-shared-contracts-20261220-01 B4: seeded property failure replays twice with identical shrunk counterexample, and dropping seed fails B4."""
        nightly_yml = (REPO_ROOT / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        self.assertIn("PROP_BUDGET=nightly", nightly_yml)

        # Seeded deviation #3 check (portable): output missing `.fixedSeed(...)` fails seed extraction.
        missing_seed, _ = _extract_seeded_failure(
            "Failure occured with input [201].\n(shrunk down from [99, 98, 97] after 3 iterations)"
        )
        self.assertIsNone(missing_seed)

        if sys.platform != "darwin" or shutil.which("swift") is None:
            return

        # Real passing PR + nightly budget runs on root SharedContractsTests.
        nightly_res = run_module_check(
            REPO_ROOT,
            module_id="shared-contracts",
            language="swift",
            prop_budget="nightly",
        )
        self.assertEqual(nightly_res.errors, (), f"Nightly SharedContractsTests failed: {nightly_res.errors}")

        local_spb = _find_local_property_based_checkout()
        self.assertIsNotNone(
            local_spb,
            "Expected swift-property-based checkout under .build/checkouts/swift-property-based after swift test",
        )
        assert local_spb is not None

        failing_invariant_source = (
            "public struct SumCheck: Sendable {\n"
            "    public static func sum(_ values: [Int]) -> Int {\n"
            "        values.reduce(0, +)\n"
            "    }\n"
            "}\n"
        )
        unseeded_test = (
            "import PropertyBased\n"
            "import SharedContracts\n"
            "import Testing\n\n"
            "@Test func seededSumInvariant() async {\n"
            "    await propertyCheck(count: 200, input: Gen.int(in: 50...100).array(of: 3...8)) { values in\n"
            "        #expect(SumCheck.sum(values) < 120)\n"
            "    }\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_swiftpm_fixture(
                Path(tmp),
                name="prop-seeded-replay",
                swift_settings=".swiftLanguageMode(.v6), .treatAllWarnings(as: .error)",
                source_code=failing_invariant_source,
                test_code=unseeded_test,
                extra_package_dep=f'.package(path: "{local_spb.as_posix()}")',
                extra_test_dep=', .product(name: "PropertyBased", package: "swift-property-based")',
            )
            first_run = subprocess.run(
                ["swift", "test", "--filter", r"^SharedContractsTests\."],
                cwd=repo,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            first_out = f"{first_run.stdout}\n{first_run.stderr}"
            self.assertNotEqual(first_run.returncode, 0, f"Seeded failure invariant must fail:\n{first_out}")
            seed, shrunk = _extract_seeded_failure(first_out)
            self.assertIsNotNone(seed, f"Property failure must emit .fixedSeed(...) for replay:\n{first_out}")
            self.assertIsNotNone(shrunk, f"Property failure must emit shrunk counterexample:\n{first_out}")
            assert seed is not None

            seeded_test = unseeded_test.replace(
                "@Test func seededSumInvariant() async {",
                f'@Test(.fixedSeed("{seed}")) func seededSumInvariant() async {{',
            )
            _write_file(repo, "shared/contracts/swift/Tests/ValueTests.swift", seeded_test)

            replay_shrunks: list[str] = []
            for _ in range(2):
                replay = subprocess.run(
                    ["swift", "test", "--filter", r"^SharedContractsTests\."],
                    cwd=repo,
                    capture_output=True,
                    text=True,
                    env=_clean_env(),
                    check=False,
                )
                replay_out = f"{replay.stdout}\n{replay.stderr}"
                self.assertNotEqual(replay.returncode, 0, f"Fixed-seed replay must fail:\n{replay_out}")
                _, replay_shrunk = _extract_seeded_failure(replay_out)
                self.assertIsNotNone(replay_shrunk, f"Replay must emit shrunk counterexample:\n{replay_out}")
                assert replay_shrunk is not None
                replay_shrunks.append(replay_shrunk)

            self.assertEqual(
                replay_shrunks[0],
                replay_shrunks[1],
                f"Two replays with fixed seed '{seed}' diverged: {replay_shrunks}",
            )

    def test_b5_empty_swift_test_selection_fails_native_check(self) -> None:
        """@task-017 B5: empty Swift test selection fails module-check instead of reporting success."""
        self.assertTrue(detect_zero_tests("swiftpm", "Test run with 0 tests in 0 suites passed after 0.001 seconds."))
        self.assertTrue(detect_zero_tests("swiftpm", "warning: No matching test cases were run"))
        self.assertFalse(detect_zero_tests("swiftpm", "Test run with 4 tests in 1 suite passed after 0.004 seconds."))

        if sys.platform != "darwin" or shutil.which("swift") is None:
            return

        with tempfile.TemporaryDirectory() as tmp:
            empty_repo = _init_swiftpm_fixture(
                Path(tmp),
                name="empty-swift-tests",
                swift_settings=".swiftLanguageMode(.v6), .treatAllWarnings(as: .error)",
                source_code="public struct EmptyTargetProbe: Sendable {}\n",
                test_code="import SharedContracts\n\nlet marker = EmptyTargetProbe()\n",
            )
            res = run_module_check(empty_repo, module_id="shared-contracts", language="swift")
            combined = "\n".join(res.errors)
            self.assertTrue(res.errors, "Empty Swift test target must fail module-check")
            self.assertIn("executed 0 tests", combined)

    def test_a1_root_swift_package_targets_belong_to_modules_yaml_without_forbidden_targets(self) -> None:
        """@task-017 @entry-shared-contracts-20261220-01 A1: every Package.swift target belongs to modules.yaml and excludes training, export, CloudKit, and model targets."""
        registry, reg_errs = load_module_registry(REPO_ROOT)
        self.assertEqual(reg_errs, [])
        assert registry is not None

        graph_report = check_import_graph(REPO_ROOT)
        self.assertEqual(graph_report.errors, (), graph_report.errors)

        package_text = (REPO_ROOT / "Package.swift").read_text(encoding="utf-8")
        for forbidden in FORBIDDEN_017_TARGET_TOKENS:
            self.assertNotIn(forbidden, package_text.lower(), f"Package.swift must not contain '{forbidden}'")

        if sys.platform != "darwin" or shutil.which("swift") is None:
            return

        proc = subprocess.run(
            ["swift", "package", "describe", "--type", "json"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=_clean_env(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        manifest = json.loads(proc.stdout)
        targets = manifest.get("targets", [])
        self.assertGreaterEqual(len(targets), 2)
        for target in targets:
            t_name = str(target["name"])
            t_path = str(target["path"])
            cls, cls_err = classify_path(t_path, registry)
            self.assertIsNone(cls_err, cls_err)
            assert cls is not None
            self.assertEqual(cls.owner_kind, OwnerKind.MODULE, f"Target {t_name} ({t_path}) not owned by module")
            combined = f"{t_name} {t_path}".lower()
            for forbidden in FORBIDDEN_017_TARGET_TOKENS:
                self.assertNotIn(forbidden, combined, f"Target {t_name} ({t_path}) violates R1/017 scope")

        # Negative: forbidden CloudKitSync target in Package.swift fails DEP-01/REL-01 in check-graph.
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_swiftpm_fixture(
                Path(tmp),
                name="bad-pkg-target",
                swift_settings=".swiftLanguageMode(.v6), .treatAllWarnings(as: .error)",
                source_code="public struct Ok: Sendable {}\n",
                test_code="import Testing\n@Test func ok() {}\n",
            )
            bad_pkg = (
                (repo / "Package.swift")
                .read_text(encoding="utf-8")
                .replace(
                    "        .testTarget(",
                    '        .target(name: "CloudKitSync", path: "shared/contracts/swift/CloudKitSync"),\n'
                    "        .testTarget(",
                )
            )
            (repo / "Package.swift").write_text(bad_pkg, encoding="utf-8")
            _write_file(repo, "shared/contracts/swift/CloudKitSync/Sync.swift", "public struct Sync {}\n")
            bad_report = check_import_graph(repo)
            self.assertFalse(bad_report.ok)
            self.assertTrue(any("CloudKitSync" in err and "REL-01" in err for err in bad_report.errors), bad_report)

    def test_a2_task_018_targets_integrate_shared_contracts_with_strict_swift6_and_oss_01(self) -> None:
        """@task-017 @entry-platform-apple-20261220-01 @entry-platform-apple-ios-20261220-01 @entry-platform-apple-macos-20261220-01 A2: task 018 app and extension targets integrate SharedContracts under Swift 6 strict concurrency with warnings as errors and pass OSS-01."""
        project_doc = yaml.safe_load((REPO_ROOT / "project.yml").read_text(encoding="utf-8"))
        base_settings = project_doc["settings"]["base"]
        self.assertEqual(base_settings["SWIFT_VERSION"], "6.0")
        self.assertEqual(base_settings["SWIFT_STRICT_CONCURRENCY"], "complete")
        self.assertIs(base_settings["SWIFT_TREAT_WARNINGS_AS_ERRORS"], True)
        self.assertEqual(project_doc["packages"]["Unpolar"]["path"], ".")

        for target_name in (
            "UnpolarIOS",
            "UnpolarIOSSafariExtension",
            "UnpolarMacOS",
            "UnpolarMacOSSafariExtension",
        ):
            deps = project_doc["targets"][target_name]["dependencies"]
            self.assertIn(
                {"package": "Unpolar", "product": "SharedContracts"},
                deps,
                f"Target {target_name} must link SharedContracts from root Package.swift",
            )

        pbxproj = (REPO_ROOT / "Unpolar.xcodeproj/project.pbxproj").read_text(encoding="utf-8")
        self.assertIn("XCLocalSwiftPackageReference", pbxproj)
        self.assertIn("productName = SharedContracts;", pbxproj)

        # Verify OSS-01 and LIC-01 pass across app targets and pinned Package.resolved.
        self.assertEqual(check_open_source(REPO_ROOT), [])
        lic_errs, _ = check_licenses(REPO_ROOT)
        self.assertEqual(lic_errs, [])

    def test_a3_package_resolved_pin_triggers_pol_01_pkg_01_maintainer_approval(self) -> None:
        """@task-017 A3: changing Package.resolved to pin the property library reports Package.resolved and requires maintainer approval (PKG-01)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_010_fixture(Path(tmp), name="fixture-017-a3")
            shutil.copy2(REPO_ROOT / "Package.resolved", repo / "Package.resolved")
            _git(repo, "add", "Package.resolved")
            self.assertEqual(_git(repo, "commit", "-m", "chore: pin swift-property-based").returncode, 0)

            code, errors, rendered = run_policy_gate(repo, base=base_sha, head="HEAD")
            self.assertEqual((code, errors), (0, []))
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn("protected=Package.resolved", rendered)


if __name__ == "__main__":
    unittest.main()
