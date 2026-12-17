"""Native behavioral (@task-P03c @agent B1-B7, A3) and architecture (@task-P03c A1-A2) tests for P03c."""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tools.repo.policy import load_verification_skill_patterns, match_protected_paths
from tools.repo.skills_sync import check_skill_links, check_skills, load_skills_lock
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
    candidate = Path(env_override).expanduser().resolve() if env_override else (REPO_ROOT.parent / "unpolar-performance")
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
        ["git", "-C", str(repo), "commit", "-m", message], capture_output=True, text=True, env=env, check=False
    )
    assert commit.returncode == 0, commit.stderr
    rev = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, env=env, check=False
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


def _extract_regression_writeup_fields(report_text: str) -> tuple[str, str]:
    """Return (commits_line, why_line) from the first write-up under ## Regressions."""
    sections = _parse_skill_sections(report_text)
    reg_lines = sections.get("Regressions", "").splitlines()
    commits_line = next((ln for ln in reg_lines if ln.startswith("- Commits:")), "")
    why_line = next((ln for ln in reg_lines if ln.startswith("- Why:")), "")
    return commits_line, why_line


def _assert_writeup_matches_record_cause(report_text: str, record: dict[str, Any]) -> None:
    """Verify B7 attribution: - Commits: names record cause commit and - Why: cites record cause summary."""
    cause = record.get("cause")
    assert isinstance(cause, dict), "record missing structured cause"
    commits_line, why_line = _extract_regression_writeup_fields(report_text)
    expected_commit = str(cause["attributed_commit"])[:7]
    expected_summary = str(cause["summary"])
    if expected_commit not in commits_line:
        raise AssertionError(f"- Commits: {commits_line!r} does not name cause commit {expected_commit!r}")
    if expected_summary not in why_line:
        raise AssertionError(f"- Why: {why_line!r} does not cite cause summary {expected_summary!r}")


class P03cArchitectureTests(unittest.TestCase):
    """@task-P03c host-portable architecture, contract, and registration checks (A1, A2, SKL-01, SKL-02)."""

    def test_a1_no_helper_copy_and_skill_calls_helpers_with_repo_unpolar(self) -> None:
        """@task-P03c A1: Tree holds zero copies of unpolar-performance helpers and skill calls them with --repo unpolar."""
        found_helpers: list[str] = []
        for root, dirs, files in os.walk(REPO_ROOT):
            dirs[:] = [d for d in dirs if d not in EXCLUDED_WALK_DIRS]
            for name in files:
                if name in FORBIDDEN_HELPER_FILENAMES:
                    found_helpers.append(str(Path(root, name).relative_to(REPO_ROOT)))
        self.assertEqual(found_helpers, [], f"forbidden helper copies in unpolar: {found_helpers}")

        skill_path = REPO_ROOT / SKILL_MD_REL
        self.assertTrue(skill_path.is_file(), f"missing {SKILL_MD_REL}")
        text = skill_path.read_text(encoding="utf-8")
        sections = _parse_skill_sections(text)
        for heading in ("Launch", "Doctor", "Drive", "Evidence", "Cleanup", "Helpers", "Stop Conditions"):
            self.assertIn(heading, sections, f"{SKILL_MD_REL} missing ## {heading}")

        for required in (
            "name: perf-report",
            "--repo unpolar",
            "report_facts.py",
            "report_metrics.py",
            "report_charts.py",
            "check_reports.py",
            "--last-end unpolar",
            "--git-common-dir",
            "rev-list --count origin/main..HEAD",
            "make check-perf-reports",
            "DecisionKit",
            "@unpolar/sites",
        ):
            self.assertIn(required, text, f"{SKILL_MD_REL} missing {required!r}")

        # Seeded deviation guards on SKILL.md: zero benchmark invocations in executable sections,
        # failing runs included, every commit named, and zero token/cost sections.
        for exec_section in ("Launch", "Doctor", "Drive"):
            self.assertIsNone(
                BENCHMARK_CMD_RE.search(sections[exec_section]),
                f"{SKILL_MD_REL} ## {exec_section} must never invoke benchmarks or perf-run",
            )
        drive_lower = sections["Drive"].lower()
        self.assertIn("every value of every record", drive_lower)
        self.assertIn("failing runs included", drive_lower)
        self.assertIn("every commit of the range", drive_lower)
        self.assertNotIn("## Cost", text)
        self.assertIn("no other section", drive_lower)

    def test_a2_github_actions_and_hooks_never_run_check_perf_reports(self) -> None:
        """@task-P03c A2: No GitHub Actions workflow or git hook invokes check-perf-reports (ADR-0064 advisory)."""
        workflows_dir = REPO_ROOT / ".github/workflows"
        workflow_files = sorted(workflows_dir.glob("*.yml")) + sorted(workflows_dir.glob("*.yaml"))
        self.assertTrue(workflow_files, "expected at least one GitHub Actions workflow")
        for wf in workflow_files:
            content = wf.read_text(encoding="utf-8")
            self.assertNotIn("check-perf-reports", content, f"{wf.name} must not run check-perf-reports")
            self.assertNotIn("check_reports.py", content, f"{wf.name} must not run check_reports.py")

        hooks_dir = REPO_ROOT / ".githooks"
        for hook in sorted(hooks_dir.iterdir()):
            if hook.is_file():
                content = hook.read_text(encoding="utf-8")
                self.assertNotIn("check-perf-reports", content, f"{hook.name} must not run check-perf-reports")

        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("--covers unpolar", makefile_text)
        self.assertIn("--source .", makefile_text)

    def test_skill_registered_in_verification_skills_and_local_skills(self) -> None:
        """@task-P03c Deliver #5: perf-report is registered in verification_skills (SKL-02) and skills.lock.json (SKL-01)."""
        patterns, errors = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(match_protected_paths([SKILL_MD_REL], patterns), [SKILL_MD_REL])

        lock_data, lock_errors = load_skills_lock(REPO_ROOT)
        self.assertEqual(lock_errors, [])
        assert lock_data is not None
        self.assertIn(SKILL_REL_DIR, lock_data.get("local_skills", []))
        self.assertEqual(check_skills(REPO_ROOT)[0], [])
        self.assertEqual(check_skill_links(REPO_ROOT)[0], [])

    def test_makefile_check_perf_reports_fails_closed_when_checkout_missing(self) -> None:
        """@task-P03c Deliver #5: make check-perf-reports fails closed when unpolar-performance checkout is absent."""
        with tempfile.TemporaryDirectory() as tmp:
            missing_perf = Path(tmp) / "does-not-exist"
            res = _run_make_check_perf_reports(REPO_ROOT, missing_perf)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("PERF-12", res.stderr)
            self.assertIn("unpolar-performance", res.stderr)


