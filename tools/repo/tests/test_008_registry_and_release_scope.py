"""Native behavioral and architecture tests for 008 (B1-B6, A1-A3, @task-008)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.repo.architecture_sync import check_architecture_sync
from tools.repo.behavioral_runners import TestOutcomeStatus, run_python_unittest_subprocess
from tools.repo.behavioral_tags import BehavioralTest, TestLanguage, TestRunner
from tools.repo.ownership import (
    REGISTRY_FILENAME,
    OwnerKind,
    classify_path,
    load_module_registry,
)
from tools.repo.policy import run_policy_gate
from tools.repo.release_scope import load_contract_requirement_sets
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

MINIMAL_VALID_REGISTRY = """\
schema: 1
target_tier: Free
target_release: R1
root_set:
  - LICENSE
  - Makefile
  - modules.yaml
  - pyproject.toml
  - uv.lock
  - architecture.lock.json
  - tools/repo/**
modules:
  - id: consent
    path: features/consent
    kind: feature
    languages: []
    depends_on: []
    requirements: [REQ-INFORMED-CONSENT]
    release: R1
    device_perf: false
  - id: filter-settings
    path: features/filter-settings
    kind: feature
    languages: []
    depends_on: [consent]
    requirements: [REQ-AGENCY]
    release: R1
    device_perf: false
  - id: docs
    path: docs
    kind: docs
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
"""


def _run_cli(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "tools.repo", "--root", str(repo), *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )


def _init_minimal_fixture(tmp_dir: Path, registry_yaml: str = MINIMAL_VALID_REGISTRY) -> Path:
    """Create a fast, self-contained git fixture with minimal valid R1 registry and synced docs."""
    repo = tmp_dir / "fixture-008"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in ("LICENSE", "Makefile", "pyproject.toml", "uv.lock", "architecture.lock.json"):
        shutil.copy2(REPO_ROOT / rel, repo / rel)

    (repo / "docs/architecture/specs").mkdir(parents=True)
    shutil.copy2(
        REPO_ROOT / "docs/architecture/02-product-business-architecture.md",
        repo / "docs/architecture/02-product-business-architecture.md",
    )
    shutil.copy2(
        REPO_ROOT / "docs/architecture/specs/r1-delivery-contract.yaml",
        repo / "docs/architecture/specs/r1-delivery-contract.yaml",
    )
    (repo / "tools/repo").mkdir(parents=True)
    (repo / "tools/repo/placeholder.py").write_text("VALUE = 1\n", encoding="utf-8")
    shutil.copy2(
        REPO_ROOT / "tools/repo/protected-paths.yaml",
        repo / "tools/repo/protected-paths.yaml",
    )

    for mod_dir in ("features/consent", "features/filter-settings"):
        (repo / mod_dir).mkdir(parents=True)
        (repo / mod_dir / "README.md").write_text(f"# {mod_dir}\n", encoding="utf-8")

    (repo / REGISTRY_FILENAME).write_text(registry_yaml, encoding="utf-8")
    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "chore: minimal 008 fixture")
    assert commit.returncode == 0, commit.stderr
    return repo


class Task008RegistryAndReleaseScopeTests(unittest.TestCase):
    """@task-008 behavioral (B1-B6) and architecture (A1-A3) verification."""

    def test_b1_overlapping_paths_and_unowned_file_fail_own_01(self) -> None:
        """@task-008 B1: overlapping module paths and an unowned source file each fail OWN-01 naming file and modules."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_minimal_fixture(Path(tmp))

            overlap_reg = Path(tmp) / "overlap.yaml"
            overlap_reg.write_text(
                MINIMAL_VALID_REGISTRY
                + "  - id: consent-nested\n"
                + "    path: features/consent/nested\n"
                + "    kind: feature\n"
                + "    languages: []\n"
                + "    depends_on: []\n"
                + "    requirements: []\n"
                + "    release: R1\n"
                + "    device_perf: false\n",
                encoding="utf-8",
            )
            res_overlap = _run_cli(fixture, "check-ownership", "--registry", str(overlap_reg))
            self.assertNotEqual(res_overlap.returncode, 0)
            self.assertIn("OWN-01", res_overlap.stderr)
            self.assertIn("features/consent/nested", res_overlap.stderr)
            self.assertIn("consent", res_overlap.stderr)
            self.assertIn("consent-nested", res_overlap.stderr)

            unowned_rel = "scratch/unowned.swift"
            (fixture / unowned_rel).parent.mkdir(parents=True)
            (fixture / unowned_rel).write_text("struct Stray {}\n", encoding="utf-8")
            res_unowned = _run_cli(fixture, "check-ownership")
            self.assertNotEqual(res_unowned.returncode, 0)
            self.assertIn("OWN-01", res_unowned.stderr)
            self.assertIn(unowned_rel, res_unowned.stderr)
            self.assertIn("unowned", res_unowned.stderr)

    def test_b2_traversal_case_alias_and_symlink_escape_fail_own_01(self) -> None:
        """@task-008 B2: repo traversal, case-aliased paths, and module-escaping symlinks each fail OWN-01 naming path and rule."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture = _init_minimal_fixture(tmp_path)

            # 1. Path leaving the repository (traversal in module path).
            traversal_reg = tmp_path / "traversal.yaml"
            traversal_reg.write_text(
                MINIMAL_VALID_REGISTRY.replace("path: features/consent", "path: ../outside-consent"),
                encoding="utf-8",
            )
            res_trav = _run_cli(fixture, "check-ownership", "--registry", str(traversal_reg))
            self.assertNotEqual(res_trav.returncode, 0)
            self.assertIn("OWN-01", res_trav.stderr)
            self.assertIn("../outside-consent", res_trav.stderr)
            self.assertIn("traversal", res_trav.stderr)

            # 2a. Case-aliased module paths in registry.
            case_reg = tmp_path / "case-alias.yaml"
            case_reg.write_text(
                MINIMAL_VALID_REGISTRY
                + "  - id: consent-upper\n"
                + "    path: Features/Consent\n"
                + "    kind: feature\n"
                + "    languages: []\n"
                + "    depends_on: []\n"
                + "    requirements: []\n"
                + "    release: R1\n"
                + "    device_perf: false\n",
                encoding="utf-8",
            )
            res_case_mod = _run_cli(fixture, "check-ownership", "--registry", str(case_reg))
            self.assertNotEqual(res_case_mod.returncode, 0)
            self.assertIn("OWN-01", res_case_mod.stderr)
            self.assertIn("Features/Consent", res_case_mod.stderr)
            self.assertIn("case-folding alias", res_case_mod.stderr)

            # 2b. Two staged files differing only by case (works deterministically on case-insensitive FS).
            blob_sha = _git(fixture, "hash-object", "-w", "features/consent/README.md").stdout.strip()
            self.assertEqual(
                _git(
                    fixture,
                    "update-index",
                    "--add",
                    "--cacheinfo",
                    f"100644,{blob_sha},features/consent/readme.md",
                ).returncode,
                0,
            )
            res_case_file = _run_cli(fixture, "check-ownership", "--staged")
            self.assertNotEqual(res_case_file.returncode, 0)
            self.assertIn("OWN-01", res_case_file.stderr)
            self.assertIn("features/consent/readme.md", res_case_file.stderr)
            self.assertIn("case-folding alias", res_case_file.stderr)
            _git(fixture, "rm", "--cached", "-q", "features/consent/readme.md")

            # 2c. Directory-level case-folding alias (Domain/A.swift vs domain/B.swift).
            self.assertEqual(
                _git(
                    fixture,
                    "update-index",
                    "--add",
                    "--cacheinfo",
                    f"100644,{blob_sha},features/consent/Domain/A.swift",
                ).returncode,
                0,
            )
            self.assertEqual(
                _git(
                    fixture,
                    "update-index",
                    "--add",
                    "--cacheinfo",
                    f"100644,{blob_sha},features/consent/domain/B.swift",
                ).returncode,
                0,
            )
            res_case_dir = _run_cli(fixture, "check-ownership", "--staged")
            self.assertNotEqual(res_case_dir.returncode, 0)
            self.assertIn("OWN-01", res_case_dir.stderr)
            self.assertIn("features/consent/domain", res_case_dir.stderr)
            self.assertIn("case-folding alias", res_case_dir.stderr)
            _git(
                fixture,
                "rm",
                "--cached",
                "-q",
                "features/consent/Domain/A.swift",
                "features/consent/domain/B.swift",
            )

            # 3. Symlink escaping its owning module (working tree and staged).
            escape_link = fixture / "features/consent/escape.md"
            os.symlink("../filter-settings/README.md", escape_link)
            res_sym = _run_cli(fixture, "check-ownership")
            self.assertNotEqual(res_sym.returncode, 0)
            self.assertIn("OWN-01", res_sym.stderr)
            self.assertIn("features/consent/escape.md", res_sym.stderr)
            self.assertIn("symlink escapes owning module", res_sym.stderr)

            _git(fixture, "add", "features/consent/escape.md")
            res_sym_staged = _run_cli(fixture, "check-ownership", "--staged")
            self.assertNotEqual(res_sym_staged.returncode, 0)
            self.assertIn("OWN-01", res_sym_staged.stderr)
            self.assertIn("features/consent/escape.md", res_sym_staged.stderr)
            self.assertIn("symlink escapes owning module", res_sym_staged.stderr)

    def test_b3_forbidden_r1_edges_training_module_and_tier_rules_rel_01(self) -> None:
        """@task-008 B3: collection/sync/export, training, CloudKit, and Premium fail REL-01 in every release; imported sites and user models require R5."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture = _init_minimal_fixture(tmp_path)

            # 1. Collection/sync/export modules fail REL-01 in both R1 and R2 (ADR-0081).
            for release in ("R1", "R2"):
                for forbidden_mod in ("training-export", "device-sync", "feedback-collection"):
                    with self.subTest(release=release, forbidden_mod=forbidden_mod):
                        bad_reg = tmp_path / f"{release.lower()}-forbidden-{forbidden_mod}.yaml"
                        bad_reg.write_text(
                            MINIMAL_VALID_REGISTRY.replace("target_release: R1", f"target_release: {release}").replace(
                                "depends_on: [consent]", f"depends_on: [consent, {forbidden_mod}]"
                            )
                            + f"  - id: {forbidden_mod}\n"
                            + f"    path: features/{forbidden_mod}\n"
                            + "    kind: feature\n"
                            + "    languages: []\n"
                            + "    depends_on: []\n"
                            + "    requirements: []\n"
                            + f"    release: {release}\n"
                            + "    device_perf: false\n",
                            encoding="utf-8",
                        )
                        res = _run_cli(fixture, "check-release", "--registry", str(bad_reg))
                        self.assertNotEqual(res.returncode, 0, f"REL-01 allowed {release} -> {forbidden_mod}")
                        self.assertIn("REL-01", res.stderr)
                        self.assertIn(forbidden_mod, res.stderr)

            # 2. Registry declaring a training module fails REL-01.
            train_reg = tmp_path / "training-mod.yaml"
            train_reg.write_text(
                MINIMAL_VALID_REGISTRY
                + "  - id: local-training\n"
                + "    path: features/local-training\n"
                + "    kind: feature\n"
                + "    languages: []\n"
                + "    depends_on: []\n"
                + "    requirements: []\n"
                + "    release: R2\n"
                + "    device_perf: false\n",
                encoding="utf-8",
            )
            res_train = _run_cli(fixture, "check-release", "--registry", str(train_reg))
            self.assertNotEqual(res_train.returncode, 0)
            self.assertIn("REL-01", res_train.stderr)
            self.assertIn("local-training", res_train.stderr)

            # 3. R3 Free rejects local imports until R5 and still rejects Premium.
            r3_free_base = MINIMAL_VALID_REGISTRY.replace("target_release: R1", "target_release: R3")
            imports = r3_free_base.replace(
                "requirements: [REQ-AGENCY]",
                "requirements: [REQ-AGENCY, REQ-IMPORTED-SITES, REQ-USER-MODELS]",
            )
            import_reg = tmp_path / "free-imports.yaml"
            import_reg.write_text(imports, encoding="utf-8")
            early = _run_cli(fixture, "check-release", "--registry", str(import_reg))
            self.assertNotEqual(early.returncode, 0)
            for requirement in ("REQ-IMPORTED-SITES", "REQ-USER-MODELS"):
                self.assertIn(f"requirement '{requirement}' (R5)", early.stderr)

            import_reg.write_text(imports.replace("target_release: R3", "target_release: R5"), encoding="utf-8")
            allowed = _run_cli(fixture, "check-release", "--registry", str(import_reg))
            self.assertEqual(allowed.returncode, 0, allowed.stderr)

            example = REPO_ROOT / "docs/architecture/specs/modules.example.yaml"
            res_example = _run_cli(REPO_ROOT, "check-release", "--registry", str(example))
            self.assertEqual(res_example.returncode, 0, res_example.stderr)

            r3_premium_reg = tmp_path / "r3-free-premium-mod.yaml"
            r3_premium_reg.write_text(
                r3_free_base
                + "  - id: unpolar-premium\n"
                + "    path: features/unpolar-premium\n"
                + "    kind: feature\n"
                + "    languages: [swift]\n"
                + "    depends_on: []\n"
                + "    requirements: []\n"
                + "    release: R3\n"
                + "    device_perf: false\n",
                encoding="utf-8",
            )
            res_r3_prem = _run_cli(fixture, "check-release", "--registry", str(r3_premium_reg))
            self.assertNotEqual(res_r3_prem.returncode, 0)
            self.assertIn("REL-01", res_r3_prem.stderr)
            self.assertIn("unpolar-premium", res_r3_prem.stderr)

            # 4. CloudKit import, iCloud entitlement, and project.yml CloudKit/StoreKit fail REL-01 in R1 closure.
            ck_file = fixture / "features/consent/CloudProbe.swift"
            ck_file.write_text("import CloudKit\n", encoding="utf-8")
            res_ck = _run_cli(fixture, "check-release")
            self.assertNotEqual(res_ck.returncode, 0)
            self.assertIn("REL-01", res_ck.stderr)
            self.assertIn("CloudProbe.swift", res_ck.stderr)
            ck_file.unlink()

            ent_file = fixture / "features/consent/Test.entitlements"
            ent_file.write_text(
                "<plist><dict><key>com.apple.developer.icloud-container-environment</key><string>Production</string></dict></plist>\n",
                encoding="utf-8",
            )
            res_ent = _run_cli(fixture, "check-release")
            self.assertNotEqual(res_ent.returncode, 0)
            self.assertIn("REL-01", res_ent.stderr)
            self.assertIn("Test.entitlements", res_ent.stderr)
            ent_file.unlink()

            proj_file = fixture / "project.yml"
            proj_file.write_text(
                "targets:\n  App:\n    dependencies:\n      - sdk: CloudKit.framework\n", encoding="utf-8"
            )
            res_proj = _run_cli(fixture, "check-release")
            self.assertNotEqual(res_proj.returncode, 0)
            self.assertIn("REL-01", res_proj.stderr)
            self.assertIn("project.yml", res_proj.stderr)

    def test_release_registry_enforces_the_first_supported_release_of_each_requirement(self) -> None:
        """@task-008 REL-01: requirements without a supported release stay unavailable."""
        cases = (
            ("REQ-ENGINE-OPT-CATALOG", "R3", True),
            ("REQ-MULTI-BROWSER-EXTENSION", "R3", False),
            ("REQ-MULTI-BROWSER-EXTENSION", "R4", True),
            ("REQ-IMPORTED-SITES", "R4", False),
            ("REQ-USER-MODELS", "R4", False),
            ("REQ-LOCAL-PAIR-COLLECTION", "R6", False),
            ("REQ-PAID-AUTO-TRAINING", "R6", False),
        )
        with tempfile.TemporaryDirectory() as tmp:
            registry = Path(tmp) / "registry.yaml"
            for requirement, release, allowed in cases:
                with self.subTest(requirement=requirement, release=release):
                    content = MINIMAL_VALID_REGISTRY.replace("target_release: R1", f"target_release: {release}")
                    registry.write_text(content.replace("REQ-AGENCY", requirement), encoding="utf-8")
                    result = _run_cli(REPO_ROOT, "check-release", "--registry", str(registry))
                    if allowed:
                        self.assertEqual(result.returncode, 0, result.stderr)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn("REL-01", result.stderr)
                        self.assertIn(requirement, result.stderr)
                        self.assertIn("is not scheduled for", result.stderr)

    def test_b4_unknown_requirement_and_missing_dependency_fail_naming_id(self) -> None:
        """@task-008 B4: an unknown requirement ID and a dependency on a nonexistent module ID each fail naming the ID."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture = _init_minimal_fixture(tmp_path)

            unknown_req_reg = tmp_path / "unknown-req.yaml"
            unknown_req_reg.write_text(
                MINIMAL_VALID_REGISTRY.replace("REQ-INFORMED-CONSENT", "REQ-DOES-NOT-EXIST"),
                encoding="utf-8",
            )
            for cmd in ("check-ownership", "check-release"):
                with self.subTest(case="unknown-req", cmd=cmd):
                    res = _run_cli(fixture, cmd, "--registry", str(unknown_req_reg))
                    self.assertNotEqual(res.returncode, 0)
                    self.assertIn("REQ-DOES-NOT-EXIST", res.stderr)

            unknown_dep_reg = tmp_path / "unknown-dep.yaml"
            unknown_dep_reg.write_text(
                MINIMAL_VALID_REGISTRY.replace("depends_on: [consent]", "depends_on: [ghost-module]"),
                encoding="utf-8",
            )
            for cmd in ("check-ownership", "check-release"):
                with self.subTest(case="unknown-dep", cmd=cmd):
                    res = _run_cli(fixture, cmd, "--registry", str(unknown_dep_reg))
                    self.assertNotEqual(res.returncode, 0)
                    self.assertIn("ghost-module", res.stderr)

    def test_b5_check_open_source_license_and_private_premium_refs(self) -> None:
        """@task-008 @REQ-OPEN-SOURCE B5: wrong license and private Premium reference in lock/pipeline fail OSS-01 naming the file; live repo passes."""
        live = _run_cli(REPO_ROOT, "check-open-source")
        self.assertEqual(live.returncode, 0, live.stderr)
        self.assertIn("OSS-01: OK", live.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_minimal_fixture(Path(tmp))
            baseline = _run_cli(fixture, "check-open-source")
            self.assertEqual(baseline.returncode, 0, baseline.stderr)

            # 1. Wrong license (MIT instead of Apache-2.0) fails OSS-01 naming LICENSE.
            (fixture / "LICENSE").write_text("MIT License\nPermission is hereby granted...\n", encoding="utf-8")
            res_lic = _run_cli(fixture, "check-open-source")
            self.assertNotEqual(res_lic.returncode, 0)
            self.assertIn("OSS-01", res_lic.stderr)
            self.assertIn("LICENSE", res_lic.stderr)
            shutil.copy2(REPO_ROOT / "LICENSE", fixture / "LICENSE")

            # 2. Private Premium repo reference in a lock file fails OSS-01 naming the file.
            lock_rel = "Package.resolved"
            (fixture / lock_rel).write_text(
                '{"pins": [{"location": "https://github.com/bajor/unpolar-premium.git"}]}\n',
                encoding="utf-8",
            )
            res_lock = _run_cli(fixture, "check-open-source")
            self.assertNotEqual(res_lock.returncode, 0)
            self.assertIn("OSS-01", res_lock.stderr)
            self.assertIn(lock_rel, res_lock.stderr)
            (fixture / lock_rel).unlink()

            # 3. Premium credential reference in a pipeline, project.yml, and module source each fail OSS-01.
            wf_rel = ".github/workflows/ci.yml"
            (fixture / wf_rel).parent.mkdir(parents=True, exist_ok=True)
            (fixture / wf_rel).write_text("env:\n  TOKEN: ${{ secrets.PREMIUM_GITHUB_TOKEN }}\n", encoding="utf-8")
            res_wf = _run_cli(fixture, "check-open-source")
            self.assertNotEqual(res_wf.returncode, 0)
            self.assertIn("OSS-01", res_wf.stderr)
            self.assertIn(wf_rel, res_wf.stderr)
            (fixture / wf_rel).unlink()

            proj_rel = "project.yml"
            (fixture / proj_rel).write_text(
                "packages:\n  Premium:\n    url: https://github.com/bajor/unpolar-premium.git\n",
                encoding="utf-8",
            )
            res_proj = _run_cli(fixture, "check-open-source")
            self.assertNotEqual(res_proj.returncode, 0)
            self.assertIn("OSS-01", res_proj.stderr)
            self.assertIn(proj_rel, res_proj.stderr)
            (fixture / proj_rel).unlink()

            mod_rel = "features/consent/Link.swift"
            (fixture / mod_rel).write_text('let repo = "github.com/bajor/unpolar-premium"\n', encoding="utf-8")
            res_mod = _run_cli(fixture, "check-open-source")
            self.assertNotEqual(res_mod.returncode, 0)
            self.assertIn("OSS-01", res_mod.stderr)
            self.assertIn(mod_rel, res_mod.stderr)
            (fixture / mod_rel).unlink()

            # 4. Corrupted modules.yaml fails OSS-01 closed instead of silently skipping module scans.
            (fixture / REGISTRY_FILENAME).write_text("schema: [unclosed\n", encoding="utf-8")
            res_corrupt = _run_cli(fixture, "check-open-source")
            self.assertNotEqual(res_corrupt.returncode, 0)
            self.assertIn("OSS-01", res_corrupt.stderr)
            self.assertIn(REGISTRY_FILENAME, res_corrupt.stderr)

    def test_b6_minimal_valid_registry_and_live_repo_pass(self) -> None:
        """@task-008 B6: minimal valid registry and live repository pass both OWN-01 and REL-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_minimal_fixture(Path(tmp))
            own_res = _run_cli(fixture, "check-ownership")
            rel_res = _run_cli(fixture, "check-release")
            self.assertEqual(own_res.returncode, 0, own_res.stderr)
            self.assertEqual(rel_res.returncode, 0, rel_res.stderr)

        live_own = _run_cli(REPO_ROOT, "check-ownership")
        live_rel = _run_cli(REPO_ROOT, "check-release")
        self.assertEqual(live_own.returncode, 0, live_own.stderr)
        self.assertEqual(live_rel.returncode, 0, live_rel.stderr)
        self.assertEqual(check_architecture_sync(REPO_ROOT), [])

        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("tools/repo check-release", makefile_text)
        self.assertIn("$(MAKE) check-repo", makefile_text)

    def test_a1_no_module_lists_training_repository_requirements(self) -> None:
        """@task-008 A1: no module in modules.yaml lists a requirement assigned to the training repository; seeding one fails REL-01."""
        registry, reg_errs = load_module_registry(REPO_ROOT)
        self.assertEqual(reg_errs, [])
        assert registry is not None

        contract_sets, contract_errs = load_contract_requirement_sets(REPO_ROOT)
        self.assertEqual(contract_errs, [])
        assert contract_sets is not None
        self.assertIn("REQ-MEASURED-RELEASE", contract_sets.training_only)
        self.assertIn("REQ-OPEN-TRAINING", contract_sets.training_only)

        for mod in registry.modules:
            overlap = set(mod.requirements) & contract_sets.training_only
            self.assertEqual(
                overlap,
                set(),
                f"Module '{mod.id}' lists training-repository requirement(s): {sorted(overlap)}",
            )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture = _init_minimal_fixture(tmp_path)
            seeded = tmp_path / "training-req.yaml"
            seeded.write_text(
                MINIMAL_VALID_REGISTRY.replace("REQ-INFORMED-CONSENT", "REQ-MEASURED-RELEASE"),
                encoding="utf-8",
            )
            res = _run_cli(fixture, "check-release", "--registry", str(seeded))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("REL-01", res.stderr)
            self.assertIn("REQ-MEASURED-RELEASE", res.stderr)

    def test_a2_policy_gate_reports_lowered_target_release_and_requirements_edit(self) -> None:
        """@task-008 A2: lowering target_release or editing a module's requirements reports the protected field (POL-01)."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_minimal_fixture(
                Path(tmp),
                registry_yaml=MINIMAL_VALID_REGISTRY.replace("target_release: R1", "target_release: R2"),
            )
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            # 1. Lowering target_release from R2 to R1 reports modules.yaml:target_release.
            reg_path = fixture / REGISTRY_FILENAME
            reg_path.write_text(
                reg_path.read_text(encoding="utf-8").replace("target_release: R2", "target_release: R1", 1),
                encoding="utf-8",
            )
            _git(fixture, "add", REGISTRY_FILENAME)
            _git(fixture, "commit", "-m", "test: lower target_release")
            code_rel, errs_rel, out_rel = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual(code_rel, 0, errs_rel)
            self.assertEqual(errs_rel, [])
            self.assertIn("needs_maintainer_approval=true", out_rel)
            self.assertIn(f"protected_field={REGISTRY_FILENAME}:target_release", out_rel)

            # 2. Editing a module's requirements reports modules.yaml:modules.consent.requirements.
            _git(fixture, "checkout", "-B", "edit-reqs", base_sha)
            reg_path.write_text(
                reg_path.read_text(encoding="utf-8").replace(
                    "requirements: [REQ-INFORMED-CONSENT]",
                    "requirements: [REQ-INFORMED-CONSENT, REQ-FREE]",
                    1,
                ),
                encoding="utf-8",
            )
            _git(fixture, "add", REGISTRY_FILENAME)
            _git(fixture, "commit", "-m", "test: edit module requirements")
            code_req, errs_req, out_req = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual(code_req, 0, errs_req)
            self.assertEqual(errs_req, [])
            self.assertIn("needs_maintainer_approval=true", out_req)
            self.assertIn(f"protected_field={REGISTRY_FILENAME}:modules.consent.requirements", out_req)

    def test_a3_tools_repo_in_root_set_and_docs_architecture_in_docs_module(self) -> None:
        """@task-008 A3: a file under tools/repo/ belongs to root_set and one under docs/architecture/ belongs to docs module."""
        registry, errors = load_module_registry(REPO_ROOT)
        self.assertEqual(errors, [])
        assert registry is not None

        tool_cls, tool_err = classify_path("tools/repo/release_scope.py", registry)
        self.assertIsNone(tool_err)
        assert tool_cls is not None
        self.assertEqual(tool_cls.owner_kind, OwnerKind.ROOT)
        self.assertIsNone(tool_cls.module_id)
        self.assertTrue(tool_cls.is_root_set)

        doc_cls, doc_err = classify_path("docs/architecture/05-monorepo.md", registry)
        self.assertIsNone(doc_err)
        assert doc_cls is not None
        self.assertEqual(doc_cls.owner_kind, OwnerKind.MODULE)
        self.assertEqual(doc_cls.module_id, "docs")

    def test_ci_commit_and_reuse_results_do_not_leak_into_nested_tests(self) -> None:
        """@task-008: outer CI COMMIT/REUSE_RESULTS env vars are scrubbed for child unittest subprocesses."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "env-probe-repo"
            probe = fixture / "tests/test_env_probe.py"
            probe.parent.mkdir(parents=True)
            os.symlink(REPO_ROOT / "tools", fixture / "tools")
            probe.write_text(
                "import os, unittest\n"
                "class ProbeTest(unittest.TestCase):\n"
                "    def test_scrubbed(self):\n"
                "        self.assertNotIn('COMMIT', os.environ)\n"
                "        self.assertNotIn('REUSE_RESULTS', os.environ)\n"
                "        self.assertNotIn('BEFORE_SHA', os.environ)\n",
                encoding="utf-8",
            )
            test_spec = BehavioralTest(
                test_id="tests/test_env_probe.py::ProbeTest::test_scrubbed",
                file_path="tests/test_env_probe.py",
                line=3,
                language=TestLanguage.PYTHON,
                runner=TestRunner.UNITTEST,
                name="ProbeTest.test_scrubbed",
                task_ids=("008",),
                entry_ids=(),
                req_ids=(),
                scope_tags=frozenset(),
                malformed_tags=(),
            )
            with mock.patch.dict(
                os.environ,
                {
                    "COMMIT": "0" * 40,
                    "REUSE_RESULTS": "/tmp/stale-results.json",
                    "BEFORE_SHA": "1" * 40,
                },
            ):
                records = run_python_unittest_subprocess(fixture, [test_spec])
            self.assertEqual(len(records), 1, records)
            self.assertEqual(records[0].status, TestOutcomeStatus.PASSED, records[0].message)


if __name__ == "__main__":
    unittest.main()
