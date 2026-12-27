"""Native behavioral and architecture tests for task 026a (B1-B5, A1-A3, seeded deviations, @task-026a)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

from tools.repo.perf_history import compute_code_tree_hash
from tools.repo.perf_runner import DeviceDescriptor, build_blocked_measurement_record, build_measurement_record
from tools.repo.policy import load_verification_skill_patterns, match_protected_paths
from tools.repo.r1_performance import (
    check_pre_push_performance,
    check_r1_performance,
    is_perf_gated_change,
    validate_budgets,
)
from tools.repo.tests._p09_fixtures import (
    REPO_ROOT,
    _clean_env,
    _git,
    _init_p09_fixture_repo,
    _make_record,
    _run_cli,
    _write_record,
)


def _make_inert_bridge_record(
    *,
    device_class: str,
    measured_commit: str,
    code_tree_hash: str,
    recorded_at_utc: str,
    load_ms: float = 120.0,
    bridge_ms: float = 45.0,
    retained_mib: float = 18.0,
    msg_count: int = 5,
    baseline_record: str | None = None,
    baseline_values: dict[str, float] | None = None,
    outcome: str = "pass",
    include_exploratory: bool = True,
    device_model_override: str | None = None,
    extra_fields: dict[str, Any] | None = None,
) -> dict[str, Any]:
    default_os = (
        {"name": "iPadOS", "version": "27.2.1", "build": "24B156"}
        if device_class == "floor-mobile"
        else {"name": "macOS", "version": "26.5.2", "build": "25F84"}
    )
    build_digest = "sha256:" + ("b" * 64)
    repro = f"tools/repo perf-run --device {device_class} --workload inert_extension_bridge"
    specs = [
        ("inert_extension_load_ms", load_ms, "ms", 20.0, None),
        ("synthetic_bridge_roundtrip_ms", bridge_ms, "ms", 20.0, None),
        ("lifecycle_retained_memory_mib", retained_mib, "MiB", 10.0, None),
        ("lifecycle_message_count", float(msg_count), "count", 0.0, None),
    ]
    values: list[dict[str, Any]] = []
    for name, val, unit, thr, bmax in specs:
        bval = baseline_values.get(name) if (baseline_record and baseline_values) else None
        delta = round(((val - bval) / abs(bval)) * 100.0, 2) if (bval is not None and bval > 0) else None
        values.append(
            {
                "metric": name,
                "statistic": "median",
                "unit": unit,
                "value": val,
                "raw_samples": [val, val, val, val, val],
                "statistics": {
                    "count": 5,
                    "min": val,
                    "median": val,
                    "mean": val,
                    "p95": val,
                    "max": val,
                    "stddev": 0.0,
                    "cv_pct": 0.0,
                },
                "command": repro,
                "budget_max": bmax,
                "threshold_pct": thr,
                "baseline_record": baseline_record if bval is not None else None,
                "baseline_value": bval,
                "delta_pct": delta,
                "verdict": "new baseline" if bval is None else "within threshold",
                "outcome": outcome,
            }
        )
    rec: dict[str, Any] = {
        "schema": 1,
        "record_id": f"{recorded_at_utc}-{device_class}-inert_extension_bridge-{measured_commit[:7]}",
        "recorded_at_utc": recorded_at_utc,
        "device_class": device_class,
        "device_model": device_model_override or ("iPad15,3" if device_class == "floor-mobile" else "Mac16,12"),
        "os_version": default_os,
        "tool_versions": {"xcode": "26.6 (17F113)", "swift": "6.3.3"},
        "environment": {"transport": "local_network" if device_class == "floor-mobile" else "local_host"},
        "fixture_identity": "loopback-127.0.0.1:41973-synthetic-v1",
        "workload": "inert_extension_bridge",
        "measured_commit": measured_commit,
        "code_tree_hash": code_tree_hash,
        "build_digest": build_digest,
        "baseline_record": baseline_record,
        "baseline_reason": "matched_baseline" if baseline_record else "initial_baseline",
        "outcome": outcome,
        "values": values,
    }
    if include_exploratory:
        rec["exploratory_check"] = {
            "scenario": "repeated_inert_extension_lifecycle_transitions",
            "hypothesis": "Repeated inert-extension lifecycle transitions retain stable memory with 1 bridge message per cycle.",
            "cycles": 5,
            "retained_memory_mib": retained_mib,
            "retained_memory_delta_mib": 0.0,
            "message_count": msg_count,
            "expected_message_count": 5,
            "measured_commit": measured_commit,
            "code_tree_hash": code_tree_hash,
            "build_digest": build_digest,
            "outcome": "pass",
        }
    if extra_fields:
        rec.update(extra_fields)
    return rec


def _load_mutated_module(source_path: Path, mutated_source: str, module_name: str) -> Any:
    full_name = f"tools.repo.{module_name}"
    with tempfile.TemporaryDirectory() as tmp:
        copy_path = Path(tmp) / source_path.name
        copy_path.write_text(mutated_source, encoding="utf-8")
        spec = importlib.util.spec_from_file_location(full_name, copy_path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[full_name] = module
        try:
            spec.loader.exec_module(module)
        finally:
            sys.modules.pop(full_name, None)
        return module


class Task026aPrepublicationPerformanceTests(unittest.TestCase):
    """@task-026a behavioral (B1-B5), architecture (A1-A3), and seeded-deviation verification."""

    def test_b1_pinned_main_and_candidate_comparisons_report_deltas_and_noise_stats(self) -> None:
        """@task-026a @REQ-EFFICIENCY @entry-perf-20261227-01 B1: pinned main vs candidate comparisons on floor-mobile and floor-mac report deltas and repeatability stats across launch_idle and inert_extension_bridge."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            mob_base = _write_record(
                repo,
                "2026-12-27-010000Z-floor-mobile-inert_extension_bridge-base.json",
                _make_inert_bridge_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-27T01:00:00Z",
                ),
            )
            mac_base = _write_record(
                repo,
                "2026-12-27-010100Z-floor-mac-inert_extension_bridge-base.json",
                _make_inert_bridge_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-27T01:01:00Z",
                ),
            )
            _git(repo, "add", mob_base, mac_base)
            _git(repo, "commit", "-m", "perf: pin main baselines")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            _git(repo, "checkout", "-b", "perf/026a-b1", main_sha)
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 26\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "feat: candidate change")
            cand_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            cand_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert cand_tree is not None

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
            built, passed = build_measurement_record(
                root=repo,
                descriptor=desc,
                tool_versions={"xcode": "26.6 (17F113)", "swift": "6.3.3"},
                workload="inert_extension_bridge",
                measured_commit=cand_sha,
                code_tree_hash=cand_tree,
                build_digest="sha256:" + ("c" * 64),
                metric_samples={
                    "inert_extension_load_ms": ([118.0, 121.0, 122.0, 124.0, 125.0], "ms"),
                    "synthetic_bridge_roundtrip_ms": ([44.0, 45.0, 46.0, 46.0, 47.0], "ms"),
                    "lifecycle_retained_memory_mib": ([18.0, 18.1, 18.1, 18.2, 18.2], "MiB"),
                    "lifecycle_message_count": ([5.0], "count"),
                },
                budgets=budgets,
                command="tools/repo perf-run --device floor-mobile --workload inert_extension_bridge",
                exploratory_check={
                    "scenario": "repeated_inert_extension_lifecycle_transitions",
                    "hypothesis": "Stable memory and exact message count across 5 cycles.",
                    "cycles": 5,
                    "retained_memory_mib": 18.1,
                    "retained_memory_delta_mib": 0.2,
                    "message_count": 5,
                    "expected_message_count": 5,
                    "measured_commit": cand_sha,
                    "code_tree_hash": cand_tree,
                    "build_digest": "sha256:" + ("c" * 64),
                    "outcome": "pass",
                },
            )
            self.assertTrue(passed)
            self.assertEqual(built["baseline_record"], mob_base)
            self.assertEqual(built["fixture_identity"], "loopback-127.0.0.1:41973-synthetic-v1")
            by_metric = {v["metric"]: v for v in built["values"]}
            self.assertAlmostEqual(by_metric["inert_extension_load_ms"]["delta_pct"], 1.67, places=2)
            self.assertIn("cv_pct", by_metric["inert_extension_load_ms"]["statistics"])

            mob_cand = _write_record(repo, "2026-12-27-020000Z-floor-mobile-inert_extension_bridge-cand.json", built)
            mac_cand = _write_record(
                repo,
                "2026-12-27-020100Z-floor-mac-inert_extension_bridge-cand.json",
                _make_inert_bridge_record(
                    device_class="floor-mac",
                    measured_commit=cand_sha,
                    code_tree_hash=cand_tree,
                    recorded_at_utc="2026-12-27T02:01:00Z",
                    load_ms=122.0,
                    bridge_ms=46.0,
                    retained_mib=18.2,
                    baseline_record=mac_base,
                    baseline_values={
                        "inert_extension_load_ms": 120.0,
                        "synthetic_bridge_roundtrip_ms": 45.0,
                        "lifecycle_retained_memory_mib": 18.0,
                        "lifecycle_message_count": 5.0,
                    },
                ),
            )
            _git(repo, "add", mob_cand, mac_cand)
            _git(repo, "commit", "-m", "perf: candidate measurements")
            proc = _run_cli(
                repo,
                "check-r1-performance",
                "--check-committed-history",
                "--enforce-regressions",
                "--require-exploratory",
                "--base",
                main_sha,
            )
            self.assertEqual(proc.returncode, 0, f"{proc.stdout}\n{proc.stderr}")
            self.assertIn("floor-mobile", proc.stdout)

    def test_b2_seeded_slowdown_under_hard_cap_fails_naming_case_and_device_and_deviation_1(self) -> None:
        """@task-026a @REQ-EFFICIENCY @entry-perf-20261227-01 B2: seeded slowdown under hard cap fails naming case and device; widening regression tolerance breaks B2 (Seeded deviation #1)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            mob_base = _write_record(
                repo,
                "2026-12-27-010000Z-floor-mobile-inert_extension_bridge-base.json",
                _make_inert_bridge_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-27T01:00:00Z",
                    retained_mib=20.0,
                ),
            )
            _git(repo, "add", mob_base)
            _git(repo, "commit", "-m", "perf: baseline")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            # 25.0 MiB is far under the 124 MiB hard cap, yet +25% exceeds max_regression_pct=10%.
            cand_dir = Path(tmp) / "cand"
            cand_dir.mkdir()
            slow_rec = _make_inert_bridge_record(
                device_class="floor-mobile",
                measured_commit=main_sha,
                code_tree_hash=base_tree,
                recorded_at_utc="2026-12-27T02:00:00Z",
                retained_mib=25.0,
                baseline_record=mob_base,
                baseline_values={
                    "inert_extension_load_ms": 120.0,
                    "synthetic_bridge_roundtrip_ms": 45.0,
                    "lifecycle_retained_memory_mib": 20.0,
                    "lifecycle_message_count": 5.0,
                },
            )
            (cand_dir / "floor-mobile.json").write_text(json.dumps(slow_rec), encoding="utf-8")

            fail_proc = _run_cli(
                repo,
                "check-r1-performance",
                "--records",
                str(cand_dir),
                "--device",
                "floor-mobile",
                "--enforce-regressions",
            )
            self.assertNotEqual(fail_proc.returncode, 0)
            self.assertIn("floor-mobile", fail_proc.stderr)
            self.assertIn("inert_extension_bridge", fail_proc.stderr)
            self.assertIn("lifecycle_retained_memory_mib", fail_proc.stderr)
            self.assertIn("exceeds max_regression_pct", fail_proc.stderr)

            # Seeded deviation #1: widen regression tolerance in a disposable copy of perf_history.py -> B2 fails (misses regression).
            hist_src = (REPO_ROOT / "tools/repo/perf_history.py").read_text(encoding="utf-8")
            widened_src = hist_src.replace(
                "if is_metric_regression(metric, delta_pct, reg_num):",
                "if is_metric_regression(metric, delta_pct, reg_num + 50.0):",
                1,
            )
            self.assertNotEqual(widened_src, hist_src)
            mutated_hist = _load_mutated_module(
                REPO_ROOT / "tools/repo/perf_history.py", widened_src, "_mutated_perf_history_dev1"
            )
            errs_mutated = mutated_hist.check_metric_against_budget(
                label="seeded (device 'floor-mobile', workload 'inert_extension_bridge')",
                metric="lifecycle_retained_memory_mib",
                value=25.0,
                baseline_val=20.0,
                outcome="pass",
                budget_entry={"max": 124, "max_regression_pct": 10},
            )
            self.assertEqual(
                errs_mutated, [], "Widening tolerance let seeded slowdown slip through (proves B2 catches it)"
            )

    def test_b3_stale_baseline_omitted_device_and_missing_exploratory_record_fail_and_deviation_2(self) -> None:
        """@task-026a @entry-perf-20261227-01 B3: stale baseline, omitted device, and missing exploratory record each fail naming the missing input; accepting stale baseline fails B3 (Seeded deviation #2)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            mob_base = _write_record(
                repo,
                "2026-12-27-010000Z-floor-mobile-inert_extension_bridge-base.json",
                _make_inert_bridge_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-27T01:00:00Z",
                ),
            )
            _git(repo, "add", mob_base)
            _git(repo, "commit", "-m", "perf: baseline")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            # 1) Stale baseline (code changed after baseline without fresh candidate record).
            _git(repo, "checkout", "-b", "perf/stale", main_sha)
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 77\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "feat: code change")
            stale_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(stale_proc.returncode, 0)
            self.assertIn("code_tree_hash", stale_proc.stderr)
            self.assertIn("floor-mobile", stale_proc.stderr)

            # 2) Omitted required device row in candidate comparison.
            cand_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            cand_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert cand_tree is not None
            omitted_dir = Path(tmp) / "omitted"
            omitted_dir.mkdir()
            (omitted_dir / "floor-mac.json").write_text(
                json.dumps(
                    _make_inert_bridge_record(
                        device_class="floor-mac",
                        measured_commit=cand_sha,
                        code_tree_hash=cand_tree,
                        recorded_at_utc="2026-12-27T02:00:00Z",
                    )
                ),
                encoding="utf-8",
            )
            omitted_proc = _run_cli(repo, "check-r1-performance", "--records", str(omitted_dir))
            self.assertNotEqual(omitted_proc.returncode, 0)
            self.assertIn("floor-mobile", omitted_proc.stderr)

            # 3) Missing exploratory record makes the maintained command nonpassing naming exploratory_check.
            no_exp_dir = Path(tmp) / "no-exp"
            no_exp_dir.mkdir()
            (no_exp_dir / "floor-mobile.json").write_text(
                json.dumps(
                    _make_inert_bridge_record(
                        device_class="floor-mobile",
                        measured_commit=cand_sha,
                        code_tree_hash=cand_tree,
                        recorded_at_utc="2026-12-27T02:00:00Z",
                        baseline_record=mob_base,
                        baseline_values={
                            "inert_extension_load_ms": 120.0,
                            "synthetic_bridge_roundtrip_ms": 45.0,
                            "lifecycle_retained_memory_mib": 18.0,
                            "lifecycle_message_count": 5.0,
                        },
                        include_exploratory=False,
                    )
                ),
                encoding="utf-8",
            )
            no_exp_proc = _run_cli(
                repo,
                "check-r1-performance",
                "--records",
                str(no_exp_dir),
                "--device",
                "floor-mobile",
                "--require-exploratory",
            )
            self.assertNotEqual(no_exp_proc.returncode, 0)
            self.assertIn("exploratory_check", no_exp_proc.stderr)

            # Seeded deviation #2: accept a stale baseline in a disposable copy of r1_performance.py -> B3 fails.
            r1_src = (REPO_ROOT / "tools/repo/r1_performance.py").read_text(encoding="utf-8")
            stale_accept_src = r1_src.replace(
                'exact_records = [\n                r for r in wl_records if str(r.data.get("code_tree_hash") or "").strip() == expected_tree_hash\n            ]',
                "exact_records = list(wl_records)",
                1,
            )
            self.assertNotEqual(stale_accept_src, r1_src)
            mutated_r1 = _load_mutated_module(
                REPO_ROOT / "tools/repo/r1_performance.py", stale_accept_src, "_mutated_r1_perf_dev2"
            )
            res_mutated = mutated_r1.check_r1_performance(
                repo, check_committed_history=True, base=main_sha, include_worktree=False
            )
            self.assertEqual(res_mutated.errors, (), "Accepting stale baseline silently passed (proves B3 catches it)")

    def test_b4_repeated_lifecycle_transitions_records_retained_memory_messages_and_identities(self) -> None:
        """@task-026a @entry-perf-20261227-01 B4: repeated inert-extension lifecycle transitions record retained memory, message counts, and matching candidate identities."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            rec = _make_inert_bridge_record(
                device_class="floor-mobile",
                measured_commit=base_sha,
                code_tree_hash=base_tree,
                recorded_at_utc="2026-12-27T02:00:00Z",
            )
            ok_dir = Path(tmp) / "ok-exp-id"
            ok_dir.mkdir()
            (ok_dir / "floor-mobile.json").write_text(json.dumps(rec), encoding="utf-8")
            ok_proc = _run_cli(
                repo,
                "check-r1-performance",
                "--records",
                str(ok_dir),
                "--device",
                "floor-mobile",
                "--require-exploratory",
            )
            self.assertEqual(ok_proc.returncode, 0, f"expected pass:\n{ok_proc.stderr}")

            # Mismatched candidate identity on exploratory_check must fail closed.
            bad_rec = json.loads(json.dumps(rec))
            bad_rec["exploratory_check"]["build_digest"] = "sha256:" + ("9" * 64)
            bad_dir = Path(tmp) / "bad-exp-id"
            bad_dir.mkdir()
            (bad_dir / "floor-mobile.json").write_text(json.dumps(bad_rec), encoding="utf-8")
            bad_proc = _run_cli(repo, "check-r1-performance", "--records", str(bad_dir), "--device", "floor-mobile")
            self.assertNotEqual(bad_proc.returncode, 0)
            self.assertIn("exploratory_check.build_digest", bad_proc.stderr)

    def test_b5_blocked_measurement_is_recorded_as_blocked_never_zero_cost(self) -> None:
        """@task-026a @entry-perf-20261227-01 B5: unavailable measurement writes explicit outcome='blocked' record with blocked_reason and never zero-cost 0 pass values."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            empty_devices = Path(tmp) / "empty-devicectl.json"
            empty_devices.write_text(json.dumps({"result": {"devices": []}}), encoding="utf-8")
            out_dir = Path(tmp) / "blocked-out"
            proc = _run_cli(
                repo,
                "perf-run",
                "--device",
                "floor-mobile",
                "--workload",
                "inert_extension_bridge",
                "--devicectl-json",
                str(empty_devices),
                "--output-dir",
                str(out_dir),
                "--write-blocked-record",
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("BLOCKED", proc.stderr)
            written = list(out_dir.glob("*-blocked.json"))
            self.assertEqual(len(written), 1)
            payload = json.loads(written[0].read_text(encoding="utf-8"))
            self.assertEqual(payload["outcome"], "blocked")
            self.assertTrue(payload["blocked_reason"])
            self.assertEqual(payload["values"], [])

            # A blocked record must fail check-r1-performance strictly for being blocked, never as a non-floor simulator row.
            chk_blocked = _run_cli(repo, "check-r1-performance", "--records", str(out_dir), "--device", "floor-mobile")
            self.assertNotEqual(chk_blocked.returncode, 0)
            self.assertIn("blocked", chk_blocked.stderr.lower())
            self.assertNotIn("is not an admitted physical", chk_blocked.stderr)

            # Append-only history with an earlier blocked ('unavailable') record followed by a newer pass record must pass.
            earlier_blocked = {**payload, "recorded_at_utc": "2026-12-27T01:00:00Z"}
            _write_record(repo, "2026-12-27-010000Z-floor-mobile-inert_extension_bridge-blocked.json", earlier_blocked)
            _write_record(
                repo,
                "2026-12-27-020000Z-floor-mobile-inert_extension_bridge-pass.json",
                _make_inert_bridge_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-27T02:00:00Z",
                ),
            )
            _git(repo, "add", "performance/measurements")
            _git(repo, "commit", "-m", "perf: blocked then pass append-only history")
            hist_ok = check_r1_performance(repo, check_committed_history=True, base=base_sha, include_worktree=False)
            self.assertEqual(hist_ok.errors, (), f"unexpected errors: {hist_ok.errors}")

            # A fake zero-cost blocked record (value=0, outcome='pass') is explicitly rejected.
            fake_zero = build_blocked_measurement_record(
                device_class="floor-mobile",
                device_model="iPad15,3",
                os_version={"name": "iPadOS", "version": "27.2.1", "build": "24B156"},
                tool_versions={"xcode": "26.6 (17F113)", "swift": "6.3.3"},
                workload="inert_extension_bridge",
                measured_commit=base_sha,
                code_tree_hash=base_tree,
                blocked_reason="device offline",
            )
            fake_zero["values"] = [{"metric": "inert_extension_load_ms", "value": 0.0, "outcome": "pass"}]
            fake_dir = Path(tmp) / "fake-zero"
            fake_dir.mkdir()
            (fake_dir / "blocked-zero.json").write_text(json.dumps(fake_zero), encoding="utf-8")
            zero_proc = _run_cli(repo, "check-r1-performance", "--records", str(fake_dir), "--device", "floor-mobile")
            self.assertNotEqual(zero_proc.returncode, 0)
            self.assertIn("zero-cost", zero_proc.stderr)

    def test_a1_pre_push_local_gate_and_hosted_ci_reach_same_outcome_and_skip_docs_only(self) -> None:
        """@task-026a @entry-perf-20261227-01 A1: local pre-push PERF-09 gate and hosted CI committed-history check reach the same outcome on perf-closure/perf/* while docs-only and non-perf branches skip cleanly."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            mob_base = _write_record(
                repo,
                "2026-12-27-010000Z-floor-mobile-launch_idle-base.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-27T01:00:00Z",
                ),
            )
            _git(repo, "add", mob_base)
            _git(repo, "commit", "-m", "perf: baseline")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            # 1) Docs-only branch skips pre-push PERF-09 cleanly.
            _git(repo, "checkout", "-b", "docs/readme-edit", main_sha)
            (repo / "docs/note.md").write_text("# Updated docs\n", encoding="utf-8")
            _git(repo, "add", "docs/note.md")
            _git(repo, "commit", "-m", "docs: edit note")
            docs_res = check_pre_push_performance(repo, base=main_sha, ref_name="docs/readme-edit")
            self.assertEqual(docs_res.errors, ())
            self.assertEqual(docs_res.status, "not-applicable")

            # 1b) Ordinary v*-prefixed feature branches must not be misclassified as release tags.
            self.assertFalse(is_perf_gated_change(repo, ref_name="visual-polish", changed_files=("docs/a.md",)))
            self.assertFalse(
                is_perf_gated_change(repo, ref_name="refs/heads/vendor-update", changed_files=("docs/a.md",))
            )
            self.assertTrue(is_perf_gated_change(repo, ref_name="refs/tags/v1.0.0", changed_files=("docs/a.md",)))

            # 2) App-affecting perf/* change without fresh measurement fails identically in pre-push and hosted CI.
            _git(repo, "checkout", "-b", "perf/a1-parity", main_sha)
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 88\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "feat: app change")
            pre_fail = check_pre_push_performance(repo, base=main_sha, ref_name="perf/a1-parity")
            ci_fail = check_r1_performance(repo, check_committed_history=True, base=main_sha, include_worktree=False)
            self.assertEqual(pre_fail.status, "fail")
            self.assertEqual(ci_fail.status, "fail")

            # 3) Committing matching physical measurement makes both pre-push and hosted CI pass.
            cand_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            cand_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert cand_tree is not None
            mob_cand = _write_record(
                repo,
                "2026-12-27-020000Z-floor-mobile-launch_idle-cand.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=cand_sha,
                    code_tree_hash=cand_tree,
                    recorded_at_utc="2026-12-27T02:00:00Z",
                    cold_ms=405.0,
                    baseline_record=mob_base,
                    baseline_values={
                        "app_launch_cold_ms": 400.0,
                        "app_launch_warm_ms": 250.0,
                        "app_idle_memory_mib": 24.0,
                    },
                ),
            )
            _git(repo, "add", mob_cand)
            _git(repo, "commit", "-m", "perf: record fresh measurement")
            pre_ok = check_pre_push_performance(repo, base=main_sha, ref_name="perf/a1-parity")
            ci_ok = check_r1_performance(repo, check_committed_history=True, base=main_sha, include_worktree=False)
            self.assertEqual(pre_ok.errors, ())
            self.assertEqual(ci_ok.errors, ())
            self.assertEqual(pre_ok.devices_seen, ci_ok.devices_seen)

            # 4) Verify tools/device-lock acquires exclusive lock and sets UNPOLAR_DEVICE_LOCK_HELD.
            lock_dir = Path(tmp) / "locks"
            env = _clean_env({"UNPOLAR_DEVICE_LOCK_DIR": str(lock_dir)})
            lock_proc = subprocess.run(
                [
                    str(REPO_ROOT / "tools/device-lock"),
                    "acquire",
                    "--device",
                    "floor-mobile",
                    "--",
                    sys.executable,
                    "-c",
                    "import os; print(os.environ['UNPOLAR_DEVICE_LOCK_HELD'])",
                ],
                cwd=REPO_ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(lock_proc.returncode, 0, lock_proc.stderr)
            self.assertEqual(lock_proc.stdout.strip(), "floor-mobile")
            self.assertTrue((lock_dir / "floor-mobile.lock").is_file())

    def test_a2_simulator_record_is_rejected_and_deviation_3(self) -> None:
        """@task-026a @entry-perf-20261227-01 A2: simulator candidate record is rejected as a device row; allowing simulator records breaks A2 (Seeded deviation #3)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            sim_dir = Path(tmp) / "sim-cand"
            sim_dir.mkdir()
            sim_rec = _make_inert_bridge_record(
                device_class="floor-mobile",
                measured_commit=base_sha,
                code_tree_hash=base_tree,
                recorded_at_utc="2026-12-27T02:00:00Z",
                device_model_override="iPad Air 11-inch (M3) Simulator",
                extra_fields={"environment": {"transport": "simulator"}},
            )
            (sim_dir / "floor-mobile.json").write_text(json.dumps(sim_rec), encoding="utf-8")

            sim_proc = _run_cli(repo, "check-r1-performance", "--records", str(sim_dir), "--device", "floor-mobile")
            self.assertNotEqual(sim_proc.returncode, 0)
            self.assertIn("simulator", sim_proc.stderr.lower())

            # Seeded deviation #3: bypass simulator rejection in a disposable copy -> A2 fails.
            hist_src = (REPO_ROOT / "tools/repo/perf_history.py").read_text(encoding="utf-8")
            bypass_src = hist_src.replace(
                "errors.extend(check_simulator_rejection(rec, rel_path, dev_out))",
                "pass",
                1,
            )
            self.assertNotEqual(bypass_src, hist_src)
            mutated_hist = _load_mutated_module(
                REPO_ROOT / "tools/repo/perf_history.py", bypass_src, "_mutated_perf_history_dev3"
            )
            _, mutated_errs = mutated_hist._validate_structured_header(sim_rec, "sim-cand/floor-mobile.json")
            self.assertEqual(
                mutated_errs, [], "Bypassing simulator guard accepted simulator row (proves A2 catches it)"
            )

    def test_a3_delivered_workloads_load_zero_collection_or_training_deps_and_device_perf_skill_protected(self) -> None:
        """@task-026a @entry-perf-20261227-01 A3: delivered R1 workloads load zero unscheduled collection/training deps (REL-01), and device-perf skill is registered in skills.lock.json and SKL-02."""
        workloads_path = REPO_ROOT / "perf/workloads.yaml"
        self.assertTrue(workloads_path.is_file())
        manifest = yaml.safe_load(workloads_path.read_text(encoding="utf-8"))
        wl_ids = {w["id"] for w in manifest["workloads"] if w.get("delivered") is True}
        self.assertEqual(wl_ids, {"launch_idle", "inert_extension_bridge"})
        for wl in manifest["workloads"]:
            self.assertEqual(wl["release"], "R1")
            self.assertEqual(wl["dependencies"], [])

        # Seeding a forbidden training/collection dependency in perf/workloads.yaml fails REL-01.
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_p09_fixture_repo(Path(tmp))
            bad_manifest = {
                "schema": 1,
                "release": "R1",
                "workloads": [
                    {
                        "id": "launch_idle",
                        "delivered": True,
                        "release": "R1",
                        "devices": ["floor-mobile"],
                        "dependencies": ["feedback-collection", "unpolar-training"],
                    }
                ],
            }
            (repo / "perf/workloads.yaml").write_text(yaml.safe_dump(bad_manifest), encoding="utf-8")
            bad_res = check_r1_performance(repo)
            self.assertTrue(any("REL-01" in e for e in bad_res.errors), bad_res.errors)

        # Deliver #5: .agents/skills/device-perf/SKILL.md registered in skills.lock.json and SKL-02 protected-paths.yaml.
        skill_path = REPO_ROOT / ".agents/skills/device-perf/SKILL.md"
        self.assertTrue(skill_path.is_file())
        lock_data = json.loads((REPO_ROOT / "skills.lock.json").read_text(encoding="utf-8"))
        self.assertIn(".agents/skills/device-perf", lock_data["local_skills"])
        patterns, errs = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errs, [])
        self.assertEqual(
            match_protected_paths([".agents/skills/device-perf/SKILL.md"], patterns),
            [".agents/skills/device-perf/SKILL.md"],
        )


if __name__ == "__main__":
    unittest.main()
