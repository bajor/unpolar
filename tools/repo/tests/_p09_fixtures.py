"""Shared fixture helpers for P09 device performance history tests (kept under SIZE-01 limit)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from tools.repo.perf_history import MEASUREMENTS_DIR_REL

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
    if (REPO_ROOT / "perf/evidence").is_dir():
        shutil.copytree(REPO_ROOT / "perf/evidence", repo / "perf/evidence", dirs_exist_ok=True)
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
        "shared/tokens",
        "tests/e2e",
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
