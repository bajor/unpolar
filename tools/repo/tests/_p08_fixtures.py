"""Shared fixture builders for P08 behavioral coverage tests (kept under SIZE-01 limit)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from tools.repo.skills_sync import SKILLS_LOCK_FILENAME
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.tests.test_p07_component_changelogs import (
    _init_p07_fixture_repo,
    _minimal_changelog,
)

SCENARIO_SKILL_DIR = ".agents/skills/scenario-coverage"
SCENARIO_SKILL_REL = f"{SCENARIO_SKILL_DIR}/SKILL.md"


def _init_p08_fixture_repo(tmp_dir: Path, *, with_hooks: bool = False) -> tuple[Path, str]:
    """Create a clean P08 fixture repository with changelogs, scenario-coverage skill, and origin/main."""
    repo, _ = _init_p07_fixture_repo(tmp_dir, with_hooks=with_hooks)
    skill_src = REPO_ROOT / SCENARIO_SKILL_DIR
    skill_dst = repo / SCENARIO_SKILL_DIR
    added: list[str] = []
    if skill_src.is_dir() and not skill_dst.exists():
        shutil.copytree(skill_src, skill_dst)
        lock_path = repo / SKILLS_LOCK_FILENAME
        lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
        local_skills = list(lock_data.get("local_skills", []))
        if SCENARIO_SKILL_DIR not in local_skills:
            local_skills.append(SCENARIO_SKILL_DIR)
        lock_data["local_skills"] = sorted(local_skills)
        lock_path.write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")
        added.extend([SCENARIO_SKILL_REL, SKILLS_LOCK_FILENAME])

    # _init_p07_fixture_repo replaces every module CHANGELOG.md with an empty stub; drop live
    # TypeScript *.test.ts specs (keeping test/fixtures/ required by SITE-01) so real
    # @entry-* tags do not leak into isolated P08 fixtures.
    for live_test_rel in (
        "platform/web-extension/test",
        "features/content-filtering/ts/test",
        "shared/contracts/ts/test",
    ):
        live_tests_dir = repo / live_test_rel
        if live_tests_dir.is_dir():
            for spec_file in sorted(live_tests_dir.glob("*.test.ts")):
                spec_file.unlink()
            _git(repo, "add", "-u", live_test_rel)

    (repo / "tools/repo/tests/test_fixture_ownership.py").write_text(
        "import unittest\n"
        "from pathlib import Path\n\n"
        "from tools.repo.ownership import check_ownership\n\n\n"
        "class FixtureOwnershipTest(unittest.TestCase):\n"
        "    def test_clean_tree(self) -> None:\n"
        '        """@task-P02 baseline ownership test."""\n'
        "        self.assertEqual(check_ownership(Path(__file__).resolve().parents[3])[0], [])\n",
        encoding="utf-8",
    )
    added.append("tools/repo/tests/test_fixture_ownership.py")
    _git(repo, "add", *added)
    commit = _git(repo, "commit", "-m", "chore: seed P08 fixture baseline")
    assert commit.returncode == 0, commit.stderr
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert _git(repo, "update-ref", "refs/remotes/origin/main", base_sha).returncode == 0
    return repo, base_sha


def _write_consent_entry(repo: Path, entry_id: str, summary: str = "Add consent behavior.") -> None:
    (repo / "features/consent/CHANGELOG.md").write_text(
        _minimal_changelog("consent", f"\n### Added\n\n- [{entry_id}] (cap-consent) {summary}\n"),
        encoding="utf-8",
    )


def _run_cli_coverage(
    repo: Path,
    *extra_args: str,
) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, "-m", "tools.repo", "--root", str(repo), "check-behavioral-coverage", *extra_args]
    return subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=False,
    )


def _commit_all(repo: Path, message: str) -> str:
    assert _git(repo, "add", ".").returncode == 0
    proc = _git(repo, "commit", "-m", message)
    assert proc.returncode == 0, proc.stderr
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _create_pinned_inference_repo(
    tmp_path: Path,
    fixture: Path,
    test_rel: str,
    swift_src: str,
    *,
    commit_msg: str = "test: pinned swift test",
    include_version: bool = False,
) -> Path:
    """Create a disposable pinned unpolar-inference git repo and write fixture Package.resolved."""
    pinned_repo = tmp_path / "unpolar-inference"
    pinned_repo.mkdir()
    _git(pinned_repo, "init", "-b", "main")
    _git(pinned_repo, "config", "user.name", "Fixture User")
    _git(pinned_repo, "config", "user.email", "fixture@unpolar.invalid")
    target = pinned_repo / test_rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(swift_src, encoding="utf-8")
    rev = _commit_all(pinned_repo, commit_msg)
    pin_doc: dict[str, object] = {
        "pins": [{"identity": "unpolar-inference", "location": str(pinned_repo), "state": {"revision": rev}}]
    }
    if include_version:
        pin_doc["version"] = 2
    (fixture / "Package.resolved").write_text(json.dumps(pin_doc), encoding="utf-8")
    return pinned_repo


def _write_vitest_disambiguation_json(root: Path, test_rel: str) -> Path:
    """Write a Vitest JSON report with two identically titled tests under Alpha and Beta suites."""
    vitest_json = root / "vitest.json"
    payload = {
        "testResults": [
            {
                "name": str((root / test_rel).resolve()),
                "assertionResults": [
                    {
                        "title": "@task-P08 shared title",
                        "ancestorTitles": ["Alpha"],
                        "status": "passed",
                        "failureMessages": [],
                    },
                    {
                        "title": "@task-P08 shared title",
                        "ancestorTitles": ["Beta"],
                        "status": "failed",
                        "failureMessages": ["beta boom"],
                    },
                ],
            }
        ]
    }
    vitest_json.write_text(json.dumps(payload), encoding="utf-8")
    return vitest_json
