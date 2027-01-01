"""Native behavioral and architecture tests for P02 (B1-B5, A1-A3, @task-P02)."""

from __future__ import annotations

import hashlib
import itertools
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.repo.architecture_sync import compute_tree_sha256
from tools.repo.ownership import (
    REGISTRY_FILENAME,
    ModuleEntry,
    OwnerKind,
    check_ownership,
    classify_path,
    load_module_registry,
)
from tools.repo.policy import run_policy_gate
from tools.repo.skills_sync import (
    DEFAULT_DESTINATION,
    DEFAULT_HARNESS_LINKS,
    DEFAULT_SKILLS_REPOSITORY,
    EXEC_GIT_MODE,
    REGULAR_GIT_MODE,
    SKILLS_LOCK_FILENAME,
    compute_grouped_catalog_sha256,
    is_executable_file,
    sync_skill_links,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

EXPECTED_P02_MODULES: tuple[tuple[str, str, str], ...] = (
    ("consent", "features/consent", "feature"),
    ("filter-settings", "features/filter-settings", "feature"),
    ("content-filtering", "features/content-filtering", "feature"),
    ("model-management", "features/model-management", "feature"),
    ("platform-apple", "platform/apple/shared", "platform"),
    ("platform-apple-ios", "platform/apple/ios", "platform"),
    ("platform-apple-macos", "platform/apple/macos", "platform"),
    ("platform-web-extension", "platform/web-extension", "platform"),
    ("shared-contracts", "shared/contracts", "shared"),
    ("tokens", "shared/tokens", "shared"),
    ("perf", "perf", "perf"),
    ("performance", "performance", "docs"),
    ("e2e", "tests/e2e", "tool"),
    ("docs", "docs", "docs"),
)

EXCLUDED_R2_AND_EXTERNAL_MODULES: frozenset[str] = frozenset(
    {
        "training",
        "local-training",
        "training-export",
        "feedback-collection",
        "device-sync",
        "decision-runtime",
    }
)

FIXTURE_ROOT_FILES: tuple[str, ...] = (
    ".gitattributes",
    ".gitignore",
    ".swift-format",
    ".swiftlint.yml",
    ".prettierrc.json",
    "eslint.config.mjs",
    "LICENSE",
    "Makefile",
    "AGENTS.md",
    "CLAUDE.md",
    "README.md",
    "package.json",
    "pnpm-workspace.yaml",
    "pnpm-lock.yaml",
    "tsconfig.base.json",
    "tsconfig.json",
    "vitest.config.ts",
    "e2e.config.ts",
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "architecture.lock.json",
    "licenses.yaml",
    REGISTRY_FILENAME,
)

OVERLAP_REGISTRY_CASES: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "exact-duplicate",
        "features/consent",
        "consent",
        "alpha-dup",
        """\
schema: 1
target_tier: Free
target_release: R1
root_set:
  - modules.yaml
modules:
  - id: consent
    path: features/consent
    kind: feature
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: alpha-dup
    path: features/consent
    kind: feature
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
""",
    ),
    (
        "nested-overlap",
        "platform/apple/ios",
        "platform-apple-all",
        "platform-apple-ios",
        """\
schema: 1
target_tier: Free
target_release: R1
root_set:
  - modules.yaml
modules:
  - id: platform-apple-all
    path: platform/apple
    kind: platform
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: platform-apple-ios
    path: platform/apple/ios
    kind: platform
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
""",
    ),
)

MAX_NESTED_AGENTS_LINES = 25


