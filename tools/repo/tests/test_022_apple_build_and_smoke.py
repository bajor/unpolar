"""Native behavioral and architecture tests for task 022 (B1-B5, A1-A2, seeded deviations, PERF-03, BUDGET-03, verify-unpolar)."""

from __future__ import annotations

import contextlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import yaml

from tools.repo import apple_jobs
from tools.repo.apple_jobs import (
    XCODEBUILD_WERROR_FLAGS,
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
) -> tuple[Callable[..., subprocess.CompletedProcess[str]], list[list[str]]]:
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


@contextlib.contextmanager
def _patched_apple_boundary(
    module_name: str,
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    sim_result: tuple[str | None, str, str | None] = ("SIM-IPAD-M4", "iPad Air 11-inch (M4) (iOS 26.5)", None),
    head_sha: str = SAMPLE_COMMIT,
    dirty: bool = False,
    automation_ready: bool = True,
    extra_env: dict[str, str] | None = None,
) -> Iterator[None]:
    """Patch external OS/Xcode/simctl/git boundaries on a target apple_jobs module."""

    def _fake_git(root: Path, args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[bytes]:
        del root, check
        if args[:2] == ["rev-parse", "HEAD"]:
            return subprocess.CompletedProcess(["git", *args], 0, stdout=f"{head_sha}\n".encode(), stderr=b"")
        if args[:2] == ["status", "--porcelain"]:
            out = b" M platform/apple/shared/UI/UnpolarInertStatusView.swift\n" if dirty else b""
            return subprocess.CompletedProcess(["git", *args], 0, stdout=out, stderr=b"")
        return subprocess.CompletedProcess(["git", *args], 0, stdout=b"", stderr=b"")

    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch(f"{module_name}.sys.platform", "darwin"))
        stack.enter_context(mock.patch(f"{module_name}.run_git", side_effect=_fake_git))
        stack.enter_context(mock.patch(f"{module_name}.check_xcodeproj_drift", return_value=[]))
        stack.enter_context(mock.patch(f"{module_name}.build_and_check_web_extension", return_value=mock.Mock(ok=True)))
        stack.enter_context(mock.patch(f"{module_name}._macos_automation_mode_ready", return_value=automation_ready))
        stack.enter_context(mock.patch(f"{module_name}._select_ios_simulator_udid", return_value=sim_result))
        if runner is not None:
            stack.enter_context(mock.patch(f"{module_name}._run", side_effect=runner))
        if extra_env:
            stack.enter_context(mock.patch.dict("os.environ", extra_env))
        yield


