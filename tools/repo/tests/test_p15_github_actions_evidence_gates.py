"""Native behavioral and architecture tests for P15 (B1, B2, B4-B6, A1, A2, @task-P15)."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.device_lab import (
    DEVICE_LAB_ENABLED,
    DEVICE_LAB_PYTHON_BIN,
    DEVICE_LOCK_CLI,
    FloorDevice,
    WorkflowSurface,
    build_device_lab_lock_command,
    evaluate_device_lab_eligibility,
    generate_device_lab_jobs,
    run_device_lab,
)
from tools.repo.hooks_audit import check_hooks_and_ci

REPO_ROOT = Path(__file__).resolve().parents[3]
CLEAN_ENV_DROP = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "GIT_ASKPASS",
    "BASE_SHA",
    "BEFORE_SHA",
    "EVENT_NAME",
    "REF_NAME",
    "COMMIT",
    "DEVICE_CLASS",
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "STAGED",
    "GITHUB_EVENT_NAME",
    "GITHUB_REF",
    "GITHUB_STEP_SUMMARY",
    "GITHUB_OUTPUT",
)


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in CLEAN_ENV_DROP}
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra:
        env.update(extra)
    return env


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )


def _run_make(
    cwd: Path,
    *args: str,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=_clean_env(extra_env),
        check=False,
    )


def _init_p15_fixture(tmp_dir: Path) -> tuple[Path, str]:
    """Create a minimal git repository fixture exercising real Makefile + tools/repo gates."""
    repo = tmp_dir / "fixture-p15"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in ("Makefile", ".gitignore"):
        shutil.copy2(REPO_ROOT / rel, repo / rel)
    shutil.copytree(REPO_ROOT / ".githooks", repo / ".githooks")
    (repo / ".github/workflows").mkdir(parents=True)
    shutil.copy2(REPO_ROOT / ".github/workflows/ci.yml", repo / ".github/workflows/ci.yml")
    shutil.copy2(REPO_ROOT / ".github/actionlint.yaml", repo / ".github/actionlint.yaml")
    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    (repo / "tools/repo/tests").mkdir(parents=True)
    (repo / "tools/repo/tests/__init__.py").write_text("", encoding="utf-8")

    (repo / "docs/architecture/r1-delivery/tasks").mkdir(parents=True)
    (repo / "docs/architecture/r1-delivery/tasks/P15-github-actions-evidence-gates.md").write_text(
        '---\nid: "P15"\nstatus: Planned\n---\n# P15\n', encoding="utf-8"
    )
    (repo / "docs/guide.md").write_text("# Guide\n", encoding="utf-8")

    (repo / "modules.yaml").write_text(
        "schema: 1\ntarget_tier: Free\ntarget_release: R1\nroot_set:\n"
        "  - Makefile\n  - modules.yaml\n  - .gitignore\n  - .githooks/**\n"
        "  - .github/workflows/**\n  - .github/actionlint.yaml\n  - tools/repo/**\n"
        "modules:\n"
        "  - id: consent\n    path: features/consent\n    kind: feature\n    languages: []\n"
        "    depends_on: []\n    requirements: []\n    release: R1\n    device_perf: false\n"
        "  - id: filter-settings\n    path: features/filter-settings\n    kind: feature\n"
        "    languages: []\n    depends_on: []\n    requirements: []\n    release: R1\n"
        "    device_perf: false\n"
        "  - id: docs\n    path: docs\n    kind: docs\n    languages: []\n    depends_on: []\n"
        "    requirements: []\n    release: R1\n    device_perf: false\n",
        encoding="utf-8",
    )

    for mod_id, rel_dir in (("consent", "features/consent"), ("filter-settings", "features/filter-settings")):
        mod_dir = repo / rel_dir
        mod_dir.mkdir(parents=True)
        (mod_dir / "CHANGELOG.md").write_text(
            f"# Changelog: {mod_id}\n\n## Unreleased\n\n### Added\n\n### Changed\n\n### Fixed\n\n### Removed\n",
            encoding="utf-8",
        )
        (mod_dir / "core.py").write_text("VALUE = 1\n", encoding="utf-8")

    (repo / "features/consent/test_consent_device.py").write_text(
        "import unittest\n\n"
        "class ConsentDeviceTests(unittest.TestCase):\n"
        "    def test_consent_on_device(self) -> None:\n"
        '        """@task-P15 @device verifies consent persistence on device."""\n'
        "        self.assertTrue(True)\n\n"
        "    def test_consent_plain_host(self) -> None:\n"
        '        """@task-P15 verifies consent logic on host."""\n'
        "        self.assertTrue(True)\n",
        encoding="utf-8",
    )
    (repo / "perf").mkdir(parents=True)
    (repo / "perf/workloads.yaml").write_text(
        "schema: 1\nworkloads:\n"
        "  - id: x-scroll-30s\n    delivered: true\n    devices: [floor-mobile, floor-mac]\n"
        "  - id: future-r2-workload\n    delivered: false\n    devices: [floor-mobile]\n",
        encoding="utf-8",
    )

    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "chore: baseline fixture")
    assert commit.returncode == 0, commit.stderr
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    (repo / ".git/info/exclude").write_text(".venv\nbuild/\n", encoding="utf-8")
    os.symlink(REPO_ROOT / ".venv", repo / ".venv")
    return repo, base_sha


class P15GitHubActionsEvidenceGatesTests(unittest.TestCase):
    """Verify P15 behavioral scenarios B1, B2, B4-B6, A1, A2, and seeded deviations."""

    def test_b1_ci_workflow_evidence_jobs_template_no_continue_on_error_and_no_history(self) -> None:
        """@task-P15 B1: active PR evidence jobs, disabled device-lab template, zero continue-on-error, no verification/history."""
        self.assertFalse(DEVICE_LAB_ENABLED)
        self.assertEqual(check_hooks_and_ci(REPO_ROOT)[0], [])
        self.assertFalse((REPO_ROOT / "verification/history").exists())

        doc = yaml.safe_load((REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        jobs = doc["jobs"]
        self.assertIn("check-changelog", jobs)
        self.assertIn("check-behavioral-coverage", jobs)
        self.assertIn("check-r1-performance", jobs)
        for job_id, job in jobs.items():
            self.assertNotEqual(job.get("continue-on-error"), True, f"job {job_id} allows continue-on-error")
            runs_on = job.get("runs-on")
            runs_on_list = [runs_on] if isinstance(runs_on, str) else (runs_on or [])
            self.assertNotIn("self-hosted", runs_on_list, f"job {job_id} uses forbidden self-hosted runner (ADR-0092)")
            for step in job.get("steps", []):
                self.assertNotEqual(step.get("continue-on-error"), True, f"step in {job_id} allows continue-on-error")

        # Verify generator template eligibility across CI, nightly, and release surfaces.
        for ref in ("refs/heads/main", "refs/heads/perf/p09", "refs/heads/bump/decisionkit"):
            decision = evaluate_device_lab_eligibility(
                surface=WorkflowSurface.CI, event_name="push", ref_name=ref, docs_only=False
            )
            self.assertTrue(decision.eligible, ref)
            self.assertFalse(decision.run_device_lab, "disabled until 017b")

        pr_decision = evaluate_device_lab_eligibility(
            surface=WorkflowSurface.CI,
            event_name="pull_request",
            ref_name="refs/heads/r1/p15-feature",
            docs_only=False,
        )
        self.assertFalse(pr_decision.eligible)
        docs_decision = evaluate_device_lab_eligibility(
            surface=WorkflowSurface.CI, event_name="push", ref_name="refs/heads/main", docs_only=True
        )
        self.assertFalse(docs_decision.eligible)
        self.assertTrue(
            evaluate_device_lab_eligibility(
                surface=WorkflowSurface.NIGHTLY,
                event_name="schedule",
                ref_name="refs/heads/main",
                docs_only=False,
            ).eligible
        )
        self.assertTrue(
            evaluate_device_lab_eligibility(
                surface=WorkflowSurface.RELEASE,
                event_name="push",
                ref_name="refs/tags/v1.0.0",
                docs_only=False,
            ).eligible
        )
        for surface in (WorkflowSurface.CI, WorkflowSurface.NIGHTLY, WorkflowSurface.RELEASE):
            generated = generate_device_lab_jobs(surface=surface, enabled=False)
            self.assertEqual(set(generated.keys()), {"check-r1-performance"})
            self.assertEqual(generated["check-r1-performance"]["runs-on"], "ubuntu-latest")

        # Seeded deviation #1: setting continue-on-error: true on check-behavioral-coverage fails B1.
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p15_fixture(Path(tmp))
            wf_path = fixture / ".github/workflows/ci.yml"
            wf_doc = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
            wf_doc["jobs"]["check-behavioral-coverage"]["steps"][-1]["continue-on-error"] = True
            wf_path.write_text(yaml.safe_dump(wf_doc, sort_keys=False), encoding="utf-8")
            errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(any("continue-on-error" in e and ".github/workflows/ci.yml" in e for e in errs), errs)

            # Standalone verification/history files are also rejected.
            shutil.copy2(REPO_ROOT / ".github/workflows/ci.yml", wf_path)
            history_file = fixture / "verification/history/legacy.md"
            history_file.parent.mkdir(parents=True)
            history_file.write_text("# forbidden\n", encoding="utf-8")
            hist_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(any("verification/history/legacy.md" in e for e in hist_errs), hist_errs)

    def test_b2_missing_changelog_and_failing_linked_behavioral_test_fail_naming_rule_and_file(self) -> None:
        """@task-P15 B2: missing changelog entry and failing linked behavioral test fail naming rule and file."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p15_fixture(Path(tmp))

            # Seeded case 1: code edit in features/consent without CHANGELOG.md update.
            (fixture / "features/consent/core.py").write_text("VALUE = 2\n", encoding="utf-8")
            _git(fixture, "add", "features/consent/core.py")
            _git(fixture, "commit", "-m", "feat(consent): seeded missing changelog")
            chg_proc = _run_make(fixture, "check-changelog", f"BASE_SHA={base_sha}")
            chg_out = chg_proc.stdout + chg_proc.stderr
            self.assertNotEqual(chg_proc.returncode, 0, chg_out)
            self.assertIn("CHG-01", chg_out)
            self.assertIn("features/consent/CHANGELOG.md", chg_out)

            # Seeded case 2: changelog entry linked to a failing native behavioral test on exact commit.
            (fixture / "features/consent/CHANGELOG.md").write_text(
                "# Changelog: consent\n\n## Unreleased\n\n### Changed\n"
                "- [consent-20261212-01] (consent-flow) Seed failing behavioral test.\n",
                encoding="utf-8",
            )
            failing_test = fixture / "features/consent/test_seeded_failure.py"
            failing_test.write_text(
                "import unittest\n\n"
                "class SeededFailureTests(unittest.TestCase):\n"
                "    def test_seeded_linked_failure(self) -> None:\n"
                '        """@task-P15 @entry-consent-20261212-01 seeded failing behavioral check."""\n'
                "        self.assertEqual(1, 2)\n",
                encoding="utf-8",
            )
            _git(fixture, "add", "features/consent/CHANGELOG.md", "features/consent/test_seeded_failure.py")
            _git(fixture, "commit", "-m", "test(consent): seeded failing behavioral test")
            head_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            bdd_proc = _run_make(
                fixture,
                "check-behavioral-coverage",
                f"BASE_SHA={base_sha}",
                f"COMMIT={head_sha}",
            )
            bdd_out = bdd_proc.stdout + bdd_proc.stderr
            self.assertNotEqual(bdd_proc.returncode, 0, bdd_out)
            self.assertIn("BDD-01", bdd_out)
            self.assertIn("features/consent/test_seeded_failure.py", bdd_out)

    def test_b4_clean_change_passes_and_docs_only_skips_device_lab_cleanly(self) -> None:
        """@task-P15 B4: clean change passes every PR gate and docs-only skips device-lab cleanly."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p15_fixture(Path(tmp))

            # Docs-only change skips device-lab on both PR and main push.
            (fixture / "docs/guide.md").write_text("# Guide\n\nUpdated docs.\n", encoding="utf-8")
            _git(fixture, "add", "docs/guide.md")
            _git(fixture, "commit", "-m", "docs: update guide")
            docs_pr = _run_make(
                fixture,
                "plan",
                "EVENT_NAME=pull_request",
                "REF_NAME=refs/heads/docs/update",
                f"BASE_SHA={base_sha}",
            )
            self.assertEqual(docs_pr.returncode, 0, docs_pr.stderr)
            self.assertIn("docs_only=true", docs_pr.stdout)
            self.assertIn("device_lab_eligible=false", docs_pr.stdout)
            self.assertIn("run_device_lab=false", docs_pr.stdout)

            docs_main = _run_make(
                fixture,
                "plan",
                "EVENT_NAME=push",
                "REF_NAME=refs/heads/main",
                f"BEFORE_SHA={base_sha}",
                "BASE_SHA=",
            )
            self.assertEqual(docs_main.returncode, 0, docs_main.stderr)
            self.assertIn("docs_only=true", docs_main.stdout)
            self.assertIn("run_device_lab=false", docs_main.stdout)

            # Clean behavioral change passes changelog, exact-commit behavioral coverage, and hooks/CI.
            (fixture / "features/consent/core.py").write_text("VALUE = 3\n", encoding="utf-8")
            (fixture / "features/consent/CHANGELOG.md").write_text(
                "# Changelog: consent\n\n## Unreleased\n\n### Changed\n"
                "- [consent-20261212-02] (consent-flow) Update consent core value.\n",
                encoding="utf-8",
            )
            (fixture / "features/consent/test_clean_change.py").write_text(
                "import unittest\n\n"
                "class CleanConsentTests(unittest.TestCase):\n"
                "    def test_clean_linked_behavior(self) -> None:\n"
                '        """@task-P15 @entry-consent-20261212-02 clean passing behavioral check."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            _git(fixture, "add", "features/consent")
            _git(fixture, "commit", "-m", "feat(consent): clean change with changelog and test")
            head_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            self.assertEqual(_run_make(fixture, "check-changelog", f"BASE_SHA={base_sha}").returncode, 0)
            bdd_ok = _run_make(
                fixture,
                "check-behavioral-coverage",
                f"BASE_SHA={base_sha}",
                f"COMMIT={head_sha}",
            )
            self.assertEqual(bdd_ok.returncode, 0, bdd_ok.stdout + bdd_ok.stderr)
            self.assertEqual(_run_make(fixture, "check-hooks-and-ci").returncode, 0)

            # ci-gate requires hosted check-r1-performance to succeed and rejects failure/skip.
            base_needs = {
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
            }
            gate_ok = _run_make(
                REPO_ROOT,
                "ci-gate",
                extra_env={
                    "NEEDS_JSON": json.dumps(base_needs),
                    "PLAN_JSON": json.dumps({"run_actionlint": "false", "run_device_lab": "false"}),
                    "POLICY_JSON": json.dumps({"needs_maintainer_approval": "false"}),
                },
            )
            self.assertEqual(gate_ok.returncode, 0, gate_ok.stdout + gate_ok.stderr)

            bad_needs = {**base_needs, "check-r1-performance": {"result": "skipped"}}
            gate_bad = _run_make(
                REPO_ROOT,
                "ci-gate",
                extra_env={
                    "NEEDS_JSON": json.dumps(bad_needs),
                    "PLAN_JSON": json.dumps({"run_actionlint": "false", "run_device_lab": "false"}),
                    "POLICY_JSON": json.dumps({"needs_maintainer_approval": "false"}),
                },
            )
            self.assertNotEqual(gate_bad.returncode, 0)
            self.assertIn("check-r1-performance", gate_bad.stdout + gate_bad.stderr)

    def test_b5_device_lab_template_wraps_delivered_workloads_and_device_tests_in_device_lock(self) -> None:
        """@task-P15 B5: device-lab command template wraps workloads and device-tagged tests in tools/device-lock."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p15_fixture(Path(tmp))
            for device in (FloorDevice.FLOOR_MOBILE, FloorDevice.FLOOR_MAC):
                proc = _run_make(
                    fixture,
                    "device-lab-select",
                    f"DEVICE_CLASS={device.value}",
                    "EVENT_NAME=push",
                    "REF_NAME=refs/heads/main",
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                payload = json.loads(proc.stdout)
                self.assertEqual(payload["delivered_workloads"], ["x-scroll-30s"])
                self.assertEqual(
                    payload["device_tests"],
                    ["features/consent/test_consent_device.py::ConsentDeviceTests::test_consent_on_device"],
                )
                lock_cmd: str = payload["lock_command"]
                prefix = f"{DEVICE_LOCK_CLI} acquire --device {device.value} -- "
                self.assertTrue(lock_cmd.startswith(prefix), lock_cmd)
                inner_argv = shlex.split(lock_cmd[len(prefix) :])
                self.assertEqual(inner_argv[:3], [DEVICE_LAB_PYTHON_BIN, "tools/repo", "check-device-lab"])
                self.assertIn("--workload", inner_argv)
                self.assertIn("x-scroll-30s", inner_argv)
                self.assertIn("--device-test", inner_argv)
                self.assertIn(
                    "features/consent/test_consent_device.py::ConsentDeviceTests::test_consent_on_device",
                    inner_argv,
                )

                # Execute the generated inner command directly through the real CLI parser:
                # it must parse cleanly (exit != 2 / no unrecognized arguments) and fail closed with PERF-09.
                inner_proc = subprocess.run(
                    inner_argv,
                    cwd=fixture,
                    capture_output=True,
                    text=True,
                    env=_clean_env(),
                    check=False,
                )
                inner_out = inner_proc.stdout + inner_proc.stderr
                self.assertEqual(inner_proc.returncode, 1, inner_out)
                self.assertNotIn("unrecognized arguments", inner_out)
                self.assertIn("PERF-09", inner_out)

            # Executing check-device-lab without tools/device-lock or on unknown workload fails closed with PERF-09.
            run_proc = _run_make(fixture, "check-device-lab", "DEVICE_CLASS=floor-mobile")
            self.assertNotEqual(run_proc.returncode, 0)
            self.assertIn("PERF-09", run_proc.stdout + run_proc.stderr)
            self.assertIn("tools/device-lock", run_proc.stdout + run_proc.stderr)

            enabled_code, enabled_errs, _ = run_device_lab(
                fixture,
                device=FloorDevice.FLOOR_MOBILE,
                workloads=("x-scroll-30s",),
                device_tests=("features/consent/test_consent_device.py::ConsentDeviceTests::test_consent_on_device",),
                locked=True,
                enabled=True,
            )
            self.assertEqual(enabled_code, 1)
            self.assertTrue(any("PERF-09" in e and "unsupported" in e for e in enabled_errs), enabled_errs)

    def test_b6_device_lab_selects_only_changed_module_device_tests_and_catches_workload_only_deviation(
        self,
    ) -> None:
        """@task-P15 B6: changing a module selects only its device-tagged tests; workload-only deviation fails B6."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p15_fixture(Path(tmp))

            consent_sel = subprocess.run(
                [
                    str(fixture / ".venv/bin/python"),
                    "tools/repo",
                    "device-lab-select",
                    "--device",
                    "floor-mobile",
                    "--changed-file",
                    "features/consent/core.py",
                ],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(consent_sel.returncode, 0, consent_sel.stderr)
            consent_data = json.loads(consent_sel.stdout)
            self.assertEqual(consent_data["affected_modules"], ["consent"])
            self.assertEqual(
                consent_data["device_tests"],
                ["features/consent/test_consent_device.py::ConsentDeviceTests::test_consent_on_device"],
            )
            self.assertNotIn("test_consent_plain_host", consent_data["lock_command"])

            filter_sel = subprocess.run(
                [
                    str(fixture / ".venv/bin/python"),
                    "tools/repo",
                    "device-lab-select",
                    "--device",
                    "floor-mobile",
                    "--changed-file",
                    "features/filter-settings/core.py",
                ],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(filter_sel.returncode, 0, filter_sel.stderr)
            filter_data = json.loads(filter_sel.stdout)
            self.assertEqual(filter_data["affected_modules"], ["filter-settings"])
            self.assertEqual(filter_data["device_tests"], [])
            self.assertNotIn("--device-test", filter_data["lock_command"])

            # Seeded deviation #3: mutate the fixture's device-lab selector so it runs workload cases
            # only and ignores @device tests, then verify the real CLI selection fails B6's assertion.
            dev_mod = fixture / "tools/repo/device_lab.py"
            orig_dev_mod = dev_mod.read_text(encoding="utf-8")
            mutated = orig_dev_mod.replace(
                "device_tests, test_errs = _select_affected_device_tests(root, registry, affected_modules, include_root)",
                "device_tests, test_errs = (), []",
                1,
            )
            self.assertNotEqual(mutated, orig_dev_mod)
            dev_mod.write_text(mutated, encoding="utf-8")
            deviated_sel = subprocess.run(
                [
                    str(fixture / ".venv/bin/python"),
                    "tools/repo",
                    "device-lab-select",
                    "--device",
                    "floor-mobile",
                    "--changed-file",
                    "features/consent/core.py",
                ],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(deviated_sel.returncode, 0, deviated_sel.stderr)
            deviated_data = json.loads(deviated_sel.stdout)
            self.assertEqual(deviated_data["delivered_workloads"], ["x-scroll-30s"])
            self.assertEqual(deviated_data["device_tests"], [])
            self.assertNotIn("--device-test", deviated_data["lock_command"])

    def test_a1_ci_evidence_steps_delegate_to_make_and_reject_inline_changelog_check(self) -> None:
        """@task-P15 A1: each evidence/device-lab step calls one make target; inline changelog check fails A1."""
        doc = yaml.safe_load((REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        jobs = doc["jobs"]
        expected_targets = {
            "check-changelog": "make check-changelog",
            "check-behavioral-coverage": "make check-behavioral-coverage",
            "check-r1-performance": "make check-r1-performance CHECK_COMMITTED_HISTORY=1",
        }
        for job_id, expected_call in expected_targets.items():
            run_script = jobs[job_id]["steps"][-1]["run"]
            self.assertIn(expected_call, run_script)

        # Seeded deviation #2: inline changelog check in .github/workflows/ci.yml fails A1.
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p15_fixture(Path(tmp))
            wf_path = fixture / ".github/workflows/ci.yml"
            wf_doc = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
            wf_doc["jobs"]["check-changelog"]["steps"][-1]["run"] = (
                "python3 -c \"import pathlib; assert pathlib.Path('features/consent/CHANGELOG.md').exists()\""
            )
            wf_path.write_text(yaml.safe_dump(wf_doc, sort_keys=False), encoding="utf-8")
            errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(any("check-changelog" in e and "inline check logic" in e for e in errs), errs)

    def test_a2_device_lab_template_targets_device_lab_queue_and_uses_device_lock_wrapper(self) -> None:
        """@task-P15 A2: CI runs hosted ubuntu-latest PERF-09 evidence verification (zero self-hosted runners, ADR-0092) and local device commands use tools/device-lock."""
        doc = yaml.safe_load((REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        jobs = doc["jobs"]
        perf_job = jobs["check-r1-performance"]
        self.assertEqual(perf_job["runs-on"], "ubuntu-latest")
        for device in (FloorDevice.FLOOR_MOBILE, FloorDevice.FLOOR_MAC):
            lock_cmd = build_device_lab_lock_command(device)
            self.assertTrue(
                lock_cmd.startswith(f"{DEVICE_LOCK_CLI} acquire --device {device.value} -- "),
                lock_cmd,
            )

        # Template drift (e.g., introducing a self-hosted runner) fails check_hooks_and_ci guard.
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p15_fixture(Path(tmp))
            wf_path = fixture / ".github/workflows/ci.yml"
            wf_doc = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
            wf_doc["jobs"]["check-r1-performance"]["runs-on"] = ["self-hosted", "macOS"]
            wf_path.write_text(yaml.safe_dump(wf_doc, sort_keys=False), encoding="utf-8")
            errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(any("self-hosted" in e for e in errs), errs)
            self.assertTrue(any("check-r1-performance" in e and "drifted" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