def _seed_minimal_skills_lock(repo: Path) -> None:
    """Seed minimal vendored/local skills referenced by AGENTS.md and generated discovery links."""
    vendored_names = ("simplicity-and-reuse", "test-unit-review")
    local_names = (
        "architecture-diagram",
        "verify-performance-sync",
        "verify-r1-boundaries",
        "verify-unpolar",
        "changelog-entry",
        "device-perf",
        "scenario-coverage",
        "perf-check",
        "perf-report",
    )
    skills_entries: dict[str, object] = {}
    for skill_name in vendored_names:
        src_dir = REPO_ROOT / DEFAULT_DESTINATION / skill_name
        dst_dir = repo / DEFAULT_DESTINATION / skill_name
        shutil.copytree(src_dir, dst_dir)
        files_meta = [
            {
                "path": p.relative_to(dst_dir).as_posix(),
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                "mode": EXEC_GIT_MODE if is_executable_file(p) else REGULAR_GIT_MODE,
            }
            for p in sorted(dst_dir.rglob("*"))
            if p.is_file()
        ]
        blobs = {item["path"]: (dst_dir / item["path"]).read_bytes() for item in files_meta}
        hashes = {item["path"]: item["sha256"] for item in files_meta}
        skills_entries[skill_name] = {
            "source_path": f"skills/{skill_name}",
            "catalog_sha256": compute_grouped_catalog_sha256(blobs),
            "tree_sha256": compute_tree_sha256(hashes),
            "files": files_meta,
        }

    local_skill_paths: list[str] = []
    for local_name in local_names:
        src_dir = REPO_ROOT / DEFAULT_DESTINATION / local_name
        if not src_dir.is_dir():
            continue
        dst_dir = repo / DEFAULT_DESTINATION / local_name
        shutil.copytree(src_dir, dst_dir)
        local_skill_paths.append(f"{DEFAULT_DESTINATION}/{local_name}")

    for component_skill in (
        "platform/apple/ios/.agents/skills/ios-app-ux",
        "platform/apple/ios/.agents/skills/ios-app-visual",
        "platform/apple/macos/.agents/skills/macos-app-ux",
        "platform/apple/macos/.agents/skills/macos-app-visual",
    ):
        src_dir = REPO_ROOT / component_skill
        assert src_dir.is_dir(), f"Missing component skill directory: {src_dir}"
        shutil.copytree(src_dir, repo / component_skill)

    real_lock = json.loads((REPO_ROOT / SKILLS_LOCK_FILENAME).read_text(encoding="utf-8"))
    notices_src = REPO_ROOT / ".agents/LICENSES"
    if notices_src.is_dir():
        shutil.copytree(notices_src, repo / ".agents/LICENSES")

    lock = {
        "schema_version": 1,
        "source": {"repository": DEFAULT_SKILLS_REPOSITORY, "commit": real_lock["source"]["commit"]},
        "destination": DEFAULT_DESTINATION,
        "harness_links": dict(DEFAULT_HARNESS_LINKS),
        "notices": real_lock.get("notices", {}),
        "skills": skills_entries,
        "local_skills": sorted(local_skill_paths),
    }
    (repo / SKILLS_LOCK_FILENAME).write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    link_errors, _ = sync_skill_links(repo)
    assert link_errors == [], link_errors


def _init_p02_fixture_repo(tmp_dir: Path) -> Path:
    """Create a minimal git fixture mirroring the P02 layout and tooling."""
    repo = tmp_dir / "p02-fixture"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in FIXTURE_ROOT_FILES:
        shutil.copy2(REPO_ROOT / rel, repo / rel)

    shutil.copytree(REPO_ROOT / "docs", repo / "docs", symlinks=True)
    shutil.copytree(REPO_ROOT / ".githooks", repo / ".githooks")
    (repo / ".github/workflows").mkdir(parents=True, exist_ok=True)
    for wf_file in sorted((REPO_ROOT / ".github/workflows").glob("*.yml")):
        shutil.copy2(wf_file, repo / ".github/workflows" / wf_file.name)
    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    (repo / "tools/repo/tests").mkdir()
    (repo / "tools/repo/tests/__init__.py").write_text("", encoding="utf-8")
    (repo / "tools/repo/tests/test_fixture_ownership.py").write_text(
        "import unittest\n"
        "from pathlib import Path\n\n"
        "from tools.repo.ownership import check_ownership\n\n\n"
        "class FixtureOwnershipTest(unittest.TestCase):\n"
        "    def test_clean_tree(self) -> None:\n"
        "        self.assertEqual(check_ownership(Path(__file__).resolve().parents[3])[0], [])\n",
        encoding="utf-8",
    )
    for _, mod_path, _ in EXPECTED_P02_MODULES:
        if mod_path == "docs":
            continue
        dst = repo / mod_path
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / mod_path / "AGENTS.md", dst / "AGENTS.md")
    for legal_rel in (
        Path("platform/apple/shared/legal/ACKNOWLEDGEMENTS.md"),
        Path("platform/apple/shared/legal/MPL-2.0.txt"),
    ):
        (repo / legal_rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / legal_rel, repo / legal_rel)
    shutil.copy2(REPO_ROOT / "perf/budgets.yaml", repo / "perf/budgets.yaml")
    shutil.copy2(REPO_ROOT / "perf/memory-ledger.yaml", repo / "perf/memory-ledger.yaml")
    if (REPO_ROOT / "perf/evidence").is_dir():
        shutil.copytree(REPO_ROOT / "perf/evidence", repo / "perf/evidence", dirs_exist_ok=True)
    shutil.copytree(REPO_ROOT / "shared/contracts/ts", repo / "shared/contracts/ts")
    shutil.copytree(
        REPO_ROOT / "features/content-filtering/ts",
        repo / "features/content-filtering/ts",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("node_modules", "dist"),
    )
    shutil.copytree(REPO_ROOT / "shared/contracts/fixtures", repo / "shared/contracts/fixtures")
    shutil.copytree(REPO_ROOT / "shared/contracts/sites", repo / "shared/contracts/sites")
    shutil.copytree(
        REPO_ROOT / "shared/tokens",
        repo / "shared/tokens",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("Tests", "test", "CHANGELOG.md"),
    )
    shutil.copytree(
        REPO_ROOT / "platform/web-extension",
        repo / "platform/web-extension",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("node_modules", "dist"),
    )
    shutil.copytree(
        REPO_ROOT / "tests/e2e",
        repo / "tests/e2e",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("node_modules", "dist", ".e2e", "*.test.ts", "CHANGELOG.md"),
    )

    _seed_minimal_skills_lock(repo)
    for harness_rel in (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json"):
        dst_cfg = repo / harness_rel
        dst_cfg.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / harness_rel, dst_cfg)
    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "chore: p02 fixture baseline")
    assert commit.returncode == 0, commit.stderr

    # Exclude symlinked .venv and node_modules (directory patterns in .gitignore do not match symlinks).
    exclude_file = repo / ".git/info/exclude"
    exclude_file.write_text(
        exclude_file.read_text(encoding="utf-8") + "\n.venv\nnode_modules\n",
        encoding="utf-8",
    )
    os.symlink(REPO_ROOT / ".venv", repo / ".venv")
    os.symlink(REPO_ROOT / "node_modules", repo / "node_modules")
    return repo


