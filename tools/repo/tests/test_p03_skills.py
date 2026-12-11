"""Native behavioral and architecture tests for P03 (B1-B3, A1-A3, @task-P03)."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.repo.ownership import load_module_registry
from tools.repo.policy import run_policy_gate
from tools.repo.skills_sync import (
    DEFAULT_DESTINATION,
    DEFAULT_NOTICES_DESTINATION,
    DEFAULT_R1_SKILLS,
    SKILLS_LOCK_FILENAME,
    check_skill_links,
    check_skills,
    is_canonical_skills_repository,
    is_executable_file,
    load_skills_lock,
    sync_skill_links,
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


class P03SkillsLockAndDiscoveryTests(unittest.TestCase):
    """@task-P03 behavioral (B1-B3) and architecture (A1-A3) verification."""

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
            stale_link = fixture / "features/consent/.claude/skills"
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

    def test_a2_discovery_links_resolve_to_agents_skills_without_second_copy(self) -> None:
        """@task-P03 A2: .claude/skills in root and every module resolves to .agents/skills without a second copy."""
        registry, reg_errors = load_module_registry(REPO_ROOT)
        self.assertEqual(reg_errors, [])
        assert registry is not None

        for base in (REPO_ROOT, *(REPO_ROOT / mod.path for mod in registry.modules)):
            link_path = base / ".claude/skills"
            expected_dir = (base / ".agents/skills").resolve()
            with self.subTest(base=base.relative_to(REPO_ROOT).as_posix()):
                self.assertTrue(link_path.is_symlink(), f"Expected symlink at {link_path}")
                self.assertEqual(os.readlink(link_path), "../.agents/skills")
                self.assertEqual(link_path.resolve(), expected_dir)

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


if __name__ == "__main__":
    unittest.main()