class P03cBehavioralAgentTests(unittest.TestCase):
    """@task-P03c @agent behavioral and seeded-deviation tests (B1-B7, A3) against real unpolar-performance helpers."""

    def test_b1_b2_uncovered_commit_fails_and_recorded_report_passes(self) -> None:
        """@task-P03c @agent B1 B2: Default HEAD fails naming unpolar and commit SHA; recorded report passes, worktree discovery works, and ## Cost fails."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _init_fixture_unpolar(tmp_path, dirname="unpolar")
            perf = _copy_perf_helpers(tmp_path, dirname="unpolar-performance")

            c1 = _commit_files(
                repo,
                {"README.md": "# Fixture\n"},
                message="chore: init fixture repo",
                date_iso="2026-12-17T08:00:00Z",
            )
            c2 = _commit_files(
                repo,
                {
                    "performance/measurements/2026-12-17-base.json": _p09_record(
                        measured_commit=c1,
                        device_class="floor-mobile",
                        outcome="pass",
                        values=[
                            {
                                "metric": "app_launch_cold_ms",
                                "statistic": "median",
                                "unit": "ms",
                                "value": 2500.0,
                                "command": "tools/repo perf-run --device floor-mobile --workload launch_idle",
                                "threshold_pct": 15.0,
                            }
                        ],
                    )
                },
                message="perf: add initial baseline",
                date_iso="2026-12-17T09:00:00Z",
            )

            # B1: default invocation (no REPORT_COMMIT or PERF_REPO override) must report unpolar: and the resolved SHA.
            uncovered = _run_make_check_perf_reports(repo)
            self.assertNotEqual(uncovered.returncode, 0, uncovered.stdout + uncovered.stderr)
            self.assertIn("unpolar:", uncovered.stdout)
            self.assertIn(c2, uncovered.stdout)

            # Record range via unpolar-performance helpers (--repo unpolar) and write compliant report.
            m_res = _run_perf_helper(
                perf,
                "report_metrics.py",
                ["--repo", "unpolar", "--source", str(repo), "--reports-dir", str(perf / "reports")],
                cwd=repo,
            )
            self.assertEqual(m_res.returncode, 0, m_res.stdout + m_res.stderr)
            c_res = _run_perf_helper(
                perf,
                "report_charts.py",
                ["--repo", "unpolar", "--reports-dir", str(perf / "reports")],
                cwd=repo,
            )
            self.assertEqual(c_res.returncode, 0, c_res.stdout + c_res.stderr)
            rows = _read_csv(perf)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[-1]["range_to"], c2)
            self.assertEqual(rows[-1]["verdict"], "new baseline")

            chart_files = sorted((perf / "reports/unpolar/charts").glob("*.svg"))
            self.assertEqual(len(chart_files), 1)
            report_path = _write_report(
                perf_repo=perf,
                date_part="2026-12-17",
                range_from="root",
                range_to=c2,
                records_count=1,
                rows_count=1,
                path_body=f"- Established initial launch baseline at `{c2[:7]}` (`{rows[0]['row_id']}`).",
                changes_body=(
                    f"- `{c1[:7]}` chore: init fixture repo (**[verified]** `{c1[:7]}`): `{rows[0]['row_id']}`.\n"
                    f"- `{c2[:7]}` perf: add initial baseline (**[verified]** `{c2[:7]}`): no record measured it."
                ),
                charts_body=f"![launch cold](charts/{chart_files[0].name})",
            )

            # B2: default invocation passes on both main checkout and a linked git worktree.
            covered = _run_make_check_perf_reports(repo)
            self.assertEqual(covered.returncode, 0, covered.stdout + covered.stderr)
            self.assertIn("ok: unpolar covers", covered.stdout)

            wt_path = tmp_path / "nested" / "wt-check"
            wt_res = _git(repo, "worktree", "add", "--detach", str(wt_path), c2)
            self.assertEqual(wt_res.returncode, 0, wt_res.stderr)
            covered_wt = _run_make_check_perf_reports(wt_path)
            self.assertEqual(covered_wt.returncode, 0, covered_wt.stdout + covered_wt.stderr)

            # Seeded deviation (Write token usage as ## Cost): B2 fails naming Cost.
            saved = report_path.read_text(encoding="utf-8")
            report_path.write_text(saved + "\n## Cost\n\n- Tokens: 9000\n", encoding="utf-8")
            cost_fail = _run_make_check_perf_reports(repo)
            self.assertNotEqual(cost_fail.returncode, 0)
            self.assertIn("Cost", cost_fail.stdout)
            report_path.write_text(saved, encoding="utf-8")

    def test_b3_both_floor_devices_and_failing_run_before_fix_without_benchmarking(self) -> None:
        """@task-P03c @agent B3: Records all values from floor-mobile + floor-mac including failing pre-fix run without running benchmarks; seeded omission fails."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _init_fixture_unpolar(tmp_path)
            perf = _copy_perf_helpers(tmp_path)
            cmd_mobile = "tools/repo perf-run --device floor-mobile --workload launch_idle"
            cmd_mac = "tools/repo perf-run --device floor-mac --workload launch_idle"

            # Spy executable in PATH to prove zero benchmark invocations occur during reporting.
            spy_dir = tmp_path / "spy-bin"
            spy_dir.mkdir()
            spy_log = tmp_path / "benchmark-spy.log"
            xcodebuild_spy = spy_dir / "xcodebuild"
            xcodebuild_spy.write_text(f"#!/bin/sh\necho invoked >> '{spy_log}'\nexit 99\n", encoding="utf-8")
            xcodebuild_spy.chmod(0o755)
            spy_env = {"PATH": f"{spy_dir}:{os.environ.get('PATH', '')}"}

            c1 = _commit_files(
                repo,
                {"platform/apple/ios/App/UnpolarIOSApp.swift": "struct UnpolarIOSApp { init() {} }\n"},
                message="feat: app init",
                date_iso="2026-12-17T08:00:00Z",
            )
            base_mobile_path = "performance/measurements/2026-12-17-0801Z-floor-mobile.json"
            base_mac_path = "performance/measurements/2026-12-17-0802Z-floor-mac.json"
            _commit_files(
                repo,
                {
                    base_mobile_path: _p09_record(
                        measured_commit=c1,
                        device_class="floor-mobile",
                        outcome="pass",
                        values=[
                            {
                                "metric": "app_launch_cold_ms",
                                "statistic": "median",
                                "unit": "ms",
                                "value": 2500.0,
                                "command": cmd_mobile,
                                "threshold_pct": 15.0,
                            }
                        ],
                    ),
                    base_mac_path: _p09_record(
                        measured_commit=c1,
                        device_class="floor-mac",
                        outcome="pass",
                        values=[
                            {
                                "metric": "app_launch_cold_ms",
                                "statistic": "median",
                                "unit": "ms",
                                "value": 800.0,
                                "command": cmd_mac,
                                "threshold_pct": 15.0,
                            }
                        ],
                    ),
                },
                message="perf: record floor-mobile and floor-mac baselines",
                date_iso="2026-12-17T08:05:00Z",
            )
            c3 = _commit_files(
                repo,
                {"platform/apple/ios/App/UnpolarIOSApp.swift": "struct UnpolarIOSApp { init() { usleep(650000) } }\n"},
                message="feat: seed slow launch init",
                date_iso="2026-12-17T08:10:00Z",
            )
            fail_mobile_path = "performance/measurements/2026-12-17-0811Z-floor-mobile-fail.json"
            profile_path = "performance/profiles/2026-12-17-0811Z-floor-mobile-fail.txt"
            c4 = _commit_files(
                repo,
                {
                    profile_path: "weight=650 | UnpolarIOSApp.init -> usleep | UnpolarIOS\n",
                    fail_mobile_path: _p09_record(
                        measured_commit=c3,
                        device_class="floor-mobile",
                        outcome="fail",
                        cause={
                            "attributed_commit": c3,
                            "summary": "UnpolarIOSApp.init called usleep(650000)",
                            "profile_file": profile_path,
                        },
                        values=[
                            {
                                "metric": "app_launch_cold_ms",
                                "statistic": "median",
                                "unit": "ms",
                                "value": 3200.0,
                                "baseline_record": base_mobile_path,
                                "baseline_value": 2500.0,
                                "command": cmd_mobile,
                                "threshold_pct": 15.0,
                                "outcome": "fail",
                            }
                        ],
                    ),
                },
                message="perf: record failing slowdown run before fix",
                date_iso="2026-12-17T08:12:00Z",
            )
            c5 = _commit_files(
                repo,
                {"platform/apple/ios/App/UnpolarIOSApp.swift": "struct UnpolarIOSApp { init() {} }\n"},
                message="fix: remove blocking sleep from app init",
                date_iso="2026-12-17T08:15:00Z",
            )
            pass_mobile_path = "performance/measurements/2026-12-17-0816Z-floor-mobile-pass.json"
            pass_mac_path = "performance/measurements/2026-12-17-0817Z-floor-mac-pass.json"
            c6 = _commit_files(
                repo,
                {
                    pass_mobile_path: _p09_record(
                        measured_commit=c5,
                        device_class="floor-mobile",
                        outcome="pass",
                        values=[
                            {
                                "metric": "app_launch_cold_ms",
                                "statistic": "median",
                                "unit": "ms",
                                "value": 2510.0,
                                "baseline_record": base_mobile_path,
                                "baseline_value": 2500.0,
                                "command": cmd_mobile,
                                "threshold_pct": 15.0,
                            }
                        ],
                    ),
                    pass_mac_path: _p09_record(
                        measured_commit=c5,
                        device_class="floor-mac",
                        outcome="pass",
                        values=[
                            {
                                "metric": "app_launch_cold_ms",
                                "statistic": "median",
                                "unit": "ms",
                                "value": 805.0,
                                "baseline_record": base_mac_path,
                                "baseline_value": 800.0,
                                "command": cmd_mac,
                                "threshold_pct": 15.0,
                            }
                        ],
                    ),
                },
                message="perf: record passing recovery runs on floor-mobile and floor-mac",
                date_iso="2026-12-17T08:20:00Z",
            )

            m_res = _run_perf_helper(
                perf,
                "report_metrics.py",
                ["--repo", "unpolar", "--source", str(repo), "--reports-dir", str(perf / "reports")],
                cwd=repo,
                extra_env=spy_env,
            )
            self.assertEqual(m_res.returncode, 0, m_res.stdout + m_res.stderr)
            rows = _read_csv(perf)
            by_path = {r["record_path"]: r for r in rows}
            self.assertEqual(
                set(by_path.keys()),
                {base_mobile_path, base_mac_path, fail_mobile_path, pass_mobile_path, pass_mac_path},
            )
            # Assert path, device, baseline, delta, outcome, and verdict for EVERY row (both devices).
            expected_rows = {
                base_mobile_path: ("floor-mobile", "", "", "", "pass", "new baseline"),
                base_mac_path: ("floor-mac", "", "", "", "pass", "new baseline"),
                fail_mobile_path: ("floor-mobile", base_mobile_path, "2500.0", "+28.0", "fail", "regression"),
                pass_mobile_path: ("floor-mobile", base_mobile_path, "2500.0", "+0.4", "pass", "within threshold"),
                pass_mac_path: ("floor-mac", base_mac_path, "800.0", "+0.6", "pass", "within threshold"),
            }
            for rec_path, expected in expected_rows.items():
                r = by_path[rec_path]
                actual = (r["device_or_host"], r["baseline_record"], r["baseline_value"], r["delta_pct"], r["outcome"], r["verdict"])
                self.assertEqual(actual, expected, rec_path)

            reg_row = by_path[fail_mobile_path]
            facts_res = _run_perf_helper(
                perf,
                "report_facts.py",
                ["--repo", "unpolar", "--source", str(repo), "--reports-dir", str(perf / "reports")],
                cwd=repo,
                extra_env=spy_env,
            )
            self.assertEqual(facts_res.returncode, 0, facts_res.stderr)
            facts = json.loads(facts_res.stdout)
            changes_lines = [
                f"- `{c['short_sha']}` {c['subject']} (**[verified]** `{c['short_sha']}`): recorded."
                for c in facts["commits"]
            ]

            _write_report(
                perf_repo=perf,
                date_part="2026-12-17",
                range_from="root",
                range_to=c6,
                records_count=5,
                rows_count=5,
                path_body=f"- Regression `{reg_row['row_id']}` at `{c3[:7]}` fixed in `{c5[:7]}`.",
                changes_body="\n".join(changes_lines),
                regressions_body=(
                    "### Cold launch slowdown before fix\n\n"
                    f"- Rows: `{reg_row['row_id']}`\n"
                    f"- Commits: `{c3[:7]}` (**[verified]** via `cause`)\n"
                    "- Why: **[verified]** UnpolarIOSApp.init called usleep(650000).\n"
                    f"- Reproduce: `git checkout {c1[:7]} && {cmd_mobile}`; "
                    f"`git checkout {c3[:7]} && {cmd_mobile}`; "
                    f"`git checkout {c3[:7]}^ && {cmd_mobile}`\n\n"
                    f"Source: profile {profile_path}\n"
                    "```log\n"
                    "weight=650 | UnpolarIOSApp.init -> usleep | UnpolarIOS\n"
                    "```"
                ),
                failed_body=f"- `{reg_row['row_id']}` (`{fail_mobile_path}`): outcome `fail` before fix `{c5[:7]}` (committed at `{c4[:7]}`).",
            )
            self.assertEqual(_run_make_check_perf_reports(repo, perf, commit=c6, extra_env=spy_env).returncode, 0)
            self.assertFalse(spy_log.exists(), "reporting workflow must never invoke benchmarks")

            # Seeded deviation: recording only the final passing records (omitting the failing run) must fail PERF-12.
            csv_path = perf / "reports/metrics/unpolar.csv"
            kept_rows = [r for r in rows if r["record_path"] != fail_mobile_path]
            with csv_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
                writer.writeheader()
                writer.writerows(kept_rows)
            omitted_fail = _run_make_check_perf_reports(repo, perf, commit=c6)
            self.assertNotEqual(omitted_fail.returncode, 0)
            self.assertIn(fail_mobile_path, omitted_fail.stdout)

    def test_b4_no_record_range_writes_single_no_record_row_and_passes(self) -> None:
        """@task-P03c @agent B4: Range adding no performance record produces one 'no record' row with reason and passes."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _init_fixture_unpolar(tmp_path)
            perf = _copy_perf_helpers(tmp_path)

            c1 = _commit_files(
                repo,
                {"docs/README.md": "# Docs only\n"},
                message="docs: add readme",
                date_iso="2026-12-17T08:00:00Z",
            )
            reason = "docs-only range with no device run"
            m_res = _run_perf_helper(
                perf,
                "report_metrics.py",
                [
                    "--repo",
                    "unpolar",
                    "--source",
                    str(repo),
                    "--reports-dir",
                    str(perf / "reports"),
                    "--no-record-reason",
                    reason,
                ],
                cwd=repo,
            )
            self.assertEqual(m_res.returncode, 0, m_res.stdout + m_res.stderr)
            rows = _read_csv(perf)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["record_path"], f"no record: {reason}")
            self.assertEqual(rows[0]["verdict"], "none")

            _write_report(
                perf_repo=perf,
                date_part="2026-12-17",
                range_from="root",
                range_to=c1,
                records_count=0,
                rows_count=1,
                path_body="None",
                changes_body=f"- `{c1[:7]}` docs: add readme (**[verified]** `{c1[:7]}`): no record measured it.",
            )
            ok = _run_make_check_perf_reports(repo, perf)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

    def test_b5_b6_uncited_record_and_token_cost_section_fail(self) -> None:
        """@task-P03c @agent B5 B6: Uncited perf-check record (caught by --source) and token-cost section each fail PERF-12."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _init_fixture_unpolar(tmp_path)
            perf = _copy_perf_helpers(tmp_path)

            c1 = _commit_files(
                repo,
                {"README.md": "# Base\n"},
                message="chore: base",
                date_iso="2026-12-17T08:00:00Z",
            )
            rec_a = "performance/measurements/2026-12-17-a.json"
            rec_uncited = "performance/measurements/2026-12-17-uncited.json"
            c2 = _commit_files(
                repo,
                {
                    rec_a: _p09_record(
                        measured_commit=c1,
                        device_class="floor-mobile",
                        outcome="pass",
                        values=[
                            {
                                "metric": "app_idle_memory_mib",
                                "statistic": "median",
                                "unit": "MiB",
                                "value": 17.0,
                                "command": "tools/repo perf-run --device floor-mobile --workload launch_idle",
                                "threshold_pct": 10.0,
                            }
                        ],
                    )
                },
                message="perf: add record A",
                date_iso="2026-12-17T08:10:00Z",
            )
            self.assertEqual(
                _run_perf_helper(
                    perf,
                    "report_metrics.py",
                    ["--repo", "unpolar", "--source", str(repo), "--reports-dir", str(perf / "reports")],
                    cwd=repo,
                ).returncode,
                0,
            )
            rows = _read_csv(perf)
            report_path = _write_report(
                perf_repo=perf,
                date_part="2026-12-17",
                range_from="root",
                range_to=c2,
                records_count=1,
                rows_count=1,
                path_body=f"- Baseline at `{c2[:7]}` (`{rows[0]['row_id']}`).",
                changes_body=(
                    f"- `{c1[:7]}` chore: base (**[verified]** `{c1[:7]}`): `{rows[0]['row_id']}`.\n"
                    f"- `{c2[:7]}` perf: add record A (**[verified]** `{c2[:7]}`): no record measured it."
                ),
            )
            self.assertEqual(_run_make_check_perf_reports(repo, perf).returncode, 0)

            # B6: adding a token-cost section fails naming the section.
            original_report = report_path.read_text(encoding="utf-8")
            report_path.write_text(original_report + "\n## Cost\n\n- Tokens: 12000\n", encoding="utf-8")
            bad_cost = _run_make_check_perf_reports(repo, perf)
            self.assertNotEqual(bad_cost.returncode, 0)
            self.assertIn("Cost", bad_cost.stdout)
            report_path.write_text(original_report, encoding="utf-8")

            # B5: add an uncited perf-check record in c2..c3 and write a 'no record' row omitting it.
            c3 = _commit_files(
                repo,
                {
                    rec_uncited: _p09_record(
                        measured_commit=c2,
                        device_class="floor-mobile",
                        outcome="pass",
                        values=[
                            {
                                "metric": "app_idle_memory_mib",
                                "statistic": "median",
                                "unit": "MiB",
                                "value": 17.2,
                                "command": "tools/repo perf-run --device floor-mobile --workload launch_idle",
                                "threshold_pct": 10.0,
                            }
                        ],
                    )
                },
                message="perf: add uncited record",
                date_iso="2026-12-17T08:20:00Z",
            )
            csv_path = perf / "reports/metrics/unpolar.csv"
            omitted_row = {col: "" for col in rows[0]}
            omitted_row.update(
                {
                    "row_id": f"unpolar:{c3[:7]}:1",
                    "range_from": c2,
                    "range_to": c3,
                    "author_date_utc": "2026-12-17T08:20:00Z",
                    "record_path": "no record: skipped record",
                    "direction": "none",
                    "threshold_pct": "none",
                    "outcome": "none",
                    "verdict": "none",
                }
            )
            with csv_path.open("a", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
                writer.writerow(omitted_row)
            _write_report(
                perf_repo=perf,
                date_part="2026-12-17",
                range_from=c2,
                range_to=c3,
                records_count=0,
                rows_count=1,
                path_body="None",
                changes_body=f"- `{c3[:7]}` perf: add uncited record (**[verified]** `{c3[:7]}`): no record measured it.",
            )
            # make check-perf-reports passes --source . and fails naming rec_uncited.
            with_source = _run_make_check_perf_reports(repo, perf)
            self.assertNotEqual(with_source.returncode, 0)
            self.assertIn(rec_uncited, with_source.stdout)

    def test_b7_three_commit_range_with_seeded_slowdown_hunk_cause_and_reproduce(self) -> None:
        """@task-P03c @agent B7: Three-commit range names all commits, verifies hunk, cause commit, cause Why, and seeded omission."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _init_fixture_unpolar(tmp_path)
            perf = _copy_perf_helpers(tmp_path)
            cmd = "tools/repo perf-run --device floor-mobile --workload launch_idle"
            base_rec = "performance/measurements/2026-12-17-base.json"
            reg_rec = "performance/measurements/2026-12-17-reg.json"

            c1 = _commit_files(
                repo,
                {
                    "platform/apple/ios/App/UnpolarIOSApp.swift": "struct UnpolarIOSApp {\n    init() {}\n}\n",
                    "Package.resolved": json.dumps(
                        {"version": 2, "pins": [{"identity": "decisionkit", "state": {"version": "1.0.0"}}]}
                    )
                    + "\n",
                },
                message="feat: initial app and DecisionKit 1.0.0",
                date_iso="2026-12-17T08:00:00Z",
            )
            c2 = _commit_files(
                repo,
                {
                    "platform/apple/ios/App/UnpolarIOSApp.swift": (
                        "struct UnpolarIOSApp {\n    init() {\n        Thread.sleep(forTimeInterval: 0.65)\n    }\n}\n"
                    ),
                    "Package.resolved": json.dumps(
                        {"version": 2, "pins": [{"identity": "decisionkit", "state": {"version": "1.1.0"}}]}
                    )
                    + "\n",
                    base_rec: _p09_record(
                        measured_commit=c1,
                        device_class="floor-mobile",
                        outcome="pass",
                        values=[
                            {
                                "metric": "app_launch_cold_ms",
                                "statistic": "median",
                                "unit": "ms",
                                "value": 2500.0,
                                "command": cmd,
                                "threshold_pct": 15.0,
                            }
                        ],
                    ),
                    reg_rec: _p09_record(
                        measured_commit="placeholder",
                        device_class="floor-mobile",
                        outcome="fail",
                        values=[
                            {
                                "metric": "app_launch_cold_ms",
                                "statistic": "median",
                                "unit": "ms",
                                "value": 3150.0,
                                "baseline_record": base_rec,
                                "baseline_value": 2500.0,
                                "command": cmd,
                                "threshold_pct": 15.0,
                                "outcome": "fail",
                            }
                        ],
                    ),
                },
                message="feat: seed launch slowdown and bump DecisionKit to 1.1.0",
                date_iso="2026-12-17T08:10:00Z",
            )
            cause_summary = "Thread.sleep(forTimeInterval: 0.65) added to UnpolarIOSApp.init()"
            reg_record_json = _p09_record(
                measured_commit=c2,
                device_class="floor-mobile",
                outcome="fail",
                cause={"attributed_commit": c2, "summary": cause_summary},
                values=[
                    {
                        "metric": "app_launch_cold_ms",
                        "statistic": "median",
                        "unit": "ms",
                        "value": 3150.0,
                        "baseline_record": base_rec,
                        "baseline_value": 2500.0,
                        "command": cmd,
                        "threshold_pct": 15.0,
                        "outcome": "fail",
                    }
                ],
            )
            c3 = _commit_files(
                repo,
                {"docs/note.md": "# Follow-up note\n", reg_rec: reg_record_json},
                message="docs: record regression attribution note",
                date_iso="2026-12-17T08:20:00Z",
            )

            facts_res = _run_perf_helper(
                perf,
                "report_facts.py",
                ["--repo", "unpolar", "--source", str(repo), "--reports-dir", str(perf / "reports")],
                cwd=repo,
            )
            self.assertEqual(facts_res.returncode, 0, facts_res.stderr)
            facts = json.loads(facts_res.stdout)
            self.assertEqual(len(facts["commits"]), 3)
            self.assertTrue(
                any(m["name"] == "decisionkit" and m["from_ref"] == "1.0.0" and m["to_ref"] == "1.1.0" for m in facts["pin_moves"]),
                facts["pin_moves"],
            )

            self.assertEqual(
                _run_perf_helper(
                    perf,
                    "report_metrics.py",
                    ["--repo", "unpolar", "--source", str(repo), "--reports-dir", str(perf / "reports")],
                    cwd=repo,
                ).returncode,
                0,
            )
            rows = _read_csv(perf)
            reg_row = next(r for r in rows if r["verdict"] == "regression")
            diff_lines = _git(repo, "show", c2, "--", "platform/apple/ios/App/UnpolarIOSApp.swift").stdout.splitlines()
            hunk_start = next(i for i, ln in enumerate(diff_lines) if ln.startswith("@@"))
            hunk_lines = diff_lines[hunk_start : hunk_start + 15]

            report_path = _write_report(
                perf_repo=perf,
                date_part="2026-12-17",
                range_from="root",
                range_to=c3,
                records_count=2,
                rows_count=2,
                path_body=(
                    f"- Moved `DecisionKit` pin `1.0.0 -> 1.1.0` at `{c2[:7]}`.\n"
                    f"- Cold launch regressed +26.0% at `{c2[:7]}` (`{reg_row['row_id']}`)."
                ),
                changes_body=(
                    f"- `{c1[:7]}` feat: initial app and DecisionKit 1.0.0 (**[verified]** `{c1[:7]}`): `{rows[0]['row_id']}`.\n"
                    f"- `{c2[:7]}` feat: seed launch slowdown and bump DecisionKit to 1.1.0 (**[verified]** `{c2[:7]}`): `{reg_row['row_id']}`.\n"
                    f"- `{c3[:7]}` docs: record regression attribution note (**[verified]** `{c3[:7]}`): no record measured it."
                ),
                regressions_body=(
                    "### Seeded launch slowdown\n\n"
                    f"- Rows: `{reg_row['row_id']}`\n"
                    f"- Commits: `{c2[:7]}` (**[verified]** via `cause`; DecisionKit `1.0.0` -> `1.1.0`)\n"
                    f"- Why: **[verified]** {cause_summary}.\n"
                    f"- Reproduce: `git checkout {c1[:7]} && {cmd}`; `git checkout {c2[:7]} && {cmd}`; "
                    f"`git checkout {c2[:7]}^ && {cmd}`\n\n"
                    f"Source: git show {c2[:7]} -- platform/apple/ios/App/UnpolarIOSApp.swift\n"
                    "```diff\n"
                    + "\n".join(hunk_lines)
                    + "\n```"
                ),
                failed_body=f"- `{reg_row['row_id']}` (`{reg_rec}`): outcome `fail`.",
            )
            ok = _run_make_check_perf_reports(repo, perf)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

            # Verify attribution matches the record's cause (and mismatches are rejected).
            report_text = report_path.read_text(encoding="utf-8")
            parsed_record = json.loads(reg_record_json)
            _assert_writeup_matches_record_cause(report_text, parsed_record)
            with self.assertRaises(AssertionError):
                _assert_writeup_matches_record_cause(
                    report_text.replace(cause_summary, "network jitter on device"), parsed_record
                )
            with self.assertRaises(AssertionError):
                _assert_writeup_matches_record_cause(
                    report_text.replace(f"- Commits: `{c2[:7]}`", f"- Commits: `{c1[:7]}`"), parsed_record
                )

            # Seeded deviation: naming only commits measured by a record (dropping c3 from ## Changes) must fail.
            broken = report_text.replace(
                f"- `{c3[:7]}` docs: record regression attribution note (**[verified]** `{c3[:7]}`): no record measured it.\n",
                "",
            )
            report_path.write_text(broken, encoding="utf-8")
            missing_commit = _run_make_check_perf_reports(repo, perf)
            self.assertNotEqual(missing_commit.returncode, 0)
            self.assertIn(c3[:7], missing_commit.stdout)

    def test_a3_fresh_session_discovery_links_and_frontmatter(self) -> None:
        """@task-P03c @agent A3: perf-report is discoverable via .agents/skills and .claude/skills with valid frontmatter."""
        agents_skill = REPO_ROOT / SKILL_MD_REL
        claude_skill = REPO_ROOT / ".claude/skills/perf-report/SKILL.md"
        self.assertTrue(agents_skill.is_file())
        self.assertTrue(claude_skill.is_file())
        self.assertEqual(claude_skill.resolve(), agents_skill.resolve())
        lines = agents_skill.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "---")
        self.assertTrue(any(ln.strip() == "name: perf-report" for ln in lines[1:10]))
        self.assertTrue(any(ln.startswith("description:") for ln in lines[1:10]))


if __name__ == "__main__":
    unittest.main()