class P02ComponentLayoutTests(unittest.TestCase):
    """@task-P02 behavioral (B1-B5) and architecture (A1-A3) verification."""

    def _assert_module_folder_and_agents(self, mod: ModuleEntry) -> None:
        self.assertEqual(mod.release, "R1")
        expected_populated: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
            "consent": (("shared-contracts",), (), ("swift",)),
            "filter-settings": (("shared-contracts",), (), ("swift",)),
            "content-filtering": (("shared-contracts",), (), ("typescript",)),
            "model-management": (("shared-contracts",), (), ("swift",)),
            "shared-contracts": ((), (), ("swift", "typescript")),
            "tokens": ((), (), ("swift",)),
            "platform-web-extension": (
                ("shared-contracts", "tokens", "content-filtering"),
                (),
                ("typescript",),
            ),
            "platform-apple": (
                ("shared-contracts", "tokens", "consent", "filter-settings", "model-management"),
                (),
                ("swift",),
            ),
            "platform-apple-ios": (("platform-apple",), (), ("swift",)),
            "platform-apple-macos": (("platform-apple",), (), ("swift",)),
            "perf": ((), (), ("swift",)),
            "e2e": ((), (), ("typescript",)),
        }
        if mod.id in expected_populated:
            self.assertEqual(
                (mod.depends_on, mod.requirements, mod.languages),
                expected_populated[mod.id],
            )
        else:
            self.assertEqual((mod.depends_on, mod.requirements, mod.languages), ((), (), ()))
        mod_dir = REPO_ROOT / mod.path
        agents_file = mod_dir / "AGENTS.md"
        self.assertTrue(mod_dir.is_dir(), f"Missing module dir {mod.path}")
        self.assertTrue(agents_file.is_file(), f"Missing {mod.path}/AGENTS.md")

        lines = agents_file.read_text(encoding="utf-8").splitlines()
        self.assertGreaterEqual(len(lines), 5)
        self.assertLessEqual(
            len(lines),
            MAX_NESTED_AGENTS_LINES,
            f"{mod.path}/AGENTS.md exceeds {MAX_NESTED_AGENTS_LINES} lines ({len(lines)})",
        )
        self.assertNotIn("## Hard R1 Guardrails", "\n".join(lines))

        if mod.kind != "docs" and not mod.languages:
            entries = sorted(p.relative_to(mod_dir).as_posix() for p in mod_dir.rglob("*") if p.is_file())
            self.assertEqual(
                entries,
                ["AGENTS.md", "CHANGELOG.md"],
                f"{mod.path} must contain no source files or stubs before code cards land: {entries}",
            )

    def test_b1_component_folders_agents_and_r1_registry(self) -> None:
        """@task-P02 B1: each P02 module folder has concise AGENTS.md and R1 registry entry."""
        registry, errors = load_module_registry(REPO_ROOT)
        self.assertEqual(errors, [])
        assert registry is not None
        self.assertEqual(registry.target_tier, "Free")
        self.assertEqual(registry.target_release, "R1")
        self.assertEqual(
            [(mod.id, mod.path, mod.kind) for mod in registry.modules],
            list(EXPECTED_P02_MODULES),
        )
        for mod in registry.modules:
            with self.subTest(module=mod.id):
                self._assert_module_folder_and_agents(mod)

    def test_b2_unowned_file_fails_make_check_fast(self) -> None:
        """@task-P02 B2: a file outside every module and root_set fails make check-fast with OWN-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            baseline = subprocess.run(
                ["make", "check-fast"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(
                baseline.returncode,
                0,
                f"Baseline fixture failed make check-fast:\n{baseline.stdout}\n{baseline.stderr}",
            )

            rogue_rel = "unowned-scratch.txt"
            (fixture / rogue_rel).write_text("stray file outside any module\n", encoding="utf-8")

            proc = subprocess.run(
                ["make", "check-fast"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            combined = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotEqual(proc.returncode, 0, "make check-fast allowed unowned file")
            self.assertIn(rogue_rel, combined)
            self.assertIn("OWN-01", combined)

    def test_b3_overlapping_module_claims_fail_own_01(self) -> None:
        """@task-P02 B3: fixture registry with two modules claiming one path fails OWN-01 naming both."""
        with tempfile.TemporaryDirectory() as tmp:
            for label, contested_path, first_mod, second_mod, yaml_body in OVERLAP_REGISTRY_CASES:
                with self.subTest(case=label):
                    reg_file = Path(tmp) / f"{label}.yaml"
                    reg_file.write_text(yaml_body, encoding="utf-8")
                    errors, _ = check_ownership(REPO_ROOT, registry_path=reg_file)
                    joined = "\n".join(errors)
                    self.assertTrue(errors, f"OWN-01 unexpectedly accepted {label}")
                    self.assertIn("OWN-01", joined)
                    self.assertIn(contested_path, joined)
                    self.assertIn(first_mod, joined)
                    self.assertIn(second_mod, joined)

    def test_b4_current_tree_passes_own_01(self) -> None:
        """@task-P02 B4: OWN-01 passes cleanly on the current repository tree."""
        errors, stats = check_ownership(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(stats["modules"], len(EXPECTED_P02_MODULES))
        self.assertGreater(stats["files_checked"], 0)

    def test_b5_policy_gate_reports_protected_target_release_field(self) -> None:
        """@task-P02 B5: diff changing target_release in modules.yaml reports the field as protected."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            reg_path = fixture / REGISTRY_FILENAME
            updated = reg_path.read_text(encoding="utf-8").replace("target_release: R1", "target_release: R2", 1)
            reg_path.write_text(updated, encoding="utf-8")
            _git(fixture, "add", REGISTRY_FILENAME)
            commit = _git(fixture, "commit", "-m", "test: mutate protected target_release")
            self.assertEqual(commit.returncode, 0, commit.stderr)

            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual(code, 0, errors)
            self.assertEqual(errors, [])
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={REGISTRY_FILENAME}", rendered)
            self.assertIn(f"protected_field={REGISTRY_FILENAME}:target_release", rendered)

    def test_a1_r1_scope_includes_host_and_model_mgmt_excludes_r2_modules(self) -> None:
        """@task-P02 A1: R1 registry includes content-filtering host and model-management, excludes R2/external modules."""
        registry, errors = load_module_registry(REPO_ROOT)
        self.assertEqual(errors, [])
        assert registry is not None
        self.assertEqual(registry.target_release, "R1")

        ids = {mod.id for mod in registry.modules}
        self.assertIn("content-filtering", ids)
        self.assertIn("model-management", ids)
        self.assertTrue(
            ids.isdisjoint(EXCLUDED_R2_AND_EXTERNAL_MODULES),
            f"Forbidden R2/external modules found in registry: {ids & EXCLUDED_R2_AND_EXTERNAL_MODULES}",
        )
        self.assertFalse(
            (REPO_ROOT / "features/content-filtering/sites").exists(),
            "Local site plugin directory must not exist in unpolar (ADR-0068)",
        )
        for forbidden in EXCLUDED_R2_AND_EXTERNAL_MODULES:
            self.assertFalse((REPO_ROOT / "features" / forbidden).exists())
            self.assertFalse((REPO_ROOT / forbidden).exists())

    def test_a2_root_tooling_makefile_and_locks_belong_to_root_set_only(self) -> None:
        """@task-P02 A2: tools/repo/, Makefile, and root lock files belong to root_set and no module."""
        registry, errors = load_module_registry(REPO_ROOT)
        self.assertEqual(errors, [])
        assert registry is not None

        for rel_path in (
            "tools/repo/cli.py",
            "tools/repo/ownership.py",
            "Makefile",
            "uv.lock",
            "Package.resolved",
            "pnpm-lock.yaml",
            "architecture.lock.json",
            REGISTRY_FILENAME,
        ):
            with self.subTest(path=rel_path):
                classification, err = classify_path(rel_path, registry)
                self.assertIsNone(err)
                assert classification is not None
                self.assertEqual(classification.owner_kind, OwnerKind.ROOT)
                self.assertIsNone(classification.module_id)
                self.assertTrue(classification.is_root_set)

    def test_a3_apple_platform_paths_are_strictly_disjoint(self) -> None:
        """@task-P02 A3: section 5.3 and modules.yaml keep Apple shared/ios/macos paths strictly disjoint."""
        monorepo_doc = (REPO_ROOT / "docs/architecture/05-monorepo.md").read_text(encoding="utf-8")
        for doc_path in ("platform/apple/shared/", "platform/apple/ios/", "platform/apple/macos/"):
            self.assertIn(doc_path, monorepo_doc)

        registry, errors = load_module_registry(REPO_ROOT)
        self.assertEqual(errors, [])
        assert registry is not None

        apple_paths = {mod.id: mod.path for mod in registry.modules if mod.id.startswith("platform-apple")}
        self.assertEqual(
            apple_paths,
            {
                "platform-apple": "platform/apple/shared",
                "platform-apple-ios": "platform/apple/ios",
                "platform-apple-macos": "platform/apple/macos",
            },
        )
        for first, second in itertools.combinations(apple_paths.values(), 2):
            self.assertNotEqual(first, second)
            self.assertFalse(second.startswith(first + "/"))
            self.assertFalse(first.startswith(second + "/"))

    def test_own_01_rejects_case_folding_module_alias(self) -> None:
        """@task-P02 regression: paths differing only by case from a module prefix fail OWN-01."""
        registry, errors = load_module_registry(REPO_ROOT)
        self.assertEqual(errors, [])
        assert registry is not None

        for alias_path in ("Features/Consent/rogue.txt", "DOCS/x.md"):
            with self.subTest(path=alias_path):
                classification, err = classify_path(alias_path, registry)
                self.assertIsNone(classification)
                self.assertIsNotNone(err)
                assert err is not None
                self.assertIn("OWN-01", err)
                self.assertIn(alias_path, err)

    def test_own_01_rejects_nested_files_matching_root_globs(self) -> None:
        """@task-P02 regression: single-star root_set globs do not cross '/' into nested paths."""
        registry, errors = load_module_registry(REPO_ROOT)
        self.assertEqual(errors, [])
        assert registry is not None

        for nested_bad in (
            "tsconfig-evil/sub/x.json",
            "eslint.config.d/deep/payload.sh",
            "x/y/Foo.xcodeproj/a",
        ):
            with self.subTest(rejected=nested_bad):
                classification, err = classify_path(nested_bad, registry)
                self.assertIsNone(classification)
                self.assertIsNotNone(err)
                assert err is not None
                self.assertIn("OWN-01", err)
                self.assertIn(nested_bad, err)

        for root_ok in (
            "tsconfig.base.json",
            "eslint.config.mjs",
            "Unpolar.xcodeproj/project.pbxproj",
        ):
            with self.subTest(accepted=root_ok):
                classification, err = classify_path(root_ok, registry)
                self.assertIsNone(err)
                assert classification is not None
                self.assertEqual(classification.owner_kind, OwnerKind.ROOT)

    def test_own_01_staged_rejects_removed_registry_from_index(self) -> None:
        """@task-P02 regression: staged OWN-01 fails when modules.yaml is removed from the git index."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            baseline_errors, _ = check_ownership(fixture, staged=True)
            self.assertEqual(baseline_errors, [], f"Dirty baseline fixture: {baseline_errors}")

            rm_proc = _git(fixture, "rm", "--cached", REGISTRY_FILENAME)
            self.assertEqual(rm_proc.returncode, 0, rm_proc.stderr)
            self.assertTrue((fixture / REGISTRY_FILENAME).is_file())

            errors, _ = check_ownership(fixture, staged=True)
            self.assertEqual(
                errors,
                [f"OWN-01: {REGISTRY_FILENAME} is missing from the git index"],
            )


if __name__ == "__main__":
    unittest.main()
