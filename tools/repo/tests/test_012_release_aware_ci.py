"""Native behavioral and architecture tests for task 012 (B1-B5, A1-A3, @task-012)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.affected import compute_affected_for_repo, module_output_key
from tools.repo.behavioral_coverage import check_behavioral_coverage
from tools.repo.behavioral_runners import (
    TestOutcomeStatus,
    default_unittest_workers,
    run_python_unittest_parallel,
)
from tools.repo.behavioral_tags import discover_tests_in_tree
from tools.repo.ci_gate import evaluate_ci_gate
from tools.repo.gen_steps import (
    CI_WORKFLOW_REL,
    GATE_ID_RE,
    NIGHTLY_WORKFLOW_REL,
    build_workflows,
    check_generated_workflows,
    write_generated_workflows,
)
from tools.repo.hooks_audit import check_hooks_and_ci
from tools.repo.module_check import detect_zero_tests, run_module_check
from tools.repo.policy import run_plan
from tools.repo.release_scope import (
    ENV_RELEASE_VAR,
    ReleaseValidationMode,
    check_release_scope,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.tests.test_p02_component_layout import _init_p02_fixture_repo
from tools.repo.tests.test_p14_shared_checks_and_hooks import _init_p14_fixture

FIXTURE_MULTI_LANG_REGISTRY = """\
schema: 1
target_tier: Free
target_release: R1
root_set:
  - LICENSE
  - Makefile
  - modules.yaml
  - pyproject.toml
  - uv.lock
  - .python-version
  - architecture.lock.json
  - skills.lock.json
  - licenses.yaml
  - .agents/**
  - .claude/**
  - .codex/**
  - .entire/**
  - .githooks/**
  - .github/workflows/**
  - .github/actionlint.yaml
  - tools/repo/**
modules:
  - id: shared-contracts
    path: shared/contracts
    kind: shared
    languages: [swift, typescript]
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: filter-settings
    path: features/filter-settings
    kind: feature
    languages: [swift]
    depends_on: [shared-contracts]
    requirements: []
    release: R1
    device_perf: false
  - id: content-filtering
    path: features/content-filtering
    kind: feature
    languages: [swift, typescript]
    depends_on: [shared-contracts, filter-settings]
    requirements: []
    release: R1
    device_perf: true
    sites:
      - id: x
        release: R1
      - id: instagram
        release: R1
  - id: platform-apple
    path: platform/apple/shared
    kind: platform
    languages: [swift]
    depends_on: [content-filtering]
    requirements: []
    release: R1
    device_perf: true
  - id: fixture-py
    path: tools/fixture-py
    kind: tool
    languages: [python]
    depends_on: []
    requirements: []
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

COMPLETE_R1_RELEASE_REGISTRY = """\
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
  - id: shared-contracts
    path: shared/contracts
    kind: shared
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: tokens
    path: shared/tokens
    kind: shared
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: consent
    path: features/consent
    kind: feature
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: filter-settings
    path: features/filter-settings
    kind: feature
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: content-filtering
    path: features/content-filtering
    kind: feature
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
    sites:
      - id: x
        release: R1
      - id: instagram
        release: R1
  - id: model-management
    path: features/model-management
    kind: feature
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: platform-apple
    path: platform/apple/shared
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
    depends_on: [platform-apple]
    requirements: []
    release: R1
    device_perf: true
  - id: platform-apple-macos
    path: platform/apple/macos
    kind: platform
    languages: []
    depends_on: [platform-apple]
    requirements: []
    release: R1
    device_perf: true
  - id: platform-web-extension
    path: platform/web-extension
    kind: platform
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: perf
    path: perf
    kind: perf
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: website
    path: website
    kind: docs
    languages: []
    depends_on: []
    requirements: []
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


def _run_make(
    repo: Path,
    *args: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", "--no-print-directory", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _run_repo(
    repo: Path,
    *args: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    py_bin = str(repo / ".venv/bin/python")
    return subprocess.run(
        [py_bin, "tools/repo", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _init_light_release_fixture(tmp_dir: Path, registry_yaml: str) -> Path:
    repo = tmp_dir / "release-fixture"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")
    for rel in ("LICENSE", "Makefile", "pyproject.toml", "uv.lock", ".python-version"):
        shutil.copy2(REPO_ROOT / rel, repo / rel)
    (repo / "docs/architecture/specs").mkdir(parents=True)
    shutil.copy2(
        REPO_ROOT / "docs/architecture/02-product-business-architecture.md",
        repo / "docs/architecture/02-product-business-architecture.md",
    )
    shutil.copy2(
        REPO_ROOT / "docs/architecture/20-enforcement.md",
        repo / "docs/architecture/20-enforcement.md",
    )
    shutil.copy2(
        REPO_ROOT / "docs/architecture/specs/r1-delivery-contract.yaml",
        repo / "docs/architecture/specs/r1-delivery-contract.yaml",
    )
    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    (repo / "modules.yaml").write_text(registry_yaml, encoding="utf-8")
    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "chore: light 012 fixture")
    assert commit.returncode == 0, commit.stderr
    (repo / ".git/info/exclude").write_text(".venv\nbuild/\n", encoding="utf-8")
    os.symlink(REPO_ROOT / ".venv", repo / ".venv")
    return repo


class Task012ReleaseAwareCITests(unittest.TestCase):
    """@task-012 behavioral (B1-B5), architecture (A1-A3), and seeded deviation verification."""

    def test_b1_gen_steps_labels_gate_ids_and_covers_all_applicable_stage_b_gates(self) -> None:
        """@task-012 B1: each generated job label names its gate IDs and every applicable stage-B gate has a job (GEN-01)."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_light_release_fixture(Path(tmp), FIXTURE_MULTI_LANG_REGISTRY)
            proc = _run_repo(fixture, "gen-steps", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads(proc.stdout)

            ci_doc = yaml.safe_load((fixture / CI_WORKFLOW_REL).read_text(encoding="utf-8"))
            jobs = ci_doc["jobs"]
            self.assertIn("shared-contracts-swift", jobs)
            self.assertIn("shared-contracts-ts", jobs)
            self.assertIn("content-filtering-ts", jobs)
            self.assertIn("fixture-py-python", jobs)

            covered: set[str] = set()
            for job_id, job in jobs.items():
                if job_id in ("plan", "ci-gate"):
                    continue
                gates_in_label = GATE_ID_RE.findall(str(job["name"]))
                self.assertTrue(gates_in_label, f"Job '{job_id}' label missing gate IDs: {job['name']}")
                covered.update(gates_in_label)

            applicable = set(summary["applicable_stage_b_gates"])
            self.assertTrue(applicable, "Expected non-empty applicable stage-B gate set")
            self.assertEqual(applicable - covered, set(), f"Missing stage-B gates: {applicable - covered}")
            self.assertIn("CON-01", covered)
            self.assertIn("TYPE-01", covered)
            self.assertIn("TEST-01", covered)

            # Missing an applicable stage-B gate must fail closed when templates drop a gate.
            tpl_path = fixture / "tools/repo/workflow_templates.py"
            orig_tpl = tpl_path.read_text(encoding="utf-8")
            mutated_tpl = orig_tpl.replace(
                '"name": "shared secrets and repo-hygiene (HYG-01)"',
                '"name": "shared secrets and repo-hygiene (GEN-01)"',
                1,
            )
            self.assertNotEqual(orig_tpl, mutated_tpl)
            tpl_path.write_text(mutated_tpl, encoding="utf-8")
            omitted_proc = _run_repo(fixture, "gen-steps", "--check")
            omitted_out = f"{omitted_proc.stdout}\n{omitted_proc.stderr}"
            self.assertNotEqual(omitted_proc.returncode, 0, "gen-steps allowed missing applicable stage-B gate HYG-01")
            self.assertIn("HYG-01", omitted_out)
            self.assertIn("stage-B", omitted_out)

    def test_b2_stale_ci_workflow_fails_make_check_fast_and_seeded_skip_breaks_b2(self) -> None:
        """@task-012 B2: stale committed ci.yml fails make check-fast naming the file; seeded GEN-01 skip breaks B2."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p14_fixture(Path(tmp))
            ci_path = fixture / CI_WORKFLOW_REL
            original = ci_path.read_text(encoding="utf-8")

            # Seed stale generated workflow file.
            ci_path.write_text(original + "# stale manual drift\n", encoding="utf-8")
            _git(fixture, "add", CI_WORKFLOW_REL)
            commit = _git(fixture, "commit", "-m", "test: seed stale ci.yml")
            self.assertEqual(commit.returncode, 0, commit.stderr)

            proc = _run_make(fixture, "check-fast")
            combined = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotEqual(proc.returncode, 0, "make check-fast allowed stale ci.yml")
            self.assertIn("GEN-01", combined)
            self.assertIn(CI_WORKFLOW_REL, combined)

            staged_proc = _run_make(fixture, "check-fast", "STAGED=1")
            staged_out = f"{staged_proc.stdout}\n{staged_proc.stderr}"
            self.assertNotEqual(staged_proc.returncode, 0, "make check-fast STAGED=1 allowed stale ci.yml")
            self.assertIn(CI_WORKFLOW_REL, staged_out)

            # Seeded deviation #1: making GEN-01 skip ci.yml causes B2's stale-file detection to fail.
            gen_steps_copy = fixture / "tools/repo/gen_steps.py"
            orig_code = gen_steps_copy.read_text(encoding="utf-8")
            mutated_code = orig_code.replace(
                "targets: list[tuple[str, str, Path | None]] = [(CI_WORKFLOW_REL, bundle.ci_yaml, ci_output)]",
                "targets: list[tuple[str, str, Path | None]] = []",
                1,
            )
            self.assertNotEqual(orig_code, mutated_code)
            gen_steps_copy.write_text(mutated_code, encoding="utf-8")
            deviated = _run_repo(fixture, "gen-steps", "--check")
            self.assertEqual(
                deviated.returncode,
                0,
                f"Expected seeded deviation skipping ci.yml to let stale file pass:\n{deviated.stderr}",
            )

    def test_b3_env_unpolar_release_cannot_lower_protected_scope_and_seeded_override_breaks_b3(self) -> None:
        """@task-012 B3: UNPOLAR_RELEASE lowering protected target_release fails naming var and scope; seeded bypass breaks B3."""
        r2_registry = FIXTURE_MULTI_LANG_REGISTRY.replace("target_release: R1", "target_release: R2", 1)
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_light_release_fixture(Path(tmp), r2_registry)
            lowered_env = _clean_env({ENV_RELEASE_VAR: "R1"})

            for cmd in (
                ("check-release",),
                ("gen-steps", "--check"),
                ("affected", "--format", "github-outputs", "--changed-file", "docs/readme.md"),
            ):
                proc = _run_repo(fixture, *cmd, env=lowered_env)
                out = f"{proc.stdout}\n{proc.stderr}"
                self.assertNotEqual(proc.returncode, 0, f"{cmd} allowed {ENV_RELEASE_VAR}=R1 to lower R2")
                self.assertIn(ENV_RELEASE_VAR, out)
                self.assertIn("target_release='R2'", out)

            # Matching UNPOLAR_RELEASE=R2 succeeds cleanly.
            matching_proc = _run_repo(fixture, "check-release", env=_clean_env({ENV_RELEASE_VAR: "R2"}))
            self.assertEqual(matching_proc.returncode, 0, matching_proc.stderr)

            # Seeded deviation #2: letting UNPOLAR_RELEASE lower protected scope breaks B3.
            rel_scope_copy = fixture / "tools/repo/release_scope.py"
            orig_src = rel_scope_copy.read_text(encoding="utf-8")
            mutated_src = orig_src.replace(
                "    if RELEASE_ORDER[override] < RELEASE_ORDER[registry.target_release]:",
                "    if False and RELEASE_ORDER[override] < RELEASE_ORDER[registry.target_release]:",
                1,
            ).replace(
                "    if override != registry.target_release:",
                "    if False and override != registry.target_release:",
                1,
            )
            self.assertNotEqual(orig_src, mutated_src)
            rel_scope_copy.write_text(mutated_src, encoding="utf-8")
            deviated = _run_repo(fixture, "check-release", env=lowered_env)
            self.assertEqual(
                deviated.returncode,
                0,
                f"Expected seeded deviation allowing UNPOLAR_RELEASE downgrade to pass:\n{deviated.stderr}",
            )

    def test_b4_incomplete_r1_registry_fails_release_validation_and_seeded_bypass_breaks_b4(self) -> None:
        """@task-012 B4: release validation rejects a registry lacking an R1 module naming missing portion even with zero work selected."""
        with tempfile.TemporaryDirectory() as tmp:
            # Complete R1 registry passes release validation.
            complete = _init_light_release_fixture(Path(tmp) / "complete", COMPLETE_R1_RELEASE_REGISTRY)
            ok_errs, ok_stats = check_release_scope(complete, mode=ReleaseValidationMode.RELEASE, env={})
            self.assertEqual(ok_errs, [], ok_errs)
            self.assertEqual(ok_stats["mode"], "release")

            # Remove model-management from the R1 registry: docs-only diff selects zero work for it,
            # yet final release validation MUST fail naming model-management and its missing R1 portions.
            incomplete_yaml = COMPLETE_R1_RELEASE_REGISTRY.replace(
                "  - id: model-management\n"
                "    path: features/model-management\n"
                "    kind: feature\n"
                "    languages: []\n"
                "    depends_on: []\n"
                "    requirements: []\n"
                "    release: R1\n"
                "    device_perf: true\n",
                "",
                1,
            )
            self.assertNotIn("id: model-management", incomplete_yaml)
            incomplete = _init_light_release_fixture(Path(tmp) / "incomplete", incomplete_yaml)

            # Confirm a docs-only diff selects zero non-docs modules (missing module selects no work).
            selection, aff_errs = compute_affected_for_repo(incomplete, changed_files=["docs/notes.md"])
            self.assertEqual(aff_errs, [])
            assert selection is not None
            self.assertEqual(selection.selected_module_ids, ("docs",))
            self.assertEqual(selection.module_tasks, ())

            rel_proc = _run_repo(incomplete, "check-release", "--mode", "release")
            rel_out = f"{rel_proc.stdout}\n{rel_proc.stderr}"
            self.assertNotEqual(rel_proc.returncode, 0, "release validation allowed missing R1 module")
            self.assertIn("model-management", rel_out)
            self.assertIn("REQ-LOCAL-INFERENCE", rel_out)
            self.assertIn("REQ-MODEL-ATOMIC", rel_out)

            # Missing bundled R1 site also fails release validation naming REQ-SITE-CHOICE.
            no_ig_yaml = COMPLETE_R1_RELEASE_REGISTRY.replace("      - id: instagram\n        release: R1\n", "", 1)
            no_ig = _init_light_release_fixture(Path(tmp) / "no-ig", no_ig_yaml)
            ig_errs, _ = check_release_scope(no_ig, mode=ReleaseValidationMode.RELEASE, env={})
            self.assertTrue(any("instagram" in e and "REQ-SITE-CHOICE" in e for e in ig_errs), ig_errs)

            # Seeded deviation #3: bypassing release completeness lets incomplete R1 pass -> B4 fails.
            rel_scope_copy = incomplete / "tools/repo/release_scope.py"
            orig_src = rel_scope_copy.read_text(encoding="utf-8")
            mutated_src = orig_src.replace(
                "    if mode is ReleaseValidationMode.RELEASE:\n"
                "        errors.extend(check_r1_release_completeness(root, registry, staged=staged))",
                "    if False and mode is ReleaseValidationMode.RELEASE:\n"
                "        errors.extend(check_r1_release_completeness(root, registry, staged=staged))",
                1,
            )
            self.assertNotEqual(orig_src, mutated_src)
            rel_scope_copy.write_text(mutated_src, encoding="utf-8")
            deviated = _run_repo(incomplete, "check-release", "--mode", "release")
            self.assertEqual(
                deviated.returncode,
                0,
                f"Expected seeded deviation bypassing release completeness to pass:\n{deviated.stderr}",
            )

    def test_b5_module_selecting_zero_tests_fails_generated_job_instead_of_passing_empty(self) -> None:
        """@task-012 B5: a module whose generated module-check job selects zero tests fails instead of passing empty."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_light_release_fixture(Path(tmp), FIXTURE_MULTI_LANG_REGISTRY)
            wf_errs, bundle = write_generated_workflows(fixture)
            self.assertEqual(wf_errs, [], wf_errs)
            assert bundle is not None

            # Confirm generated job command for fixture-py runs `make module-check MODULE=fixture-py LANG=python`.
            py_job = bundle.ci_doc["jobs"]["fixture-py-python"]
            run_lines = [s.get("run", "") for s in py_job["steps"] if isinstance(s.get("run"), str)]
            self.assertIn("make module-check MODULE=fixture-py LANG=python", run_lines)

            # Case 1: empty test file with 0 test methods -> unittest prints "Ran 0 tests" -> MUST FAIL.
            mod_dir = fixture / "tools/fixture-py"
            mod_dir.mkdir(parents=True)
            (mod_dir / "test_empty.py").write_text("import unittest\n", encoding="utf-8")
            empty_res = run_module_check(fixture, module_id="fixture-py", language="python")
            self.assertTrue(empty_res.errors, "module-check passed on 0 executed tests")
            self.assertTrue(any("executed 0 tests" in err for err in empty_res.errors), empty_res.errors)

            # Case 2: adding 1 real test makes the exact same generated command pass and emit results JSON.
            (mod_dir / "test_empty.py").write_text(
                "import unittest\n\n\n"
                "class RealFixtureTest(unittest.TestCase):\n"
                "    def test_passes(self) -> None:\n"
                "        self.assertEqual(1 + 1, 2)\n",
                encoding="utf-8",
            )
            ok_proc = _run_make(fixture, "module-check", "MODULE=fixture-py", "LANG=python")
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
            result_json = fixture / "build/results/fixture-py/module-check-python.json"
            self.assertTrue(result_json.is_file())
            record = json.loads(result_json.read_text(encoding="utf-8"))
            self.assertEqual(record["status"], "pass")
            self.assertEqual(len(record["commit"]), 40)

            # Swift 6 dual-runner (XCTest + Swift Testing) and Vitest zero-test boundaries.
            self.assertFalse(
                detect_zero_tests(
                    "swiftpm",
                    "Executed 0 tests, with 0 failures (0 unexpected)\nTest run with 4 tests passed after 0.01s.",
                )
            )
            self.assertFalse(
                detect_zero_tests(
                    "swiftpm",
                    "Executed 3 tests, with 0 failures (0 unexpected)\nTest run with 0 tests passed.",
                )
            )
            self.assertTrue(
                detect_zero_tests(
                    "swiftpm",
                    "Executed 0 tests, with 0 failures (0 unexpected)\nTest run with 0 tests passed.",
                )
            )
            self.assertTrue(detect_zero_tests("vitest", "No test files found, exiting with code 1"))
            self.assertFalse(detect_zero_tests("vitest", "Test Files  1 passed (1)\nTests  3 passed (3)"))

    def test_a1_make_impact_and_generated_ci_plan_select_identical_modules(self) -> None:
        """@task-012 A1: make impact and the generated pipeline select the exact same modules for the same diff."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_light_release_fixture(Path(tmp), FIXTURE_MULTI_LANG_REGISTRY)
            wf_errs, bundle = write_generated_workflows(fixture)
            self.assertEqual(wf_errs, [], wf_errs)
            assert bundle is not None

            ci_jobs = bundle.ci_doc["jobs"]
            module_job_flags: dict[str, str] = {
                spec.job_id: module_output_key(spec.module_id) for spec in bundle.module_jobs
            }
            # Every generated module job must gate directly on its plan output flag.
            for job_id, flag in module_job_flags.items():
                self.assertIn(f"needs.plan.outputs.{flag} == 'true'", ci_jobs[job_id]["if"])
                self.assertIn(flag, ci_jobs["plan"]["outputs"])

            for changed in (
                ["shared/contracts/messages.json"],
                ["features/filter-settings/Filter.swift"],
                ["tools/fixture-py/core.py"],
                ["docs/guide.md"],
            ):
                impact_sel, imp_errs = compute_affected_for_repo(fixture, changed_files=changed)
                self.assertEqual(imp_errs, [])
                assert impact_sel is not None

                code, plan_errs, plan_out = run_plan(
                    fixture,
                    event_name="",
                    base_sha="",
                    changed_files=changed,
                )
                self.assertEqual(code, 0, plan_errs)
                outputs = dict(line.split("=", 1) for line in plan_out.splitlines() if "=" in line)

                ci_selected_modules = sorted(
                    {
                        spec.module_id
                        for spec in bundle.module_jobs
                        if outputs.get(module_output_key(spec.module_id)) == "true"
                    }
                )
                impact_modules_with_lang = sorted(mod.module_id for mod in impact_sel.selected_modules if mod.languages)
                self.assertEqual(
                    ci_selected_modules,
                    impact_modules_with_lang,
                    f"Mismatch for diff {changed}: CI={ci_selected_modules}, impact={impact_modules_with_lang}",
                )
                self.assertEqual(json.loads(outputs["affected_modules"]), list(impact_sel.selected_module_ids))

    def test_a2_generated_pipeline_contains_p01_stage1_swift_pol01_p15_evidence_and_nightly_shell(self) -> None:
        """@task-012 A2: generated CI includes P01 checks, check-fast-portable, check-fast-swift, POL-01/PKG-01, P15 evidence, fan-in, and nightly shell."""
        # Live repository workflows must match fresh generation with zero drift and pass actionlint + hooks_audit.
        drift_errs, bundle = check_generated_workflows(REPO_ROOT, env={})
        self.assertEqual(drift_errs, [], drift_errs)
        assert bundle is not None

        hooks_errs, _ = check_hooks_and_ci(REPO_ROOT)
        self.assertEqual(hooks_errs, [], hooks_errs)
        for wf_rel in (CI_WORKFLOW_REL, NIGHTLY_WORKFLOW_REL):
            parsed_wf = yaml.safe_load((REPO_ROOT / wf_rel).read_text(encoding="utf-8"))
            self.assertIsInstance(parsed_wf, dict, wf_rel)
            self.assertIsInstance(parsed_wf.get("jobs"), dict, wf_rel)

        jobs = bundle.ci_doc["jobs"]
        for required_job in (
            "plan",
            "check-fast-portable",
            "hygiene",
            "policy-gate",
            "policy-approval",
            "actionlint",
            "check-changelog",
            "check-behavioral-coverage",
            "check-fast-swift",
            "check-apple",
            "check-behavioral-evidence",
            "check-r1-performance",
            "ci-gate",
        ):
            self.assertIn(required_job, jobs, f"Missing required CI job '{required_job}'")

        # 3-stage fail-fast: Stage 2 Swift & evidence jobs depend on Stage 1 (plan, check-fast-portable, hygiene).
        stage1 = {"plan", "check-fast-portable", "hygiene"}
        self.assertTrue(stage1 <= set(jobs["check-fast-swift"]["needs"]))
        self.assertIn("check-fast-swift", jobs["check-apple"]["needs"])
        for spec in bundle.module_jobs:
            if spec.language == "swift":
                self.assertIn("check-fast-swift", jobs[spec.job_id]["needs"])
            self.assertTrue(stage1 <= set(jobs[spec.job_id]["needs"]))

        # POL-01 / PKG-01 protected-paths block.
        self.assertEqual(jobs["policy-approval"]["environment"], "protected-paths")
        self.assertIn("POL-01", jobs["policy-gate"]["name"])
        self.assertIn("PKG-01", jobs["policy-gate"]["name"])

        # Artifact upload on module jobs and non-clobbering download + --verify-results fan-in on exact GITHUB_SHA.
        fanin_steps = jobs["check-behavioral-evidence"]["steps"]
        download_steps = [step for step in fanin_steps if "actions/download-artifact@" in str(step.get("uses", ""))]
        self.assertEqual(len(download_steps), 1, fanin_steps)
        self.assertIs(download_steps[0]["with"]["merge-multiple"], False)
        self.assertTrue(
            any("make check-behavioral-evidence" in str(step.get("run", "")) for step in fanin_steps),
            fanin_steps,
        )
        # check-behavioral-coverage downloads exact-commit portable results and passes REUSE_RESULTS.
        cov_steps = jobs["check-behavioral-coverage"]["steps"]
        cov_dl = [step for step in cov_steps if "actions/download-artifact@" in str(step.get("uses", ""))]
        self.assertEqual(len(cov_dl), 1, cov_steps)
        self.assertEqual(cov_dl[0]["with"]["name"], "results-portable-${{ github.sha }}")
        self.assertEqual(cov_dl[0]["with"]["path"], "build/results")
        self.assertTrue(
            any("REUSE_RESULTS=build/results/python-unittest.json" in str(step.get("run", "")) for step in cov_steps),
            cov_steps,
        )
        self.assertIn("!failure() && !cancelled()", jobs["check-apple"]["if"])
        for macos_job in (
            jobs["check-fast-swift"],
            jobs["check-apple"],
            bundle.nightly_doc["jobs"]["check-all-macos"],
        ):
            self.assertTrue(
                any("make sync-macos-tools" in str(step.get("run", "")) for step in macos_job["steps"]),
                macos_job,
            )
        self.assertEqual(
            bundle.nightly_doc["jobs"]["check-all-macos"].get("if"),
            "github.event_name == 'workflow_dispatch'",
        )
        strict_bundle, strict_errs = build_workflows(REPO_ROOT, env={}, macos_ci_advisory=False)
        self.assertEqual(strict_errs, [], strict_errs)
        assert strict_bundle is not None
        self.assertIn("!failure() && !cancelled()", strict_bundle.ci_doc["jobs"]["check-apple"]["if"])
        self.assertNotIn("if", strict_bundle.nightly_doc["jobs"]["check-all-macos"])

        # End-to-end exact-commit fan-in verification (--verify-results) across nested artifact directories
        # with Unpolar.xcodeproj Xcode Swift tests deferred to check-apple and zero filename collisions.
        with tempfile.TemporaryDirectory() as tmp:
            p14_fixture, _ = _init_p14_fixture(Path(tmp))
            (p14_fixture / "Unpolar.xcodeproj").mkdir()
            apple_test = p14_fixture / "platform/apple/ios/Tests/FixtureAppleTests.swift"
            apple_test.parent.mkdir(parents=True)
            apple_test.write_text(
                'import Testing\n@Test("@task-P14 fixture xcode test") func fixtureApple() {}\n',
                encoding="utf-8",
            )
            _git(p14_fixture, "add", "platform/apple/ios/Tests/FixtureAppleTests.swift")
            commit_proc = _git(p14_fixture, "commit", "-m", "test: add xcode swift test for fan-in check")
            self.assertEqual(commit_proc.returncode, 0, commit_proc.stderr)
            head_sha = _git(p14_fixture, "rev-parse", "HEAD").stdout.strip()

            py_run = _run_repo(p14_fixture, "run-python-tests", "--results-dir", "build/stage1-results")
            self.assertEqual(py_run.returncode, 0, py_run.stderr)

            fanin_dir = p14_fixture / "build/fanin-results"
            portable_dir = fanin_dir / f"results-portable-{head_sha}"
            portable_dir.mkdir(parents=True)
            shutil.copy2(
                p14_fixture / "build/stage1-results/python-unittest.json",
                portable_dir / "python-unittest.json",
            )
            for mod_name in ("platform-apple", "perf"):
                mod_dir = fanin_dir / f"results-{mod_name}-swift-{head_sha}"
                mod_dir.mkdir(parents=True)
                (mod_dir / "module-check-swift.json").write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "kind": "module-check",
                            "commit": head_sha,
                            "dirty": False,
                            "module": mod_name,
                            "language": "swift",
                            "status": "pass",
                            "results": [],
                        }
                    )
                    + "\n",
                    encoding="utf-8",
                )

            fanin_ok = check_behavioral_coverage(
                p14_fixture,
                base=f"{head_sha}~1",
                commit=head_sha,
                results_dir=fanin_dir,
                verify_results=True,
            )
            self.assertEqual(fanin_ok.errors, [], fanin_ok.errors)
            self.assertEqual(fanin_ok.stats["apple_xcode_via_check_apple"], 1)

            # A failed module-check artifact in any nested artifact directory fails fan-in verification.
            bad_mod_json = fanin_dir / f"results-perf-swift-{head_sha}/module-check-swift.json"
            bad_data = json.loads(bad_mod_json.read_text(encoding="utf-8"))
            bad_data["status"] = "fail"
            bad_mod_json.write_text(json.dumps(bad_data) + "\n", encoding="utf-8")
            fanin_bad = check_behavioral_coverage(
                p14_fixture,
                base=f"{head_sha}~1",
                commit=head_sha,
                results_dir=fanin_dir,
                verify_results=True,
            )
            self.assertTrue(any("module-check status is 'fail'" in e for e in fanin_bad.errors), fanin_bad.errors)

        # Scheduled nightly shell provisioned without stub/R2 jobs.
        nightly_doc = bundle.nightly_doc
        self.assertEqual(nightly_doc["on"]["schedule"], [{"cron": "0 2 * * *"}])
        self.assertIn("check-all-portable", nightly_doc["jobs"])

        # Dynamic ci-gate requires selected ubuntu module jobs and fan-in evidence job.
        needs_ok = {
            "plan": {"result": "success"},
            "check-fast-portable": {"result": "success"},
            "check-changelog": {"result": "success"},
            "check-behavioral-coverage": {"result": "success"},
            "check-traceability": {"result": "success"},
            "hygiene": {"result": "success"},
            "policy-gate": {"result": "success"},
            "policy-approval": {"result": "skipped"},
            "actionlint": {"result": "skipped"},
            "check-r1-performance": {"result": "success"},
            "check-behavioral-evidence": {"result": "success"},
            "shared-contracts-ts": {"result": "success"},
        }
        self.assertEqual(
            evaluate_ci_gate(
                needs=needs_ok,
                plan_outputs={
                    "run_actionlint": "false",
                    "run_behavioral_evidence": "true",
                    "run_shared_contracts": "true",
                },
                policy_outputs={"needs_maintainer_approval": "false"},
            ),
            [],
        )
        skipped_mod = evaluate_ci_gate(
            needs={**needs_ok, "shared-contracts-ts": {"result": "skipped"}},
            plan_outputs={
                "run_actionlint": "false",
                "run_behavioral_evidence": "true",
                "run_shared_contracts": "true",
            },
            policy_outputs={"needs_maintainer_approval": "false"},
        )
        self.assertTrue(any("shared-contracts-ts" in e for e in skipped_mod), skipped_mod)

    def test_a3_r1_generated_workflows_contain_zero_export_training_or_cloudkit_sync_cases(self) -> None:
        """@task-012 A3: R1 generated CI and Nightly workflows pull no export, training, or CloudKit sync cases (REL-01)."""
        ci_text = (REPO_ROOT / CI_WORKFLOW_REL).read_text(encoding="utf-8")
        nightly_text = (REPO_ROOT / NIGHTLY_WORKFLOW_REL).read_text(encoding="utf-8")
        combined = f"{ci_text}\n{nightly_text}"
        for forbidden in (
            "feedback-collection",
            "training-export",
            "device-sync",
            "unpolar-training",
            "unpolar-premium",
            "CloudKit",
            "StoreKit",
            "PAIR-01",
            "DATA-01",
            "CFG-01",
            "CAT-01",
            "TOOL-01",
            "MEAS-01",
            "PERF-07",
        ):
            self.assertNotIn(forbidden, combined, f"Forbidden R2/R3 marker '{forbidden}' leaked into R1 workflows")

        # Attempting to generate R1 workflows from a registry containing a deferred R2/R3 module fails REL-01.
        with tempfile.TemporaryDirectory() as tmp:
            bad_reg = (
                FIXTURE_MULTI_LANG_REGISTRY
                + "  - id: training-export\n"
                + "    path: features/training-export\n"
                + "    kind: feature\n"
                + "    languages: [swift]\n"
                + "    depends_on: []\n"
                + "    requirements: []\n"
                + "    release: R1\n"
                + "    device_perf: false\n"
            )
            fixture = _init_light_release_fixture(Path(tmp), bad_reg)
            bundle, errs = build_workflows(fixture, env={})
            self.assertIsNone(bundle)
            self.assertTrue(any("REL-01" in e and "training-export" in e for e in errs), errs)

        # Verify _init_p02_fixture_repo still passes make check-steps after copying workflows.
        with tempfile.TemporaryDirectory() as tmp:
            p02_fixture = _init_p02_fixture_repo(Path(tmp))
            steps_proc = _run_make(p02_fixture, "check-steps")
            self.assertEqual(steps_proc.returncode, 0, steps_proc.stderr)

    def test_parallel_unittest_runner_preserves_order_and_isolates_failures(self) -> None:
        """@task-012: parallel per-file unittest execution preserves deterministic order and isolates file failures."""
        self.assertEqual(default_unittest_workers(1), 1)
        self.assertGreaterEqual(default_unittest_workers(4), 1)

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            tests_dir = fixture / "tools/repo/tests"
            tests_dir.mkdir(parents=True, exist_ok=True)
            (tests_dir / "__init__.py").write_text("", encoding="utf-8")
            (tests_dir / "test_alpha.py").write_text(
                "import unittest\n"
                "class AlphaTests(unittest.TestCase):\n"
                '    def test_pass_one(self) -> None:\n        """@task-012 pass."""\n        self.assertEqual(1, 1)\n',
                encoding="utf-8",
            )
            (tests_dir / "test_beta.py").write_text(
                "import unittest\n"
                "class BetaTests(unittest.TestCase):\n"
                '    def test_fail_one(self) -> None:\n        """@task-012 fail."""\n        self.assertEqual(1, 2)\n',
                encoding="utf-8",
            )
            discovered, parse_errs = discover_tests_in_tree(fixture)
            self.assertEqual(parse_errs, [])
            selected = [t for t in discovered if t.file_path.endswith(("test_alpha.py", "test_beta.py"))]
            self.assertEqual(len(selected), 2)

            records = run_python_unittest_parallel(fixture, selected, max_workers=2)
            self.assertEqual([r.test_id for r in records], [t.test_id for t in selected])
            by_name = {r.name: r.status for r in records}
            self.assertEqual(by_name["test_pass_one"], TestOutcomeStatus.PASSED)
            self.assertEqual(by_name["test_fail_one"], TestOutcomeStatus.FAILED)


if __name__ == "__main__":
    unittest.main()
