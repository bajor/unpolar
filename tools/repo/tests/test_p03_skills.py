"""Native behavioral and architecture tests for P03 (B1-B3, A1-A3, @task-P03)."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.repo.policy import run_policy_gate
from tools.repo.skills_sync import (
    DEFAULT_DESTINATION,
    DEFAULT_NOTICES_DESTINATION,
    DEFAULT_R1_SKILLS,
    SKILLS_LOCK_FILENAME,
    check_skill_links,
    check_skills,
    expected_skill_links,
    is_canonical_skills_repository,
    is_executable_file,
    load_skills_lock,
    sync_skill_links,
    sync_skills,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, SHA40_RE, _clean_env, _git
from tools.repo.tests.test_p02_component_layout import _init_p02_fixture_repo


def _run_make_check_fast(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", "check-fast"],
        cwd=repo,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )


def _add_component_skill_fixture(repo: Path, component_rel: str = "features/consent") -> Path:
    """Create a component-scoped .agents/skills/ fixture and generate its discovery link."""
    skill_dir = repo / component_rel / ".agents/skills/fixture-probe"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: fixture-probe\ndescription: Fixture component skill.\n---\n# Probe\n",
        encoding="utf-8",
    )
    errors, _ = sync_skill_links(repo)
    assert errors == [], errors
    _git(repo, "add", f"{component_rel}/.agents", f"{component_rel}/.claude")
    commit = _git(repo, "commit", "-m", "test: add component skill fixture")
    assert commit.returncode == 0, commit.stderr
    return repo / component_rel / ".claude/skills"


class P03SkillsLockAndDiscoveryTests(unittest.TestCase):
    """@task-P03 behavioral (B1-B3), architecture (A1-A3), and review regression verification."""

    def test_b1_one_byte_edit_fails_make_check_fast(self) -> None:
        """@task-P03 B1: one-byte edit in simplicity-and-reuse fails make check-fast naming skill and file."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            baseline = _run_make_check_fast(fixture)
            self.assertEqual(
                baseline.returncode,
                0,
                f"Baseline fixture failed make check-fast:\n{baseline.stdout}\n{baseline.stderr}",
            )

            target = fixture / DEFAULT_DESTINATION / "simplicity-and-reuse" / "SKILL.md"
            target.write_bytes(target.read_bytes() + b" ")

            proc = _run_make_check_fast(fixture)
            combined = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotEqual(proc.returncode, 0, "make check-fast allowed one-byte skill edit")
            self.assertIn("SKL-01", combined)
            self.assertIn("simplicity-and-reuse", combined)
            self.assertIn("SKILL.md", combined)

    def test_b1_one_byte_edit_fails_staged_skl_01(self) -> None:
        """@task-P03 B1: staged one-byte edit in simplicity-and-reuse fails SKL-01 naming skill and file."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            target = fixture / DEFAULT_DESTINATION / "simplicity-and-reuse" / "SKILL.md"
            target.write_bytes(target.read_bytes() + b" ")
            _git(fixture, "add", str(target.relative_to(fixture)))

            staged_errors, _ = check_skills(fixture, staged=True)
            joined = "\n".join(staged_errors)
            self.assertTrue(staged_errors, "staged SKL-01 allowed one-byte skill edit")
            self.assertIn("SKL-01", joined)
            self.assertIn("simplicity-and-reuse", joined)
            self.assertIn("SKILL.md", joined)

    def test_b2_policy_gate_reports_skills_lock_as_protected(self) -> None:
        """@task-P03 B2: fixture diff changing skills.lock.json triggers protected-path approval."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            lock_path = fixture / SKILLS_LOCK_FILENAME
            lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
            lock_data["source"]["commit"] = "c" * 40
            lock_path.write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")
            _git(fixture, "add", SKILLS_LOCK_FILENAME)
            commit = _git(fixture, "commit", "-m", "test: bump skills.lock.json")
            self.assertEqual(commit.returncode, 0, commit.stderr)

            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual(code, 0, errors)
            self.assertEqual(errors, [])
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={SKILLS_LOCK_FILENAME}", rendered)

    def test_b3_removed_discovery_links_fail_make_check_fast(self) -> None:
        """@task-P03 B3: removing root and component discovery links fails make check-fast naming each link."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            _add_component_skill_fixture(fixture)
            baseline = _run_make_check_fast(fixture)
            self.assertEqual(
                baseline.returncode,
                0,
                f"Baseline fixture failed make check-fast:\n{baseline.stdout}\n{baseline.stderr}",
            )

            removed_links = (".claude/skills", "features/consent/.claude/skills")
            for rel in removed_links:
                (fixture / rel).unlink()

            proc = _run_make_check_fast(fixture)
            combined = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotEqual(proc.returncode, 0, "make check-fast allowed removed discovery links")
            self.assertIn("GEN-01", combined)
            for rel in removed_links:
                self.assertIn(rel, combined)

    def test_b3_removed_discovery_links_fail_staged_gen_01(self) -> None:
        """@task-P03 B3: removing root and component links from git index fails staged GEN-01 naming each link."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            _add_component_skill_fixture(fixture)
            removed_links = (".claude/skills", "features/consent/.claude/skills")
            _git(fixture, "rm", "--cached", *removed_links)

            staged_errors, _ = check_skill_links(fixture, staged=True)
            joined = "\n".join(staged_errors)
            self.assertIn("GEN-01", joined)
            for rel in removed_links:
                self.assertIn(rel, joined)

    def test_a1_regenerating_discovery_links_is_idempotent(self) -> None:
        """@task-P03 A1: regenerating discovery links on an unchanged tree produces zero changes."""
        errors, changed = sync_skill_links(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(changed, 0)

    def test_a1_stale_discovery_link_target_fails_gen_01(self) -> None:
        """@task-P03 A1: hand-edited discovery link target fails GEN-01 and is repaired by regeneration."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            stale_link = _add_component_skill_fixture(fixture)
            stale_link.unlink()
            os.symlink("../.agents/wrong-target", stale_link)

            check_errors, _ = check_skill_links(fixture)
            joined = "\n".join(check_errors)
            self.assertIn("GEN-01", joined)
            self.assertIn("features/consent/.claude/skills", joined)

            regen_errors, regen_changed = sync_skill_links(fixture)
            self.assertEqual(regen_errors, [])
            self.assertEqual(regen_changed, 1)
            self.assertEqual(check_skill_links(fixture)[0], [])

    def test_a2_discovery_links_resolve_to_existing_agents_skills_without_second_copy(self) -> None:
        """@task-P03 A2: every active discovery link resolves strictly to an existing .agents/skills dir."""
        expected, exp_errors = expected_skill_links(REPO_ROOT)
        self.assertEqual(exp_errors, [])
        self.assertIn(".claude/skills", expected)

        for link_rel, target in expected.items():
            link_path = REPO_ROOT / link_rel
            expected_dir = (link_path.parent / target).resolve(strict=True)
            with self.subTest(link=link_rel):
                self.assertTrue(link_path.is_symlink())
                self.assertEqual(os.readlink(link_path), target)
                self.assertTrue(link_path.is_dir(), f"Dangling link: {link_rel}")
                self.assertEqual(link_path.resolve(strict=True), expected_dir)

        real_claude_copies = [
            p.relative_to(REPO_ROOT).as_posix()
            for p in (REPO_ROOT / ".claude").rglob("SKILL.md")
        ]
        self.assertEqual(real_claude_copies, [], f"Duplicate skill copies under .claude/: {real_claude_copies}")

    def test_a3_imported_architecture_documents_component_agents_skills(self) -> None:
        """@task-P03 A3: synced docs/architecture/21-skills.md documents component-scoped .agents/skills/."""
        doc = (REPO_ROOT / "docs/architecture/21-skills.md").read_text(encoding="utf-8")
        self.assertIn("application-specific skill", doc)
        self.assertIn("a component's", doc)
        self.assertIn(".agents/skills/", doc)
        self.assertIn("platform/apple/{ios,macos}/.agents/skills/", doc)

    def test_r1_lock_matches_example_skill_set_and_passes_skl_01(self) -> None:
        """@task-P03 regression: R1 skills.lock.json matches example active set and passes SKL-01."""
        lock_data, errors = load_skills_lock(REPO_ROOT)
        self.assertEqual(errors, [])
        assert lock_data is not None
        self.assertRegex(lock_data["source"]["commit"], SHA40_RE)

        example = json.loads(
            (REPO_ROOT / "docs/architecture/specs/skills.lock.example.json").read_text(encoding="utf-8")
        )
        self.assertEqual(sorted(lock_data["skills"].keys()), sorted(example["skills"].keys()))
        self.assertEqual(sorted(lock_data["skills"].keys()), list(DEFAULT_R1_SKILLS))

        skl_errors, stats = check_skills(REPO_ROOT)
        self.assertEqual(skl_errors, [])
        self.assertEqual(stats["skills"], len(DEFAULT_R1_SKILLS))

    def test_vendored_skills_preserve_upstream_licenses_and_exec_bits(self) -> None:
        """@task-P03 regression: vendored copies preserve MIT license notices and executable script bits."""
        for notice in ("pstack-MIT.txt", "dimillian-skills-MIT.txt"):
            self.assertTrue((REPO_ROOT / DEFAULT_NOTICES_DESTINATION / notice).is_file())
        for apple_skill in ("apple-build-verify", "apple-debug", "apple-performance", "apple-smoke-test"):
            self.assertTrue((REPO_ROOT / DEFAULT_DESTINATION / apple_skill / "LICENSE").is_file())
        self.assertTrue(
            is_executable_file(REPO_ROOT / DEFAULT_DESTINATION / "simplicity-and-reuse/scripts/inspect_diff.py")
        )

    def test_canonical_skills_repository_accepts_agents_redirect_alias(self) -> None:
        """@task-P03 regression: repository URL check accepts both bajor/skills and bajor/agents redirect alias."""
        for accepted in (
            "https://github.com/bajor/skills",
            "https://github.com/bajor/skills.git",
            "https://github.com/bajor/agents",
            "https://github.com/bajor/agents.git",
        ):
            self.assertTrue(is_canonical_skills_repository(accepted), accepted)
        self.assertFalse(is_canonical_skills_repository("https://github.com/evil/skills"))

    def test_gen_01_rejects_dangling_component_discovery_link(self) -> None:
        """@task-P03 regression: dangling component link without .agents/skills/ fails GEN-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            dangling = fixture / "features/consent/.claude/skills"
            dangling.parent.mkdir(parents=True, exist_ok=True)
            os.symlink("../.agents/skills", dangling)

            errors, _ = check_skill_links(fixture)
            joined = "\n".join(errors)
            self.assertIn("GEN-01", joined)
            self.assertIn("features/consent/.claude/skills", joined)

    def test_skl_01_rejects_unregistered_skill_dir_under_destination(self) -> None:
        """@task-P03 regression: hand-copied skill directory outside lock and local_skills fails SKL-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            rogue = fixture / DEFAULT_DESTINATION / "handcopied" / "SKILL.md"
            rogue.parent.mkdir(parents=True)
            rogue.write_text("# Rogue\n", encoding="utf-8")

            work_errors, _ = check_skills(fixture, staged=False)
            self.assertTrue(any("SKL-01" in e and "handcopied" in e for e in work_errors), work_errors)

            _git(fixture, "add", str(rogue.relative_to(fixture)))
            staged_errors, _ = check_skills(fixture, staged=True)
            self.assertTrue(any("SKL-01" in e and "handcopied" in e for e in staged_errors), staged_errors)

    def test_skl_01_rejects_file_mode_drift_in_worktree_and_staged(self) -> None:
        """@task-P03 regression: stripping executable bit on a locked script fails SKL-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            script = fixture / DEFAULT_DESTINATION / "simplicity-and-reuse/scripts/inspect_diff.py"
            os.chmod(script, 0o644)

            work_errors, _ = check_skills(fixture, staged=False)
            self.assertTrue(any("SKL-01" in e and "mode" in e and "inspect_diff.py" in e for e in work_errors))

            _git(fixture, "add", str(script.relative_to(fixture)))
            staged_errors, _ = check_skills(fixture, staged=True)
            self.assertTrue(any("SKL-01" in e and "mode" in e and "inspect_diff.py" in e for e in staged_errors))

    def test_skl_01_worktree_ignores_gitignored_files(self) -> None:
        """@task-P03 regression: gitignored .DS_Store inside a vendored skill does not fail worktree SKL-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            (fixture / DEFAULT_DESTINATION / "simplicity-and-reuse/.DS_Store").write_bytes(b"\x00")
            errors, _ = check_skills(fixture, staged=False)
            self.assertEqual(errors, [])

    def test_skills_sync_rejects_local_source_with_non_canonical_origin(self) -> None:
        """@task-P03 regression: local --source without canonical bajor/skills origin is rejected."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture = _init_p02_fixture_repo(tmp_path)
            fake_src = tmp_path / "fake-skills"
            fake_src.mkdir()
            _git(fake_src, "init", "-b", "main")
            _git(fake_src, "config", "user.name", "Fixture")
            _git(fake_src, "config", "user.email", "fixture@unpolar.invalid")
            _git(fake_src, "remote", "add", "origin", "https://github.com/evil/skills.git")
            (fake_src / "README.md").write_text("# Fake\n", encoding="utf-8")
            _git(fake_src, "add", "README.md")
            _git(fake_src, "commit", "-m", "init")
            sha = _git(fake_src, "rev-parse", "HEAD").stdout.strip()

            with self.assertRaisesRegex(ValueError, "canonical"):
                sync_skills(fixture, ref=sha, source=str(fake_src))


if __name__ == "__main__":
    unittest.main()