@contextlib.contextmanager
def _mutated_apple_jobs(tmp_dir: Path, name: str, replacements: list[tuple[str, str]]) -> Iterator[tuple[str, Any]]:
    """Load an isolated mutated copy of tools/repo/apple_jobs.py to verify seeded deviations fail B-assertions."""
    src = (REPO_ROOT / "tools/repo/apple_jobs.py").read_text(encoding="utf-8")
    mutated = src
    for target, replacement in replacements:
        updated = mutated.replace(target, replacement, 1)
        assert updated != mutated, f"Seeded mutation target not found in apple_jobs.py: {target}"
        mutated = updated
    mod_path = tmp_dir / f"{name}.py"
    mod_path.write_text(mutated, encoding="utf-8")
    full_name = f"tools.repo.{name}"
    spec = importlib.util.spec_from_file_location(full_name, mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[full_name] = mod
    try:
        spec.loader.exec_module(mod)
        yield full_name, mod
    finally:
        sys.modules.pop(full_name, None)


class Task022AppleBuildAndSmokeTests(unittest.TestCase):
    """@task-022 behavioral (B1-B5), architecture (A1-A2), seeded deviations, and PERF-03/BUDGET-03 verification."""

    def _assert_b1_warnings_as_errors(self, mod_name: str, mod: Any, project_root: Path, tmp_dir: Path) -> None:
        warn_file = "platform/apple/shared/Composition/UnpolarAppComposition.swift"
        warn_line = f"{warn_file}:14:13: error: immutable value 'seededUnused' was never used [-Werror]\n"

        def _werror_sensitive_runner(
            cmd: list[str], *, cwd: Path, timeout: int = 360
        ) -> subprocess.CompletedProcess[str]:
            del cwd, timeout
            if cmd[:2] == ["xcodebuild", "-project"] and "-resultBundlePath" in cmd:
                scheme = cmd[cmd.index("-scheme") + 1]
                bundle_path = Path(cmd[cmd.index("-resultBundlePath") + 1])
                bundle_path.mkdir(parents=True, exist_ok=True)
                (bundle_path / "Info.plist").write_text(f"<plist>{scheme}</plist>\n", encoding="utf-8")
                if "SWIFT_TREAT_WARNINGS_AS_ERRORS=YES" in cmd:
                    return _fake_proc(cmd, rc=65, stderr=warn_line)
                return _fake_proc(cmd, rc=0, stdout=f"warning: {warn_line}")
            if cmd[:4] == ["xcrun", "xcresulttool", "metadata", "get"]:
                return _fake_proc(cmd, rc=0, stdout="{}\n")
            if cmd[:5] == ["xcrun", "xcresulttool", "get", "test-results", "summary"]:
                return _fake_proc(
                    cmd,
                    rc=0,
                    stdout=json.dumps({"totalTestCount": 4, "passedTests": 4, "failedTests": 0, "skippedTests": 0}),
                )
            return _fake_proc(cmd, rc=0)

        with _patched_apple_boundary(mod_name, runner=_werror_sensitive_runner):
            res = mod.run_apple_test(
                project_root,
                target=mod.AppleJobTarget.ALL,
                commit=SAMPLE_COMMIT,
                xcresult_root=tmp_dir / "xc-b1",
                derived_data=tmp_dir / "dd-b1",
            )
        self.assertEqual(len(res.errors), 2, f"Expected both destinations to fail on warning: {res.errors}")
        self.assertTrue(any("macos" in err and warn_file in err for err in res.errors), res.errors)
        self.assertTrue(any("ios-simulator" in err and warn_file in err for err in res.errors), res.errors)

    def _assert_b2_failing_smoke_records_identity(self, mod_name: str, mod: Any, tmp_dir: Path) -> None:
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
        res_root = tmp_dir / "xc-b2"
        with _patched_apple_boundary(mod_name, runner=fake_run):
            res = mod.run_apple_smoke(
                REPO_ROOT,
                target=mod.AppleJobTarget.ALL,
                commit=SAMPLE_COMMIT,
                xcresult_root=res_root,
                derived_data=tmp_dir / "dd-b2",
            )
        self.assertTrue(res.errors, "Expected failing smoke assertion to fail SMK-01")
        ios_rec = next(r for r in res.records if r.target == "ios-simulator")
        self.assertEqual(ios_rec.exit_code, 65)
        self.assertEqual(ios_rec.commit, SAMPLE_COMMIT)
        self.assertIsNotNone(ios_rec.xcresult_id)
        self.assertIn(SAMPLE_COMMIT, str(ios_rec.xcresult_id))
        self.assertIn("XCTAssertTrue failed", Path(ios_rec.raw_log_path).read_text(encoding="utf-8"))
        self.assertIn(SAMPLE_COMMIT, res.errors[0])
        self.assertIn(str(ios_rec.xcresult_id), res.errors[0])

        saved_json = json.loads(
            (res_root / "ios-simulator" / f"smoke-UnpolarIOS-{SAMPLE_COMMIT[:12]}.result.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(saved_json["commit"], SAMPLE_COMMIT)
        self.assertEqual(saved_json["exit_code"], 65)
        self.assertEqual(saved_json["xcresult_id"], ios_rec.xcresult_id)

    def _assert_b3_empty_selector_rejected(self, mod_name: str, mod: Any, tmp_dir: Path) -> None:
        fake_ok, _ = _make_fake_xcode_runner()
        with _patched_apple_boundary(mod_name, runner=fake_ok):
            res = mod.run_apple_test(
                REPO_ROOT,
                target=mod.AppleJobTarget.IOS_SIMULATOR,
                commit=SAMPLE_COMMIT,
                selectors=[""],
                xcresult_root=tmp_dir / "xc-b3",
                derived_data=tmp_dir / "dd-b3",
            )
        self.assertTrue(res.errors, "Empty test selector must fail closed instead of passing (B3)")

    def test_b1_seeded_compiler_warning_fails_each_destination_naming_file_and_seeded_deviation_breaks_b1(self) -> None:
        """@task-022 B1: seeded compiler warning fails APL-01 for iOS Simulator and macOS naming file; turning warnings-as-errors off breaks B1."""
        self.assertEqual(validate_warnings_as_errors_config(REPO_ROOT), [])
        self.assertIn("SWIFT_TREAT_WARNINGS_AS_ERRORS=YES", XCODEBUILD_WERROR_FLAGS)
        self.assertIn("GCC_TREAT_WARNINGS_AS_ERRORS=YES", XCODEBUILD_WERROR_FLAGS)

        with tempfile.TemporaryDirectory() as tmp:
            self._assert_b1_warnings_as_errors("tools.repo.apple_jobs", apple_jobs, REPO_ROOT, Path(tmp) / "real")

            # Config validator rejects SDK-scoped and target-scoped disabling of warnings-as-errors (M2).
            spec_copy_root = Path(tmp) / "dev-repo"
            spec_copy_root.mkdir()
            spec_doc = yaml.safe_load((REPO_ROOT / "project.yml").read_text(encoding="utf-8"))
            spec_doc["targets"]["UnpolarIOS"]["settings"]["base"][
                "SWIFT_TREAT_WARNINGS_AS_ERRORS[sdk=iphonesimulator*]"
            ] = False
            (spec_copy_root / "project.yml").write_text(yaml.safe_dump(spec_doc, sort_keys=False), encoding="utf-8")
            dev_errs = validate_warnings_as_errors_config(spec_copy_root)
            self.assertTrue(
                any(
                    "UnpolarIOS" in e and "SWIFT_TREAT_WARNINGS_AS_ERRORS[sdk=iphonesimulator*]" in e for e in dev_errs
                ),
                dev_errs,
            )

            # Seeded deviation #1: turning warnings-as-errors off in apple_jobs causes B1's assertion to fail.
            with (
                _mutated_apple_jobs(
                    Path(tmp),
                    "_seeded_werror_off",
                    [('"SWIFT_TREAT_WARNINGS_AS_ERRORS=YES",', '"SWIFT_TREAT_WARNINGS_AS_ERRORS=NO",')],
                ) as (mut_name, mut_mod),
                self.assertRaises(AssertionError),
            ):
                self._assert_b1_warnings_as_errors(mut_name, mut_mod, REPO_ROOT, Path(tmp) / "dev1")

    def test_b2_failing_smoke_assertion_preserves_exit_raw_output_and_exact_commit_xcresult_id(self) -> None:
        """@task-022 B2: failing SMK-01 assertion preserves exit status, raw output, and exact-commit xcresult_id; dropping xcresult_id breaks B2."""
        with tempfile.TemporaryDirectory() as tmp:
            self._assert_b2_failing_smoke_records_identity("tools.repo.apple_jobs", apple_jobs, Path(tmp) / "real")

            # Seeded deviation #2: dropping xcresult_id from output causes B2's assertion to fail.
            with (
                _mutated_apple_jobs(
                    Path(tmp),
                    "_seeded_drop_xcresult_id",
                    [("        xcresult_id=xcresult_id,", "        xcresult_id=None,")],
                ) as (mut_name, mut_mod),
                self.assertRaises(AssertionError),
            ):
                self._assert_b2_failing_smoke_records_identity(mut_name, mut_mod, Path(tmp) / "dev2")

    def test_b3_empty_selector_missing_destination_all_skipped_and_commit_mismatch_fail_closed(self) -> None:
        """@task-022 B3: empty selector, missing destination, zero/all-skipped tests, mismatched --commit, and dirty CI tree fail closed; seeded bypass breaks B3."""
        self.assertIsNotNone(validate_selectors([], gate="APL-01")[1])
        self.assertIsNotNone(validate_selectors(["   "], gate="SMK-01")[1])
        self.assertIsNotNone(validate_explicit_destination("", gate="APL-01", target="ios-simulator")[1])
        self.assertIsNotNone(
            validate_explicit_destination("generic/platform=iOS Simulator", gate="APL-01", target="ios-simulator")[1]
        )
        self.assertIsNotNone(
            validate_explicit_destination("platform=iOS Simulator,id=SIM-1", gate="APL-01", target="macos")[1]
        )
        self.assertIsNotNone(
            validate_explicit_destination("platform=macOS,arch=arm64", gate="APL-01", target="ios-simulator")[1]
        )

        with tempfile.TemporaryDirectory() as tmp:
            self._assert_b3_empty_selector_rejected("tools.repo.apple_jobs", apple_jobs, Path(tmp) / "real")

            # Missing simulator destination fails closed.
            with _patched_apple_boundary(
                "tools.repo.apple_jobs",
                sim_result=(None, "", "no eligible iOS 26+ simulator found"),
            ):
                missing_dest_res = run_apple_test(
                    REPO_ROOT,
                    target=AppleJobTarget.IOS_SIMULATOR,
                    commit=SAMPLE_COMMIT,
                    xcresult_root=Path(tmp) / "xc-missing",
                    derived_data=Path(tmp) / "dd",
                )
            self.assertTrue(any("simulator" in e.lower() for e in missing_dest_res.errors), missing_dest_res.errors)

            # Non-iPad simulator selection fails floor-mobile coverage (L2).
            with _patched_apple_boundary(
                "tools.repo.apple_jobs",
                sim_result=("SIM-IPHONE", "iPhone 17 (iOS 26.5)", None),
            ):
                non_ipad_res = run_apple_test(
                    REPO_ROOT,
                    target=AppleJobTarget.IOS_SIMULATOR,
                    commit=SAMPLE_COMMIT,
                    xcresult_root=Path(tmp) / "xc-iphone",
                    derived_data=Path(tmp) / "dd",
                )
            self.assertTrue(any("floor-mobile iPad" in e for e in non_ipad_res.errors), non_ipad_res.errors)

            # Zero executed tests and all-skipped tests both fail closed (B3, L4).
            for counts, expected_tok in (
                ({"totalTestCount": 0, "passedTests": 0, "failedTests": 0, "skippedTests": 0}, "executed 0 tests"),
                ({"totalTestCount": 2, "passedTests": 0, "failedTests": 0, "skippedTests": 2}, "0 passing tests"),
            ):
                fake_runner, _ = _make_fake_xcode_runner(test_counts={"UnpolarIOS": counts})
                with _patched_apple_boundary("tools.repo.apple_jobs", runner=fake_runner):
                    bad_res = run_apple_test(
                        REPO_ROOT,
                        target=AppleJobTarget.IOS_SIMULATOR,
                        commit=SAMPLE_COMMIT,
                        xcresult_root=Path(tmp) / f"xc-{expected_tok[:4]}",
                        derived_data=Path(tmp) / "dd",
                    )
                self.assertTrue(any(expected_tok in e for e in bad_res.errors), bad_res.errors)

            # Mismatched --commit and dirty tree with explicit --commit both fail closed.
            with _patched_apple_boundary("tools.repo.apple_jobs", head_sha="b" * 40):
                mismatch_res = run_apple_test(REPO_ROOT, target=AppleJobTarget.IOS_SIMULATOR, commit=SAMPLE_COMMIT)
            self.assertTrue(any("does not match HEAD" in e for e in mismatch_res.errors), mismatch_res.errors)

            with _patched_apple_boundary("tools.repo.apple_jobs", dirty=True):
                dirty_res = run_apple_test(REPO_ROOT, target=AppleJobTarget.IOS_SIMULATOR, commit=SAMPLE_COMMIT)
            self.assertTrue(any("dirty working tree" in e for e in dirty_res.errors), dirty_res.errors)

            # Empty --macos-destination "" and non-iPad explicit --ios-destination both fail closed.
            with _patched_apple_boundary("tools.repo.apple_jobs"):
                empty_mac = run_apple_test(
                    REPO_ROOT, target=AppleJobTarget.MACOS, commit=SAMPLE_COMMIT, macos_destination=""
                )
                non_ipad_explicit = run_apple_test(
                    REPO_ROOT,
                    target=AppleJobTarget.IOS_SIMULATOR,
                    commit=SAMPLE_COMMIT,
                    ios_destination="platform=iOS Simulator,name=iPhone 17",
                )
            self.assertTrue(any("empty destination" in e for e in empty_mac.errors), empty_mac.errors)
            self.assertTrue(any("floor-mobile iPad" in e for e in non_ipad_explicit.errors), non_ipad_explicit.errors)

            # Seeded deviation #3: allowing an empty selector causes B3's assertion to fail.
            with (
                _mutated_apple_jobs(
                    Path(tmp),
                    "_seeded_allow_empty_selector",
                    [
                        (
                            '        if not val:\n            return None, f"{gate}: empty test selector is forbidden (B3)"',
                            "        if not val:\n            continue",
                        )
                    ],
                ) as (mut_name, mut_mod),
                self.assertRaises(AssertionError),
            ):
                self._assert_b3_empty_selector_rejected(mut_name, mut_mod, Path(tmp) / "dev3")

    def test_b4_hosted_macos_tcc_canary_preserves_artifacts_and_blocks_until_017b(self) -> None:
        """@task-022 B4/M3/M4: macOS TCC canary preserves both xcresult bundles without overwriting, blocks before 017b, and routes cleanly when device-lab is enabled."""
        self.assertTrue(
            is_hosted_macos_tcc_canary_failure(
                "Test Case 'UnpolarMacOSSmokeTests' failed (1.2s)\nUI Testing Failure - Failed to authorize: not allowed assistive access"
            )
        )
        self.assertFalse(
            is_hosted_macos_tcc_canary_failure(
                "not allowed assistive access\nXCTAssertTrue failed - Expected absent-consent state"
            )
        )
        self.assertFalse(is_hosted_macos_tcc_canary_failure("Test Case failed: XCTAssertTrue failed"))

        def _make_canary_runner() -> Callable[..., subprocess.CompletedProcess[str]]:
            calls = {"mac": 0}

            def _runner(cmd: list[str], *, cwd: Path, timeout: int = 360) -> subprocess.CompletedProcess[str]:
                del cwd, timeout
                if cmd[:2] == ["xcodebuild", "-project"] and "-resultBundlePath" in cmd:
                    bundle_path = Path(cmd[cmd.index("-resultBundlePath") + 1])
                    bundle_path.mkdir(parents=True, exist_ok=True)
                    (bundle_path / "Info.plist").write_text(f"<plist>{bundle_path.stem}</plist>\n", encoding="utf-8")
                    calls["mac"] += 1
                    if calls["mac"] == 1:
                        return _fake_proc(
                            cmd, rc=65, stderr="UI Testing Failure - Failed to authorize: kAXErrorAPIDisabled"
                        )
                    return _fake_proc(cmd, rc=0, stdout="Test Suite 'UnpolarMacOSSmokeBridgeTests' passed.\n")
                if cmd[:4] == ["xcrun", "xcresulttool", "metadata", "get"]:
                    return _fake_proc(cmd, rc=0, stdout="{}\n")
                if cmd[:5] == ["xcrun", "xcresulttool", "get", "test-results", "summary"]:
                    count = 0 if calls["mac"] == 1 else 1
                    return _fake_proc(
                        cmd,
                        rc=0,
                        stdout=json.dumps(
                            {"totalTestCount": count, "passedTests": count, "failedTests": 0, "skippedTests": 0}
                        ),
                    )
                return _fake_proc(cmd, rc=0)

            return _runner

        with tempfile.TemporaryDirectory() as tmp:
            # Before 017b (device_lab_enabled=False): blocks with both canary and -fallback bundles preserved (M3+M4).
            blocked_root = Path(tmp) / "xc-blocked"
            with (
                _patched_apple_boundary(
                    "tools.repo.apple_jobs", runner=_make_canary_runner(), extra_env={"CI": "true"}
                ),
                mock.patch("tools.repo.apple_jobs._run_direct_macos_launch_smoke", return_value=[]),
            ):
                blocked_res = run_apple_smoke(
                    REPO_ROOT,
                    target=AppleJobTarget.MACOS,
                    commit=SAMPLE_COMMIT,
                    xcresult_root=blocked_root,
                    derived_data=Path(tmp) / "dd-blocked",
                    device_lab_enabled=False,
                )
            self.assertEqual(len(blocked_res.records), 2)
            self.assertEqual(blocked_res.records[0].canary_mode, "macos-xcuitest-canary-fail")
            self.assertEqual(blocked_res.records[1].status, "blocked")
            self.assertEqual(blocked_res.records[1].canary_mode, "blocked_missing_macos_gui_or_tcc")
            self.assertTrue(any("blocked" in e and "017b" in e for e in blocked_res.errors), blocked_res.errors)
            self.assertTrue((blocked_root / "macos" / f"smoke-UnpolarMacOS-{SAMPLE_COMMIT[:12]}.xcresult").is_dir())
            self.assertTrue(
                (blocked_root / "macos" / f"smoke-UnpolarMacOS-{SAMPLE_COMMIT[:12]}-fallback.xcresult").is_dir()
            )

            # Even when device_lab_enabled=True, fallback stays fail-closed blocked until task 017b wires real floor-mac XCUITest dispatch with .xcresult evidence.
            for fn_name, runner_fn in (("smoke", run_apple_smoke), ("test", run_apple_test)):
                enabled_root = Path(tmp) / f"xc-enabled-{fn_name}"
                with (
                    _patched_apple_boundary(
                        "tools.repo.apple_jobs", runner=_make_canary_runner(), extra_env={"CI": "true"}
                    ),
                    mock.patch("tools.repo.apple_jobs._run_direct_macos_launch_smoke", return_value=[]),
                ):
                    unwired_res = runner_fn(
                        REPO_ROOT,
                        target=AppleJobTarget.MACOS,
                        commit=SAMPLE_COMMIT,
                        xcresult_root=enabled_root,
                        derived_data=Path(tmp) / f"dd-{fn_name}",
                        device_lab_enabled=True,
                    )
                self.assertEqual(len(unwired_res.records), 2)
                self.assertEqual(unwired_res.records[0].canary_mode, "macos-xcuitest-canary-fail")
                self.assertEqual(unwired_res.records[1].status, "blocked")
                self.assertEqual(unwired_res.records[1].canary_mode, "blocked_device_lab_floor_mac_unwired")
                self.assertTrue(
                    any("blocked" in e and "floor-mac" in e for e in unwired_res.errors), unwired_res.errors
                )

    def test_b5_apple_jobs_select_strictly_from_product_dependency_closure(self) -> None:
        """@task-022 B5: changes outside Apple/product dependency closure set run_apple=false; changes inside set run_apple=true."""
        for outside in (
            ["docs/safari-fixture-route.md"],
            ["performance/README.md"],
            ["docs/transactional-store-qualification.md"],
        ):
            code, errs, rendered = run_plan(REPO_ROOT, event_name="", base_sha="", changed_files=outside)
            self.assertEqual((code, errs), (0, []), f"plan failed for {outside}: {errs}")
            outputs = dict(line.split("=", 1) for line in rendered.splitlines() if "=" in line)
            self.assertEqual(outputs["run_apple"], "false", f"Expected run_apple=false for outside change {outside}")
            self.assertEqual(outputs["run_product_closure"], "false")

        for inside, expect_product in (
            (["platform/apple/shared/UI/UnpolarInertStatusView.swift"], True),
            (["features/consent/AGENTS.md"], True),
            (["platform/web-extension/src/content/index.ts"], True),
            (["shared/contracts/ts/src/index.ts"], True),
            (["shared/tokens/typography.json"], True),
            (["perf/benchmarks/LaunchIdleSmokeBenchmarks.swift"], False),
        ):
            code, errs, rendered = run_plan(REPO_ROOT, event_name="", base_sha="", changed_files=inside)
            self.assertEqual((code, errs), (0, []), f"plan failed for {inside}: {errs}")
            outputs = dict(line.split("=", 1) for line in rendered.splitlines() if "=" in line)
            self.assertEqual(outputs["run_apple"], "true", f"Expected run_apple=true for inside change {inside}")
            if expect_product:
                self.assertEqual(outputs["run_product_closure"], "true")
            else:
                self.assertEqual(outputs["run_perf_closure"], "true")

    def test_a1_explicit_destinations_separate_xcresult_dirs_and_ipad_matrix_coverage(self) -> None:
        """@task-022 A1: apple-test uses explicit destinations, writes separate ios-simulator and macos xcresult dirs, and records iPad floor-mobile coverage."""
        fake_run, cmds = _make_fake_xcode_runner()
        with tempfile.TemporaryDirectory() as tmp:
            res_root = Path(tmp) / "xcresult"
            with _patched_apple_boundary("tools.repo.apple_jobs", runner=fake_run):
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
                for flag in XCODEBUILD_WERROR_FLAGS:
                    self.assertIn(flag, c)

    def test_a2_gen_01_generates_labeled_apl01_and_smk01_steps_and_validators_cover_perf03_budget03_and_skill(
        self,
    ) -> None:
        """@task-022 A2: GEN-01 generates APL-01 and SMK-01 jobs/steps; PERF-03, BUDGET-03, and verify-unpolar skill are active and protected."""
        drift_errs, bundle = check_generated_workflows(REPO_ROOT, env={})
        self.assertEqual(drift_errs, [], drift_errs)
        assert bundle is not None

        for gate in ("APL-01", "SMK-01", "PERF-03", "BUDGET-03"):
            self.assertIn(gate, bundle.applicable_stage_b_gates)

        ci_jobs = bundle.ci_doc["jobs"]
        self.assertIn("APL-01", ci_jobs["check-apple"]["name"])
        self.assertTrue(any("APL-01" in str(s.get("name", "")) for s in ci_jobs["check-apple"]["steps"]))
        self.assertIn("SMK-01", ci_jobs["apple-smoke"]["name"])
        self.assertTrue(any("SMK-01" in str(s.get("name", "")) for s in ci_jobs["apple-smoke"]["steps"]))
        self.assertIn("needs.plan.outputs.run_apple == 'true'", ci_jobs["apple-smoke"]["if"])

        strict_bundle, strict_errs = build_workflows(REPO_ROOT, env={}, macos_ci_advisory=False)
        self.assertEqual(strict_errs, [], strict_errs)
        assert strict_bundle is not None
        self.assertIn("apple-smoke", strict_bundle.ci_doc["jobs"])

        self.assertTrue((REPO_ROOT / ".agents/skills/verify-unpolar/SKILL.md").is_file())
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

            ledger_doc["profiles"]["ios-decision"]["entries"][-1]["max_bytes"] = None
            ledger_path.write_text(yaml.safe_dump(ledger_doc, sort_keys=False), encoding="utf-8")
            found_res = check_memory_ledger(fixture, mode=BudgetValidationMode.FOUNDATION)
            self.assertEqual(found_res.errors, ())
            self.assertIn("ios-decision.overcap-transient", found_res.unmeasured)
            rel_res = check_memory_ledger(fixture, mode=BudgetValidationMode.RELEASE)
            self.assertTrue(any("unmeasured max_bytes=null" in e for e in rel_res.errors), rel_res.errors)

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

            _git(fixture, "add", "perf/budgets.yaml")
            staged_rel = check_budgets(fixture, staged=True, mode=BudgetValidationMode.RELEASE)
            self.assertTrue(staged_rel.errors)


if __name__ == "__main__":
    unittest.main()
