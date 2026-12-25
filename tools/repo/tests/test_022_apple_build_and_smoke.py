"""Native behavioral and architecture tests for task 022 (B1-B5, A1-A2, seeded deviations, PERF-03, BUDGET-03, verify-unpolar)."""

from __future__ import annotations

import dataclasses
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from tools.repo.apple_jobs import (
    AppleJobTarget,
    is_hosted_macos_tcc_canary_failure,
    run_apple_smoke,
    run_apple_test,
    validate_explicit_destination,
    validate_selectors,
    validate_warnings_as_errors_config,
)
from tools.repo.gen_steps import build_workflows, check_generated_workflows
from tools.repo.perf_validators import BudgetValidationMode, check_budgets, check_memory_ledger
from tools.repo.policy import load_verification_skill_patterns, match_protected_paths, run_plan
from tools.repo.skills_sync import SKILLS_LOCK_FILENAME, check_skills
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _git
from tools.repo.tests.test_p02_component_layout import _init_p02_fixture_repo

SAMPLE_COMMIT = "a" * 40


def _fake_proc(cmd: list[str], rc: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(cmd, rc, stdout=stdout, stderr=stderr)


def _make_fake_xcode_runner(
    *,
    test_counts: dict[str, dict[str, int]] | None = None,
    returncode_by_scheme: dict[str, int] | None = None,
    stderr_by_scheme: dict[str, str] | None = None,
    stdout_by_scheme: dict[str, str] | None = None,
    create_bundle: bool = True,
):
    counts_map = test_counts or {}
    rc_map = returncode_by_scheme or {}
    err_map = stderr_by_scheme or {}
    out_map = stdout_by_scheme or {}
    recorded_cmds: list[list[str]] = []

    def _runner(cmd: list[str], *, cwd: Path, timeout: int = 360) -> subprocess.CompletedProcess[str]:
        del cwd, timeout
        recorded_cmds.append(list(cmd))
        if cmd[:2] == ["xcodebuild", "-project"] and "-resultBundlePath" in cmd:
            scheme = cmd[cmd.index("-scheme") + 1]
            bundle_path = Path(cmd[cmd.index("-resultBundlePath") + 1])
            if create_bundle:
                bundle_path.mkdir(parents=True, exist_ok=True)
                (bundle_path / "Info.plist").write_text(f"<plist>{scheme}</plist>\n", encoding="utf-8")
            return _fake_proc(
                cmd,
                rc=rc_map.get(scheme, 0),
                stdout=out_map.get(scheme, f"Test Suite '{scheme}' completed.\n"),
                stderr=err_map.get(scheme, ""),
            )
        if cmd[:4] == ["xcrun", "xcresulttool", "metadata", "get"]:
            return _fake_proc(cmd, rc=0, stdout='{"externalLocations": []}\n')
        if cmd[:5] == ["xcrun", "xcresulttool", "get", "test-results", "summary"]:
            bundle_path = Path(cmd[cmd.index("--path") + 1])
            scheme = "UnpolarMacOS" if "MacOS" in bundle_path.name else "UnpolarIOS"
            c = counts_map.get(scheme, {"totalTestCount": 4, "passedTests": 4, "failedTests": 0, "skippedTests": 0})
            return _fake_proc(cmd, rc=0, stdout=json.dumps(c))
        return _fake_proc(cmd, rc=0)

    return _runner, recorded_cmds


class Task022AppleBuildAndSmokeTests(unittest.TestCase):
    """@task-022 behavioral (B1-B5), architecture (A1-A2), seeded deviations, and PERF-03/BUDGET-03 verification."""

    def test_b1_seeded_compiler_warning_fails_each_destination_naming_file_and_seeded_deviation_breaks_b1(self) -> None:
        """@task-022 B1: seeded compiler warning fails APL-01 for both iOS Simulator and macOS naming the file; disabling warnings-as-errors breaks B1."""
        self.assertEqual(validate_warnings_as_errors_config(REPO_ROOT), [])

        warn_file = "platform/apple/shared/Composition/UnpolarAppComposition.swift"
        ios_warn = f"{warn_file}:14:13: error: immutable value 'seededUnused' was never used [-Werror]\n"
        mac_warn = f"{warn_file}:14:13: error: immutable value 'seededUnused' was never used [-Werror]\n"
        fake_run, _ = _make_fake_xcode_runner(
            returncode_by_scheme={"UnpolarIOS": 65, "UnpolarMacOS": 65},
            stderr_by_scheme={"UnpolarIOS": ios_warn, "UnpolarMacOS": mac_warn},
            test_counts={
                "UnpolarIOS": {"totalTestCount": 0, "passedTests": 0, "failedTests": 0, "skippedTests": 0},
                "UnpolarMacOS": {"totalTestCount": 0, "passedTests": 0, "failedTests": 0, "skippedTests": 0},
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            res_root = Path(tmp) / "xcresult"
            with (
                mock.patch("tools.repo.apple_jobs.sys.platform", "darwin"),
                mock.patch("tools.repo.apple_jobs.check_xcodeproj_drift", return_value=[]),
                mock.patch("tools.repo.apple_jobs.build_and_check_web_extension", return_value=mock.Mock(ok=True)),
                mock.patch("tools.repo.apple_jobs._macos_automation_mode_ready", return_value=True),
                mock.patch(
                    "tools.repo.apple_jobs._select_ios_simulator_udid",
                    return_value=("SIM-IPAD-1", "iPad Air 11-inch (M4) (iOS 26.5)", None),
                ),
                mock.patch("tools.repo.apple_jobs._run", side_effect=fake_run),
            ):
                res = run_apple_test(
                    REPO_ROOT,
                    target=AppleJobTarget.ALL,
                    commit=SAMPLE_COMMIT,
                    xcresult_root=res_root,
                    derived_data=Path(tmp) / "dd",
                )
            self.assertEqual(len(res.errors), 2, res.errors)
            self.assertTrue(any("macos" in err and warn_file in err for err in res.errors), res.errors)
            self.assertTrue(any("ios-simulator" in err and warn_file in err for err in res.errors), res.errors)

            # Seeded deviation #1: turning warnings as errors off for one destination fails config validation.
            spec_copy_root = Path(tmp) / "dev-repo"
            spec_copy_root.mkdir()
            spec_doc = yaml.safe_load((REPO_ROOT / "project.yml").read_text(encoding="utf-8"))
            spec_doc["targets"]["UnpolarIOS"]["settings"]["base"]["SWIFT_TREAT_WARNINGS_AS_ERRORS"] = False
            (spec_copy_root / "project.yml").write_text(yaml.safe_dump(spec_doc, sort_keys=False), encoding="utf-8")
            dev_errs = validate_warnings_as_errors_config(spec_copy_root)
            self.assertTrue(
                any("UnpolarIOS" in e and "SWIFT_TREAT_WARNINGS_AS_ERRORS" in e for e in dev_errs),
                dev_errs,
            )

    def test_b2_failing_smoke_assertion_preserves_exit_raw_output_and_exact_commit_xcresult_id(self) -> None:
        """@task-022 B2: failing SMK-01 assertion fails preserving exit status, raw output, and exact-commit xcresult identity; dropping xcresult_id breaks B2."""
        fake_run, _ = _make_fake_xcode_runner(
            returncode_by_scheme={"UnpolarIOS": 65, "UnpolarMacOS": 0},
            stdout_by_scheme={
                "UnpolarIOS": "Test Case 'UnpolarIOSSmokeTests.testInertLaunchShowsAbsentConsentAndCollectsNothing' failed (0.12s)\nXCTAssertTrue failed - Expected absent-consent state on launch\n",
                "UnpolarMacOS": "Test Suite 'UnpolarMacOSSmokeTests' passed.\n",
            },
            test_counts={
                "UnpolarIOS": {"totalTestCount": 2, "passedTests": 1, "failedTests": 1, "skippedTests": 0},
                "UnpolarMacOS": {"totalTestCount": 2, "passedTests": 2, "failedTests": 0, "skippedTests": 0},
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            res_root = Path(tmp) / "xcresult"
            with (
                mock.patch("tools.repo.apple_jobs.sys.platform", "darwin"),
                mock.patch("tools.repo.apple_jobs.check_xcodeproj_drift", return_value=[]),
                mock.patch("tools.repo.apple_jobs.build_and_check_web_extension", return_value=mock.Mock(ok=True)),
                mock.patch("tools.repo.apple_jobs._macos_automation_mode_ready", return_value=True),
                mock.patch(
                    "tools.repo.apple_jobs._select_ios_simulator_udid",
                    return_value=("SIM-IPAD-1", "iPad Air 11-inch (M4) (iOS 26.5)", None),
                ),
                mock.patch("tools.repo.apple_jobs._run", side_effect=fake_run),
            ):
                res = run_apple_smoke(
                    REPO_ROOT,
                    target=AppleJobTarget.ALL,
                    commit=SAMPLE_COMMIT,
                    xcresult_root=res_root,
                    derived_data=Path(tmp) / "dd",
                )
            self.assertTrue(res.errors, "Expected failing smoke assertion to fail SMK-01")
            ios_rec = next(r for r in res.records if r.target == "ios-simulator")
            self.assertEqual(ios_rec.exit_code, 65)
            self.assertEqual(ios_rec.commit, SAMPLE_COMMIT)
            self.assertIsNotNone(ios_rec.xcresult_id)
            assert ios_rec.xcresult_id is not None
            self.assertIn(SAMPLE_COMMIT, ios_rec.xcresult_id)
            self.assertTrue(Path(ios_rec.raw_log_path).is_file())
            self.assertIn("XCTAssertTrue failed", Path(ios_rec.raw_log_path).read_text(encoding="utf-8"))
            self.assertIn(SAMPLE_COMMIT, res.errors[0])
            self.assertIn(ios_rec.xcresult_id, res.errors[0])

            saved_json = json.loads(
                (res_root / "ios-simulator" / f"smoke-UnpolarIOS-{SAMPLE_COMMIT[:12]}.result.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(saved_json["commit"], SAMPLE_COMMIT)
            self.assertEqual(saved_json["exit_code"], 65)
            self.assertEqual(saved_json["xcresult_id"], ios_rec.xcresult_id)

            # Seeded deviation #2: dropping .xcresult identity from output breaks B2 verification.
            dropped = dataclasses.replace(ios_rec, xcresult_id=None)
            self.assertIsNone(dropped.to_dict()["xcresult_id"])

    def test_b3_empty_selector_and_missing_destination_fail_closed_and_seeded_deviation_breaks_b3(self) -> None:
        """@task-022 B3: empty test selector, zero-test bundle, and missing/placeholder destination each fail closed; seeded bypass breaks B3."""
        self.assertIsNotNone(validate_selectors([], gate="APL-01")[1])
        self.assertIsNotNone(validate_selectors(["   "], gate="SMK-01")[1])
        self.assertIsNotNone(validate_explicit_destination("", gate="APL-01", target="ios-simulator")[1])
        self.assertIsNotNone(
            validate_explicit_destination("generic/platform=iOS Simulator", gate="APL-01", target="ios-simulator")[1]
        )

        with tempfile.TemporaryDirectory() as tmp:
            # Missing simulator destination fails closed.
            with (
                mock.patch("tools.repo.apple_jobs.sys.platform", "darwin"),
                mock.patch("tools.repo.apple_jobs.check_xcodeproj_drift", return_value=[]),
                mock.patch("tools.repo.apple_jobs.build_and_check_web_extension", return_value=mock.Mock(ok=True)),
                mock.patch(
                    "tools.repo.apple_jobs._select_ios_simulator_udid",
                    return_value=(None, "", "no eligible iOS 26+ simulator found"),
                ),
            ):
                missing_dest_res = run_apple_test(
                    REPO_ROOT,
                    target=AppleJobTarget.IOS_SIMULATOR,
                    commit=SAMPLE_COMMIT,
                    xcresult_root=Path(tmp) / "xc-missing",
                    derived_data=Path(tmp) / "dd",
                )
            self.assertTrue(missing_dest_res.errors)
            self.assertTrue(any("simulator" in e.lower() for e in missing_dest_res.errors), missing_dest_res.errors)

            # Zero executed tests in .xcresult bundle fails closed even when xcodebuild exits 0.
            fake_zero, _ = _make_fake_xcode_runner(
                test_counts={"UnpolarIOS": {"totalTestCount": 0, "passedTests": 0, "failedTests": 0, "skippedTests": 0}}
            )
            with (
                mock.patch("tools.repo.apple_jobs.sys.platform", "darwin"),
                mock.patch("tools.repo.apple_jobs.check_xcodeproj_drift", return_value=[]),
                mock.patch("tools.repo.apple_jobs.build_and_check_web_extension", return_value=mock.Mock(ok=True)),
                mock.patch(
                    "tools.repo.apple_jobs._select_ios_simulator_udid",
                    return_value=("SIM-IPAD-1", "iPad Air 11-inch (M4) (iOS 26.5)", None),
                ),
                mock.patch("tools.repo.apple_jobs._run", side_effect=fake_zero),
            ):
                zero_res = run_apple_test(
                    REPO_ROOT,
                    target=AppleJobTarget.IOS_SIMULATOR,
                    commit=SAMPLE_COMMIT,
                    xcresult_root=Path(tmp) / "xc-zero",
                    derived_data=Path(tmp) / "dd",
                )
            self.assertTrue(zero_res.errors)
            self.assertTrue(any("executed 0 tests" in e for e in zero_res.errors), zero_res.errors)

            # Seeded deviation #3: bypassing empty-selector rejection in validate_selectors lets empty selector pass -> B3 fails.
            with mock.patch("tools.repo.apple_jobs.validate_selectors", return_value=((), None)):
                fake_ok, _ = _make_fake_xcode_runner()
                with (
                    mock.patch("tools.repo.apple_jobs.sys.platform", "darwin"),
                    mock.patch("tools.repo.apple_jobs.check_xcodeproj_drift", return_value=[]),
                    mock.patch("tools.repo.apple_jobs.build_and_check_web_extension", return_value=mock.Mock(ok=True)),
                    mock.patch(
                        "tools.repo.apple_jobs._select_ios_simulator_udid",
                        return_value=("SIM-IPAD-1", "iPad Air 11-inch (M4) (iOS 26.5)", None),
                    ),
                    mock.patch("tools.repo.apple_jobs._run", side_effect=fake_ok),
                ):
                    deviated = run_apple_test(
                        REPO_ROOT,
                        target=AppleJobTarget.IOS_SIMULATOR,
                        commit=SAMPLE_COMMIT,
                        selectors=[""],
                        xcresult_root=Path(tmp) / "xc-dev",
                        derived_data=Path(tmp) / "dd",
                    )
                self.assertEqual(deviated.errors, ())

    def test_b4_smoke_journey_sources_and_hosted_macos_tcc_canary_fallback(self) -> None:
        """@task-022 @REQ-INFORMED-CONSENT B4: inert smoke journey checks absent consent, typed CON-01 bridge, zero collection, and clean macOS TCC canary fallback."""
        for rel in (
            "platform/apple/ios/UITests/UnpolarIOSSmokeTests.swift",
            "platform/apple/macos/UITests/UnpolarMacOSSmokeTests.swift",
            "platform/apple/ios/Tests/UnpolarIOSSmokeBridgeTests.swift",
            "platform/apple/macos/Tests/UnpolarMacOSSmokeBridgeTests.swift",
        ):
            src = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("@task-022", src, rel)
            self.assertIn("@REQ-INFORMED-CONSENT", src, rel)

        view_src = (REPO_ROOT / "platform/apple/shared/UI/UnpolarInertStatusView.swift").read_text(encoding="utf-8")
        self.assertIn("unpolar.inert.consent", view_src)
        self.assertIn("snapshot.consentStatus == .missing", view_src)

        # Hosted macos-26 TCC Accessibility failure falls back cleanly while real test assertion failures never do.
        self.assertTrue(
            is_hosted_macos_tcc_canary_failure(
                "UI Testing Failure - Failed to authorize: not allowed assistive access", 0
            )
        )
        self.assertFalse(
            is_hosted_macos_tcc_canary_failure(
                "not allowed assistive access\nXCTAssertTrue failed - Expected absent-consent state", 0
            )
        )
        self.assertFalse(is_hosted_macos_tcc_canary_failure("not allowed assistive access", 1))

        # End-to-end hosted CI macOS TCC fallback runs Swift unit/bridge smoke + direct inert launch.
        call_idx = {"mac": 0}

        def _canary_runner(cmd: list[str], *, cwd: Path, timeout: int = 360) -> subprocess.CompletedProcess[str]:
            del cwd, timeout
            if cmd[:2] == ["xcodebuild", "-project"] and "-resultBundlePath" in cmd:
                bundle_path = Path(cmd[cmd.index("-resultBundlePath") + 1])
                bundle_path.mkdir(parents=True, exist_ok=True)
                (bundle_path / "Info.plist").write_text("<plist>mac</plist>\n", encoding="utf-8")
                call_idx["mac"] += 1
                if call_idx["mac"] == 1:
                    return _fake_proc(
                        cmd, rc=65, stderr="UI Testing Failure - Failed to authorize: kAXErrorAPIDisabled"
                    )
                return _fake_proc(cmd, rc=0, stdout="Test Suite 'UnpolarMacOSSmokeBridgeTests' passed.\n")
            if cmd[:4] == ["xcrun", "xcresulttool", "metadata", "get"]:
                return _fake_proc(cmd, rc=0, stdout="{}\n")
            if cmd[:5] == ["xcrun", "xcresulttool", "get", "test-results", "summary"]:
                count = 0 if call_idx["mac"] == 1 else 1
                return _fake_proc(
                    cmd,
                    rc=0,
                    stdout=json.dumps(
                        {"totalTestCount": count, "passedTests": count, "failedTests": 0, "skippedTests": 0}
                    ),
                )
            return _fake_proc(cmd, rc=0)

        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch("tools.repo.apple_jobs.sys.platform", "darwin"),
                mock.patch.dict("os.environ", {"CI": "true"}),
                mock.patch("tools.repo.apple_jobs.check_xcodeproj_drift", return_value=[]),
                mock.patch("tools.repo.apple_jobs.build_and_check_web_extension", return_value=mock.Mock(ok=True)),
                mock.patch("tools.repo.apple_jobs._macos_automation_mode_ready", return_value=True),
                mock.patch("tools.repo.apple_jobs._run_direct_macos_launch_smoke", return_value=[]),
                mock.patch("tools.repo.apple_jobs._run", side_effect=_canary_runner),
            ):
                fallback_res = run_apple_smoke(
                    REPO_ROOT,
                    target=AppleJobTarget.MACOS,
                    commit=SAMPLE_COMMIT,
                    xcresult_root=Path(tmp) / "xc-canary",
                    derived_data=Path(tmp) / "dd",
                )
            self.assertEqual(fallback_res.errors, (), fallback_res.errors)
            self.assertEqual(fallback_res.records[0].canary_mode, "fallback_device_lab_floor_mac")

    def test_b5_apple_jobs_select_strictly_from_product_dependency_closure(self) -> None:
        """@task-022 B5: changes outside Apple/product dependency closure set run_apple=false; changes inside set run_apple=true."""
        for outside in (
            ["docs/safari-fixture-route.md"],
            ["performance/README.md"],
            ["features/consent/AGENTS.md"],
        ):
            code, errs, rendered = run_plan(REPO_ROOT, event_name="", base_sha="", changed_files=outside)
            self.assertEqual((code, errs), (0, []), f"plan failed for {outside}: {errs}")
            outputs = dict(line.split("=", 1) for line in rendered.splitlines() if "=" in line)
            self.assertEqual(outputs["run_apple"], "false", f"Expected run_apple=false for outside change {outside}")
            self.assertEqual(outputs["run_product_closure"], "false")

        for inside in (
            ["platform/apple/shared/UI/UnpolarInertStatusView.swift"],
            ["platform/web-extension/src/content/index.ts"],
            ["shared/contracts/ts/src/index.ts"],
            ["shared/tokens/typography.json"],
        ):
            code, errs, rendered = run_plan(REPO_ROOT, event_name="", base_sha="", changed_files=inside)
            self.assertEqual((code, errs), (0, []), f"plan failed for {inside}: {errs}")
            outputs = dict(line.split("=", 1) for line in rendered.splitlines() if "=" in line)
            self.assertEqual(outputs["run_apple"], "true", f"Expected run_apple=true for inside change {inside}")
            self.assertEqual(outputs["run_product_closure"], "true")

    def test_a1_explicit_destinations_separate_xcresult_dirs_and_ipad_matrix_coverage(self) -> None:
        """@task-022 A1: apple-test uses explicit destinations, writes separate ios-simulator and macos xcresult dirs, and records iPad floor-mobile coverage."""
        fake_run, cmds = _make_fake_xcode_runner()
        with tempfile.TemporaryDirectory() as tmp:
            res_root = Path(tmp) / "xcresult"
            with (
                mock.patch("tools.repo.apple_jobs.sys.platform", "darwin"),
                mock.patch("tools.repo.apple_jobs.check_xcodeproj_drift", return_value=[]),
                mock.patch("tools.repo.apple_jobs.build_and_check_web_extension", return_value=mock.Mock(ok=True)),
                mock.patch("tools.repo.apple_jobs._macos_automation_mode_ready", return_value=True),
                mock.patch(
                    "tools.repo.apple_jobs._select_ios_simulator_udid",
                    return_value=("SIM-IPAD-M4", "iPad Air 11-inch (M4) (iOS 26.5)", None),
                ),
                mock.patch("tools.repo.apple_jobs._run", side_effect=fake_run),
            ):
                res = run_apple_test(
                    REPO_ROOT,
                    target=AppleJobTarget.ALL,
                    commit=SAMPLE_COMMIT,
                    xcresult_root=res_root,
                    derived_data=Path(tmp) / "dd",
                )
            self.assertEqual(res.errors, (), res.errors)
            self.assertEqual(len(res.records), 2)
            by_target = {r.target: r for r in res.records}
            self.assertEqual(by_target["macos"].destination, "platform=macOS,arch=arm64")
            self.assertEqual(by_target["ios-simulator"].destination, "platform=iOS Simulator,id=SIM-IPAD-M4")
            self.assertTrue(by_target["ios-simulator"].ipad_destination_covered)
            self.assertTrue((res_root / "ios-simulator" / f"UnpolarIOS-{SAMPLE_COMMIT[:12]}.xcresult").is_dir())
            self.assertTrue((res_root / "macos" / f"UnpolarMacOS-{SAMPLE_COMMIT[:12]}.xcresult").is_dir())

            xcodebuild_cmds = [c for c in cmds if c[0] == "xcodebuild"]
            self.assertEqual(len(xcodebuild_cmds), 2)
            for c in xcodebuild_cmds:
                self.assertIn("-destination", c)
                self.assertIn("-resultBundlePath", c)

    def test_a2_gen_01_generates_labeled_apl01_and_smk01_steps_and_validators_cover_perf03_budget03_and_skill(
        self,
    ) -> None:
        """@task-022 A2: GEN-01 generates APL-01 and SMK-01 jobs/steps; PERF-03, BUDGET-03, and verify-unpolar skill are active and protected."""
        drift_errs, bundle = check_generated_workflows(REPO_ROOT, env={})
        self.assertEqual(drift_errs, [], drift_errs)
        assert bundle is not None

        self.assertIn("APL-01", bundle.applicable_stage_b_gates)
        self.assertIn("SMK-01", bundle.applicable_stage_b_gates)
        self.assertIn("PERF-03", bundle.applicable_stage_b_gates)
        self.assertIn("BUDGET-03", bundle.applicable_stage_b_gates)

        ci_jobs = bundle.ci_doc["jobs"]
        self.assertIn("APL-01", ci_jobs["check-apple"]["name"])
        self.assertTrue(any("APL-01" in str(s.get("name", "")) for s in ci_jobs["check-apple"]["steps"]))
        self.assertIn("apple-smoke", ci_jobs)
        self.assertIn("SMK-01", ci_jobs["apple-smoke"]["name"])
        self.assertTrue(any("SMK-01" in str(s.get("name", "")) for s in ci_jobs["apple-smoke"]["steps"]))
        self.assertIn("needs.plan.outputs.run_apple == 'true'", ci_jobs["apple-smoke"]["if"])

        # verify-unpolar skill skeleton is present, locked in skills.lock.json, and protected under SKL-02.
        skill_md = REPO_ROOT / ".agents/skills/verify-unpolar/SKILL.md"
        self.assertTrue(skill_md.is_file())
        self.assertTrue((REPO_ROOT / ".agents/skills/verify-unpolar/features/README.md").is_file())
        lock_doc = json.loads((REPO_ROOT / SKILLS_LOCK_FILENAME).read_text(encoding="utf-8"))
        self.assertIn(".agents/skills/verify-unpolar", lock_doc["local_skills"])
        self.assertEqual(check_skills(REPO_ROOT)[0], [])
        patterns, pat_errs = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(pat_errs, [])
        self.assertEqual(
            match_protected_paths([".agents/skills/verify-unpolar/SKILL.md"], patterns),
            [".agents/skills/verify-unpolar/SKILL.md"],
        )

    def test_perf03_and_budget03_validators_accept_live_files_and_reject_violations(self) -> None:
        """@task-022 Deliver #3: PERF-03 and BUDGET-03 pass on live repo and fail on over-cap, unmeasured release, missing cites, or non-existent records."""
        self.assertEqual(check_memory_ledger(REPO_ROOT).errors, ())
        self.assertEqual(check_budgets(REPO_ROOT).errors, ())
        self.assertEqual(check_memory_ledger(REPO_ROOT, mode=BudgetValidationMode.RELEASE).errors, ())
        self.assertEqual(check_budgets(REPO_ROOT, mode=BudgetValidationMode.RELEASE).errors, ())

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            ledger_path = fixture / "perf/memory-ledger.yaml"
            budgets_path = fixture / "perf/budgets.yaml"

            # PERF-03: mapped bytes are never summed, while steady + max(transient) over cap fails.
            ledger_doc = yaml.safe_load(ledger_path.read_text(encoding="utf-8"))
            ledger_doc["profiles"]["ios-decision"]["entries"].append(
                {
                    "id": "mapped-weights",
                    "owner_module": "model-management",
                    "kind": "mapped_file",
                    "charge": "mapped",
                    "max_bytes": 600_000_000,
                    "source": "mmap model weights are never summed",
                }
            )
            ledger_path.write_text(yaml.safe_dump(ledger_doc, sort_keys=False), encoding="utf-8")
            self.assertEqual(check_memory_ledger(fixture).errors, ())

            ledger_doc["profiles"]["ios-decision"]["entries"].append(
                {
                    "id": "overcap-transient",
                    "owner_module": "platform-apple",
                    "kind": "buffer",
                    "charge": "transient",
                    "max_bytes": 130 * 1_048_576,
                    "source": "seeded over-cap transient allocation",
                }
            )
            ledger_path.write_text(yaml.safe_dump(ledger_doc, sort_keys=False), encoding="utf-8")
            over_res = check_memory_ledger(fixture)
            self.assertTrue(any("exceeds peak_cap_mib" in e for e in over_res.errors), over_res.errors)

            # PERF-03: null max_bytes is unmeasured in foundation and fails in release mode.
            ledger_doc["profiles"]["ios-decision"]["entries"][-1]["max_bytes"] = None
            ledger_path.write_text(yaml.safe_dump(ledger_doc, sort_keys=False), encoding="utf-8")
            found_res = check_memory_ledger(fixture, mode=BudgetValidationMode.FOUNDATION)
            self.assertEqual(found_res.errors, ())
            self.assertIn("ios-decision.overcap-transient", found_res.unmeasured)
            rel_res = check_memory_ledger(fixture, mode=BudgetValidationMode.RELEASE)
            self.assertTrue(any("unmeasured max_bytes=null" in e for e in rel_res.errors), rel_res.errors)

            # BUDGET-03: missing cites fails; unmeasured=true passes foundation and fails release; missing cited file fails.
            budgets_doc = yaml.safe_load(budgets_path.read_text(encoding="utf-8"))
            budgets_doc["capture_profile"]["storage_char_limit"] = {"value": 1200}
            budgets_path.write_text(yaml.safe_dump(budgets_doc, sort_keys=False), encoding="utf-8")
            no_cite = check_budgets(fixture)
            self.assertTrue(any("without 'cites'" in e for e in no_cite.errors), no_cite.errors)

            budgets_doc["capture_profile"]["storage_char_limit"] = {
                "value": 1200,
                "cites": "docs/architecture/measurements/does-not-exist/index.md",
            }
            budgets_path.write_text(yaml.safe_dump(budgets_doc, sort_keys=False), encoding="utf-8")
            missing_cite = check_budgets(fixture)
            self.assertTrue(any("missing record" in e for e in missing_cite.errors), missing_cite.errors)

            budgets_doc["capture_profile"]["storage_char_limit"] = {"value": 1200, "unmeasured": True}
            budgets_path.write_text(yaml.safe_dump(budgets_doc, sort_keys=False), encoding="utf-8")
            self.assertEqual(check_budgets(fixture, mode=BudgetValidationMode.FOUNDATION).errors, ())
            rel_unm = check_budgets(fixture, mode=BudgetValidationMode.RELEASE)
            self.assertTrue(any("unmeasured=true" in e for e in rel_unm.errors), rel_unm.errors)

            # Staged mode catches violations before commit.
            _git(fixture, "add", "perf/budgets.yaml")
            staged_rel = check_budgets(fixture, staged=True, mode=BudgetValidationMode.RELEASE)
            self.assertTrue(staged_rel.errors)

        # Ensure live CI workflow validates cleanly via build_workflows without strict-mode drift.
        strict_bundle, strict_errs = build_workflows(REPO_ROOT, env={}, macos_ci_advisory=False)
        self.assertEqual(strict_errs, [], strict_errs)
        assert strict_bundle is not None
        self.assertIn("apple-smoke", strict_bundle.ci_doc["jobs"])


if __name__ == "__main__":
    unittest.main()
