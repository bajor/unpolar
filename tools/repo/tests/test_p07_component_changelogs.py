"""Native behavioral and architecture tests for P07 (B1-B4, A1-A3, @task-P07)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.changelog import CHANGELOG_FILENAME, check_changelog, parse_changelog
from tools.repo.ownership import REGISTRY_FILENAME, load_module_registry
from tools.repo.policy import PROTECTED_PATHS_REL, run_policy_gate
from tools.repo.skills_sync import SKILLS_LOCK_FILENAME
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.tests.test_p03a_verification_skills import _init_p03a_fixture_repo

CHANGELOG_SKILL_DIR = ".agents/skills/changelog-entry"
CHANGELOG_SKILL_REL = f"{CHANGELOG_SKILL_DIR}/SKILL.md"


def _minimal_changelog(module_id: str, extra: str = "") -> str:
    body = f"# Changelog: {module_id}\n\n## Unreleased\n"
    return f"{body}{extra}"


def _init_p07_fixture_repo(tmp_dir: Path, *, with_hooks: bool = False) -> tuple[Path, str]:
    """Create a fixture repo with modules.yaml, tools/repo, and valid CHANGELOG.md per non-docs module."""
    repo = _init_p03a_fixture_repo(tmp_dir, with_hooks=with_hooks)
    skill_src = REPO_ROOT / CHANGELOG_SKILL_DIR
    skill_dst = repo / CHANGELOG_SKILL_DIR
    paths_to_add: list[str] = []
    if skill_src.is_dir() and not skill_dst.exists():
        shutil.copytree(skill_src, skill_dst)
        lock_path = repo / SKILLS_LOCK_FILENAME
        lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
        local_skills = list(lock_data.get("local_skills", []))
        if CHANGELOG_SKILL_DIR not in local_skills:
            local_skills.append(CHANGELOG_SKILL_DIR)
        lock_data["local_skills"] = local_skills
        lock_path.write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")
        paths_to_add.extend([CHANGELOG_SKILL_REL, SKILLS_LOCK_FILENAME])

    registry, errors = load_module_registry(repo)
    assert errors == [] and registry is not None, errors
    for mod in registry.modules:
        if mod.kind == "docs":
            continue
        chg_rel = f"{mod.path}/{CHANGELOG_FILENAME}"
        (repo / chg_rel).write_text(_minimal_changelog(mod.id), encoding="utf-8")
        paths_to_add.append(chg_rel)

    _git(repo, "add", *paths_to_add)
    commit = _git(repo, "commit", "-m", "chore: seed component changelogs for P07 fixture")
    assert commit.returncode == 0, commit.stderr
    return repo, _git(repo, "rev-parse", "HEAD").stdout.strip()


def _add_p09_performance_docs_module(fixture: Path) -> str:
    reg_path = fixture / REGISTRY_FILENAME
    reg_doc = yaml.safe_load(reg_path.read_text(encoding="utf-8"))
    existing_ids = {mod["id"] for mod in reg_doc["modules"]}
    if "performance" not in existing_ids:
        reg_doc["modules"].append(
            {
                "id": "performance",
                "path": "performance",
                "kind": "docs",
                "languages": [],
                "depends_on": [],
                "requirements": [],
                "release": "R1",
                "device_perf": False,
            }
        )
        reg_path.write_text(yaml.safe_dump(reg_doc, sort_keys=False), encoding="utf-8")
    (fixture / "performance").mkdir(exist_ok=True)
    (fixture / "performance/README.md").write_text("# Performance evidence\n", encoding="utf-8")
    _git(fixture, "add", REGISTRY_FILENAME, "performance/README.md")
    if _git(fixture, "diff", "--cached", "--quiet").returncode != 0:
        commit = _git(fixture, "commit", "-m", "chore: add P09 docs module")
        assert commit.returncode == 0, commit.stderr
    return _git(fixture, "rev-parse", "HEAD").stdout.strip()


def _run_cli_check_changelog(
    repo: Path,
    base_sha: str | None = None,
    *,
    head: str | None = None,
) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, "-m", "tools.repo", "--root", str(repo), "check-changelog"]
    if base_sha is not None:
        cmd.extend(["--base", base_sha])
    if head is not None:
        cmd.extend(["--head", head])
    return subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=False,
    )


class P07ComponentChangelogsTests(unittest.TestCase):
    """@task-P07 behavioral (B1-B4) and architecture (A1-A3) verification."""

    def test_b1_missing_entry_in_second_changed_module_fails_naming_module(self) -> None:
        """@task-P07 B1: changing two modules with an entry in only one fails naming the missing module."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            (fixture / "features/consent/state.swift").write_text("struct Consent {}\n", encoding="utf-8")
            (fixture / "features/filter-settings/gate.swift").write_text("struct Gate {}\n", encoding="utf-8")
            (fixture / "features/consent/CHANGELOG.md").write_text(
                _minimal_changelog(
                    "consent",
                    "\n### Added\n\n- [consent-20261211-01] (cap-consent-filter) Add consent state.\n",
                ),
                encoding="utf-8",
            )
            _git(fixture, "add", "features/consent", "features/filter-settings")
            self.assertEqual(_git(fixture, "commit", "-m", "feat: two modules with one entry").returncode, 0)

            proc = _run_cli_check_changelog(fixture, base_sha)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("filter-settings", proc.stderr)
            self.assertNotIn("module 'consent' changed", proc.stderr)

    def test_b1_root_set_change_does_not_exempt_changed_module(self) -> None:
        """@task-P07 stop condition: a root_set edit never skips changelog checks for changed module files."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            makefile = fixture / "Makefile"
            makefile.write_text(makefile.read_text(encoding="utf-8") + "\n# touch root\n", encoding="utf-8")
            (fixture / "features/consent/state.swift").write_text("struct Consent {}\n", encoding="utf-8")
            _git(fixture, "add", "Makefile", "features/consent/state.swift")
            self.assertEqual(_git(fixture, "commit", "-m", "chore: edit root and consent").returncode, 0)

            result = check_changelog(fixture, base=base_sha)
            self.assertTrue(any("consent" in err for err in result.errors), result.errors)

    def test_b2_entries_in_both_changed_modules_pass(self) -> None:
        """@task-P07 B2: adding valid Unreleased entries in both changed modules passes check-changelog."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            (fixture / "features/consent/state.swift").write_text("struct Consent {}\n", encoding="utf-8")
            (fixture / "features/filter-settings/gate.swift").write_text("struct Gate {}\n", encoding="utf-8")
            (fixture / "features/consent/CHANGELOG.md").write_text(
                _minimal_changelog(
                    "consent",
                    "\n### Added\n\n- [consent-20261211-01] (cap-two-mod) Add consent state.\n",
                ),
                encoding="utf-8",
            )
            (fixture / "features/filter-settings/CHANGELOG.md").write_text(
                _minimal_changelog(
                    "filter-settings",
                    "\n### Added\n\n- [filter-settings-20261211-01] (cap-two-mod) Add gate validation.\n",
                ),
                encoding="utf-8",
            )
            _git(fixture, "add", "features/consent", "features/filter-settings")
            self.assertEqual(_git(fixture, "commit", "-m", "feat: two modules with entries").returncode, 0)

            proc = _run_cli_check_changelog(fixture, base_sha)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("CHG-01: OK", proc.stdout)

    def test_b2_entry_plus_no_behavior_change_declaration_passes_and_prints_declaration(self) -> None:
        """@task-P07 B2: an entry in one module plus a No-Behavior-Change trailer for the other passes and prints it."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            (fixture / "features/consent/state.swift").write_text("struct Consent {}\n", encoding="utf-8")
            (fixture / "features/filter-settings/helper.swift").write_text("struct Helper {}\n", encoding="utf-8")
            (fixture / "features/consent/CHANGELOG.md").write_text(
                _minimal_changelog(
                    "consent",
                    "\n### Added\n\n- [consent-20261211-01] (cap-consent-only) Add consent state.\n",
                ),
                encoding="utf-8",
            )
            _git(fixture, "add", "features/consent", "features/filter-settings")
            reason = "rename internal filter helper without altering observable behavior"
            msg = f"feat: add consent state and tidy filter helper\n\nNo-Behavior-Change: filter-settings: {reason}"
            self.assertEqual(_git(fixture, "commit", "-m", msg).returncode, 0)

            proc = _run_cli_check_changelog(fixture, base_sha)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("filter-settings", proc.stdout)
            self.assertIn(reason, proc.stdout)

    def test_b2_rejects_module_with_both_entry_and_declaration(self) -> None:
        """@task-P07 invariant: combining a new entry and a No-Behavior-Change declaration for one module fails."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            (fixture / "features/consent/state.swift").write_text("struct Consent {}\n", encoding="utf-8")
            (fixture / "features/consent/CHANGELOG.md").write_text(
                _minimal_changelog(
                    "consent",
                    "\n### Added\n\n- [consent-20261211-01] (cap-consent) Add consent state.\n",
                ),
                encoding="utf-8",
            )
            _git(fixture, "add", "features/consent")
            msg = "feat: conflicting entry\n\nNo-Behavior-Change: consent: internal refactor only"
            self.assertEqual(_git(fixture, "commit", "-m", msg).returncode, 0)

            result = check_changelog(fixture, base=base_sha)
            self.assertTrue(any("both" in err and "consent" in err for err in result.errors), result.errors)

    def test_b2_rejects_malformed_or_unknown_module_declaration(self) -> None:
        """@task-P07 invariant: malformed or unknown-module No-Behavior-Change trailers fail."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            (fixture / "features/consent/state.swift").write_text("struct Consent {}\n", encoding="utf-8")
            _git(fixture, "add", "features/consent/state.swift")
            msg = "refactor: bad trailer\n\nNo-Behavior-Change: unknown-mod: internal cleanup"
            self.assertEqual(_git(fixture, "commit", "-m", msg).returncode, 0)

            result = check_changelog(fixture, base=base_sha)
            self.assertTrue(any("unknown-mod" in err for err in result.errors), result.errors)

    def test_b3_duplicate_entry_id_fails_naming_file_and_reason(self) -> None:
        """@task-P07 B3: duplicate entry IDs fail naming the file and reason."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            (fixture / "features/consent/CHANGELOG.md").write_text(
                _minimal_changelog(
                    "consent",
                    (
                        "\n### Added\n\n"
                        "- [consent-20261211-01] (cap-one) First entry.\n"
                        "- [consent-20261211-01] (cap-two) Duplicate ID.\n"
                    ),
                ),
                encoding="utf-8",
            )
            _git(fixture, "add", "features/consent/CHANGELOG.md")
            self.assertEqual(_git(fixture, "commit", "-m", "test: duplicate entry id").returncode, 0)

            result = check_changelog(fixture, base=base_sha)
            self.assertTrue(
                any(
                    "features/consent/CHANGELOG.md" in err and "duplicate entry ID" in err
                    for err in result.errors
                ),
                result.errors,
            )

    def test_b3_malformed_entry_fails_naming_file_and_reason(self) -> None:
        """@task-P07 B3: malformed entries fail naming the file and reason."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            (fixture / "features/consent/CHANGELOG.md").write_text(
                _minimal_changelog("consent", "\n### Added\n\n- Missing IDs and capability format.\n"),
                encoding="utf-8",
            )
            _git(fixture, "add", "features/consent/CHANGELOG.md")
            self.assertEqual(_git(fixture, "commit", "-m", "test: malformed entry").returncode, 0)

            result = check_changelog(fixture, base=base_sha)
            self.assertTrue(
                any(
                    "features/consent/CHANGELOG.md" in err and "malformed" in err
                    for err in result.errors
                ),
                result.errors,
            )

    def test_b3_edit_to_released_section_fails_naming_file_and_reason(self) -> None:
        """@task-P07 B3: editing a released section below Unreleased fails naming the file and reason."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p07_fixture_repo(Path(tmp))
            released_content = _minimal_changelog(
                "consent",
                (
                    "\n## 0.1.0 - 2026-12-01\n\n### Added\n\n"
                    "- [consent-20261201-01] (cap-init) Initial consent state.\n"
                ),
            )
            (fixture / "features/consent/CHANGELOG.md").write_text(released_content, encoding="utf-8")
            _git(fixture, "add", "features/consent/CHANGELOG.md")
            self.assertEqual(_git(fixture, "commit", "-m", "chore: seed released section").returncode, 0)
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            edited_released = released_content.replace("Initial consent state.", "Rewritten history.")
            (fixture / "features/consent/CHANGELOG.md").write_text(edited_released, encoding="utf-8")
            _git(fixture, "add", "features/consent/CHANGELOG.md")
            self.assertEqual(_git(fixture, "commit", "-m", "test: edit released section").returncode, 0)

            result = check_changelog(fixture, base=base_sha)
            self.assertTrue(
                any(
                    "features/consent/CHANGELOG.md" in err and "released section" in err
                    for err in result.errors
                ),
                result.errors,
            )

    def test_b4_module_markdown_changelog_and_skills_only_need_no_entry(self) -> None:
        """@task-P07 B4: editing only a module's AGENTS.md, CHANGELOG.md, or skills needs no entry."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            agents = fixture / "features/consent/AGENTS.md"
            agents.write_text(agents.read_text(encoding="utf-8") + "\nExtra note.\n", encoding="utf-8")
            skill = fixture / "features/consent/.agents/skills/consent-check/SKILL.md"
            skill.parent.mkdir(parents=True, exist_ok=True)
            skill.write_text("---\nname: consent-check\ndescription: Fixture.\n---\n", encoding="utf-8")
            chg = fixture / "features/consent/CHANGELOG.md"
            chg.write_text(chg.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            _git(fixture, "add", "features/consent")
            self.assertEqual(_git(fixture, "commit", "-m", "docs: module markdown and skill only").returncode, 0)

            result = check_changelog(fixture, base=base_sha)
            self.assertEqual(result.errors, [])
            self.assertEqual(result.stats["changed_modules"], 0)

    def test_b4_docs_kind_modules_including_p09_performance_need_no_entry(self) -> None:
        """@task-P07 B4: files in docs and a P09 performance module (kind: docs) need no changelog or entry."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p07_fixture_repo(Path(tmp))
            base_sha = _add_p09_performance_docs_module(fixture)
            (fixture / "docs/notes.txt").write_text("docs note\n", encoding="utf-8")
            (fixture / "performance/measurement.json").write_text("{}\n", encoding="utf-8")
            _git(fixture, "add", "docs/notes.txt", "performance/measurement.json")
            self.assertEqual(_git(fixture, "commit", "-m", "docs: add docs and performance evidence").returncode, 0)

            result = check_changelog(fixture, base=base_sha)
            self.assertEqual(result.errors, [])
            self.assertEqual(result.stats["changed_modules"], 0)

    def test_a1_every_non_docs_module_has_valid_changelog_including_ios_and_macos(self) -> None:
        """@task-P07 A1: every non-docs module in live modules.yaml has a valid CHANGELOG.md, and deleting macOS fails."""
        registry, errors = load_module_registry(REPO_ROOT)
        self.assertEqual(errors, [])
        assert registry is not None
        non_docs = [mod for mod in registry.modules if mod.kind != "docs"]
        self.assertTrue({"platform/apple/ios", "platform/apple/macos"}.issubset({m.path for m in non_docs}))

        for mod in non_docs:
            rel_path = f"{mod.path}/{CHANGELOG_FILENAME}"
            full_path = REPO_ROOT / rel_path
            self.assertTrue(full_path.is_file(), f"Missing {rel_path}")
            parsed, parse_errors = parse_changelog(rel_path, mod.id, full_path.read_text(encoding="utf-8"))
            self.assertEqual(parse_errors, [], f"Invalid {rel_path}: {parse_errors}")
            self.assertIsNotNone(parsed)
        for mod in registry.modules:
            if mod.kind == "docs":
                self.assertFalse((REPO_ROOT / mod.path / CHANGELOG_FILENAME).exists())

        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            self.assertEqual(_git(fixture, "rm", "platform/apple/macos/CHANGELOG.md").returncode, 0)
            self.assertEqual(_git(fixture, "commit", "-m", "test: delete macOS changelog").returncode, 0)
            result = check_changelog(fixture, base=base_sha)
            self.assertTrue(
                any("platform-apple-macos" in err and "CHANGELOG.md" in err for err in result.errors),
                result.errors,
            )

    def test_a2_architecture_states_format_once_and_root_agents_requires_component_changelog(self) -> None:
        """@task-P07 A2: changelog format lives once in section 11, CHG-01 aligns, and AGENTS.md enforces new components."""
        arch_root = REPO_ROOT / "docs/architecture"
        format_homes: list[str] = []
        for md_file in sorted(arch_root.rglob("*.md")):
            rel = md_file.relative_to(arch_root).as_posix()
            if rel.startswith(("r1-delivery/", "r2-delivery/", "optimization-delivery/")):
                continue
            text = md_file.read_text(encoding="utf-8")
            if "## Component changelogs and versions" in text or "<module>-<YYYYMMDD>-<seq>" in text:
                format_homes.append(rel)
        self.assertEqual(format_homes, ["11-versioning-architecture.md"])

        enforcement = (arch_root / "20-enforcement.md").read_text(encoding="utf-8")
        self.assertIn("| CHG-01 |", enforcement)
        self.assertIn("tools/repo check-changelog", enforcement)

        root_agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Every new non-docs component lands with its own `CHANGELOG.md`", root_agents)
        self.assertIn(".agents/skills/changelog-entry/SKILL.md", root_agents)

    def test_a3_changelog_entry_skill_mixed_edit_blocks_policy_gate_not_pre_commit(self) -> None:
        """@task-P07 A3: editing .agents/skills/changelog-entry/ with a product file passes pre-commit and blocks POL-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp), with_hooks=True)
            skill_path = fixture / CHANGELOG_SKILL_REL
            skill_path.write_text(skill_path.read_text(encoding="utf-8") + "\nUpdated step.\n", encoding="utf-8")
            product_rel = "features/consent/note.txt"
            (fixture / product_rel).write_text("product edit with skill\n", encoding="utf-8")
            _git(fixture, "add", CHANGELOG_SKILL_REL, product_rel)

            commit = _git(fixture, "commit", "-m", "test: edit changelog-entry skill with product file")
            self.assertEqual(
                commit.returncode,
                0,
                f"Local pre-commit unexpectedly blocked mixed skill edit:\n{commit.stdout}\n{commit.stderr}",
            )

            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual((code, errors), (0, []))
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={CHANGELOG_SKILL_REL}", rendered)
            self.assertIn(f"verification_skill={CHANGELOG_SKILL_REL}", rendered)
            self.assertTrue((REPO_ROOT / PROTECTED_PATHS_REL).is_file())

    def test_missing_origin_main_without_base_fails_closed(self) -> None:
        """@task-P07 regression: omitting --base when origin/main is absent fails closed instead of passing."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p07_fixture_repo(Path(tmp))
            (fixture / "features/consent/state.swift").write_text("struct Consent {}\n", encoding="utf-8")
            _git(fixture, "add", "features/consent/state.swift")
            self.assertEqual(_git(fixture, "commit", "-m", "feat: consent change without origin/main").returncode, 0)

            proc = _run_cli_check_changelog(fixture)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("origin/main", proc.stderr)

    def test_head_ref_without_base_checks_target_ref_against_origin_main(self) -> None:
        """@task-P07 regression: --head <ref> without --base diffs and reads changelogs from <ref>."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            self.assertEqual(_git(fixture, "update-ref", "refs/remotes/origin/main", base_sha).returncode, 0)
            self.assertEqual(_git(fixture, "checkout", "-b", "feat/missing-entry").returncode, 0)
            (fixture / "features/consent/state.swift").write_text("struct Consent {}\n", encoding="utf-8")
            _git(fixture, "add", "features/consent/state.swift")
            self.assertEqual(_git(fixture, "commit", "-m", "feat: unlogged consent change").returncode, 0)

            self.assertEqual(_git(fixture, "checkout", "--detach", base_sha).returncode, 0)
            proc = _run_cli_check_changelog(fixture, head="feat/missing-entry")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("consent", proc.stderr)

    def test_base_flag_reads_committed_changelog_ignoring_uncommitted_entry(self) -> None:
        """@task-P07 regression: --base reads committed HEAD changelogs and rejects an uncommitted entry."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p07_fixture_repo(Path(tmp))
            (fixture / "features/consent/state.swift").write_text("struct Consent {}\n", encoding="utf-8")
            _git(fixture, "add", "features/consent/state.swift")
            self.assertEqual(_git(fixture, "commit", "-m", "feat: consent without committed entry").returncode, 0)

            (fixture / "features/consent/CHANGELOG.md").write_text(
                _minimal_changelog(
                    "consent",
                    "\n### Added\n\n- [consent-20261211-01] (cap-uncommitted) Uncommitted entry.\n",
                ),
                encoding="utf-8",
            )
            proc = _run_cli_check_changelog(fixture, base_sha=base_sha)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("consent", proc.stderr)


if __name__ == "__main__":
    unittest.main()
