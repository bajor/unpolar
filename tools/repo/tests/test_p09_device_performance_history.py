"""Native behavioral and architecture tests for task P09 (B1-B7, A1-A3, @task-P09)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tools.repo.changelog import check_changelog
from tools.repo.ownership import (
    OwnerKind,
    check_ownership,
    classify_path,
    load_module_registry,
)
from tools.repo.perf_history import (
    MEASUREMENTS_DIR_REL,
    PROFILES_DIR_REL,
    compute_code_tree_hash,
    find_profile_violations,
    find_record_identifiers,
)
from tools.repo.policy import load_verification_skill_patterns, match_protected_paths

REPO_ROOT = Path(__file__).resolve().parents[3]
SENSITIVE_ENV_KEYS = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "GIT_ASKPASS",
    "BASE_SHA",
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "STAGED",
    "GITHUB_EVENT_NAME",
    "GITHUB_REF",
    "GITHUB_STEP_SUMMARY",
    "GITHUB_OUTPUT",
    "DEVICE_CLASS",
    "RECORDS",
    "PAYLOAD",
    "LIVE_CI",
    "CHECK_COMMITTED_HISTORY",
    "HEAD_REF",
)


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in SENSITIVE_ENV_KEYS}
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra:
        env.update(extra)
    return env


def _run(
    cmd: list[str],
    *,
    cwd: Path = REPO_ROOT,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    proc = _run(["git", *args], cwd=repo)
    assert proc.returncode == 0, f"git {' '.join(args)} failed:\n{proc.stdout}\n{proc.stderr}"
    return proc


def _init_p09_fixture_repo(tmp_dir: Path) -> tuple[Path, str]:
    """Create a minimal git repo with real budgets, ledger, modules.yaml, and initial code commit."""
    repo = tmp_dir / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test@example.invalid")

    (repo / "perf").mkdir()
    shutil.copy2(REPO_ROOT / "perf/budgets.yaml", repo / "perf/budgets.yaml")
    shutil.copy2(REPO_ROOT / "perf/memory-ledger.yaml", repo / "perf/memory-ledger.yaml")
    shutil.copy2(REPO_ROOT / "modules.yaml", repo / "modules.yaml")
    for mod_dir in (
        "features/consent",
        "features/filter-settings",
        "features/content-filtering",
        "features/model-management",
        "platform/apple/shared",
        "platform/apple/ios",
        "platform/apple/macos",
        "platform/web-extension",
        "shared/contracts",
        "performance/measurements",
        "performance/profiles",
        "docs",
    ):
        (repo / mod_dir).mkdir(parents=True, exist_ok=True)
        if mod_dir not in ("docs", "performance/measurements", "performance/profiles"):
            (repo / mod_dir / "CHANGELOG.md").write_text(
                f"# Changelog: {Path(mod_dir).name}\n\n## Unreleased\n",
                encoding="utf-8",
            )
    (repo / "perf/CHANGELOG.md").write_text("# Changelog: perf\n\n## Unreleased\n", encoding="utf-8")
    (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 1\n", encoding="utf-8")
    (repo / "docs/note.md").write_text("# Note\n", encoding="utf-8")
    (repo / "performance/README.md").write_text("# Performance\n", encoding="utf-8")
    (repo / "performance/profiles/README.md").write_text("# Profiles\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "chore: initial fixture repo")
    sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    return repo, sha


def _make_record(
    *,
    device_class: str,
    measured_commit: str,
    code_tree_hash: str,
    recorded_at_utc: str,
    cold_ms: float = 400.0,
    warm_ms: float = 250.0,
    idle_mib: float = 24.0,
    os_ver: dict[str, str] | None = None,
    tools: dict[str, str] | None = None,
    baseline_record: str | None = None,
    baseline_values: dict[str, float] | None = None,
    outcome: str = "pass",
    cause: dict[str, Any] | str | None = None,
    omit_command: bool = False,
) -> dict[str, Any]:
    default_os = (
        {"name": "iPadOS", "version": "27.2.1", "build": "24B156"}
        if device_class == "floor-mobile"
        else {"name": "macOS", "version": "26.5.2", "build": "25F84"}
    )
    default_tools = {"xcode": "26.6 (17F113)", "swift": "6.3.3"}
    repro = f"tools/repo perf-run --device {device_class} --workload launch_idle"
    metrics_spec = [
        ("app_launch_cold_ms", cold_ms, "ms", 15.0),
        ("app_launch_warm_ms", warm_ms, "ms", 15.0),
        ("app_idle_memory_mib", idle_mib, "MiB", 10.0),
    ]
    values: list[dict[str, Any]] = []
    for name, val, unit, thr in metrics_spec:
        bval = baseline_values.get(name) if (baseline_record and baseline_values) else None
        delta = round(((val - bval) / abs(bval)) * 100.0, 2) if (bval is not None and bval > 0) else None
        entry: dict[str, Any] = {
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
            },
            "budget_max": None,
            "threshold_pct": thr,
            "baseline_record": baseline_record if bval is not None else None,
            "baseline_value": bval,
            "delta_pct": delta,
            "verdict": "new baseline" if bval is None else "within threshold",
            "outcome": outcome,
        }
        if not omit_command:
            entry["command"] = repro
        values.append(entry)

    rec: dict[str, Any] = {
        "schema": 1,
        "record_id": f"{recorded_at_utc}-{device_class}-launch_idle-{measured_commit[:7]}",
        "recorded_at_utc": recorded_at_utc,
        "device_class": device_class,
        "device_model": "iPad15,3" if device_class == "floor-mobile" else "Mac16,12",
        "os_version": os_ver or default_os,
        "tool_versions": tools or default_tools,
        "workload": "launch_idle",
        "measured_commit": measured_commit,
        "code_tree_hash": code_tree_hash,
        "build_digest": "sha256:" + ("a" * 64),
        "baseline_record": baseline_record,
        "baseline_reason": "matched_baseline" if baseline_record else "initial_baseline",
        "outcome": outcome,
        "values": values,
    }
    if cause is not None:
        rec["cause"] = cause
    return rec


def _write_record(repo: Path, filename: str, payload: dict[str, Any]) -> str:
    rel = f"{MEASUREMENTS_DIR_REL.as_posix()}/{filename}"
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return rel


def _run_cli(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return _run(
        [sys.executable, str(REPO_ROOT / "tools/repo"), "--root", str(repo), *args],
        cwd=REPO_ROOT,
    )


class P09DevicePerformanceHistoryTests(unittest.TestCase):
    """@task-P09 behavioral (B1-B7) and architecture (A1-A3) verification."""

    def test_b1_exact_commit_records_pass_committed_history_and_live_ci(self) -> None:
        """@task-P09 @REQ-EFFICIENCY @entry-perf-20261217-02 B1: exact-commit floor-mobile + floor-mac records with full commit, tree hash, build digest, and baseline delta pass committed-history and live CI modes."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, err = compute_code_tree_hash(repo, ref="HEAD")
            self.assertIsNone(err)
            assert base_tree is not None

            mob_base = _write_record(
                repo,
                "2026-12-17-010000Z-floor-mobile-launch_idle-base.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:00:00Z",
                ),
            )
            mac_base = _write_record(
                repo,
                "2026-12-17-010100Z-floor-mac-launch_idle-base.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:01:00Z",
                ),
            )
            _git(repo, "add", mob_base, mac_base)
            _git(repo, "commit", "-m", "perf: record initial baselines")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            _git(repo, "checkout", "-b", "perf/b1-candidate")
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 2\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "feat: tweak marker")
            cand_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            cand_tree, err = compute_code_tree_hash(repo, ref="HEAD")
            self.assertIsNone(err)
            assert cand_tree is not None

            base_vals = {
                "app_launch_cold_ms": 400.0,
                "app_launch_warm_ms": 250.0,
                "app_idle_memory_mib": 24.0,
            }
            mob_cand = _make_record(
                device_class="floor-mobile",
                measured_commit=cand_sha,
                code_tree_hash=cand_tree,
                recorded_at_utc="2026-12-17T02:00:00Z",
                cold_ms=410.0,
                warm_ms=255.0,
                idle_mib=24.5,
                baseline_record=mob_base,
                baseline_values=base_vals,
            )
            mac_cand = _make_record(
                device_class="floor-mac",
                measured_commit=cand_sha,
                code_tree_hash=cand_tree,
                recorded_at_utc="2026-12-17T02:01:00Z",
                cold_ms=405.0,
                warm_ms=252.0,
                idle_mib=24.2,
                baseline_record=mac_base,
                baseline_values=base_vals,
            )

            # Live CI mode evaluates fresh build/perf outputs (floor-mobile alone suffices per ADR-0073).
            live_dir = repo / "build/perf"
            live_dir.mkdir(parents=True)
            (live_dir / "floor-mobile.json").write_text(json.dumps(mob_cand), encoding="utf-8")
            live_proc = _run_cli(repo, "check-r1-performance", "--live-ci")
            self.assertEqual(live_proc.returncode, 0, f"{live_proc.stdout}\n{live_proc.stderr}")
            self.assertIn("mode=live-ci", live_proc.stdout)
            self.assertIn("floor-mobile", live_proc.stdout)

            # Live CI rejects stale code_tree_hash (Finding #6).
            stale_live = dict(mob_cand, code_tree_hash="sha256:" + "0" * 64)
            (live_dir / "floor-mobile.json").write_text(json.dumps(stale_live), encoding="utf-8")
            stale_live_proc = _run_cli(repo, "check-r1-performance", "--live-ci")
            self.assertNotEqual(stale_live_proc.returncode, 0)
            self.assertIn("code_tree_hash", stale_live_proc.stderr)

            # Committed-history mode validates floor-mobile without requiring floor-mac (ADR-0073),
            # while still accepting optional floor-mac records when present.
            shutil.rmtree(live_dir)
            mob_cand_rel = _write_record(repo, "2026-12-17-020000Z-floor-mobile-launch_idle-cand.json", mob_cand)
            _git(repo, "add", mob_cand_rel)
            _git(repo, "commit", "-m", "perf: record floor-mobile candidate measurement")

            hist_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertEqual(hist_proc.returncode, 0, f"{hist_proc.stdout}\n{hist_proc.stderr}")
            self.assertIn("mode=committed-history", hist_proc.stdout)
            self.assertIn("floor-mobile", hist_proc.stdout)

            mac_cand_rel = _write_record(repo, "2026-12-17-020100Z-floor-mac-launch_idle-cand.json", mac_cand)
            _git(repo, "add", mac_cand_rel)
            _git(repo, "commit", "-m", "perf: record optional floor-mac candidate measurement")
            hist_with_mac = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertEqual(hist_with_mac.returncode, 0, f"{hist_with_mac.stdout}\n{hist_with_mac.stderr}")

            # Verify mutually exclusive flags fail closed.
            both_proc = _run_cli(repo, "check-r1-performance", "--live-ci", "--check-committed-history")
            self.assertNotEqual(both_proc.returncode, 0)

    def test_b2_deleted_device_record_other_code_and_missing_baseline_fail(self) -> None:
        """@task-P09 @entry-perf-20261217-02 B2: deleting one device record (naming the device), recording other code (Seeded deviation #5), or missing baseline each fail."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            mob_rel = _write_record(
                repo,
                "2026-12-17-010000Z-floor-mobile-launch_idle-base.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:00:00Z",
                ),
            )
            mac_rel = _write_record(
                repo,
                "2026-12-17-010100Z-floor-mac-launch_idle-base.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:01:00Z",
                ),
            )
            _git(repo, "add", mob_rel, mac_rel)
            _git(repo, "commit", "-m", "perf: baselines")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            # 1) Delete floor-mobile record -> must fail naming floor-mobile.
            _git(repo, "checkout", "-b", "case-delete", main_sha)
            _git(repo, "rm", mob_rel)
            _git(repo, "commit", "-m", "test: delete mobile record")
            del_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(del_proc.returncode, 0)
            self.assertIn("floor-mobile", del_proc.stderr)

            # 2) Change code after recording -> stale code_tree_hash must fail (Seeded deviation #5).
            _git(repo, "checkout", "-b", "case-stale", main_sha)
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 99\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "feat: code change without fresh perf record")
            stale_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(stale_proc.returncode, 0)
            self.assertIn("code_tree_hash", stale_proc.stderr)

            # 3) Missing referenced baseline_record AND omitted baseline when main baseline exists both fail.
            _git(repo, "checkout", "-b", "case-missing-baseline", main_sha)
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 42\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "feat: update marker for missing baseline case")
            c_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            c_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert c_tree is not None

            bad_ref = _write_record(
                repo,
                "2026-12-17-030000Z-floor-mobile-launch_idle-cand.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=c_sha,
                    code_tree_hash=c_tree,
                    recorded_at_utc="2026-12-17T03:00:00Z",
                    baseline_record="performance/measurements/does-not-exist.json",
                    baseline_values={"app_launch_cold_ms": 400.0, "app_launch_warm_ms": 250.0, "app_idle_memory_mib": 24.0},
                ),
            )
            _git(repo, "add", bad_ref)
            _git(repo, "commit", "-m", "perf: missing baseline ref case")
            miss_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(miss_proc.returncode, 0)
            self.assertIn("does-not-exist.json", miss_proc.stderr)

            # Separately, omitting baseline_record on floor-mobile when an accepted main baseline exists must fail.
            _git(repo, "checkout", "-b", "case-omitted-baseline", main_sha)
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 43\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "feat: update marker for omitted baseline case")
            c2_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            c2_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert c2_tree is not None
            omitted_base = _write_record(
                repo,
                "2026-12-17-030100Z-floor-mobile-launch_idle-cand.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=c2_sha,
                    code_tree_hash=c2_tree,
                    recorded_at_utc="2026-12-17T03:01:00Z",
                    baseline_record=None,
                ),
            )
            _git(repo, "add", omitted_base)
            _git(repo, "commit", "-m", "perf: omitted baseline case")
            omit_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(omit_proc.returncode, 0)
            self.assertIn("omits baseline_record", omit_proc.stderr)

    def test_b3_seeded_slowdown_informational_in_r1_and_append_only_enforced(self) -> None:
        """@task-P09 @REQ-EFFICIENCY @entry-perf-20261217-02 B3: seeded slowdown with valid cause reports ADR-0073 informational notice (exit 0 in R1); recovery retains earlier record; deleting it fails (Seeded deviation #3); tolerance widening & self-baseline fail."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            mob_base = _write_record(
                repo,
                "2026-12-17-010000Z-floor-mobile-launch_idle-base.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:00:00Z",
                ),
            )
            mac_base = _write_record(
                repo,
                "2026-12-17-010100Z-floor-mac-launch_idle-base.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:01:00Z",
                ),
            )
            _git(repo, "add", mob_base, mac_base)
            _git(repo, "commit", "-m", "perf: baselines")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            _git(repo, "checkout", "-b", "perf/b3-slowdown", main_sha)
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 500\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "feat: seeded launch slowdown")
            slow_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            slow_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert slow_tree is not None

            base_vals = {"app_launch_cold_ms": 400.0, "app_launch_warm_ms": 250.0, "app_idle_memory_mib": 24.0}
            cause = {
                "attributed_commit": slow_sha,
                "evidence": "Reran parent commit and confirmed +25% cold launch regression introduced by seeded delay.",
                "summary": "Seeded launch slowdown.",
                "profile_file": None,
            }
            mob_fail = _write_record(
                repo,
                "2026-12-17-020000Z-floor-mobile-launch_idle-slow.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=slow_sha,
                    code_tree_hash=slow_tree,
                    recorded_at_utc="2026-12-17T02:00:00Z",
                    cold_ms=500.0,
                    baseline_record=mob_base,
                    baseline_values=base_vals,
                    outcome="fail",
                    cause=cause,
                ),
            )
            mac_fail = _write_record(
                repo,
                "2026-12-17-020100Z-floor-mac-launch_idle-slow.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=slow_sha,
                    code_tree_hash=slow_tree,
                    recorded_at_utc="2026-12-17T02:01:00Z",
                    cold_ms=500.0,
                    baseline_record=mac_base,
                    baseline_values=base_vals,
                    outcome="fail",
                    cause=cause,
                ),
            )
            _git(repo, "add", mob_fail, mac_fail)
            _git(repo, "commit", "-m", "perf: record seeded slowdown failure")
            after_fail_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            # ADR-0073: in R1, a seeded slowdown past max_regression_pct with valid cause is reported
            # informationally (exit 0, never blocking merge; merge-blocking deferred to R2 PERF-R2-01).
            info_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertEqual(info_proc.returncode, 0, f"{info_proc.stdout}\n{info_proc.stderr}")
            self.assertIn("PERF-09 INFO [R1 informational, ADR-0073]", info_proc.stdout)
            self.assertIn("regression", info_proc.stdout)

            # Negative guards (Stop conditions): widened threshold_pct, self-baseline, and missing per-value baseline_record must all fail.
            bad_widen = _make_record(
                device_class="floor-mobile",
                measured_commit=slow_sha,
                code_tree_hash=slow_tree,
                recorded_at_utc="2026-12-17T02:02:00Z",
                cold_ms=500.0,
                baseline_record=mob_base,
                baseline_values=base_vals,
                outcome="fail",
            )
            bad_widen["values"][0]["threshold_pct"] = 1000
            bad_widen["values"][1]["baseline_record"] = None
            widen_rel = _write_record(repo, "2026-12-17-020200Z-floor-mobile-launch_idle-widen.json", bad_widen)
            widen_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(widen_proc.returncode, 0)
            self.assertIn("widen", widen_proc.stderr)
            self.assertIn("per-value 'baseline_record'", widen_proc.stderr)
            (repo / widen_rel).unlink()

            self_ref_rel = "performance/measurements/2026-12-17-020300Z-floor-mobile-launch_idle-self.json"
            _write_record(
                repo,
                "2026-12-17-020300Z-floor-mobile-launch_idle-self.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=slow_sha,
                    code_tree_hash=slow_tree,
                    recorded_at_utc="2026-12-17T02:03:00Z",
                    cold_ms=500.0,
                    baseline_record=self_ref_rel,
                    baseline_values={"app_launch_cold_ms": 500.0, "app_launch_warm_ms": 250.0, "app_idle_memory_mib": 24.0},
                ),
            )
            self_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(self_proc.returncode, 0)
            self.assertIn("references itself", self_proc.stderr)
            (repo / self_ref_rel).unlink()

            # Fix slowdown, add new passing records while keeping failing records in history.
            (repo / "platform/apple/shared/AppMarker.swift").write_text("public let marker = 2\n", encoding="utf-8")
            _git(repo, "add", "platform/apple/shared/AppMarker.swift")
            _git(repo, "commit", "-m", "fix: remove seeded slowdown")
            fix_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            fix_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert fix_tree is not None

            mob_fix = _write_record(
                repo,
                "2026-12-17-030000Z-floor-mobile-launch_idle-fix.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=fix_sha,
                    code_tree_hash=fix_tree,
                    recorded_at_utc="2026-12-17T03:00:00Z",
                    cold_ms=405.0,
                    baseline_record=mob_base,
                    baseline_values=base_vals,
                ),
            )
            mac_fix = _write_record(
                repo,
                "2026-12-17-030100Z-floor-mac-launch_idle-fix.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=fix_sha,
                    code_tree_hash=fix_tree,
                    recorded_at_utc="2026-12-17T03:01:00Z",
                    cold_ms=404.0,
                    baseline_record=mac_base,
                    baseline_values=base_vals,
                ),
            )
            _git(repo, "add", mob_fix, mac_fix)
            _git(repo, "commit", "-m", "perf: record fixed measurements")

            pass_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertEqual(pass_proc.returncode, 0, f"{pass_proc.stdout}\n{pass_proc.stderr}")
            self.assertTrue((repo / mob_fail).is_file())
            self.assertTrue((repo / mac_fail).is_file())

            # Deleting the earlier failing record relative to after_fail_sha MUST FAIL (Seeded deviation #3).
            _git(repo, "rm", mob_fail)
            _git(repo, "commit", "-m", "test: erase failing history record")
            erase_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", after_fail_sha)
            self.assertNotEqual(erase_proc.returncode, 0)
            self.assertIn("append-only", erase_proc.stderr)

    def test_b4_evidence_only_commit_passes_and_docs_only_is_not_applicable(self) -> None:
        """@task-P09 @entry-perf-20261217-02 B4: evidence-only commit keeps records valid; docs-only change reports not-applicable without device runs (Seeded deviation #6)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            mob_rel = _write_record(
                repo,
                "2026-12-17-010000Z-floor-mobile-launch_idle-base.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:00:00Z",
                ),
            )
            mac_rel = _write_record(
                repo,
                "2026-12-17-010100Z-floor-mac-launch_idle-base.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:01:00Z",
                ),
            )
            _git(repo, "add", mob_rel, mac_rel)
            _git(repo, "commit", "-m", "perf: baselines")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            # 1) Evidence-only commit under performance/profiles/ keeps existing records valid.
            _git(repo, "checkout", "-b", "evidence-only", main_sha)
            prof_rel = f"{PROFILES_DIR_REL.as_posix()}/2026-12-17-010000Z-floor-mobile-launch_idle-base.txt"
            (repo / prof_rel).write_text("weight=42 | start | Unpolar\n", encoding="utf-8")
            _git(repo, "add", prof_rel)
            _git(repo, "commit", "-m", "perf: add sanitized profile evidence")
            ev_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertEqual(ev_proc.returncode, 0, f"{ev_proc.stdout}\n{ev_proc.stderr}")

            # 2) Docs-only change reports not-applicable even with zero device records for new commit.
            _git(repo, "checkout", "-b", "docs-only", main_sha)
            (repo / "docs/note.md").write_text("# Updated Note\n", encoding="utf-8")
            _git(repo, "add", "docs/note.md")
            _git(repo, "commit", "-m", "docs: update note")
            docs_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertEqual(docs_proc.returncode, 0, f"{docs_proc.stdout}\n{docs_proc.stderr}")
            self.assertIn("not-applicable", docs_proc.stdout)

    def test_b5_changed_os_or_tool_version_records_new_baseline_and_rejects_comparison(self) -> None:
        """@task-P09 @entry-perf-20261217-02 B5: changed OS or tool version records explicit new baseline and fails if compared against older OS/tool baseline (Seeded deviation #1)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            mob_base = _write_record(
                repo,
                "2026-12-17-010000Z-floor-mobile-launch_idle-base.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:00:00Z",
                ),
            )
            mac_base = _write_record(
                repo,
                "2026-12-17-010100Z-floor-mac-launch_idle-base.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:01:00Z",
                ),
            )
            _git(repo, "add", mob_base, mac_base)
            _git(repo, "commit", "-m", "perf: baselines")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            # Explicit new baseline on upgraded OS / Xcode passes with no comparison.
            _git(repo, "checkout", "-b", "os-upgrade-ok", main_sha)
            mob_new = _write_record(
                repo,
                "2026-12-17-020000Z-floor-mobile-launch_idle-os28.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T02:00:00Z",
                    os_ver={"name": "iPadOS", "version": "28.0", "build": "25A100"},
                    baseline_record=None,
                ),
            )
            mac_new = _write_record(
                repo,
                "2026-12-17-020100Z-floor-mac-launch_idle-xcode27.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T02:01:00Z",
                    tools={"xcode": "27.0 (18A100)", "swift": "6.4.0"},
                    baseline_record=None,
                ),
            )
            _git(repo, "add", mob_new, mac_new)
            _git(repo, "commit", "-m", "perf: new baselines after OS/tool upgrade")
            ok_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertEqual(ok_proc.returncode, 0, f"{ok_proc.stdout}\n{ok_proc.stderr}")

            # Seeded deviation #1: comparing candidate on iPadOS 28.0 against iPadOS 27.2.1 baseline MUST FAIL.
            _git(repo, "checkout", "-b", "os-upgrade-bad-compare", main_sha)
            bad_compare = _write_record(
                repo,
                "2026-12-17-020000Z-floor-mobile-launch_idle-bad.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T02:00:00Z",
                    os_ver={"name": "iPadOS", "version": "28.0", "build": "25A100"},
                    baseline_record=mob_base,
                    baseline_values={"app_launch_cold_ms": 400.0, "app_launch_warm_ms": 250.0, "app_idle_memory_mib": 24.0},
                ),
            )
            _git(repo, "add", bad_compare)
            _git(repo, "commit", "-m", "test: cross-OS baseline comparison")
            bad_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(bad_proc.returncode, 0)
            self.assertIn("mismatched", bad_proc.stderr)

    def test_b6_unavailable_required_device_reports_blocked_and_fails(self) -> None:
        """@task-P09 @entry-perf-20261217-02 B6: unavailable floor-mobile device (or missing xcodebuild on non-macOS host) reports BLOCKED with exit 2 (never traceback, never pass, never simulator)."""
        with tempfile.TemporaryDirectory() as tmp:
            empty_devices = Path(tmp) / "devicectl-empty.json"
            empty_devices.write_text(json.dumps({"result": {"devices": []}}), encoding="utf-8")
            proc = _run_cli(REPO_ROOT, "perf-run", "--device", "floor-mobile", "--doctor", "--devicectl-json", str(empty_devices))
            self.assertEqual(proc.returncode, 2)
            self.assertIn("BLOCKED", proc.stderr)
            self.assertNotIn("OK", proc.stdout)
            # Also verify missing xcodebuild fails closed with BLOCKED (exit 2) rather than FileNotFoundError.
            env = _clean_env()
            env["PATH"] = str(Path(tmp))
            no_xc = subprocess.run(
                [sys.executable, "-m", "tools.repo", "--root", str(REPO_ROOT), "perf-run", "--device", "floor-mobile", "--doctor"],
                cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(no_xc.returncode, 2)
            self.assertIn("BLOCKED", no_xc.stderr)
            self.assertNotIn("Traceback", no_xc.stderr)

    def test_b7_past_threshold_cause_missing_command_and_profile_sanitization(self) -> None:
        """@task-P09 @entry-perf-20261217-02 B7: past-threshold (slower and faster) without cause (Seeded deviation #4), missing command, and profile holding /Users/<name>/ each fail naming file and field; fixing them passes."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            base_tree, _ = compute_code_tree_hash(repo, ref="HEAD")
            assert base_tree is not None

            mob_base = _write_record(
                repo,
                "2026-12-17-010000Z-floor-mobile-launch_idle-base.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:00:00Z",
                ),
            )
            mac_base = _write_record(
                repo,
                "2026-12-17-010100Z-floor-mac-launch_idle-base.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T01:01:00Z",
                ),
            )
            _git(repo, "add", mob_base, mac_base)
            _git(repo, "commit", "-m", "perf: baselines")
            main_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            base_vals = {"app_launch_cold_ms": 400.0, "app_launch_warm_ms": 250.0, "app_idle_memory_mib": 24.0}
            _git(repo, "checkout", "-b", "b7-checks", main_sha)

            # Slower (+25%) without cause, faster (-25%) without cause, missing command, dirty profile.
            slower_rel = _write_record(
                repo,
                "2026-12-17-020000Z-floor-mobile-launch_idle-slower.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T02:00:00Z",
                    cold_ms=500.0,
                    baseline_record=mob_base,
                    baseline_values=base_vals,
                    outcome="fail",
                ),
            )
            faster_rel = _write_record(
                repo,
                "2026-12-17-020100Z-floor-mac-launch_idle-faster.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T02:01:00Z",
                    cold_ms=300.0,
                    baseline_record=mac_base,
                    baseline_values=base_vals,
                ),
            )
            no_cmd_rel = _write_record(
                repo,
                "2026-12-17-020200Z-floor-mobile-launch_idle-nocmd.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T02:02:00Z",
                    cold_ms=405.0,
                    baseline_record=mob_base,
                    baseline_values=base_vals,
                    omit_command=True,
                ),
            )
            dirty_prof_rel = f"{PROFILES_DIR_REL.as_posix()}/dirty-profile.txt"
            (repo / dirty_prof_rel).write_text(
                "weight=99 | launchApp (/Users/alice/src/Unpolar/App.swift:12) | Unpolar\n",
                encoding="utf-8",
            )
            bad_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertNotEqual(bad_proc.returncode, 0)
            for token in (slower_rel, faster_rel, no_cmd_rel, dirty_prof_rel, "cause", "command"):
                self.assertIn(token, bad_proc.stderr)

            # Fix: add unknown + what was tried for slower & faster, restore command, sanitize raw profile.
            unknown_cause = {
                "attributed_commit": "unknown",
                "evidence": "Reran parent commit and inspected launch call tree; cause remained inconclusive.",
                "summary": "Unknown variance under investigation.",
                "profile_file": dirty_prof_rel,
            }
            _write_record(
                repo,
                "2026-12-17-020000Z-floor-mobile-launch_idle-slower.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T02:00:00Z",
                    cold_ms=500.0,
                    baseline_record=mob_base,
                    baseline_values=base_vals,
                    outcome="fail",
                    cause=unknown_cause,
                ),
            )
            _write_record(
                repo,
                "2026-12-17-020100Z-floor-mac-launch_idle-faster.json",
                _make_record(
                    device_class="floor-mac",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T02:01:00Z",
                    cold_ms=300.0,
                    baseline_record=mac_base,
                    baseline_values=base_vals,
                    cause=unknown_cause,
                ),
            )
            _write_record(
                repo,
                "2026-12-17-020200Z-floor-mobile-launch_idle-nocmd.json",
                _make_record(
                    device_class="floor-mobile",
                    measured_commit=base_sha,
                    code_tree_hash=base_tree,
                    recorded_at_utc="2026-12-17T02:02:00Z",
                    cold_ms=405.0,
                    baseline_record=mob_base,
                    baseline_values=base_vals,
                ),
            )
            raw_sample = Path(tmp) / "raw-sample.txt"
            raw_sample.write_text(
                "Analysis of sampling Unpolar (pid 1234) /Users/alice/Unpolar.app\n"
                "  105 main (in Unpolar) + 0  [0x104a1b000]\n"
                "    84 UnpolarApp.body (in Unpolar) + 32  [0x104a1bc00]  App.swift:42\n"
                "      84 slowSeededWork (in Unpolar) + 8  [0x104a1bd00]\n"
                "    21 swift_allocObject (in libswiftCore.dylib) + 12  [0x199a01200]\n",
                encoding="utf-8",
            )
            san_proc = _run_cli(repo, "perf-sanitize-profile", "--input", str(raw_sample), "--output", dirty_prof_rel)
            self.assertEqual(san_proc.returncode, 0, f"{san_proc.stdout}\n{san_proc.stderr}")
            cleaned_prof = (repo / dirty_prof_rel).read_text(encoding="utf-8")
            self.assertIn("weight=84 | main -> UnpolarApp.body -> slowSeededWork | Unpolar", cleaned_prof)
            self.assertEqual(find_profile_violations(cleaned_prof), [])

            ok_proc = _run_cli(repo, "check-r1-performance", "--check-committed-history", "--base", main_sha)
            self.assertEqual(ok_proc.returncode, 0, f"{ok_proc.stdout}\n{ok_proc.stderr}")

    def test_a1_committed_records_and_profiles_hold_zero_identifiers_or_paths(self) -> None:
        """@task-P09 @entry-perf-20261217-02 A1: committed performance/measurements/ and performance/profiles/ contain zero device IDs, file paths, emails, UUIDs, or addresses."""
        meas_dir = REPO_ROOT / MEASUREMENTS_DIR_REL
        prof_dir = REPO_ROOT / PROFILES_DIR_REL
        self.assertTrue(meas_dir.is_dir(), "performance/measurements/ must exist")
        self.assertTrue(prof_dir.is_dir(), "performance/profiles/ must exist")

        for rec_file in sorted(meas_dir.rglob("*.json")):
            text = rec_file.read_text(encoding="utf-8")
            self.assertEqual(find_record_identifiers(text), [], f"Identifier leak in {rec_file.name}")

        for prof_file in sorted(prof_dir.rglob("*")):
            if not prof_file.is_file() or prof_file.name.startswith(".") or prof_file.name.lower() == "readme.md":
                continue
            text = prof_file.read_text(encoding="utf-8")
            self.assertEqual(find_profile_violations(text), [], f"Violation in {prof_file.name}")

    def test_a2_performance_module_is_single_docs_evidence_module_exempt_from_changelog(self) -> None:
        """@task-P09 @entry-perf-20261217-02 A2: OWN-01 and CHG-01 classify performance/measurements/ and performance/profiles/ under single docs module id=performance needing no changelog."""
        registry, errs = load_module_registry(REPO_ROOT)
        self.assertEqual(errs, [])
        assert registry is not None

        perf_mods = [m for m in registry.modules if m.id == "performance"]
        self.assertEqual(len(perf_mods), 1)
        self.assertEqual(perf_mods[0].path, "performance")
        self.assertEqual(perf_mods[0].kind, "docs")
        self.assertFalse(perf_mods[0].device_perf)

        for sample_path in (
            "performance/measurements/2026-12-17-sample.json",
            "performance/profiles/2026-12-17-sample.txt",
        ):
            cls, cls_err = classify_path(sample_path, registry)
            self.assertIsNone(cls_err)
            assert cls is not None
            self.assertEqual(cls.owner_kind, OwnerKind.MODULE)
            self.assertEqual(cls.module_id, "performance")

        own_errs, _ = check_ownership(REPO_ROOT)
        self.assertEqual(own_errs, [], own_errs)

        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_p09_fixture_repo(Path(tmp))
            (repo / "performance/measurements/sample.json").write_text("{}\n", encoding="utf-8")
            (repo / "performance/profiles/sample.txt").write_text("weight=1 | f | Unpolar\n", encoding="utf-8")
            _git(repo, "add", "performance/")
            _git(repo, "commit", "-m", "perf: evidence only")
            chg = check_changelog(repo, base=base_sha)
            self.assertEqual(chg.errors, [], chg.errors)
            self.assertEqual(chg.stats["changed_modules"], 0)

    def test_a3_docs_catalog_agents_md_and_perf_check_skill_preserve_scope_and_skl_02(self) -> None:
        """@task-P09 @entry-perf-20261217-02 A3: section 29.8.1, PERF-09 catalog row, root AGENTS.md, and perf-check skill preserve docs-only exclusion, scope physical runs to main/nightly/release/perf/*/bump/*, and register perf-check under SKL-02."""
        sec29 = (REPO_ROOT / "docs/architecture/29-device-performance.md").read_text(encoding="utf-8")
        self.assertIn("docs-only", sec29)
        self.assertIn("not-applicable", sec29)

        enf20 = (REPO_ROOT / "docs/architecture/20-enforcement.md").read_text(encoding="utf-8")
        self.assertIn("| PERF-09 |", enf20)
        for token in ("main", "nightly", "release", "perf/*", "bump/*", "docs-only", "ADR-0073", "PERF-R2-01"):
            self.assertIn(token, enf20)

        agents_md = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for token in ("`main`", "`nightly`", "`release`", "`perf/*`", "`bump/*`", "`docs-only`", "ADR-0073", "PERF-R2-01"):
            self.assertIn(token, agents_md)

        skill_md = REPO_ROOT / ".agents/skills/perf-check/SKILL.md"
        self.assertTrue(skill_md.is_file(), "Missing root .agents/skills/perf-check/SKILL.md")
        skill_text = skill_md.read_text(encoding="utf-8")
        for heading in ("## Launch", "## Doctor", "## Drive", "## Evidence", "## Cleanup", "## Helpers"):
            self.assertIn(heading, skill_text)
        self.assertIn("ADR-0073", skill_text)
        self.assertIn("PERF-R2-01", skill_text)
        self.assertNotIn("Buildkite", skill_text)

        patterns, errs = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errs, [])
        self.assertEqual(
            match_protected_paths([".agents/skills/perf-check/SKILL.md"], patterns),
            [".agents/skills/perf-check/SKILL.md"],
        )


if __name__ == "__main__":
    unittest.main()
