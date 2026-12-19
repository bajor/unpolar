"""Native behavioral and architecture tests for P03d (B1-B2, A1, @task-P03d)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tools.repo.policy import load_verification_skill_patterns, match_protected_paths
from tools.repo.skills_sync import (
    check_skill_links,
    check_skills,
    is_executable_file,
    load_skills_lock,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

SKILL_REL_DIR = ".agents/skills/verify-performance-sync"
SKILL_MD_REL = f"{SKILL_REL_DIR}/SKILL.md"
SCRIPT_PATH = REPO_ROOT / SKILL_REL_DIR / "scripts/verify_performance_sync.py"
BUDGETS_EXAMPLE_PATH = REPO_ROOT / "docs/architecture/specs/budgets.example.yaml"
BUDGET_CITED_DOCS: tuple[str, ...] = (
    "docs/architecture/measurements/2026-11-11-extension-model-load/index.md",
    "docs/architecture/measurements/2026-11-24-decision-runtime-spike/index.md",
    "docs/architecture/measurements/2026-11-27-floor-iphone/index.md",
    "docs/architecture/measurements/2026-12-09-review-measurements/index.md",
    "docs/architecture/adr/0057-five-seconds-per-post.md",
)


def _init_git_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.name", "Fixture User")
    _git(path, "config", "user.email", "fixture@unpolar.invalid")


def _commit_all(repo: Path, message: str) -> str:
    add = _git(repo, "add", "-A")
    assert add.returncode == 0, add.stderr
    commit = _git(repo, "commit", "-m", message)
    assert commit.returncode == 0, commit.stderr
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _create_product_fixture(tmp_dir: Path, *, with_budgets: bool = False) -> Path:
    """Create a minimal disposable github.com/bajor/unpolar fixture repo."""
    repo = tmp_dir / "unpolar-fixture"
    _init_git_repo(repo)
    shutil.copy2(REPO_ROOT / "modules.yaml", repo / "modules.yaml")
    for rel in BUDGET_CITED_DOCS:
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text("# Fixture source\n", encoding="utf-8")
    if with_budgets:
        (repo / "perf").mkdir(parents=True, exist_ok=True)
        shutil.copy2(BUDGETS_EXAMPLE_PATH, repo / "perf/budgets.yaml")
    _commit_all(repo, "chore: init product fixture")
    return repo


def _write_perf_html_fixtures(perf: Path) -> None:
    (perf / "src/kontekst.html").write_text(
        "<p>1&#8239;200 znakow i 2&#8239;400 B, do 3 pytan na iOS i do 9 na Mac.</p>\n",
        encoding="utf-8",
    )
    (perf / "src/inne.html").write_text("<p>Okno 1200 znakow / 2400 B.</p>\n", encoding="utf-8")
    (perf / "src/pytania.html").write_text(
        "<p>Limit do 3 pytan na iOS/iPadOS oraz do 9 na macOS.</p>\n", encoding="utf-8"
    )
    (perf / "src/czas.html").write_text(
        "<p>Cel 5&#8239;000&#8239;ms na post przy do 3 / do 9 pytan.</p>\n", encoding="utf-8"
    )


def _create_perf_fixture(
    tmp_dir: Path,
    *,
    unpolar_commit: str | None = None,
    mobile_mem_limit: int = 124,
) -> Path:
    """Create a self-contained disposable github.com/bajor/unpolar-performance fixture."""
    perf = tmp_dir / "unpolar-performance"
    _init_git_repo(perf)
    for sub in ("data", "scripts", "src"):
        (perf / sub).mkdir()
    meta: dict[str, Any] = {
        "as_of": "2026-12-11",
        "source_commit": "deadbeef1234",
        "source_commits": {"unpolar": unpolar_commit} if unpolar_commit is not None else {},
    }
    rows = [
        {"title": "iPad Air M3, handler Safari", "limit": {"value": mobile_mem_limit}},
        {"title": "Mac M4, stock pico", "limit": {"value": 730}},
    ]
    (perf / "data/meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (perf / "data/charts.json").write_text(
        json.dumps({"mem-budgets": {"rows": rows}}, indent=2) + "\n", encoding="utf-8"
    )
    (perf / "scripts/build.py").write_text("#!/usr/bin/env python3\n", encoding="utf-8")
    (perf / "scripts/check_site.py").write_text("#!/usr/bin/env python3\n", encoding="utf-8")
    (perf / "Makefile").write_text(".PHONY: check\ncheck:\n\t@echo ok\n", encoding="utf-8")
    _write_perf_html_fixtures(perf)
    _commit_all(perf, "chore: init perf fixture")
    return perf


def _run_verifier(
    command: str,
    *,
    repo_root: Path,
    perf_root: Path,
    branch_safe: bool = False,
    evidence_dir: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    cmd = [
        sys.executable,
        str(SCRIPT_PATH),
        command,
        "--repo-root",
        str(repo_root),
        "--perf-root",
        str(perf_root),
    ]
    if branch_safe:
        cmd.append("--branch-safe")
    if evidence_dir is not None:
        cmd.extend(["--evidence-dir", str(evidence_dir)])
    return subprocess.run(cmd, cwd=repo_root, capture_output=True, text=True, env=_clean_env(), check=False)


class P03dPerformanceSyncSkillTests(unittest.TestCase):
    """@task-P03d behavioral (B1-B2), architecture (A1), and CLI contract tests."""

    def test_b1_not_yet_initialized_repo_passes_with_evidence(self) -> None:
        """@task-P03d B1: Given pre-018/P09 clean repo, when running all, then exit 0, PASS, and write evidence."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None)
            evidence_dir = tmp_path / "proof"

            res = _run_verifier("all", repo_root=repo, perf_root=perf, evidence_dir=evidence_dir)
            self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
            self.assertIn("not-yet-initialized", res.stdout)
            self.assertIn("Overall: PASS (total_errors=0)", res.stdout)
            report = json.loads((evidence_dir / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["total_errors"], 0)
            self.assertTrue((evidence_dir / "summary.md").is_file())

    def test_b1_synced_source_commits_unpolar_passes(self) -> None:
        """@task-P03d B1: Given budgets.yaml synced via source_commits.unpolar (ignoring arch source_commit), when running all, then PASS."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=True)
            head_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            perf = _create_perf_fixture(tmp_path, unpolar_commit=head_sha)

            res = _run_verifier("all", repo_root=repo, perf_root=perf)
            self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
            self.assertIn("Overall: PASS (total_errors=0)", res.stdout)

    def test_b2_uncommitted_budgets_edit_fails(self) -> None:
        """@task-P03d B2: Given uncommitted perf/budgets.yaml edit, when running all, then FAIL naming file and refresh-limits."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None)
            (repo / "perf").mkdir(exist_ok=True)
            shutil.copy2(BUDGETS_EXAMPLE_PATH, repo / "perf/budgets.yaml")

            res = _run_verifier("all", repo_root=repo, perf_root=perf)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("perf/budgets.yaml", res.stdout)
            self.assertIn("refresh-limits", res.stdout)

    def test_b2_unpushed_budgets_commit_fails(self) -> None:
        """@task-P03d B2: Given committed perf/budgets.yaml edit after source_commits.unpolar, when running all, then FAIL naming file and refresh-limits."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=True)
            base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            perf = _create_perf_fixture(tmp_path, unpolar_commit=base_sha)
            budgets_file = repo / "perf/budgets.yaml"
            budgets_file.write_text(budgets_file.read_text(encoding="utf-8") + "\n# drift\n", encoding="utf-8")
            _commit_all(repo, "perf: edit budgets without syncing perf site")

            res = _run_verifier("all", repo_root=repo, perf_root=perf)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("perf/budgets.yaml", res.stdout)
            self.assertIn("refresh-limits", res.stdout)

    def test_unseeded_main_falls_back_to_parity_when_aligned(self) -> None:
        """@task-P03d Deliver #1: Given unseeded source_commits.unpolar on main without origin/main, aligned parity passes without deadlocking."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=True)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None, mobile_mem_limit=124)

            res = _run_verifier("all", repo_root=repo, perf_root=perf)
            self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
            self.assertIn("Overall: PASS (total_errors=0)", res.stdout)

    def test_b2_unseeded_unpushed_commit_ahead_of_origin_main_fails(self) -> None:
        """@task-P03d B2: Given unseeded source_commits and reachable origin/main, an unpushed budgets.yaml commit fails naming file and refresh-limits."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            self.assertEqual(_git(repo, "update-ref", "refs/remotes/origin/main", base_sha).returncode, 0)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None)

            (repo / "perf").mkdir(exist_ok=True)
            shutil.copy2(BUDGETS_EXAMPLE_PATH, repo / "perf/budgets.yaml")
            _commit_all(repo, "perf: add budgets.yaml ahead of origin/main")

            res = _run_verifier("all", repo_root=repo, perf_root=perf)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("perf/budgets.yaml", res.stdout)
            self.assertIn("refresh-limits", res.stdout)

    def test_unseeded_non_ancestor_origin_main_skips_diff_without_deadlock(self) -> None:
        """@task-P03d Deliver #1: Given unseeded source_commits and a non-ancestor origin/main ref, detect exits 0 without deadlocking."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=True)
            self.assertEqual(_git(repo, "checkout", "--orphan", "unrelated-remote").returncode, 0)
            self.assertEqual(_git(repo, "rm", "-rf", ".").returncode, 0)
            (repo / "README.md").write_text("# Orphan\n", encoding="utf-8")
            orphan_sha = _commit_all(repo, "chore: orphan remote base")
            self.assertEqual(_git(repo, "checkout", "main").returncode, 0)
            self.assertEqual(_git(repo, "update-ref", "refs/remotes/origin/main", orphan_sha).returncode, 0)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None)

            res = _run_verifier("detect", repo_root=repo, perf_root=perf)
            self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
            self.assertIn("Overall: PASS (total_errors=0)", res.stdout)

    def test_b2_stale_perf_site_fails_parity(self) -> None:
        """@task-P03d B2: Given stale unpolar-performance budget cap, when running all on main, then FAIL naming charts.json and refresh-limits."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=True)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None, mobile_mem_limit=120)

            res = _run_verifier("all", repo_root=repo, perf_root=perf)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("charts.json", res.stdout)
            self.assertIn("refresh-limits", res.stdout)

    def test_detect_filters_decision_kit_pin_moves(self) -> None:
        """@task-P03d Deliver #1: Package.resolved triggers detect only when the DecisionKit pin changes."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None)
            pkg = repo / "Package.resolved"

            pkg.write_text(json.dumps({"version": 2, "pins": [{"identity": "swift-log"}]}) + "\n", encoding="utf-8")
            self.assertEqual(_run_verifier("detect", repo_root=repo, perf_root=perf).returncode, 0)

            dk = {
                "version": 2,
                "pins": [{"identity": "decisionkit", "location": "https://github.com/bajor/unpolar-inference"}],
            }
            pkg.write_text(json.dumps(dk) + "\n", encoding="utf-8")
            dirty = _run_verifier("detect", repo_root=repo, perf_root=perf)
            self.assertNotEqual(dirty.returncode, 0, dirty.stdout)
            self.assertIn("Package.resolved", dirty.stdout)

    def test_detect_filters_sites_pin_moves(self) -> None:
        """@task-P03d Deliver #1: pnpm-lock.yaml triggers detect only when the @unpolar/sites pin changes."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None)
            lock = repo / "pnpm-lock.yaml"

            lock.write_text("packages:\n  vitest@1.0.0:\n    resolution: {}\n", encoding="utf-8")
            self.assertEqual(_run_verifier("detect", repo_root=repo, perf_root=perf).returncode, 0)

            lock.write_text("packages:\n  '@unpolar/sites@1.0.0':\n    resolution: {}\n", encoding="utf-8")
            dirty = _run_verifier("detect", repo_root=repo, perf_root=perf)
            self.assertNotEqual(dirty.returncode, 0, dirty.stdout)
            self.assertIn("pnpm-lock.yaml", dirty.stdout)

    def test_detect_filters_device_perf_hot_paths(self) -> None:
        """@task-P03d Deliver #1: modules.yaml device_perf Swift/TS hot paths trigger detect while non-perf and test files do not."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None)

            (repo / "features/consent").mkdir(parents=True, exist_ok=True)
            (repo / "features/consent/ConsentView.swift").write_text("struct ConsentView {}\n", encoding="utf-8")
            (repo / "features/content-filtering/Tests").mkdir(parents=True, exist_ok=True)
            (repo / "features/content-filtering/Tests/FilterGateTests.swift").write_text(
                "struct T {}\n", encoding="utf-8"
            )
            self.assertEqual(_run_verifier("detect", repo_root=repo, perf_root=perf).returncode, 0)

            (repo / "features/content-filtering/FilterGate.swift").write_text(
                "struct FilterGate {}\n", encoding="utf-8"
            )
            dirty = _run_verifier("detect", repo_root=repo, perf_root=perf)
            self.assertNotEqual(dirty.returncode, 0, dirty.stdout)
            self.assertIn("features/content-filtering/FilterGate.swift", dirty.stdout)
            self.assertNotIn("ConsentView.swift", dirty.stdout)
            self.assertNotIn("FilterGateTests.swift", dirty.stdout)

    def test_branch_safe_defers_watched_sync_on_feature_branch(self) -> None:
        """@task-P03d Deliver #1: --branch-safe defers watched sync and dirty sibling warnings on feature branches while strict mode fails."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            perf = _create_perf_fixture(tmp_path, unpolar_commit=base_sha)

            self.assertEqual(_git(repo, "checkout", "-b", "r1/feature-perf").returncode, 0)
            (repo / "perf").mkdir(exist_ok=True)
            shutil.copy2(BUDGETS_EXAMPLE_PATH, repo / "perf/budgets.yaml")
            (perf / "src/dirty.tmp").write_text("wip\n", encoding="utf-8")

            safe = _run_verifier("all", repo_root=repo, perf_root=perf, branch_safe=True)
            self.assertEqual(safe.returncode, 0, f"{safe.stdout}\n{safe.stderr}")
            self.assertIn("[site] WARN:", safe.stdout)
            self.assertIn("Overall: PASS (total_errors=0)", safe.stdout)

            strict = _run_verifier("all", repo_root=repo, perf_root=perf, branch_safe=False)
            self.assertNotEqual(strict.returncode, 0, strict.stdout)

    def test_branch_safe_enforces_source_commits_ancestry(self) -> None:
        """@task-P03d Deliver #1: --branch-safe still rejects unresolvable source_commits.unpolar on feature branches."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            perf = _create_perf_fixture(tmp_path, unpolar_commit="f" * 40)
            self.assertEqual(_git(repo, "checkout", "-b", "r1/feature-perf").returncode, 0)

            res = _run_verifier("detect", repo_root=repo, perf_root=perf, branch_safe=True)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("does not resolve", res.stdout)

    def test_a1_skill_registered_in_verification_skills(self) -> None:
        """@task-P03d A1: SKILL.md is protected by verification_skills in tools/repo/protected-paths.yaml (SKL-02/POL-01)."""
        patterns, errors = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(match_protected_paths([SKILL_MD_REL], patterns), [SKILL_MD_REL])

    def test_skill_registered_in_local_skills_lock(self) -> None:
        """@task-P03d Deliver #2: skill directory is declared in skills.lock.json local_skills and passes SKL-01/GEN-01."""
        lock_data, lock_errors = load_skills_lock(REPO_ROOT)
        self.assertEqual(lock_errors, [])
        assert lock_data is not None
        self.assertIn(SKILL_REL_DIR, lock_data.get("local_skills", []))
        self.assertEqual(check_skills(REPO_ROOT)[0], [])
        self.assertEqual(check_skill_links(REPO_ROOT)[0], [])

    def test_skill_follows_create_verification_skill_layout(self) -> None:
        """@task-P03d Deliver #1: skill ships executable script, 6 SKILL.md sections, and 4-H2 features/*.md."""
        self.assertTrue(is_executable_file(SCRIPT_PATH))
        skill_text = (REPO_ROOT / SKILL_MD_REL).read_text(encoding="utf-8")
        for section in ("## Launch", "## Doctor", "## Drive", "## Evidence", "## Cleanup", "## Helpers"):
            self.assertIn(section, skill_text)

        features_dir = REPO_ROOT / SKILL_REL_DIR / "features"
        feature_docs = [p for p in sorted(features_dir.glob("*.md")) if p.name != "README.md"]
        self.assertGreaterEqual(len(feature_docs), 3)
        for doc_path in feature_docs:
            text = doc_path.read_text(encoding="utf-8")
            for heading in (
                "## Sub-features",
                "## How to get to it (user POV)",
                "## Driving it with",
                "## Gotchas",
            ):
                self.assertIn(heading, text, f"{doc_path.name} missing {heading}")

    def test_agents_md_mandates_verify_performance_sync(self) -> None:
        """@task-P03d Deliver #3: root AGENTS.md mandates running verify-performance-sync before pushing."""
        agents_text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(".agents/skills/verify-performance-sync/SKILL.md", agents_text)
        self.assertIn("--branch-safe", agents_text)
        self.assertIn("refresh-limits", agents_text)


if __name__ == "__main__":
    unittest.main()
