"""Shared fixture helpers for P03c performance-report tests (kept under SIZE-01 limit)."""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

SKILL_REL_DIR = ".agents/skills/perf-report"
SKILL_MD_REL = f"{SKILL_REL_DIR}/SKILL.md"
FORBIDDEN_HELPER_FILENAMES: frozenset[str] = frozenset(
    {
        "check_reports.py",
        "report_facts.py",
        "report_metrics.py",
        "report_charts.py",
        "report_schema.py",
        "report_source_check.py",
    }
)
EXCLUDED_WALK_DIRS: frozenset[str] = frozenset({".git", ".venv", "build", "node_modules", "__pycache__"})
BENCHMARK_CMD_RE = re.compile(r"\b(?:perf-run|xcodebuild|check-r1-performance)\b")


def _perf_repo_source() -> Path:
    env_override = os.environ.get("UNPOLAR_PERFORMANCE_REPO", "").strip()
    candidate = (
        Path(env_override).expanduser().resolve() if env_override else (REPO_ROOT.parent / "unpolar-performance")
    )
    if not (candidate / "scripts/check_reports.py").is_file():
        raise AssertionError(
            f"PERF-12 @agent test requires unpolar-performance checkout at {candidate} "
            "(set UNPOLAR_PERFORMANCE_REPO if located elsewhere)"
        )
    return candidate


def _copy_perf_helpers(tmp_path: Path, *, dirname: str = "unpolar-performance") -> Path:
    """Create an isolated disposable unpolar-performance copy with real scripts and empty reports/."""
    src = _perf_repo_source()
    dst = tmp_path / dirname
    shutil.copytree(src / "scripts", dst / "scripts")
    (dst / "reports/unpolar").mkdir(parents=True, exist_ok=True)
    (dst / "reports/metrics").mkdir(parents=True, exist_ok=True)
    return dst


def _parse_skill_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current = "_preamble"
    sections[current] = []
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        else:
            sections[current].append(line)
    return {name: "\n".join(lines) for name, lines in sections.items()}


def _init_fixture_unpolar(tmp_path: Path, *, dirname: str = "unpolar-fixture") -> Path:
    """Create a disposable unpolar git checkout carrying the real Makefile."""
    repo = tmp_path / dirname
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")
    shutil.copy2(REPO_ROOT / "Makefile", repo / "Makefile")
    return repo


def _commit_files(repo: Path, files: dict[str, str], message: str, date_iso: str) -> str:
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    env = _clean_env()
    env["GIT_AUTHOR_DATE"] = date_iso
    env["GIT_COMMITTER_DATE"] = date_iso
    add = subprocess.run(["git", "-C", str(repo), "add", "-A"], capture_output=True, text=True, env=env, check=False)
    assert add.returncode == 0, add.stderr
    commit = subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", message],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert commit.returncode == 0, commit.stderr
    rev = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert rev.returncode == 0, rev.stderr
    return rev.stdout.strip()


def _run_make_check_perf_reports(
    repo: Path,
    perf_repo: Path | None = None,
    *,
    commit: str | None = None,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = _clean_env()
    env.pop("UNPOLAR_PERFORMANCE_REPO", None)
    if extra_env:
        env.update(extra_env)
    cmd = ["make", "--no-print-directory", "check-perf-reports", f"HOST_PY={sys.executable}"]
    if perf_repo is not None:
        cmd.append(f"PERF_REPO={perf_repo}")
    if commit is not None:
        cmd.append(f"REPORT_COMMIT={commit}")
    return subprocess.run(cmd, cwd=repo, capture_output=True, text=True, env=env, check=False)


def _run_perf_helper(
    perf_repo: Path,
    script: str,
    args: list[str],
    *,
    cwd: Path,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = _clean_env()
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, str(perf_repo / "scripts" / script), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def _read_csv(perf_repo: Path) -> list[dict[str, str]]:
    csv_path = perf_repo / "reports/metrics/unpolar.csv"
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_report(
    *,
    perf_repo: Path,
    date_part: str,
    range_from: str,
    range_to: str,
    records_count: int,
    rows_count: int,
    path_body: str,
    changes_body: str,
    regressions_body: str = "None",
    improvements_body: str = "None",
    failed_body: str = "None",
    charts_body: str = "None",
    extra_section: str = "",
) -> Path:
    report_path = perf_repo / f"reports/unpolar/{date_part}-{range_to[:7]}.md"
    content = (
        f"# {date_part}: unpolar {range_from[:7] if range_from != 'root' else 'root'}..{range_to[:7]}\n\n"
        f"- Range: unpolar {range_from}..{range_to}\n"
        f"- Records: {records_count} records, {rows_count} rows\n\n"
        f"## Path\n\n{path_body}\n\n"
        f"## Changes\n\n{changes_body}\n\n"
        f"## Regressions\n\n{regressions_body}\n\n"
        f"## Improvements\n\n{improvements_body}\n\n"
        f"## Failed and blocked\n\n{failed_body}\n\n"
        f"## Charts\n\n{charts_body}\n"
    )
    if extra_section:
        content += f"\n{extra_section}\n"
    report_path.write_text(content, encoding="utf-8")
    return report_path


def _p09_record(
    *,
    measured_commit: str,
    device_class: str,
    outcome: str,
    values: list[dict[str, Any]],
    workload: str = "launch_idle",
    cause: dict[str, Any] | None = None,
) -> str:
    payload: dict[str, Any] = {
        "schema": 1,
        "measured_commit": measured_commit,
        "device_class": device_class,
        "workload": workload,
        "outcome": outcome,
        "values": values,
    }
    if cause is not None:
        payload["cause"] = cause
    return json.dumps(payload, indent=2) + "\n"
