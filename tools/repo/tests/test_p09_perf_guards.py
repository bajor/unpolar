"""Focused regression guards for P09 baseline/tolerance integrity (rebase-safe main tree, append-only tightening, baseline validity)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.repo.perf_history import compute_code_tree_hash
from tools.repo.perf_runner import DeviceDescriptor, build_measurement_record
from tools.repo.r1_performance import validate_budgets
from tools.repo.tests.test_p01_foundation import _git
from tools.repo.tests.test_p09_device_performance_history import (
    _init_p09_fixture_repo,
    _make_record,
    _run_cli,
    _write_record,
)


class P09BaselineAndToleranceGuardsTests(unittest.TestCase):
    """@task-P09 @entry-perf-20261217-02 regression guards for rebase-merge main baseline, budget tightening, and baseline link integrity."""

    def test_rebase_merged_main_record_wins_and_budget_tightening_keeps_history_valid(self) -> None:
        """@task-P09 @entry-perf-20261217-02: main tree lookup survives rebase-merge rewritten SHAs; tightening max_regression_pct preserves append-only history; non-passing or dangling baselines fail."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            # Simulate a rebase-merged main record whose measured_commit SHA was rewritten and is NOT in rev-list main.
            rewritten_sha = "deadbeef" * 5
            main_base = _write_record(
                repo,
                "2026-12-17-010000Z-floor-mobile-launch_idle-main.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=rewritten_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:00:00Z",
                ),
            )
            _git(repo, "add", main_base)
            _git(repo, "commit", "-m", "perf: rebase-merged main baseline")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            _git(repo, "checkout", "-b", "perf/feature-run", main_sha)
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 7\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "feat: branch change")
            feat_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            feat_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert feat_tree is not None

            base_vals = {
                "app_launch_cold_ms": 400.0,
                "app_launch_warm_ms": 250.0,
                "app_idle_memory_mib": 24.0,
            }
            branch_rec = _write_record(
                repo,
                "2026-12-17-020000Z-floor-mobile-launch_idle-br1.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=feat_sha,
                    code_tree_hash=feat_tree,
                    recorded_at_utc="2026-12-17T02:00:00Z",
                    cold_ms=410.0,
                    baseline_record=main_base,
                    baseline_values=base_vals,
                ),
            )
            _git(repo, "add", branch_rec)
            _git(repo, "commit", "-m", "perf: branch run 1")

            # Runner must select main's tree record (not the earlier branch run) even with rewritten SHA.
            budgets, b_errs = validate_budgets(repo)
            self.assertEqual(b_errs, [])
            assert budgets is not None
            desc = DeviceDescriptor(
                device_class="floor-mobile",
                device_model="iPad15,3",
                os_version={"name": "iPadOS", "version": "27.2.1", "build": "24B156"},
                transport="local_network",
                xcode_destination="platform=iOS,id=fixture",
            )
            rec, _ = build_measurement_record(
                root=repo,
                descriptor=desc,
                tool_versions={"xcode": "26.6 (17F113)", "swift": "6.3.3"},
                workload="launch_idle",
                measured_commit=feat_sha,
                code_tree_hash=feat_tree,
                build_digest="sha256:" + "a" * 64,
                metric_samples={
                    "app_launch_cold_ms": ([412.0], "ms"),
                    "app_launch_warm_ms": ([252.0], "ms"),
                    "app_idle_memory_mib": ([24.2], "MiB"),
                },
                budgets=budgets,
                command="tools/repo perf-run --device floor-mobile --workload launch_idle",
            )
            self.assertEqual(rec["baseline_record"], main_base)

            # Citing the branch record instead of main_base must fail committed-history check.
            wrong_base = _write_record(
                repo,
                "2026-12-17-020500Z-floor-mobile-launch_idle-wrongbase.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=feat_sha,
                    code_tree_hash=feat_tree,
                    recorded_at_utc="2026-12-17T02:05:00Z",
                    cold_ms=412.0,
                    baseline_record=branch_rec,
                    baseline_values={
                        "app_launch_cold_ms": 410.0,
                        "app_launch_warm_ms": 250.0,
                        "app_idle_memory_mib": 24.0,
                    },
                ),
            )
            wrong_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(wrong_proc.returncode, 0)
            self.assertIn("expected accepted main baseline", wrong_proc.stderr)
            (repo / wrong_base).unlink()

            # Dangling per-value baseline_record with record-level null baseline_record must fail (Finding C).
            dangling = _make_record(
                device_class="floor-mobile",
                measured_commit=feat_sha,
                code_tree_hash=feat_tree,
                recorded_at_utc="2026-12-17T02:06:00Z",
                baseline_record=None,
            )
            dangling["values"][0]["baseline_record"] = "performance/measurements/does-not-exist.json"
            dangling["values"][0]["baseline_value"] = 400.0
            dangling_rel = _write_record(repo, "2026-12-17-020600Z-floor-mobile-launch_idle-dangling.json", dangling)
            dang_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(dang_proc.returncode, 0)
            self.assertIn("record-level baseline_record is null", dang_proc.stderr)
            (repo / dangling_rel).unlink()

            # Tightening max_regression_pct from 15 -> 12 must NOT break historical records (Finding B).
            budgets_path = repo / "perf/budgets.yaml"
            budgets_path.write_text(
                budgets_path.read_text(encoding="utf-8").replace("max_regression_pct: 15", "max_regression_pct: 12"),
                encoding="utf-8",
            )
            _git(repo, "add", "perf/budgets.yaml")
            _git(repo, "commit", "-m", "perf: tighten launch tolerance to 12%")
            tight_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            tight_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert tight_tree is not None
            tight_rec = _make_record(
                device_class="floor-mobile",
                measured_commit=tight_sha,
                code_tree_hash=tight_tree,
                recorded_at_utc="2026-12-17T03:00:00Z",
                cold_ms=408.0,
                baseline_record=main_base,
                baseline_values=base_vals,
            )
            for v in tight_rec["values"]:
                if v["metric"] in ("app_launch_cold_ms", "app_launch_warm_ms"):
                    v["threshold_pct"] = 12.0
            tight_rel = _write_record(repo, "2026-12-17-030000Z-floor-mobile-launch_idle-tight.json", tight_rec)
            _git(repo, "add", tight_rel)
            _git(repo, "commit", "-m", "perf: record after tightening tolerance")
            # Merge-base is now branch_rec commit so main_base & branch_rec are historical (15%) while tight_rec is added (12%).
            tight_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", "HEAD~2")
            self.assertEqual(tight_proc.returncode, 0, f"{tight_proc.stdout}\n{tight_proc.stderr}")

            # Non-passing baseline_record must be rejected.
            fail_base = _write_record(
                repo,
                "2026-12-17-030100Z-floor-mobile-launch_idle-failbase.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=tight_sha,
                    code_tree_hash=tight_tree,
                    recorded_at_utc="2026-12-17T03:01:00Z",
                    outcome="fail",
                ),
            )
            bad_ref_fail = _write_record(
                repo,
                "2026-12-17-030200Z-floor-mobile-launch_idle-ref-fail.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=tight_sha,
                    code_tree_hash=tight_tree,
                    recorded_at_utc="2026-12-17T03:02:00Z",
                    baseline_record=fail_base,
                    baseline_values=base_vals,
                ),
            )
            failbase_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", "HEAD~2")
            self.assertNotEqual(failbase_proc.returncode, 0)
            self.assertIn("non-passing baseline_record", failbase_proc.stderr)
            (repo / fail_base).unlink()
            (repo / bad_ref_fail).unlink()
            self.assertTrue(json.loads((repo / tight_rel).read_text(encoding="utf-8"))["baseline_record"] == main_base)

    def test_floor_mobile_detection_prefers_iphone_air_then_falls_back_to_ipad_air_m3(self) -> None:
        """@task-P09 @entry-perf-20261231-01: ADR-0099 _detect_floor_mobile prefers physical iPhone Air (iPhone18,4) before iPad Air M3 (iPad15,3) and blocks when neither is available."""
        from tools.repo.device_lab import FloorDevice
        from tools.repo.perf_runner import _match_physical_ios_destination, detect_floor_device

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            both_json = td / "both.json"
            both_json.write_text(
                json.dumps(
                    {
                        "result": {
                            "devices": [
                                {
                                    "identifier": "ipad-core-id",
                                    "hardwareProperties": {
                                        "productType": "iPad15,3",
                                        "platform": "iOS",
                                        "reality": "physical",
                                        "udid": "IPAD-UDID",
                                    },
                                    "deviceProperties": {
                                        "developerModeStatus": "enabled",
                                        "osVersionNumber": "27.2.1",
                                        "osBuildUpdate": "24B156",
                                    },
                                    "connectionProperties": {"pairingState": "paired", "transportType": "localNetwork"},
                                },
                                {
                                    "identifier": "iphone-core-id",
                                    "hardwareProperties": {
                                        "productType": "iPhone18,4",
                                        "platform": "iOS",
                                        "reality": "physical",
                                        "udid": "IPHONE-UDID",
                                    },
                                    "deviceProperties": {
                                        "developerModeStatus": "enabled",
                                        "osVersionNumber": "27.2.1",
                                        "osBuildUpdate": "24B156",
                                    },
                                    "connectionProperties": {"pairingState": "paired", "transportType": "localNetwork"},
                                },
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            desc, err = detect_floor_device(td, FloorDevice.FLOOR_MOBILE, devicectl_json=both_json)
            self.assertIsNone(err)
            assert desc is not None
            self.assertEqual(desc.device_model, "iPhone18,4")
            self.assertEqual(desc.os_version["name"], "iOS")

            ipad_only_json = td / "ipad_only.json"
            ipad_only_json.write_text(
                json.dumps(
                    {
                        "result": {
                            "devices": [
                                {
                                    "identifier": "ipad-core-id",
                                    "hardwareProperties": {
                                        "productType": "iPad15,3",
                                        "platform": "iOS",
                                        "reality": "physical",
                                        "udid": "IPAD-UDID",
                                    },
                                    "deviceProperties": {
                                        "developerModeStatus": "enabled",
                                        "osVersionNumber": "27.2.1",
                                        "osBuildUpdate": "24B156",
                                    },
                                    "connectionProperties": {"pairingState": "paired", "transportType": "localNetwork"},
                                }
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            desc_ipad, err_ipad = detect_floor_device(td, FloorDevice.FLOOR_MOBILE, devicectl_json=ipad_only_json)
            self.assertIsNone(err_ipad)
            assert desc_ipad is not None
            self.assertEqual(desc_ipad.device_model, "iPad15,3")
            self.assertEqual(desc_ipad.os_version["name"], "iPadOS")

            none_json = td / "none.json"
            none_json.write_text(json.dumps({"result": {"devices": []}}), encoding="utf-8")
            desc_none, err_none = detect_floor_device(td, FloorDevice.FLOOR_MOBILE, devicectl_json=none_json)
            self.assertIsNone(desc_none)
            self.assertIsNotNone(err_none)
            assert err_none is not None
            self.assertIn("iPhone18,4", err_none)
            self.assertIn("iPad15,3", err_none)

            # Destination matching must use UDID/CoreDevice ID (independent of user-assigned device name).
            dest_out = (
                "Available destinations:\n"
                "  { platform:iOS, arch:arm64, id:00008140-0011223344556677, name:android M }\n"
                "Ineligible destinations:\n"
                "  { platform:iOS, arch:arm64, id:00008140-9999999999999999, name:iPad (2), error:offline }\n"
            )
            self.assertEqual(
                _match_physical_ios_destination(dest_out, {"00008140-0011223344556677"}),
                "platform=iOS,id=00008140-0011223344556677",
            )
            self.assertIsNone(_match_physical_ios_destination(dest_out, {"00008140-9999999999999999"}))


if __name__ == "__main__":
    unittest.main()
