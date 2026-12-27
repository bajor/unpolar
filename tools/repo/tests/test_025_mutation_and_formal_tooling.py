"""Offline deterministic behavioral and architecture tests for task 025 (B1-B5, A1-A2, seeded deviations, @task-025)."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from typing import Any

import yaml

from tools.repo.formal_check import (
    FORMAL_FIXTURES_REL,
    FormalVerdictStatus,
    evaluate_tlc_output,
    parse_cfg_constants,
)
from tools.repo.gen_steps import CI_WORKFLOW_REL, NIGHTLY_WORKFLOW_REL, check_generated_workflows
from tools.repo.mutation import (
    REGISTERED_MUTATION_TARGETS,
    evaluate_muter_report,
    evaluate_stryker_report,
    run_module_mutation,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT

QUAL_JSON = REPO_ROOT / "docs" / "mutation-and-formal-qualification.json"
QUAL_MD = REPO_ROOT / "docs" / "mutation-and-formal-qualification.md"
TOOLCHAIN_JSON = REPO_ROOT / "tools" / "repo" / "toolchain.json"
PACKAGE_JSON = REPO_ROOT / "package.json"
PNPM_LOCK = REPO_ROOT / "pnpm-lock.yaml"
LICENSES_YAML = REPO_ROOT / "licenses.yaml"
DOC_27 = REPO_ROOT / "docs" / "architecture" / "27-functional-core-verification.md"
DOC_20 = REPO_ROOT / "docs" / "architecture" / "20-enforcement.md"
RAW_SECRET_PATTERNS = (
    re.compile(r"/Users/[^/\s]+"),
    re.compile(r"\b00008\d{3}-[0-9A-Fa-f]{16}\b"),
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

TLC_PASS_OUTPUT = """\
TLC2 Version 2.19 of 08 August 2024 (rev: 5a47802)
Finished computing initial states: 1 distinct state generated at 2026-12-27 05:04:20.
Model checking completed. No error has been found.
5 states generated, 3 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 3.
"""

TLC_VIOLATION_OUTPUT = """\
TLC2 Version 2.19 of 08 August 2024 (rev: 5a47802)
Finished computing initial states: 1 distinct state generated at 2026-12-27 05:04:21.
Error: Invariant AuthRequiresActive is violated.
Error: The behavior up to this point is:
State 1: <Initial predicate>
/\\ authorized = FALSE
State 2: <Grant line 16, col 5 to line 20, col 25 of module BoundedGateViolationCanary>
/\\ authorized = TRUE
State 3: <BuggyRevoke line 23, col 5 to line 27, col 25 of module BoundedGateViolationCanary>
/\\ authorized = TRUE
3 states generated, 3 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 3.
"""

TLC_ZERO_STATES_OUTPUT = """\
TLC2 Version 2.19 of 08 August 2024 (rev: 5a47802)
Finished computing initial states: 0 distinct states generated at 2026-12-27 05:04:23.
Model checking completed. No error has been found.
0 states generated, 0 distinct states found, 0 states left on queue.
The depth of the complete state graph search is 1.
"""


def _parse_catalog_row(doc_text: str, gate_id: str) -> list[str]:
    prefix = f"| {gate_id} |"
    for line in doc_text.splitlines():
        stripped = line.strip()
        if stripped.startswith(prefix):
            return [cell.strip() for cell in stripped.strip("|").split("|")]
    raise AssertionError(f"Gate row '{gate_id}' not found in 20-enforcement.md")


def _load_mutated_repo_module(rel_path: str, old: str, new: str, *, module_name: str) -> types.ModuleType:
    """Copy a tools/repo module into a disposable temp file, apply one seeded edit, and import it."""
    src_text = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
    if old not in src_text:
        raise AssertionError(f"Expected snippet not found in {rel_path}: {old!r}")
    mutated_text = src_text.replace(old, new, 1)
    with tempfile.TemporaryDirectory(prefix="unpolar-025-seeded-") as tmp:
        target = Path(tmp) / Path(rel_path).name
        target.write_text(mutated_text, encoding="utf-8")
        spec = importlib.util.spec_from_file_location(module_name, target)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        mod.__package__ = "tools.repo"
        sys.modules[module_name] = mod
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.modules.pop(module_name, None)
        return mod


class Task025MutationAndFormalToolingTests(unittest.TestCase):
    """@task-025 offline deterministic behavioral (B1-B5), architecture (A1-A2), and seeded deviation tests."""

    def test_b1_ts_and_swift_behavioral_mutants_and_advisory_policy(self) -> None:
        """@task-025 B1: Stryker kills TS behavioral mutants; Swift muter runs under advisory policy."""
        stryker_fixture: dict[str, Any] = {
            "files": {
                "shared/contracts/ts/src/schemaVersion.ts": {
                    "mutants": [
                        {"id": "1", "mutatorName": "EqualityOperator", "status": "Killed"},
                        {"id": "2", "mutatorName": "ConditionalExpression", "status": "Killed"},
                        {"id": "3", "mutatorName": "StringLiteral", "status": "CompileError"},
                    ]
                }
            }
        }
        ts_eval = evaluate_stryker_report(stryker_fixture)
        self.assertTrue(ts_eval.ok)
        self.assertEqual(ts_eval.killed, 2)
        self.assertEqual(ts_eval.invalid, 1)
        self.assertEqual(ts_eval.valid_executed, 2)
        self.assertEqual(ts_eval.effective_kill_rate_pct, 100.0)

        muter_fixture: dict[str, Any] = {
            "numberOfKilledMutants": 2,
            "fileReports": [
                {
                    "fileName": "ContractSchemaVersion.swift",
                    "appliedOperators": [
                        {"testSuiteOutcome": "failed"},
                        {"testSuiteOutcome": "failed"},
                    ],
                }
            ],
        }
        sw_eval = evaluate_muter_report(muter_fixture)
        self.assertTrue(sw_eval.ok)
        self.assertEqual(sw_eval.killed, 2)
        self.assertEqual(sw_eval.survived, 0)

        for (mod_id, lang), target in REGISTERED_MUTATION_TARGETS.items():
            plan, errs = run_module_mutation(REPO_ROOT, module_id=mod_id, language=lang, dry_run=True)
            self.assertEqual(errs, [], f"Dry-run failed for {mod_id}/{lang}: {errs}")
            assert plan is not None
            self.assertEqual(plan["files"], list(target.files))
            self.assertTrue(all((REPO_ROOT / rel).is_file() for rel in target.files))

        nightly_doc = yaml.safe_load((REPO_ROOT / NIGHTLY_WORKFLOW_REL).read_text(encoding="utf-8"))
        self.assertTrue(nightly_doc["jobs"]["nightly-mutation-swift"].get("continue-on-error"))
        _, py_errs = run_module_mutation(REPO_ROOT, module_id="consent", language="python", dry_run=True)
        self.assertTrue(any("excluded in R1" in err for err in py_errs))

    def test_b2_compile_invalid_mutant_not_counted_as_killed(self) -> None:
        """@task-025 B2: Compile-invalid mutants are classified invalid, never counted as killed."""
        stryker_report = {
            "files": {
                "src/gate.ts": {
                    "mutants": [
                        {"id": "1", "status": "Killed"},
                        {"id": "2", "status": "CompileError"},
                        {"id": "3", "status": "CompileError"},
                    ]
                }
            }
        }
        ts_eval = evaluate_stryker_report(stryker_report)
        self.assertTrue(ts_eval.ok)
        self.assertEqual(ts_eval.killed, 1)
        self.assertEqual(ts_eval.invalid, 2)
        self.assertEqual(ts_eval.valid_executed, 1)

        muter_report = {
            "numberOfKilledMutants": 2,
            "fileReports": [
                {
                    "fileName": "Gate.swift",
                    "appliedOperators": [
                        {"testSuiteOutcome": "buildError"},
                        {"testSuiteOutcome": "runtimeError"},
                    ],
                }
            ],
        }
        sw_eval = evaluate_muter_report(muter_report)
        self.assertFalse(sw_eval.ok)
        self.assertEqual(sw_eval.killed, 0)
        self.assertEqual(sw_eval.invalid, 1)
        self.assertEqual(sw_eval.runtime_error, 1)
        self.assertEqual(sw_eval.valid_executed, 0)

    def test_b3_mutation_timeout_makes_validation_nonpassing(self) -> None:
        """@task-025 B3: A timed-out mutant makes nightly mutation validation fail for both tools."""
        ts_timeout = evaluate_stryker_report(
            {
                "files": {
                    "src/loop.ts": {
                        "mutants": [
                            {"id": "1", "status": "Killed"},
                            {"id": "2", "status": "Timeout"},
                            {"id": "3", "status": "CompileError"},
                        ]
                    }
                }
            }
        )
        self.assertFalse(ts_timeout.ok)
        self.assertEqual(ts_timeout.killed, 1)
        self.assertEqual(ts_timeout.timeout, 1)
        self.assertEqual(ts_timeout.invalid, 1)
        self.assertTrue(any("timed out" in err for err in ts_timeout.errors))

        muter_timeout = evaluate_muter_report(
            {"fileReports": [{"fileName": "Loop.swift", "appliedOperators": [{"testSuiteOutcome": "timeout"}]}]}
        )
        self.assertFalse(muter_timeout.ok)
        self.assertEqual(muter_timeout.timeout, 1)

    def test_b4_formal_canary_counterexample_and_zero_states_failure(self) -> None:
        """@task-025 B4: FORM-01 reports a counterexample and fails on zero explored states or timeout."""
        fixtures_dir = REPO_ROOT / FORMAL_FIXTURES_REL
        for name in (
            "BoundedGateCanary.tla",
            "BoundedGateCanary.cfg",
            "BoundedGateViolationCanary.tla",
            "BoundedGateViolationCanary.cfg",
            "ZeroStatesCanary.tla",
            "ZeroStatesCanary.cfg",
        ):
            self.assertTrue((fixtures_dir / name).is_file(), f"Missing formal fixture '{name}'")

        passed = evaluate_tlc_output(TLC_PASS_OUTPUT, "", 0)
        self.assertTrue(passed.ok)
        self.assertEqual(passed.status, FormalVerdictStatus.PASS)
        self.assertEqual(passed.distinct_states, 3)
        self.assertEqual(passed.states_generated, 5)
        self.assertEqual(passed.search_depth, 3)

        viol = evaluate_tlc_output(TLC_VIOLATION_OUTPUT, "", 12)
        self.assertFalse(viol.ok)
        self.assertEqual(viol.status, FormalVerdictStatus.COUNTEREXAMPLE)
        self.assertEqual(viol.violated_invariant, "AuthRequiresActive")
        self.assertEqual(len(viol.counterexample_states), 3)

        zero = evaluate_tlc_output(TLC_ZERO_STATES_OUTPUT, "", 0)
        self.assertFalse(zero.ok)
        self.assertEqual(zero.status, FormalVerdictStatus.ZERO_STATES)
        self.assertEqual(zero.distinct_states, 0)

        timeout_verdict = evaluate_tlc_output("", "", None, timed_out=True)
        self.assertFalse(timeout_verdict.ok)
        self.assertEqual(timeout_verdict.status, FormalVerdictStatus.TIMEOUT)

    def test_b5_gen_01_fails_naming_dropped_nightly_canary_while_prs_unblocked(self) -> None:
        """@task-025 B5: GEN-01 fails naming dropped MUT-01/FORM-01 nightly steps while PR CI stays unblocked."""
        nightly_raw = (REPO_ROOT / NIGHTLY_WORKFLOW_REL).read_text(encoding="utf-8")
        ci_raw = (REPO_ROOT / CI_WORKFLOW_REL).read_text(encoding="utf-8")
        self.assertNotIn("make check-formal-canary", ci_raw)
        self.assertNotIn("make module-mutation", ci_raw)
        self.assertNotIn("MUT-01", ci_raw)
        self.assertNotIn("FORM-01", ci_raw)

        with tempfile.TemporaryDirectory(prefix="unpolar-025-b5-") as tmp:
            tmp_path = Path(tmp)
            dropped_formal = yaml.safe_load(nightly_raw)
            del dropped_formal["jobs"]["nightly-formal-canary"]
            p_formal = tmp_path / "nightly-no-formal.yml"
            p_formal.write_text(yaml.safe_dump(dropped_formal, sort_keys=False), encoding="utf-8")
            errs_formal, _ = check_generated_workflows(REPO_ROOT, nightly_output=p_formal)
            self.assertTrue(errs_formal)
            joined_formal = "\n".join(errs_formal)
            self.assertIn("nightly-formal-canary", joined_formal)
            self.assertIn("make check-formal-canary", joined_formal)

            dropped_mut = yaml.safe_load(nightly_raw)
            dropped_mut["jobs"]["nightly-mutation-ts"]["steps"] = [
                step
                for step in dropped_mut["jobs"]["nightly-mutation-ts"]["steps"]
                if "make module-mutation" not in str(step.get("run", ""))
            ]
            p_mut = tmp_path / "nightly-no-mut.yml"
            p_mut.write_text(yaml.safe_dump(dropped_mut, sort_keys=False), encoding="utf-8")
            errs_mut, _ = check_generated_workflows(REPO_ROOT, nightly_output=p_mut)
            self.assertTrue(errs_mut)
            joined_mut = "\n".join(errs_mut)
            self.assertIn("nightly-mutation-ts", joined_mut)
            self.assertIn("make module-mutation MODULE=shared-contracts LANG=typescript", joined_mut)

    def test_a1_recorded_qualification_versions_match_bootstrap_pins(self) -> None:
        """@task-025 A1: Recorded qualification tool versions and digests match bootstrap/lockfile pins."""
        qual = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        toolchain = json.loads(TOOLCHAIN_JSON.read_text(encoding="utf-8"))
        pkg = json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))
        pnpm_lock = yaml.safe_load(PNPM_LOCK.read_text(encoding="utf-8"))
        root_dev_deps = pnpm_lock["importers"]["."]["devDependencies"]
        licenses = yaml.safe_load(LICENSES_YAML.read_text(encoding="utf-8"))
        lic_by_id = {item["id"]: item for item in licenses["inputs"]}

        pinned = toolchain["pinned_check_tools"]
        q_pins = qual["toolchain_pins"]

        stryker_ver = q_pins["stryker"]["version"]
        self.assertEqual(stryker_ver, pinned["stryker"]["exact"])
        for dep in q_pins["stryker"]["packages"]:
            self.assertEqual(pkg["devDependencies"][dep], stryker_ver)
            self.assertEqual(root_dev_deps[dep]["specifier"], stryker_ver)
            self.assertTrue(str(root_dev_deps[dep]["version"]).startswith(stryker_ver))
        self.assertEqual(lic_by_id["stryker-mutator-core"]["version"], stryker_ver)

        self.assertEqual(q_pins["muter"]["version"], pinned["muter"]["exact"])
        self.assertEqual(q_pins["muter"]["archive_sha256"], pinned["muter"]["sha256"])
        self.assertEqual(lic_by_id["muter"]["version"], pinned["muter"]["exact"])

        self.assertEqual(q_pins["tla2tools"]["version"], pinned["tla2tools"]["exact"])
        self.assertEqual(q_pins["tla2tools"]["tlc_version"], pinned["tla2tools"]["tlc_version"])
        self.assertEqual(q_pins["tla2tools"]["jar_sha256"], pinned["tla2tools"]["sha256"])
        self.assertEqual(lic_by_id["tla2tools"]["version"], pinned["tla2tools"]["exact"])

        self.assertEqual(q_pins["temurin_jre"]["version"], pinned["temurin_jre"]["exact"])
        self.assertEqual(lic_by_id["temurin-jre"]["version"], pinned["temurin_jre"]["exact"])
        self.assertEqual(
            lic_by_id["temurin-jre"]["commercial_use_review"]["basis"],
            "unmodified_external_tool_runtime",
        )
        tc_plats = pinned["temurin_jre"]["platforms"]
        q_plats = q_pins["temurin_jre"]["platform_sha256"]
        self.assertEqual(set(q_plats.keys()), set(tc_plats.keys()))
        for plat_key, expected_sha in tc_plats.items():
            self.assertRegex(expected_sha["sha256"], SHA256_RE)
            self.assertEqual(q_plats[plat_key], expected_sha["sha256"])

        for path in (QUAL_JSON, QUAL_MD):
            text = path.read_text(encoding="utf-8")
            for pattern in RAW_SECRET_PATTERNS:
                self.assertIsNone(pattern.search(text), f"Sensitive local path/ID leaked in {path.name}")

    def test_a2_recorded_qualification_matches_section_27_4_and_catalog(self) -> None:
        """@task-025 A2: Qualification tools, cfg proof bounds, and stages match §27.4 and catalog."""
        qual = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        doc_27_text = DOC_27.read_text(encoding="utf-8")
        doc_20_text = DOC_20.read_text(encoding="utf-8")

        self.assertIn("27.4 Mutation testing (Nightly / R2)", doc_27_text)
        mut_row = _parse_catalog_row(doc_20_text, "MUT-01")
        form_row = _parse_catalog_row(doc_20_text, "FORM-01")

        self.assertEqual(mut_row[4], qual["catalog_alignment"]["MUT-01"]["stage"])
        for expected_tool in ("Stryker", "mutmut", "muter"):
            self.assertIn(expected_tool, mut_row[2])
        q_tools = qual["catalog_alignment"]["MUT-01"]["tools"]
        self.assertEqual(q_tools["typescript"], "stryker")
        self.assertEqual(q_tools["swift"], "muter")
        self.assertIn("mutmut", q_tools["python"])
        self.assertFalse(qual["training_language_mutation_excluded_in_r1"]["installed"])

        self.assertIn("N", form_row[4].split())
        self.assertIn("make check-formal-canary", form_row[2])
        self.assertIn("TLC", form_row[2])
        self.assertFalse(qual["catalog_alignment"]["MUT-01"]["pr_blocking"])
        self.assertFalse(qual["catalog_alignment"]["FORM-01"]["pr_blocking"])

        cfg_bounds = parse_cfg_constants(REPO_ROOT / FORMAL_FIXTURES_REL / "BoundedGateCanary.cfg")
        self.assertEqual(cfg_bounds["MaxRev"], qual["catalog_alignment"]["FORM-01"]["proof_bounds"]["MaxRev"])

        nightly_doc = yaml.safe_load((REPO_ROOT / NIGHTLY_WORKFLOW_REL).read_text(encoding="utf-8"))
        for job_id in (
            *qual["catalog_alignment"]["MUT-01"]["nightly_jobs"],
            *qual["catalog_alignment"]["FORM-01"]["nightly_jobs"],
        ):
            self.assertIn(job_id, nightly_doc["jobs"])

    def test_seeded_deviation_compile_error_counted_as_kill_breaks_b2(self) -> None:
        """@task-025 seeded deviation (B2): Counting a compile error as a kill in a disposable copy breaks B2."""
        deviated_mod = _load_mutated_repo_module(
            "tools/repo/mutation.py",
            'elif status == "CompileError":\n                    invalid += 1',
            'elif status == "CompileError":\n                    killed += 1',
            module_name="tools.repo._seeded_mut_b2",
        )
        compile_only: dict[str, Any] = {"files": {"src/x.ts": {"mutants": [{"id": "1", "status": "CompileError"}]}}}
        deviated_res = deviated_mod.evaluate_stryker_report(compile_only)
        self.assertEqual(deviated_res.killed, 1)
        self.assertTrue(deviated_res.ok)

        deviated_muter = _load_mutated_repo_module(
            "tools/repo/mutation.py",
            'elif outcome == "buildError":\n                    invalid += 1',
            'elif outcome == "buildError":\n                    killed += 1',
            module_name="tools.repo._seeded_muter_b2",
        )
        muter_compile_only: dict[str, Any] = {
            "fileReports": [{"fileName": "X.swift", "appliedOperators": [{"testSuiteOutcome": "buildError"}]}]
        }
        deviated_sw = deviated_muter.evaluate_muter_report(muter_compile_only)
        self.assertEqual(deviated_sw.killed, 1)
        self.assertTrue(deviated_sw.ok)

    def test_seeded_deviation_zero_explored_states_allowed_breaks_b4(self) -> None:
        """@task-025 seeded deviation (B4): Removing the zero-state guard in a disposable copy lets 0 states pass."""
        deviated_formal = _load_mutated_repo_module(
            "tools/repo/formal_check.py",
            "elif distinct_states <= 0 or states_generated <= 0:",
            "elif False:",
            module_name="tools.repo._seeded_formal_b4",
        )
        deviated_v = deviated_formal.evaluate_tlc_output(TLC_ZERO_STATES_OUTPUT, "", 0)
        self.assertTrue(deviated_v.ok)
        self.assertEqual(deviated_v.distinct_states, 0)

    def test_seeded_deviation_gen_01_skips_nightly_comparison_breaks_b5(self) -> None:
        """@task-025 seeded deviation (B5): Skipping nightly.yml comparison in a disposable copy misses dropped canary."""
        deviated_gen = _load_mutated_repo_module(
            "tools/repo/gen_steps.py",
            "if include_nightly:\n        targets.append((NIGHTLY_WORKFLOW_REL, bundle.nightly_yaml, nightly_output))",
            "if False and include_nightly:\n        targets.append((NIGHTLY_WORKFLOW_REL, bundle.nightly_yaml, nightly_output))",
            module_name="tools.repo._seeded_gen_b5",
        )
        nightly_doc = yaml.safe_load((REPO_ROOT / NIGHTLY_WORKFLOW_REL).read_text(encoding="utf-8"))
        del nightly_doc["jobs"]["nightly-formal-canary"]
        with tempfile.TemporaryDirectory(prefix="unpolar-025-dev-b5-") as tmp:
            mutated = Path(tmp) / "nightly-dropped.yml"
            mutated.write_text(yaml.safe_dump(nightly_doc, sort_keys=False), encoding="utf-8")
            deviated_errs, _ = deviated_gen.check_generated_workflows(REPO_ROOT, nightly_output=mutated)
            self.assertEqual(deviated_errs, [])


if __name__ == "__main__":
    unittest.main()
