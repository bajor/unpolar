"""Native behavioral and architecture tests for 009 (B1-B6, A1-A2, @task-009)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.hooks_audit import check_hooks_and_ci
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

FIXTURE_REGISTRY = """\
schema: 1
target_tier: Free
target_release: R1
root_set:
  - Makefile
  - modules.yaml
  - .gitignore
  - tools/repo/**
  - perf/budgets.yaml
modules:
  - id: shared-contracts
    path: shared/contracts
    kind: shared
    languages: [swift, typescript]
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: alpha
    path: features/alpha
    kind: feature
    languages: [python]
    depends_on: [shared-contracts]
    requirements: []
    release: R1
    device_perf: false
  - id: beta
    path: features/beta
    kind: feature
    languages: [swift]
    depends_on: [alpha, shared-contracts]
    requirements: []
    release: R1
    device_perf: true
  - id: gamma
    path: features/gamma
    kind: feature
    languages: [typescript]
    depends_on: [beta]
    requirements: []
    release: R1
    device_perf: false
  - id: perf
    path: perf
    kind: perf
    languages: [swift]
    depends_on: [beta]
    requirements: []
    release: R1
    device_perf: true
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


def _run_repo(
    cwd: Path,
    *args: str,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(cwd / ".venv/bin/python"), "tools/repo", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=_clean_env(extra_env),
        check=False,
    )


def _parse_kv_outputs(stdout: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            parsed[key.strip()] = value.strip()
    return parsed


def _init_fixture_repo(
    tmp_dir: Path,
    *,
    registry_yaml: str = FIXTURE_REGISTRY,
    create_origin_main: bool = True,
) -> tuple[Path, str]:
    """Create a fast git fixture with Makefile, tools/repo, and an optional origin/main ref."""
    repo = tmp_dir / "fixture-009"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in ("Makefile", ".gitignore"):
        shutil.copy2(REPO_ROOT / rel, repo / rel)
    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    if (REPO_ROOT / "tools/rex-offload").is_file():
        shutil.copy2(REPO_ROOT / "tools/rex-offload", repo / "tools/rex-offload")
    (repo / "modules.yaml").write_text(registry_yaml, encoding="utf-8")

    seed_files = {
        "shared/contracts/schema.json": '{"version": 1}\n',
        "features/alpha/core.py": "VALUE = 1\n",
        "features/alpha/test_alpha.py": (
            "import unittest\n\n"
            "class AlphaTests(unittest.TestCase):\n"
            "    def test_value(self) -> None:\n"
            "        self.assertEqual(1, 1)\n"
        ),
        "features/beta/core.swift": "public let betaValue = 1\n",
        "features/gamma/index.ts": "export const gamma = 1;\n",
        "perf/budgets.yaml": "schema: 1\nmemory_unit: MiB\n",
        "perf/bench.swift": "public let bench = 1\n",
        "docs/guide.md": "# Guide\n",
    }
    for rel, content in seed_files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "chore: baseline 009 fixture")
    assert commit.returncode == 0, commit.stderr
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    if create_origin_main:
        ref_proc = _git(repo, "update-ref", "refs/remotes/origin/main", base_sha)
        assert ref_proc.returncode == 0, ref_proc.stderr

    (repo / ".git/info/exclude").write_text(".venv\nbuild/\n", encoding="utf-8")
    os.symlink(REPO_ROOT / ".venv", repo / ".venv")
    return repo, base_sha


class Task009AffectedChangeSelectionTests(unittest.TestCase):
    """@task-009 behavioral (B1-B6) and architecture (A1-A2) verification."""

    def test_b1_reverse_dependency_closure_names_dependency_paths(self) -> None:
        """@task-009 B1: changing module A selects A, B, and transitive dependents with dependency paths."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_fixture_repo(Path(tmp))
            (repo / "features/alpha/core.py").write_text("VALUE = 2\n", encoding="utf-8")

            text_proc = _run_make(repo, "impact")
            self.assertEqual(text_proc.returncode, 0, text_proc.stderr)
            self.assertIn("alpha", text_proc.stdout)
            self.assertIn("beta", text_proc.stdout)
            self.assertIn("gamma", text_proc.stdout)
            self.assertIn("perf", text_proc.stdout)
            self.assertIn("beta -> alpha", text_proc.stdout)
            self.assertIn("gamma -> beta -> alpha", text_proc.stdout)
            self.assertIn("perf -> beta -> alpha", text_proc.stdout)
            self.assertNotIn("  - docs [", text_proc.stdout)
            self.assertNotIn("  - shared-contracts [", text_proc.stdout)

            json_proc = _run_make(repo, "impact", "FORMAT=json")
            self.assertEqual(json_proc.returncode, 0, json_proc.stderr)
            payload = json.loads(json_proc.stdout)
            by_id = {item["id"]: item for item in payload["selected_modules"]}
            self.assertEqual(set(by_id), {"alpha", "beta", "gamma", "perf"})
            self.assertEqual(by_id["alpha"]["origin"], "direct")
            self.assertTrue(any("features/alpha/core.py" in r for r in by_id["alpha"]["reasons"]))
            self.assertEqual(by_id["beta"]["origin"], "transitive")
            self.assertTrue(any("beta -> alpha" in r for r in by_id["beta"]["reasons"]))
            self.assertTrue(any("gamma -> beta -> alpha" in r for r in by_id["gamma"]["reasons"]))
            self.assertTrue(any("perf -> beta -> alpha" in r for r in by_id["perf"]["reasons"]))

    def test_b2_shared_contracts_change_selects_all_dependents_and_language_checks(self) -> None:
        """@task-009 B2: changing shared/contracts selects every dependent module with reasons and module checks."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_fixture_repo(Path(tmp))
            (repo / "shared/contracts/schema.json").write_text('{"version": 2}\n', encoding="utf-8")

            proc = _run_make(repo, "impact", "FORMAT=json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            by_id = {item["id"]: item for item in payload["selected_modules"]}
            self.assertEqual(
                set(by_id),
                {"shared-contracts", "alpha", "beta", "gamma", "perf"},
            )
            self.assertNotIn("docs", by_id)
            for consumer in ("alpha", "beta", "gamma", "perf"):
                self.assertTrue(
                    any("shared-contracts" in r for r in by_id[consumer]["reasons"]),
                    f"Missing shared-contracts dependency path for {consumer}: {by_id[consumer]['reasons']}",
                )
            commands = {task["command"] for task in payload["module_tasks"]}
            self.assertIn("make module-check MODULE=shared-contracts LANG=swift", commands)
            self.assertIn("make module-check MODULE=shared-contracts LANG=typescript", commands)
            self.assertIn("make module-check MODULE=alpha LANG=python", commands)
            self.assertIn("make module-check MODULE=beta LANG=swift", commands)
            self.assertIn("make module-check MODULE=gamma LANG=typescript", commands)
            self.assertIn("make module-check MODULE=perf LANG=swift", commands)

    def test_b3_root_set_change_selects_every_module_naming_root_set(self) -> None:
        """@task-009 B3: changing Makefile or an in-module root_set path selects all modules naming root_set."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_fixture_repo(Path(tmp))
            for rel_path in ("Makefile", "perf/budgets.yaml"):
                with self.subTest(root_file=rel_path):
                    target = repo / rel_path
                    original = target.read_text(encoding="utf-8")
                    target.write_text(original + "\n# touch\n", encoding="utf-8")
                    try:
                        proc = _run_make(repo, "impact", "FORMAT=json")
                        self.assertEqual(proc.returncode, 0, proc.stderr)
                        payload = json.loads(proc.stdout)
                        self.assertTrue(payload["all_modules_selected"])
                        self.assertFalse(payload["docs_only"])
                        self.assertIn(rel_path, payload["root_set_files"])
                        selected_ids = {item["id"] for item in payload["selected_modules"]}
                        self.assertEqual(
                            selected_ids,
                            {"shared-contracts", "alpha", "beta", "gamma", "perf", "docs"},
                        )
                        for mod in payload["selected_modules"]:
                            self.assertEqual(mod["origin"], "root_set")
                            self.assertTrue(
                                any("root_set" in r and rel_path in r for r in mod["reasons"]),
                                mod,
                            )
                    finally:
                        target.write_text(original, encoding="utf-8")

    def test_b4_docs_only_change_selects_docs_and_always_run_checks_with_reasons(self) -> None:
        """@task-009 B4: docs-only change selects only docs + explained always-run checks, and extra_inputs stay respected."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_fixture_repo(Path(tmp))
            (repo / "docs/guide.md").write_text("# Guide\n\nUpdated paragraph.\n", encoding="utf-8")

            text_proc = _run_make(repo, "impact")
            self.assertEqual(text_proc.returncode, 0, text_proc.stderr)
            self.assertIn("docs_only=true", text_proc.stdout)
            self.assertIn("Always-run checks", text_proc.stdout)
            self.assertIn("always-run:", text_proc.stdout)

            json_proc = _run_make(repo, "impact", "FORMAT=json")
            self.assertEqual(json_proc.returncode, 0, json_proc.stderr)
            payload = json.loads(json_proc.stdout)
            self.assertTrue(payload["docs_only"])
            self.assertFalse(payload["product_closure_selected"])
            self.assertFalse(payload["perf_closure_selected"])
            self.assertFalse(payload["swift_checks_needed"])
            self.assertEqual([m["id"] for m in payload["selected_modules"]], ["docs"])
            self.assertEqual(payload["selected_modules"][0]["reasons"], ["direct: docs/guide.md"])
            self.assertEqual(payload["module_tasks"], [])
            always_names = {c["name"] for c in payload["always_run_checks"]}
            self.assertTrue({"check-fast-portable", "check-repo", "check-hygiene", "policy-gate"} <= always_names)
            for check in payload["always_run_checks"]:
                self.assertTrue(check["reason"].strip(), check)

            # Verify extra_inputs on a module selects that consumer when matched.
            extra_reg = FIXTURE_REGISTRY + (
                "  - id: site-docs-consumer\n"
                "    path: features/site-docs-consumer\n"
                "    kind: feature\n"
                "    languages: []\n"
                "    depends_on: []\n"
                "    extra_inputs:\n"
                "      - docs/guide.md\n"
                "    requirements: []\n"
                "    release: R1\n"
                "    device_perf: false\n"
            )
            (repo / "features/site-docs-consumer").mkdir(parents=True)
            (repo / "modules.yaml").write_text(extra_reg, encoding="utf-8")
            _git(repo, "add", "modules.yaml")
            _git(repo, "commit", "-m", "chore: add extra_inputs consumer")
            new_base = _git(repo, "rev-parse", "HEAD").stdout.strip()
            _git(repo, "update-ref", "refs/remotes/origin/main", new_base)
            (repo / "docs/guide.md").write_text("# Guide\n\nSecond update.\n", encoding="utf-8")
            extra_proc = _run_make(repo, "impact", "FORMAT=json")
            self.assertEqual(extra_proc.returncode, 0, extra_proc.stderr)
            extra_payload = json.loads(extra_proc.stdout)
            self.assertFalse(extra_payload["docs_only"])
            by_id = {m["id"]: m for m in extra_payload["selected_modules"]}
            self.assertIn("site-docs-consumer", by_id)
            self.assertTrue(
                any("extra_input" in r and "docs/guide.md" in r for r in by_id["site-docs-consumer"]["reasons"]),
                by_id["site-docs-consumer"],
            )

    def test_b5_rename_deletion_spaces_and_non_ascii_staged_and_unstaged(self) -> None:
        """@task-009 B5: rename, deletion, spaces, and non-ASCII filenames (staged and unstaged) attribute to owners."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_fixture_repo(Path(tmp))
            # Seed tracked files to exercise rename and deletion across modules.
            (repo / "features/alpha/old name.txt").write_text("move me\n", encoding="utf-8")
            (repo / "features/gamma/drop me.ts").write_text("export const x = 1;\n", encoding="utf-8")
            (repo / "docs/remove unstaged.md").write_text("# Drop\n", encoding="utf-8")
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "chore: add rename/delete fixtures")
            new_base = _git(repo, "rev-parse", "HEAD").stdout.strip()
            _git(repo, "update-ref", "refs/remotes/origin/main", new_base)

            # 1) Staged cross-module rename with spaces + non-ASCII destination.
            moved_dest = "features/beta/plan zażółć 01.swift"
            mv_res = _git(repo, "mv", "features/alpha/old name.txt", moved_dest)
            self.assertEqual(mv_res.returncode, 0, mv_res.stderr)
            # 2) Staged deletion in gamma.
            rm_res = _git(repo, "rm", "features/gamma/drop me.ts")
            self.assertEqual(rm_res.returncode, 0, rm_res.stderr)
            # 3) Unstaged deletion in docs.
            (repo / "docs/remove unstaged.md").unlink()
            # 4) Unstaged untracked file with spaces and non-ASCII in shared-contracts.
            unstaged_utf8 = "shared/contracts/café contract 02.json"
            (repo / unstaged_utf8).write_text('{"ok": true}\n', encoding="utf-8")

            proc = _run_make(repo, "impact", "FORMAT=json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            attr_by_path = {item["path"]: item for item in payload["attributions"]}

            expected_owners = {
                "features/alpha/old name.txt": "alpha",
                moved_dest: "beta",
                "features/gamma/drop me.ts": "gamma",
                "docs/remove unstaged.md": "docs",
                unstaged_utf8: "shared-contracts",
            }
            for rel_path, expected_mod in expected_owners.items():
                self.assertIn(rel_path, attr_by_path, f"Missing attribution for {rel_path}: {attr_by_path}")
                self.assertEqual(attr_by_path[rel_path]["module_id"], expected_mod)

            # Verify --changed-files and changed-files alias return the exact same path list.
            aff_cf = _run_repo(repo, "affected", "--changed-files")
            alias_cf = _run_repo(repo, "changed-files")
            self.assertEqual(aff_cf.returncode, 0, aff_cf.stderr)
            self.assertEqual(alias_cf.returncode, 0, alias_cf.stderr)
            self.assertEqual(aff_cf.stdout, alias_cf.stdout)
            for rel_path in expected_owners:
                self.assertIn(rel_path, aff_cf.stdout.splitlines())

            # Verify staged-only mode captures staged rename (both sides) and staged deletion.
            staged_proc = _run_make(repo, "impact", "STAGED=1", "FORMAT=json")
            self.assertEqual(staged_proc.returncode, 0, staged_proc.stderr)
            staged_paths = {item["path"] for item in json.loads(staged_proc.stdout)["attributions"]}
            self.assertIn("features/alpha/old name.txt", staged_paths)
            self.assertIn(moved_dest, staged_paths)
            self.assertIn("features/gamma/drop me.ts", staged_paths)
            self.assertNotIn("docs/remove unstaged.md", staged_paths)
            self.assertNotIn(unstaged_utf8, staged_paths)

    def test_b6_unowned_file_unresolved_dependency_and_missing_merge_base_fail_clearly(self) -> None:
        """@task-009 B6: unowned file, unresolved/cyclic dependency, and missing merge base fail with named reasons."""
        # Case 1: unowned file.
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_fixture_repo(Path(tmp))
            (repo / "orphan-top-level.txt").write_text("unowned\n", encoding="utf-8")
            proc = _run_make(repo, "impact")
            combined = proc.stdout + proc.stderr
            self.assertNotEqual(proc.returncode, 0, f"Unowned file must not succeed:\n{combined}")
            self.assertIn("orphan-top-level.txt", combined)
            self.assertIn("OWN-01", combined)
            self.assertNotIn("Affected modules (0)", combined)

        # Case 2: unresolved dependency in modules.yaml.
        with tempfile.TemporaryDirectory() as tmp:
            bad_dep_registry = FIXTURE_REGISTRY.replace(
                "depends_on: [beta]",
                "depends_on: [nonexistent-module]",
                1,
            )
            repo, _ = _init_fixture_repo(Path(tmp), registry_yaml=bad_dep_registry)
            (repo / "features/alpha/core.py").write_text("VALUE = 3\n", encoding="utf-8")
            proc = _run_make(repo, "impact")
            combined = proc.stdout + proc.stderr
            self.assertNotEqual(proc.returncode, 0, f"Unresolved dependency must not succeed:\n{combined}")
            self.assertIn("nonexistent-module", combined)
            self.assertNotIn("Affected modules (0)", combined)

        # Case 3: dependency cycle in modules.yaml.
        with tempfile.TemporaryDirectory() as tmp:
            cycle_registry = FIXTURE_REGISTRY.replace(
                "depends_on: [shared-contracts]",
                "depends_on: [shared-contracts, gamma]",
                1,
            )
            repo, _ = _init_fixture_repo(Path(tmp), registry_yaml=cycle_registry)
            (repo / "features/alpha/core.py").write_text("VALUE = 4\n", encoding="utf-8")
            proc = _run_make(repo, "impact")
            combined = proc.stdout + proc.stderr
            self.assertNotEqual(proc.returncode, 0, f"Dependency cycle must not succeed:\n{combined}")
            self.assertIn("cycle", combined.lower())

        # Case 4: missing origin/main merge base.
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_fixture_repo(Path(tmp), create_origin_main=False)
            proc = _run_make(repo, "impact")
            combined = proc.stdout + proc.stderr
            self.assertNotEqual(proc.returncode, 0, f"Missing origin/main must fail:\n{combined}")
            self.assertIn("merge base", combined.lower())
            self.assertNotIn("Affected modules (0)", combined)

            # Explicit nonexistent 40-char --base also fails clearly.
            bad_base = _run_make(repo, "impact", f"BASE_SHA={'deadbeef' * 5}")
            self.assertNotEqual(bad_base.returncode, 0)
            self.assertIn("merge base", (bad_base.stdout + bad_base.stderr).lower())

            # Explicit absolute --changed-file path must be rejected by OWN-01, never silently normalized.
            abs_proc = _run_repo(repo, "affected", "--changed-file", "/docs/guide.md")
            self.assertNotEqual(abs_proc.returncode, 0)
            self.assertIn("OWN-01", abs_proc.stdout + abs_proc.stderr)

        # Case 5: unrelated histories (two commits with no common ancestor).
        with tempfile.TemporaryDirectory() as tmp:
            repo, main_sha = _init_fixture_repo(Path(tmp))
            self.assertEqual(_git(repo, "checkout", "--orphan", "unrelated").returncode, 0)
            self.assertEqual(_git(repo, "commit", "-m", "chore: unrelated root").returncode, 0)
            unrelated_proc = _run_make(repo, "impact", f"BASE_SHA={main_sha}")
            combined = unrelated_proc.stdout + unrelated_proc.stderr
            self.assertNotEqual(unrelated_proc.returncode, 0, combined)
            self.assertIn("merge base", combined.lower())

    def test_a1_local_make_impact_and_ci_github_outputs_parity(self) -> None:
        """@task-009 A1: make impact and structured CI selection emit identical modules and reasons."""
        scenarios = [
            ("alpha-transitive", "features/alpha/core.py", "VALUE = 99\n", False),
            ("shared-contracts", "shared/contracts/schema.json", '{"version": 9}\n', False),
            ("docs-only", "docs/guide.md", "# Updated\n", True),
            ("root-set", "Makefile", "# root touch\n", False),
        ]
        for label, rel_path, content, expected_docs_only in scenarios:
            with self.subTest(scenario=label), tempfile.TemporaryDirectory() as tmp:
                repo, base_sha = _init_fixture_repo(Path(tmp))
                target = repo / rel_path
                target.write_text(target.read_text(encoding="utf-8") + "\n" + content, encoding="utf-8")
                _git(repo, "add", rel_path)
                self.assertEqual(_git(repo, "commit", "-m", f"test: {label}").returncode, 0)

                impact_json_proc = _run_make(repo, "impact", f"BASE_SHA={base_sha}", "FORMAT=json")
                self.assertEqual(impact_json_proc.returncode, 0, impact_json_proc.stderr)
                impact_data = json.loads(impact_json_proc.stdout)
                impact_modules = [m["id"] for m in impact_data["selected_modules"]]
                impact_reasons = {m["id"]: m["reasons"] for m in impact_data["selected_modules"]}

                impact_text_proc = _run_make(repo, "impact", f"BASE_SHA={base_sha}")
                self.assertEqual(impact_text_proc.returncode, 0, impact_text_proc.stderr)
                for mod_id in impact_modules:
                    self.assertIn(f"  - {mod_id} [", impact_text_proc.stdout)

                ci_out_file = Path(tmp) / "github_output.txt"
                plan_proc = _run_make(
                    repo,
                    "plan",
                    "EVENT_NAME=pull_request",
                    "REF_NAME=refs/heads/r1/test",
                    f"BASE_SHA={base_sha}",
                    extra_env={"GITHUB_OUTPUT": str(ci_out_file)},
                )
                self.assertEqual(plan_proc.returncode, 0, plan_proc.stderr)
                kv_stdout = _parse_kv_outputs(plan_proc.stdout)
                kv_file = _parse_kv_outputs(ci_out_file.read_text(encoding="utf-8"))
                self.assertEqual(kv_stdout, kv_file)

                ci_modules = json.loads(kv_stdout["affected_modules"])
                ci_reasons = json.loads(kv_stdout["affected_reasons"])
                self.assertEqual(ci_modules, impact_modules)
                self.assertEqual(ci_reasons, impact_reasons)
                self.assertEqual(kv_stdout["docs_only"], "true" if expected_docs_only else "false")
                for mod_id in ("shared-contracts", "alpha", "beta", "gamma", "perf", "docs"):
                    key = f"run_{mod_id.replace('-', '_')}"
                    self.assertEqual(kv_stdout[key], "true" if mod_id in impact_modules else "false")

    def test_a2_pipeline_has_no_handwritten_module_path_list(self) -> None:
        """@task-009 A2: CI workflow holds no handwritten module path lists and delegates selection to make plan."""
        self.assertEqual(check_hooks_and_ci(REPO_ROOT)[0], [])

        ci_path = REPO_ROOT / ".github/workflows/ci.yml"
        doc = yaml.safe_load(ci_path.read_text(encoding="utf-8"))
        triggers = doc.get("on") if "on" in doc else doc.get(True)
        self.assertIsInstance(triggers, dict)
        for trig_name, trig_cfg in triggers.items():
            if isinstance(trig_cfg, dict):
                self.assertNotIn("paths", trig_cfg, f"trigger {trig_name} must not define paths:")
                self.assertNotIn("paths-ignore", trig_cfg, f"trigger {trig_name} must not define paths-ignore:")
        plan_steps = doc["jobs"]["plan"]["steps"]
        self.assertTrue(
            any("make plan" in str(step.get("run", "")) for step in plan_steps),
            "plan job must delegate to make plan (tools/repo affected)",
        )

        # Seeded deviation #3: adding a handwritten module path list to a pipeline step or trigger fails A2.
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "ci-audit-fixture"
            fixture.mkdir()
            for rel in ("Makefile", "modules.yaml"):
                shutil.copy2(REPO_ROOT / rel, fixture / rel)
            shutil.copytree(REPO_ROOT / ".githooks", fixture / ".githooks")
            wf_dir = fixture / ".github/workflows"
            wf_dir.mkdir(parents=True)
            wf_copy = wf_dir / "ci.yml"
            shutil.copy2(ci_path, wf_copy)
            self.assertEqual(check_hooks_and_ci(fixture)[0], [])

            # Deviation 3a: handwritten module paths in a pipeline step.
            mutated_step_doc = yaml.safe_load(wf_copy.read_text(encoding="utf-8"))
            mutated_step_doc["jobs"]["check-fast-portable"]["steps"].append(
                {
                    "name": "Handwritten module path list",
                    "with": {"filters": "features/consent/**\nshared/contracts/**"},
                    "run": "make check-fast-portable",
                }
            )
            wf_copy.write_text(yaml.safe_dump(mutated_step_doc, sort_keys=False), encoding="utf-8")
            step_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("handwritten module path" in err and "features/consent" in err for err in step_errs),
                step_errs,
            )

            # Deviation 3b: handwritten `paths:` filter on pull_request trigger.
            mutated_trig_doc = yaml.safe_load(ci_path.read_text(encoding="utf-8"))
            trig_key = "on" if "on" in mutated_trig_doc else True
            mutated_trig_doc[trig_key]["pull_request"] = {"paths": ["features/consent/**"]}
            wf_copy.write_text(yaml.safe_dump(mutated_trig_doc, sort_keys=False), encoding="utf-8")
            trig_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("handwritten 'paths' filter" in err for err in trig_errs),
                trig_errs,
            )

    def test_module_check_dispatch_executes_real_tests_and_rejects_invalid_or_missing_targets(self) -> None:
        """@task-009 Deliver #3: make module-check validates MODULE/LANG, runs real tests, and never fakes passes."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_fixture_repo(Path(tmp))

            # Passing Python module check executes real unittest suite and writes build/results/<module>/.
            ok_proc = _run_make(repo, "module-check", "MODULE=alpha", "LANG=python")
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stdout + ok_proc.stderr)
            self.assertIn("MODULE-CHECK: OK (alpha/python", ok_proc.stdout)
            res_file = repo / "build/results/alpha/module-check-python.json"
            self.assertTrue(res_file.is_file())
            self.assertEqual(json.loads(res_file.read_text(encoding="utf-8"))["status"], "pass")

            # Failing test inside module causes make module-check to fail.
            (repo / "features/alpha/test_alpha.py").write_text(
                "import unittest\n\n"
                "class AlphaTests(unittest.TestCase):\n"
                "    def test_value(self) -> None:\n"
                "        self.assertEqual(1, 2)\n",
                encoding="utf-8",
            )
            fail_proc = _run_make(repo, "module-check", "MODULE=alpha", "LANG=python")
            self.assertNotEqual(fail_proc.returncode, 0)
            self.assertIn("alpha/python failed", fail_proc.stdout + fail_proc.stderr)

            # Ambient shell LANG (e.g. en_US.UTF-8) must never be mistaken for an explicit LANG=... argument.
            missing_lang = _run_make(repo, "module-check", "MODULE=alpha", extra_env={"LANG": "en_US.UTF-8"})
            self.assertNotEqual(missing_lang.returncode, 0)
            self.assertIn("MODULE=<id> and LANG=", missing_lang.stdout + missing_lang.stderr)

            # Unknown module, undeclared language, and unprovisioned TypeScript all fail clearly.
            unknown_mod = _run_make(repo, "module-check", "MODULE=unknown-mod", "LANG=python")
            self.assertNotEqual(unknown_mod.returncode, 0)
            self.assertIn("unknown module", unknown_mod.stdout + unknown_mod.stderr)

            wrong_lang = _run_make(repo, "module-check", "MODULE=alpha", "LANG=swift")
            self.assertNotEqual(wrong_lang.returncode, 0)
            self.assertIn("does not declare language 'swift'", wrong_lang.stdout + wrong_lang.stderr)

            unprovisioned_ts = _run_make(repo, "module-check", "MODULE=gamma", "LANG=typescript")
            self.assertNotEqual(unprovisioned_ts.returncode, 0)
            self.assertIn("task 019", unprovisioned_ts.stdout + unprovisioned_ts.stderr)

    def test_p09_docs_only_scope_uses_affected_and_fails_closed_on_selection_error(self) -> None:
        """@task-009 Deliver #3: P09 check-r1-performance delegates docs-only scope to tools/repo affected."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_fixture_repo(Path(tmp))
            # Provide valid R1 budgets and memory ledger so check-r1-performance reaches scope evaluation.
            shutil.copy2(REPO_ROOT / "perf/budgets.yaml", repo / "perf/budgets.yaml")
            shutil.copy2(REPO_ROOT / "perf/memory-ledger.yaml", repo / "perf/memory-ledger.yaml")
            if (REPO_ROOT / "perf/evidence").is_dir():
                shutil.copytree(REPO_ROOT / "perf/evidence", repo / "perf/evidence", dirs_exist_ok=True)
            _git(repo, "add", "perf/budgets.yaml", "perf/memory-ledger.yaml", "perf/evidence")
            _git(repo, "commit", "-m", "chore: valid perf budgets and ledger")
            perf_base = _git(repo, "rev-parse", "HEAD").stdout.strip()

            # 1) Pure docs commit -> PERF-09 reports not-applicable.
            (repo / "docs/guide.md").write_text("# Guide\n\nDocs only.\n", encoding="utf-8")
            _git(repo, "add", "docs/guide.md")
            _git(repo, "commit", "-m", "docs: update guide")
            docs_res = _run_repo(
                repo,
                "check-r1-performance",
                "--check-committed-history",
                "--base",
                perf_base,
            )
            self.assertEqual(docs_res.returncode, 0, docs_res.stdout + docs_res.stderr)
            self.assertIn("not-applicable", docs_res.stdout)

            # 2) Unowned file commit -> selection error must fail clearly, never returning not-applicable.
            _git(repo, "checkout", "-b", "unowned-perf", perf_base)
            (repo / "unowned-by-anyone.txt").write_text("oops\n", encoding="utf-8")
            _git(repo, "add", "unowned-by-anyone.txt")
            _git(repo, "commit", "-m", "test: unowned file")
            err_res = _run_repo(
                repo,
                "check-r1-performance",
                "--check-committed-history",
                "--base",
                perf_base,
            )
            combined = err_res.stdout + err_res.stderr
            self.assertNotEqual(err_res.returncode, 0, combined)
            self.assertIn("unowned-by-anyone.txt", combined)
            self.assertNotIn("not-applicable", combined)

            # 3) Missing --base ref -> fails clearly, never returning not-applicable.
            bad_base_res = _run_repo(
                repo,
                "check-r1-performance",
                "--check-committed-history",
                "--base",
                "f" * 40,
            )
            self.assertNotEqual(bad_base_res.returncode, 0)
            self.assertNotIn("not-applicable", bad_base_res.stdout)
            self.assertIn("merge base", (bad_base_res.stdout + bad_base_res.stderr).lower())
            self.assertTrue(base_sha)


if __name__ == "__main__":
    unittest.main()
