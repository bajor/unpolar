"""Native behavioral and architecture tests for P03a (B1-B5, A1-A2, @task-P03a)."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.architecture_sync import compute_tree_sha256
from tools.repo.install_hooks import install_hooks
from tools.repo.ownership import load_module_registry
from tools.repo.policy import (
    PROTECTED_PATHS_REL,
    load_verification_skill_patterns,
    match_protected_paths,
    run_plan,
    run_policy_gate,
)
from tools.repo.skills_sync import (
    DEFAULT_DESTINATION,
    SKILLS_LOCK_FILENAME,
    check_skill_links,
    check_skills,
    compute_grouped_catalog_sha256,
    load_skills_lock,
    sync_skill_links,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _git
from tools.repo.tests.test_p02_component_layout import _init_p02_fixture_repo

VENDORED_VERIFICATION_SKILL_NAMES: frozenset[str] = frozenset(
    {"simplicity-and-reuse", "test-unit-review"}
)


def _install_fixture_hooks(repo: Path) -> str:
    """Copy real .githooks into repo, commit them if changed, install local hooks, and return HEAD SHA."""
    shutil.copytree(REPO_ROOT / ".githooks", repo / ".githooks", dirs_exist_ok=True)
    _git(repo, "add", ".githooks")
    diff = _git(repo, "diff", "--cached", "--quiet")
    if diff.returncode != 0:
        commit = _git(repo, "commit", "-m", "chore: add git hooks to fixture")
        assert commit.returncode == 0, commit.stderr
    code, message = install_hooks(repo)
    assert code == 0, message
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _init_p03a_fixture_repo(tmp_dir: Path, *, with_hooks: bool = False) -> Path:
    """Create a P03a fixture repo based on P02/P03, optionally with real pre-commit hooks."""
    repo = _init_p02_fixture_repo(tmp_dir)
    if with_hooks:
        _install_fixture_hooks(repo)
    return repo


def _append_verification_skill_pattern(repo: Path, pattern: str) -> None:
    policy_path = repo / PROTECTED_PATHS_REL
    doc = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
    doc["verification_skills"].append(pattern)
    policy_path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")


def _seed_component_verification_skill(repo: Path, component_rel: str, skill_name: str) -> tuple[str, str]:
    """Commit an existing component verification skill registered in verification_skills."""
    skill_rel = f"{component_rel}/{DEFAULT_DESTINATION}/{skill_name}/SKILL.md"
    skill_file = repo / skill_rel
    skill_file.parent.mkdir(parents=True, exist_ok=True)
    skill_file.write_text(
        f"---\nname: {skill_name}\ndescription: Component verification skill fixture.\n---\n# {skill_name}\n",
        encoding="utf-8",
    )
    link_errors, _ = sync_skill_links(repo)
    assert link_errors == [], link_errors
    _append_verification_skill_pattern(repo, f"{component_rel}/{DEFAULT_DESTINATION}/{skill_name}/**")
    _git(
        repo,
        "add",
        skill_rel,
        f"{component_rel}/.claude/skills",
        PROTECTED_PATHS_REL.as_posix(),
    )
    commit = _git(repo, "commit", "-m", f"chore: seed component verification skill {skill_name}")
    assert commit.returncode == 0, commit.stderr
    return skill_rel, _git(repo, "rev-parse", "HEAD").stdout.strip()


def _update_vendored_skill_lock(repo: Path, skill_name: str) -> None:
    """Recompute lock hashes for one vendored skill after a fixture edit."""
    skill_dir = repo / DEFAULT_DESTINATION / skill_name
    lock_path = repo / SKILLS_LOCK_FILENAME
    lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    entry = lock_data["skills"][skill_name]
    blobs: dict[str, bytes] = {}
    hashes: dict[str, str] = {}
    for file_meta in entry["files"]:
        raw = (skill_dir / file_meta["path"]).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        file_meta["sha256"] = digest
        blobs[file_meta["path"]] = raw
        hashes[file_meta["path"]] = digest
    entry["catalog_sha256"] = compute_grouped_catalog_sha256(blobs)
    entry["tree_sha256"] = compute_tree_sha256(hashes)
    lock_path.write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")


def _apply_skill_removal_case(fixture: Path, base_sha: str, skill_rel: str, case: str) -> None:
    _git(fixture, "checkout", "-B", case, base_sha)
    if case.startswith("delete"):
        _git(fixture, "rm", skill_rel)
    else:
        _git(fixture, "mv", skill_rel, "docs/moved-skill.md")
    if case.endswith("with-product"):
        product_rel = "features/consent/note.txt"
        (fixture / product_rel).write_text(f"{case}\n", encoding="utf-8")
        _git(fixture, "add", product_rel)
    commit = _git(fixture, "commit", "-m", f"test: {case}")
    assert commit.returncode == 0, commit.stderr


def _stage_new_component_skill(fixture: Path, skill_rel: str, pattern: str) -> None:
    skill_path = fixture / skill_rel
    skill_path.parent.mkdir(parents=True, exist_ok=True)
    skill_path.write_text(
        "---\nname: ios-app-ux\ndescription: iOS UX verification skill.\n---\n# iOS UX\n",
        encoding="utf-8",
    )
    link_errors, _ = sync_skill_links(fixture)
    assert link_errors == [], link_errors
    _append_verification_skill_pattern(fixture, pattern)
    product_rel = "features/consent/note.txt"
    (fixture / product_rel).write_text("feature code in same PR\n", encoding="utf-8")
    _git(
        fixture,
        "add",
        skill_rel,
        "platform/apple/ios/.claude/skills",
        PROTECTED_PATHS_REL.as_posix(),
        product_rel,
    )


def _discover_active_verification_skill_files(root: Path) -> list[str]:
    """Discover SKILL.md paths of all landed local (root/component) and vendored verification skills."""
    lock_data, lock_errors = load_skills_lock(root)
    registry, reg_errors = load_module_registry(root)
    assert lock_errors == [] and lock_data is not None, lock_errors
    assert reg_errors == [] and registry is not None, reg_errors
    vendored_names = set(lock_data["skills"].keys())

    found: list[str] = []
    for base in ("", *(mod.path for mod in registry.modules)):
        skills_dir = root / base / DEFAULT_DESTINATION if base else root / DEFAULT_DESTINATION
        if not skills_dir.is_dir():
            continue
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            name = skill_md.parent.name
            is_non_verification_vendored = (
                not base and name in vendored_names and name not in VENDORED_VERIFICATION_SKILL_NAMES
            )
            if not is_non_verification_vendored:
                found.append(skill_md.relative_to(root).as_posix())
    return sorted(found)


class P03aVerificationSkillsProtectionTests(unittest.TestCase):
    """@task-P03a behavioral (B1-B5) and architecture (A1-A2) verification."""

    def test_b1_existing_skill_mixed_edit_blocks_policy_gate_not_pre_commit(self) -> None:
        """@task-P03a B1: editing an existing verification skill with a product file passes pre-commit and blocks POL-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp), with_hooks=False)
            skill_rel, _ = _seed_component_verification_skill(fixture, "platform/apple/ios", "fixture-ios-ux")
            base_sha = _install_fixture_hooks(fixture)

            skill_path = fixture / skill_rel
            skill_path.write_text(
                skill_path.read_text(encoding="utf-8") + "Extra verification line.\n",
                encoding="utf-8",
            )
            product_rel = "features/consent/note.txt"
            (fixture / product_rel).write_text("product change alongside skill\n", encoding="utf-8")
            _git(fixture, "add", skill_rel, product_rel)

            commit = _git(fixture, "commit", "-m", "test: edit existing verification skill with product file")
            self.assertEqual(
                commit.returncode,
                0,
                f"Local pre-commit unexpectedly blocked mixed skill edit:\n{commit.stdout}\n{commit.stderr}",
            )

            out_file = Path(tmp) / "policy-b1.out"
            code, errors, rendered = run_policy_gate(
                fixture, base=base_sha, head="HEAD", github_output=str(out_file)
            )
            self.assertEqual((code, errors), (0, []))
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={skill_rel}", rendered)
            self.assertIn(f"verification_skill={skill_rel}", rendered)
            self.assertIn("needs_maintainer_approval=true", out_file.read_text(encoding="utf-8"))

    def test_plan_disables_diff_scoping_when_verification_skill_changes(self) -> None:
        """@task-P03a regression: PR plan treats component verification_skills edits as protected (diff_scoped=false)."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp))
            skill_rel, base_sha = _seed_component_verification_skill(
                fixture, "platform/apple/ios", "fixture-ios-ux"
            )
            target = fixture / skill_rel
            target.write_text(target.read_text(encoding="utf-8") + "\nChange.\n", encoding="utf-8")
            _git(fixture, "add", skill_rel)
            commit = _git(fixture, "commit", "-m", "test: edit component verification skill for plan")
            self.assertEqual(commit.returncode, 0, commit.stderr)

            code, errors, rendered = run_plan(fixture, event_name="pull_request", base_sha=base_sha, head="HEAD")
            self.assertEqual((code, errors), (0, []))
            self.assertIn("diff_scoped=false", rendered)

    def test_b2_skill_delete_and_rename_block_policy_gate(self) -> None:
        """@task-P03a B2: deleting or renaming an existing verification skill (alone or mixed) blocks POL-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp))
            skill_rel, base_sha = _seed_component_verification_skill(
                fixture, "platform/apple/macos", "fixture-macos-ux"
            )

            for case in ("delete-alone", "delete-with-product", "rename-with-product"):
                with self.subTest(case=case):
                    _apply_skill_removal_case(fixture, base_sha, skill_rel, case)
                    code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
                    self.assertEqual((code, errors), (0, []))
                    self.assertIn("needs_maintainer_approval=true", rendered)
                    self.assertIn(f"protected={skill_rel}", rendered)
                    self.assertIn(f"verification_skill={skill_rel}", rendered)

    def test_b3_skill_edit_with_lock_update_passes_skl_01_and_blocks_policy_gate(self) -> None:
        """@task-P03a B3: editing a vendored verification skill with its lock update passes SKL-01 and triggers POL-01."""
        skill_name = "simplicity-and-reuse"
        skill_rel = f"{DEFAULT_DESTINATION}/{skill_name}/SKILL.md"
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            target = fixture / skill_rel
            target.write_text(target.read_text(encoding="utf-8") + "\nSynced update.\n", encoding="utf-8")
            _update_vendored_skill_lock(fixture, skill_name)
            _git(fixture, "add", skill_rel, SKILLS_LOCK_FILENAME)

            self.assertEqual(check_skills(fixture, staged=True)[0], [])
            commit = _git(fixture, "commit", "-m", "test: update vendored skill and lock together")
            self.assertEqual(commit.returncode, 0, commit.stderr)
            self.assertEqual(check_skills(fixture, staged=False)[0], [])

            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual((code, errors), (0, []))
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={SKILLS_LOCK_FILENAME}", rendered)
            self.assertIn(f"protected={skill_rel}", rendered)
            self.assertIn(f"verification_skill={skill_rel}", rendered)

    def test_b4_new_skill_with_pattern_and_product_file_blocks_once_without_skill_only_pr(self) -> None:
        """@task-P03a B4: adding a new component skill with its verification_skills pattern passes pre-commit and blocks POL-01 once."""
        skill_rel = "platform/apple/ios/.agents/skills/fixture-ios-ux/SKILL.md"
        pattern = "platform/apple/ios/.agents/skills/fixture-ios-ux/**"
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp), with_hooks=True)
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()
            _stage_new_component_skill(fixture, skill_rel, pattern)

            commit = _git(fixture, "commit", "-m", "test: add new component skill with pattern and feature")
            self.assertEqual(
                commit.returncode,
                0,
                f"Local pre-commit unexpectedly blocked new skill + feature commit:\n{commit.stdout}\n{commit.stderr}",
            )

            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual((code, errors), (0, []))
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={PROTECTED_PATHS_REL.as_posix()}", rendered)
            self.assertIn(f"protected={skill_rel}", rendered)
            self.assertIn(f"verification_skill={skill_rel}", rendered)

    def test_b5_unrelated_rebased_branch_passes_policy_gate(self) -> None:
        """@task-P03a B5: unrelated rebased branch touching no skill or protected path passes policy-gate."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp))
            _git(fixture, "checkout", "-b", "feature/unrelated")
            (fixture / "features/consent/note.txt").write_text("unrelated feature edit\n", encoding="utf-8")
            _git(fixture, "add", "features/consent/note.txt")
            self.assertEqual(_git(fixture, "commit", "-m", "feat: unrelated consent note").returncode, 0)

            _git(fixture, "checkout", "main")
            (fixture / "features/filter-settings/note.txt").write_text("main advance\n", encoding="utf-8")
            _git(fixture, "add", "features/filter-settings/note.txt")
            self.assertEqual(_git(fixture, "commit", "-m", "chore: advance main").returncode, 0)
            new_main_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            _git(fixture, "checkout", "feature/unrelated")
            self.assertEqual(_git(fixture, "rebase", "main").returncode, 0)

            code, errors, rendered = run_policy_gate(fixture, base=new_main_sha, head="HEAD")
            self.assertEqual((code, errors), (0, []))
            self.assertEqual(rendered, "needs_maintainer_approval=false")

    def test_a1_verification_skills_single_source_and_gen_01_rejects_second_copy(self) -> None:
        """@task-P03a A1: verification_skills has one home in protected-paths.yaml and GEN-01 rejects a second copy."""
        self.assertEqual(check_skill_links(REPO_ROOT, staged=False)[0], [])

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp), with_hooks=True)
            dup_file = fixture / "tools/repo/duplicate_policy.py"
            dup_file.write_text(
                'verification_skills = ["/.agents/skills/simplicity-and-reuse/**"]\n',
                encoding="utf-8",
            )
            worktree_errors, _ = check_skill_links(fixture, staged=False)
            self.assertTrue(
                any("GEN-01" in err and "tools/repo/duplicate_policy.py" in err for err in worktree_errors),
                worktree_errors,
            )
            _git(fixture, "add", "tools/repo/duplicate_policy.py")
            staged_errors, _ = check_skill_links(fixture, staged=True)
            self.assertTrue(
                any("GEN-01" in err and "tools/repo/duplicate_policy.py" in err for err in staged_errors),
                staged_errors,
            )

    def test_ci_and_enforcement_docs_align_with_skl_02(self) -> None:
        """@task-P03a Deliver #3: CI job names and synced 20-enforcement.md align with SKL-02."""
        ci_text = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("policy gate (POL-01 PKG-01 SKL-02)", ci_text)
        self.assertIn("maintainer approval for protected paths (POL-01 PKG-01 SKL-02)", ci_text)

        enforcement_doc = (REPO_ROOT / "docs/architecture/20-enforcement.md").read_text(encoding="utf-8")
        self.assertIn("| SKL-02 |", enforcement_doc)
        self.assertIn("Verification skills: the `verification_skills` patterns (SKL-02)", enforcement_doc)

    def test_a2_every_landed_r1_verification_skill_matches_protected_paths_yaml(self) -> None:
        """@task-P03a A2: every landed local/vendored verification skill matches verification_skills in protected-paths.yaml."""
        patterns, errors = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errors, [])

        discovered = _discover_active_verification_skill_files(REPO_ROOT)
        self.assertIn(".agents/skills/simplicity-and-reuse/SKILL.md", discovered)
        self.assertIn(".agents/skills/test-unit-review/SKILL.md", discovered)
        self.assertEqual(match_protected_paths(discovered, patterns), discovered)

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp))
            unregistered = fixture / "platform/apple/ios/.agents/skills/fixture-unregistered-ux/SKILL.md"
            unregistered.parent.mkdir(parents=True)
            unregistered.write_text("# Unregistered\n", encoding="utf-8")
            fixture_discovered = _discover_active_verification_skill_files(fixture)
            fixture_patterns, fixture_errors = load_verification_skill_patterns(fixture)
            self.assertEqual(fixture_errors, [])
            self.assertNotEqual(
                match_protected_paths(fixture_discovered, fixture_patterns),
                fixture_discovered,
            )

    def test_policy_gate_keeps_base_verification_skills_when_head_drops_pattern(self) -> None:
        """@task-P03a regression: dropping a pattern in HEAD while editing that skill still flags the skill via base."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp))
            skill_rel, base_sha = _seed_component_verification_skill(
                fixture, "platform/apple/ios", "ios-app-visual"
            )

            policy_path = fixture / PROTECTED_PATHS_REL
            doc = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
            doc["verification_skills"] = [
                pat for pat in doc["verification_skills"] if "ios-app-visual" not in pat
            ]
            policy_path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")

            skill_path = fixture / skill_rel
            skill_path.write_text(skill_path.read_text(encoding="utf-8") + "\nTampered.\n", encoding="utf-8")
            _git(fixture, "add", PROTECTED_PATHS_REL.as_posix(), skill_rel)
            self.assertEqual(_git(fixture, "commit", "-m", "test: drop pattern and edit skill together").returncode, 0)

            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual((code, errors), (0, []))
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={PROTECTED_PATHS_REL.as_posix()}", rendered)
            self.assertIn(f"verification_skill={skill_rel}", rendered)


if __name__ == "__main__":
    unittest.main()
