"""Native behavioral and architecture tests for task 025 (B1-B5, A1-A2, seeded deviations, @task-025)."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

from tools.repo.formal_check import (
    FORMAL_FIXTURES_REL,
    FormalVerdictStatus,
    evaluate_tlc_output,
    run_formal_canary,
    run_tlc_model,
)
from tools.repo.gen_steps import CI_WORKFLOW_REL, NIGHTLY_WORKFLOW_REL, check_generated_workflows
from tools.repo.mutation import (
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


def _create_ts_fixture_workspace(tmp_root: Path, *, src_name: str, src_code: str, test_code: str) -> Path:
    work = tmp_root / "ts-fixture"
    (work / "src").mkdir(parents=True)
    (work / "test").mkdir(parents=True)
    os.symlink(REPO_ROOT / "node_modules", work / "node_modules")
    (work / "package.json").write_text(
        json.dumps({"name": "mut01-fixture", "private": True, "type": "module"}, indent=2) + "\n",
        encoding="utf-8",
    )
    (work / "tsconfig.json").write_text(
        json.dumps(
            {
                "compilerOptions": {
                    "target": "ES2023",
                    "module": "NodeNext",
                    "moduleResolution": "NodeNext",
                    "strict": True,
                    "noUncheckedIndexedAccess": True,
                    "exactOptionalPropertyTypes": True,
                    "noEmit": True,
                },
                "include": ["src/**/*.ts", "test/**/*.ts"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (work / "vitest.config.ts").write_text(
        "import { defineConfig } from 'vitest/config';\n"
        "export default defineConfig({ test: { include: ['test/**/*.test.ts'] } });\n",
        encoding="utf-8",
    )
    (work / "src" / src_name).write_text(src_code, encoding="utf-8")
    (work / "test" / f"{Path(src_name).stem}.test.ts").write_text(test_code, encoding="utf-8")
    return work


def _create_swift_fixture_workspace(tmp_root: Path, *, src_name: str, src_code: str, test_code: str) -> Path:
    work = tmp_root / "swift-fixture"
    (work / "Sources" / "Canary").mkdir(parents=True)
    (work / "Tests" / "CanaryTests").mkdir(parents=True)
    (work / "Package.swift").write_text(
        "// swift-tools-version: 6.2\n"
        "import PackageDescription\n"
        "let package = Package(\n"
        '    name: "Canary",\n'
        "    platforms: [.macOS(.v26)],\n"
        "    targets: [\n"
        '        .target(name: "Canary"),\n'
        '        .testTarget(name: "CanaryTests", dependencies: ["Canary"]),\n'
        "    ]\n"
        ")\n",
        encoding="utf-8",
    )
    (work / "Sources" / "Canary" / src_name).write_text(src_code, encoding="utf-8")
    (work / "Tests" / "CanaryTests" / "CanaryTests.swift").write_text(test_code, encoding="utf-8")
    return work


def _parse_catalog_row(doc_text: str, gate_id: str) -> list[str]:
    prefix = f"| {gate_id} |"
    for line in doc_text.splitlines():
        stripped = line.strip()
        if stripped.startswith(prefix):
            return [cell.strip() for cell in stripped.strip("|").split("|")]
    raise AssertionError(f"Gate row '{gate_id}' not found in 20-enforcement.md")


class Task025MutationAndFormalToolingTests(unittest.TestCase):
    """@task-025 behavioral (B1-B5), architecture (A1-A2), and seeded deviation tests."""

    def test_b1_ts_and_swift_behavioral_mutants_and_advisory_policy(self) -> None:
        """@task-025 B1: Stryker kills TS behavioral mutants; Swift muter qualifies under advisory policy."""
        with tempfile.TemporaryDirectory(prefix="unpolar-025-b1-") as tmp:
            tmp_path = Path(tmp)
            ts_work = _create_ts_fixture_workspace(
                tmp_path,
                src_name="gate.ts",
                src_code=(
                    "export function allows(score: number, limit: number): boolean {\n"
                    "  return score > limit;\n"
                    "}\n"
                    "export function describeMode(mode: 'on' | 'off'): 'enabled' | 'disabled' {\n"
                    "  return mode === 'on' ? 'enabled' : 'disabled';\n"
                    "}\n"
                ),
                test_code=(
                    "import { describe, expect, it } from 'vitest';\n"
                    "import { allows, describeMode } from '../src/gate.js';\n"
                    "describe('gate', () => {\n"
                    "  it('detects behavioral mutants', () => {\n"
                    "    expect(allows(10, 10)).toBe(false);\n"
                    "    expect(allows(11, 10)).toBe(true);\n"
                    "    expect(allows(9, 10)).toBe(false);\n"
                    "    expect(describeMode('on')).toBe('enabled');\n"
                    "    expect(describeMode('off')).toBe('disabled');\n"
                    "  });\n"
                    "});\n"
                ),
            )
            ts_summary, ts_errs = run_module_mutation(
                REPO_ROOT,
                module_id="fixture-ts",
                language="typescript",
                files_override=("src/gate.ts",),
                tsconfig_override="tsconfig.json",
                work_dir=ts_work,
                output_dir=tmp_path / "out-ts",
                timeout_seconds=120,
            )
            self.assertEqual(ts_errs, [], f"Stryker B1 fixture failed: {ts_errs}")
            assert ts_summary is not None
            self.assertTrue(ts_summary["ok"])
            self.assertGreaterEqual(ts_summary["evaluation"]["killed"], 6)
            self.assertGreaterEqual(ts_summary["evaluation"]["invalid"], 3)
            self.assertEqual(ts_summary["evaluation"]["timeout"], 0)

            if sys.platform == "darwin":
                swift_work = _create_swift_fixture_workspace(
                    tmp_path,
                    src_name="Gate.swift",
                    src_code=(
                        "public enum Gate {\n"
                        "    public static func allows(score: Int, limit: Int) -> Bool {\n"
                        "        score > limit\n"
                        "    }\n"
                        "}\n"
                    ),
                    test_code=(
                        "import Testing\n"
                        "@testable import Canary\n"
                        '@Suite("Canary Gate")\n'
                        "struct GateTests {\n"
                        '    @Test("allows strictly above limit")\n'
                        "    func allowsStrictlyAbove() {\n"
                        "        #expect(Gate.allows(score: 10, limit: 10) == false)\n"
                        "        #expect(Gate.allows(score: 11, limit: 10) == true)\n"
                        "        #expect(Gate.allows(score: 9, limit: 10) == false)\n"
                        "    }\n"
                        "}\n"
                    ),
                )
                swift_summary, swift_errs = run_module_mutation(
                    REPO_ROOT,
                    module_id="fixture-swift",
                    language="swift",
                    files_override=("Sources/Canary/Gate.swift",),
                    swift_filter_override="CanaryTests",
                    work_dir=swift_work,
                    output_dir=tmp_path / "out-swift",
                    timeout_seconds=120,
                )
                self.assertEqual(swift_errs, [], f"Muter B1 fixture failed: {swift_errs}")
                assert swift_summary is not None
                self.assertTrue(swift_summary["ok"])
                self.assertGreaterEqual(swift_summary["evaluation"]["killed"], 1)
                self.assertEqual(swift_summary["evaluation"]["survived"], 0)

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

        if sys.platform == "darwin":
            with tempfile.TemporaryDirectory(prefix="unpolar-025-b2-swift-") as tmp:
                tmp_path = Path(tmp)
                swift_work = _create_swift_fixture_workspace(
                    tmp_path,
                    src_name="CompileInvalid.swift",
                    src_code=(
                        "public struct OnlyGreater: Sendable {\n"
                        "    public let n: Int\n"
                        "    public init(_ n: Int) { self.n = n }\n"
                        "    public static func > (lhs: OnlyGreater, rhs: OnlyGreater) -> Bool { lhs.n > rhs.n }\n"
                        "}\n"
                        "public enum Probe {\n"
                        "    public static func cmp(_ a: OnlyGreater, _ b: OnlyGreater) -> Bool { a > b }\n"
                        "}\n"
                    ),
                    test_code=(
                        "import Testing\n"
                        "@testable import Canary\n"
                        '@Suite("Probe")\n'
                        "struct ProbeTests {\n"
                        '    @Test("cmp") func cmp() {\n'
                        "        #expect(Probe.cmp(OnlyGreater(2), OnlyGreater(1)) == true)\n"
                        "    }\n"
                        "}\n"
                    ),
                )
                summary, errs = run_module_mutation(
                    REPO_ROOT,
                    module_id="fixture-swift-invalid",
                    language="swift",
                    files_override=("Sources/Canary/CompileInvalid.swift",),
                    swift_filter_override="CanaryTests",
                    work_dir=swift_work,
                    output_dir=tmp_path / "out-invalid",
                    timeout_seconds=120,
                )
                self.assertTrue(errs)
                assert summary is not None
                self.assertFalse(summary["ok"])
                self.assertTrue(summary.get("baseline_compile_abort"))

    def test_b3_mutation_timeout_makes_validation_nonpassing(self) -> None:
        """@task-025 B3: A timed-out mutant or worker run makes nightly mutation validation fail."""
        with tempfile.TemporaryDirectory(prefix="unpolar-025-b3-") as tmp:
            tmp_path = Path(tmp)
            ts_work = _create_ts_fixture_workspace(
                tmp_path,
                src_name="loop.ts",
                src_code=(
                    "export function countDown(n: number): number {\n"
                    "  let i = n;\n"
                    "  while (i > 0) {\n"
                    "    i -= 1;\n"
                    "  }\n"
                    "  return i;\n"
                    "}\n"
                ),
                test_code=(
                    "import { describe, expect, it } from 'vitest';\n"
                    "import { countDown } from '../src/loop.js';\n"
                    "describe('loop', () => {\n"
                    "  it('reaches zero', () => { expect(countDown(3)).toBe(0); });\n"
                    "});\n"
                ),
            )
            summary, errs = run_module_mutation(
                REPO_ROOT,
                module_id="fixture-timeout",
                language="typescript",
                files_override=("src/loop.ts",),
                tsconfig_override="tsconfig.json",
                work_dir=ts_work,
                output_dir=tmp_path / "out-timeout",
                timeout_seconds=120,
                mutant_timeout_ms=500,
            )
            self.assertTrue(errs, "Expected timeout mutants to make MUT-01 fail")
            assert summary is not None
            self.assertFalse(summary["ok"])
            self.assertGreater(summary["evaluation"]["timeout"], 0)
            self.assertTrue(any("timed out" in err for err in errs))

        muter_timeout = evaluate_muter_report(
            {"fileReports": [{"fileName": "Loop.swift", "appliedOperators": [{"testSuiteOutcome": "timeout"}]}]}
        )
        self.assertFalse(muter_timeout.ok)
        self.assertEqual(muter_timeout.timeout, 1)

    def test_b4_formal_canary_counterexample_and_zero_states_failure(self) -> None:
        """@task-025 B4: FORM-01 reports a real counterexample and fails on zero explored states."""
        with tempfile.TemporaryDirectory(prefix="unpolar-025-b4-") as tmp:
            summary, errs = run_formal_canary(REPO_ROOT, output_dir=Path(tmp))
            self.assertEqual(errs, [], f"FORM-01 canary failed: {errs}")
            assert summary is not None
            self.assertTrue(summary["ok"])

            passed = summary["cases"]["bounded_pass"]
            self.assertTrue(passed["ok"])
            self.assertEqual(passed["distinct_states"], 3)
            self.assertEqual(passed["states_generated"], 5)

            viol = summary["cases"]["invariant_violation"]
            self.assertFalse(viol["ok"])
            self.assertEqual(viol["status"], FormalVerdictStatus.COUNTEREXAMPLE.value)
            self.assertEqual(viol["violated_invariant"], "AuthRequiresActive")
            self.assertEqual(len(viol["counterexample_states"]), 3)

            zero = summary["cases"]["zero_states"]
            self.assertFalse(zero["ok"])
            self.assertEqual(zero["status"], FormalVerdictStatus.ZERO_STATES.value)
            self.assertEqual(zero["distinct_states"], 0)
            self.assertEqual(zero["returncode"], 0)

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
        """@task-025 A1: Recorded qualification tool versions match bootstrap/toolchain/lockfile pins."""
        qual = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        toolchain = json.loads(TOOLCHAIN_JSON.read_text(encoding="utf-8"))
        pkg = json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))
        pnpm_lock = PNPM_LOCK.read_text(encoding="utf-8")
        licenses = yaml.safe_load(LICENSES_YAML.read_text(encoding="utf-8"))
        lic_by_id = {item["id"]: item for item in licenses["inputs"]}

        pinned = toolchain["pinned_check_tools"]
        q_pins = qual["toolchain_pins"]

        stryker_ver = q_pins["stryker"]["version"]
        self.assertEqual(stryker_ver, pinned["stryker"]["exact"])
        for dep in q_pins["stryker"]["packages"]:
            self.assertEqual(pkg["devDependencies"][dep], stryker_ver)
            self.assertIn(f"'{dep}':", pnpm_lock)
            self.assertIn(f"version: {stryker_ver}", pnpm_lock)
        self.assertEqual(lic_by_id["stryker-mutator-core"]["version"], stryker_ver)

        self.assertEqual(q_pins["muter"]["version"], pinned["muter"]["exact"])
        self.assertEqual(q_pins["muter"]["archive_sha256"], pinned["muter"]["sha256"])
        self.assertEqual(lic_by_id["muter"]["version"], pinned["muter"]["exact"])

        self.assertEqual(q_pins["tla2tools"]["version"], pinned["tla2tools"]["exact"])
        self.assertEqual(q_pins["tla2tools"]["jar_sha256"], pinned["tla2tools"]["sha256"])
        self.assertEqual(lic_by_id["tla2tools"]["version"], pinned["tla2tools"]["exact"])

        self.assertEqual(q_pins["temurin_jre"]["version"], pinned["temurin_jre"]["exact"])
        self.assertEqual(lic_by_id["temurin-jre"]["version"], pinned["temurin_jre"]["exact"])

        for path in (QUAL_JSON, QUAL_MD):
            text = path.read_text(encoding="utf-8")
            for pattern in RAW_SECRET_PATTERNS:
                self.assertIsNone(pattern.search(text), f"Sensitive local path/ID leaked in {path.name}")

    def test_a2_recorded_qualification_matches_section_27_4_and_catalog(self) -> None:
        """@task-025 A2: Qualification tools, bounds, and stages match section 27.4 and 20-enforcement.md."""
        qual = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        doc_27_text = DOC_27.read_text(encoding="utf-8")
        doc_20_text = DOC_20.read_text(encoding="utf-8")

        self.assertIn("27.4 Mutation testing (Nightly / R2)", doc_27_text)
        self.assertIn("StrykerJS", doc_27_text)
        self.assertIn("muter", doc_27_text)

        mut_row = _parse_catalog_row(doc_20_text, "MUT-01")
        form_row = _parse_catalog_row(doc_20_text, "FORM-01")

        self.assertEqual(mut_row[4], qual["catalog_alignment"]["MUT-01"]["stage"])
        self.assertIn("N", form_row[4].split())
        self.assertIn("make check-formal-canary", form_row[2])
        self.assertFalse(qual["catalog_alignment"]["MUT-01"]["pr_blocking"])
        self.assertFalse(qual["catalog_alignment"]["FORM-01"]["pr_blocking"])
        self.assertFalse(qual["training_language_mutation_excluded_in_r1"]["installed"])
        self.assertEqual(qual["catalog_alignment"]["FORM-01"]["proof_bounds"]["MaxRev"], 2)

        nightly_doc = yaml.safe_load((REPO_ROOT / NIGHTLY_WORKFLOW_REL).read_text(encoding="utf-8"))
        for job_id in (
            *qual["catalog_alignment"]["MUT-01"]["nightly_jobs"],
            *qual["catalog_alignment"]["FORM-01"]["nightly_jobs"],
        ):
            self.assertIn(job_id, nightly_doc["jobs"])

    def test_seeded_deviation_compile_error_counted_as_kill_breaks_b2(self) -> None:
        """@task-025 seeded deviation (B2): Counting a compile error as a kill violates B2."""
        compile_only: dict[str, Any] = {"files": {"src/x.ts": {"mutants": [{"id": "1", "status": "CompileError"}]}}}
        strict_res = evaluate_stryker_report(compile_only)
        deviated_res = evaluate_stryker_report(compile_only, count_compile_error_as_killed=True)
        self.assertEqual(strict_res.killed, 0)
        self.assertEqual(strict_res.invalid, 1)
        self.assertFalse(strict_res.ok)
        self.assertEqual(deviated_res.killed, 1)
        self.assertTrue(deviated_res.ok)

        muter_compile_only: dict[str, Any] = {
            "fileReports": [{"fileName": "X.swift", "appliedOperators": [{"testSuiteOutcome": "buildError"}]}]
        }
        strict_sw = evaluate_muter_report(muter_compile_only)
        deviated_sw = evaluate_muter_report(muter_compile_only, count_build_error_as_killed=True)
        self.assertEqual(strict_sw.killed, 0)
        self.assertFalse(strict_sw.ok)
        self.assertEqual(deviated_sw.killed, 1)
        self.assertTrue(deviated_sw.ok)

    def test_seeded_deviation_zero_explored_states_allowed_breaks_b4(self) -> None:
        """@task-025 seeded deviation (B4): Allowing zero explored states to pass violates B4."""
        fixtures_dir = REPO_ROOT / FORMAL_FIXTURES_REL
        strict_v, s_errs = run_tlc_model(
            REPO_ROOT,
            fixtures_dir / "ZeroStatesCanary.tla",
            fixtures_dir / "ZeroStatesCanary.cfg",
            require_explored_states=True,
        )
        deviated_v, d_errs = run_tlc_model(
            REPO_ROOT,
            fixtures_dir / "ZeroStatesCanary.tla",
            fixtures_dir / "ZeroStatesCanary.cfg",
            require_explored_states=False,
        )
        self.assertEqual(s_errs, [])
        self.assertEqual(d_errs, [])
        assert strict_v is not None and deviated_v is not None
        self.assertFalse(strict_v.ok)
        self.assertEqual(strict_v.status, FormalVerdictStatus.ZERO_STATES)
        self.assertTrue(deviated_v.ok)
        self.assertEqual(deviated_v.distinct_states, 0)

    def test_seeded_deviation_gen_01_skips_nightly_comparison_breaks_b5(self) -> None:
        """@task-025 seeded deviation (B5): Skipping nightly.yml comparison lets a dropped canary pass."""
        nightly_doc = yaml.safe_load((REPO_ROOT / NIGHTLY_WORKFLOW_REL).read_text(encoding="utf-8"))
        del nightly_doc["jobs"]["nightly-formal-canary"]
        with tempfile.TemporaryDirectory(prefix="unpolar-025-dev-b5-") as tmp:
            mutated = Path(tmp) / "nightly-dropped.yml"
            mutated.write_text(yaml.safe_dump(nightly_doc, sort_keys=False), encoding="utf-8")
            strict_errs, _ = check_generated_workflows(REPO_ROOT, nightly_output=mutated, include_nightly=True)
            deviated_errs, _ = check_generated_workflows(REPO_ROOT, nightly_output=mutated, include_nightly=False)
            self.assertTrue(any("nightly-formal-canary" in err for err in strict_errs))
            self.assertEqual(deviated_errs, [])


if __name__ == "__main__":
    unittest.main()
