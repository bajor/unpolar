"""Behavioral and architectural tests for Task 072a (B1, B2, A1-A5).

@task-072a @REQ-ONE-TRAINING @REQ-MODEL-CHOICE @REQ-MODEL-ATOMIC
@entry-perf-20270101-01 @entry-platform-apple-20270101-01
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.repo import import_graph, licenses, model_checks, perf_validators, pins, policy

REPO_ROOT = Path(__file__).resolve().parents[3]


def _copy_pin_workspace(tmp_path: Path) -> Path:
    """Create a minimal workspace mirroring pin files for isolated MODEL-08 tests."""
    (tmp_path / "perf").mkdir(parents=True, exist_ok=True)
    for rel in (
        "package.json",
        "pnpm-lock.yaml",
        "Package.swift",
        "Package.resolved",
        "licenses.yaml",
        "LICENSE",
        "platform/apple/shared/legal/MPL-2.0.txt",
        ".agents/LICENSES/pstack-MIT.txt",
        ".agents/LICENSES/dimillian-skills-MIT.txt",
        "perf/bundled-models.lock.json",
        "perf/budgets.yaml",
    ):
        src = REPO_ROOT / rel
        if src.exists():
            dst = tmp_path / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    sites_dir = REPO_ROOT / "node_modules" / "@unpolar" / "sites"
    if sites_dir.is_dir():
        dst_sites = tmp_path / "node_modules" / "@unpolar" / "sites"
        dst_sites.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(sites_dir, dst_sites, symlinks=True)
    return tmp_path


class Test072aEnginePinAndModels(unittest.TestCase):
    """@task-072a @REQ-ONE-TRAINING @REQ-MODEL-CHOICE @REQ-MODEL-ATOMIC @entry-perf-20270101-01 @entry-platform-apple-20270101-01"""

    def test_b1_untagged_decisionkit_pin_fails_check_pins(self) -> None:
        """B1: Package.resolved pinning DecisionKit at an untagged revision fails check-pins (MODEL-08). @task-072a"""
        with tempfile.TemporaryDirectory(prefix="unpolar-072a-b1-") as td:
            ws = _copy_pin_workspace(Path(td))
            ok_res = pins.check_pins(ws)
            self.assertTrue(ok_res.ok, f"Expected tagged DecisionKit pin to pass, got: {ok_res.errors}")

            resolved_path = ws / "Package.resolved"
            resolved_doc = json.loads(resolved_path.read_text(encoding="utf-8"))
            for pin in resolved_doc["pins"]:
                if pin.get("identity") == "unpolar-inference":
                    pin["state"].pop("version", None)
                    pin["state"]["branch"] = "main"
            resolved_path.write_text(json.dumps(resolved_doc, indent=2) + "\n", encoding="utf-8")

            fail_res = pins.check_pins(ws)
            self.assertFalse(fail_res.ok)
            combined = "\n".join(fail_res.errors)
            self.assertTrue("DecisionKit" in combined or "unpolar-inference" in combined)
            self.assertIn("MODEL-08", combined)

    def test_b2_check_models_and_check_artifact_invoke_pinned_decisions_check(self) -> None:
        """B2: check-models and check-artifact run pinned decisions check and fail when it fails. @task-072a @REQ-ONE-TRAINING @REQ-MODEL-CHOICE @REQ-MODEL-ATOMIC @entry-perf-20270101-01"""
        with tempfile.TemporaryDirectory(prefix="unpolar-072a-b2-") as td:
            ws = _copy_pin_workspace(Path(td) / "repo")
            for profile in ("ios-decision", "macos-decision"):
                pdir = ws / "build" / "bundled-models" / profile
                pdir.mkdir(parents=True)
                (pdir / f"{profile}.release.json").write_text('{"schema": 1}\n', encoding="utf-8")

            fake_checkout = Path(td) / "fake-inference"
            (fake_checkout / "contract").mkdir(parents=True)
            fake_bin = Path(td) / "fake-decisions"
            fake_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_bin.chmod(0o755)

            invocations: list[list[str]] = []

            def fake_run_ok(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                invocations.append(list(cmd))
                return subprocess.CompletedProcess(cmd, 0, stdout="decisions check: ADMITTED\n", stderr="")

            def fake_run_fail(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="REFUSED: digest mismatch")

            with (
                mock.patch.object(
                    model_checks,
                    "_resolve_pinned_checkout",
                    return_value=(fake_checkout, []),
                ),
                mock.patch.object(
                    model_checks,
                    "_materialize_pinned_worktree",
                    return_value=(fake_checkout, []),
                ),
                mock.patch.object(
                    model_checks,
                    "_build_pinned_decision_tools",
                    return_value=(
                        model_checks.PinnedDecisionTools(
                            decisions_bin=fake_bin,
                            reference_bin=fake_bin,
                            contract_dir=fake_checkout / "contract",
                        ),
                        [],
                    ),
                ),
                mock.patch.object(model_checks, "_check_budget_04_parity", return_value=[]),
            ):
                with mock.patch.object(subprocess, "run", side_effect=fake_run_ok):
                    ok_models = model_checks.check_models(ws)
                    self.assertTrue(ok_models.ok, f"Expected check_models OK, got: {ok_models.errors}")
                    self.assertEqual(len(invocations), 2)
                    self.assertTrue(any("ios-decision" in c for c in invocations))
                    self.assertTrue(any("macos-decision" in c for c in invocations))
                    self.assertTrue(all(c[1] == "check" for c in invocations))

                    invocations.clear()
                    ok_artifact = model_checks.check_artifact(ws, profile="ios-decision")
                    self.assertTrue(ok_artifact.ok, f"Expected check_artifact OK, got: {ok_artifact.errors}")
                    self.assertEqual(len(invocations), 1)
                    self.assertEqual(invocations[0][1], "check")
                    self.assertIn("ios-decision", invocations[0])

                with mock.patch.object(subprocess, "run", side_effect=fake_run_fail):
                    bad_models = model_checks.check_models(ws)
                    self.assertFalse(bad_models.ok)
                    self.assertTrue(any("REFUSED" in e or "decisions check" in e for e in bad_models.errors))

                    bad_artifact = model_checks.check_artifact(ws, profile="macos-decision")
                    self.assertFalse(bad_artifact.ok)
                    self.assertTrue(any("REFUSED" in e or "decisions check" in e for e in bad_artifact.errors))

    def test_a1_dep01_rejects_decisionkit_outside_model_management_and_basalruntime_in_domain(self) -> None:
        """A1: DEP-01 fails DecisionKit imports outside model-management and BasalRuntime in Domain. @task-072a"""
        with tempfile.TemporaryDirectory(prefix="unpolar-072a-a1-") as td:
            ws = Path(td) / "ws"
            ws.mkdir(parents=True)
            shutil.copy2(REPO_ROOT / "Package.swift", ws / "Package.swift")
            shutil.copy2(REPO_ROOT / "Package.resolved", ws / "Package.resolved")
            shutil.copy2(REPO_ROOT / "modules.yaml", ws / "modules.yaml")

            # Seeded violation 1: DecisionKit imported from content-filtering.
            bad_cf = ws / "features/content-filtering/swift/Adapters/BadImport.swift"
            bad_cf.parent.mkdir(parents=True, exist_ok=True)
            bad_cf.write_text("import DecisionKit\npublic enum Bad {}\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=ws, check=True)
            subprocess.run(["git", "add", "-A"], cwd=ws, check=True)

            res_outside = import_graph.check_import_graph(ws)
            self.assertFalse(res_outside.ok)
            joined_outside = "\n".join(res_outside.errors)
            self.assertIn("DecisionKit", joined_outside)
            self.assertIn("content-filtering", joined_outside)

            # Seeded violation 2: BasalRuntime imported inside model-management Domain.
            bad_cf.unlink()
            bad_domain = ws / "features/model-management/swift/Domain/BadRuntimeImport.swift"
            bad_domain.parent.mkdir(parents=True, exist_ok=True)
            bad_domain.write_text("import BasalRuntime\npublic enum BadDomain {}\n", encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=ws, check=True)

            res_domain = import_graph.check_import_graph(ws)
            self.assertFalse(res_domain.ok)
            joined_domain = "\n".join(res_domain.errors)
            self.assertIn("BasalRuntime", joined_domain)
            self.assertIn("BadRuntimeImport.swift", joined_domain)

    def test_a2_swiftpm_graph_routes_llamacpp_only_through_pinned_decisionkit(self) -> None:
        """A2: SwiftPM graph routes llama.cpp solely through pinned DecisionKit. @task-072a"""
        pkg_text = (REPO_ROOT / "Package.swift").read_text(encoding="utf-8")
        resolved_doc = json.loads((REPO_ROOT / "Package.resolved").read_text(encoding="utf-8"))

        self.assertIn("https://github.com/bajor/unpolar-inference.git", pkg_text)
        self.assertNotIn(".binaryTarget", pkg_text)
        self.assertNotIn("LlamaRuntime", pkg_text)
        self.assertNotIn("LlamaReference", pkg_text)
        self.assertNotIn("llama.cpp", pkg_text)

        inference_pins = [p for p in resolved_doc.get("pins", []) if p.get("identity") == "unpolar-inference"]
        self.assertEqual(len(inference_pins), 1)
        self.assertEqual(inference_pins[0]["state"].get("version"), "7.1.0")

        res = import_graph.check_import_graph(REPO_ROOT)
        self.assertTrue(res.ok, f"Expected clean DEP-01 graph, got: {res.errors}")

    def test_a3_perf03_sums_decision_engine_peak_or_ledger_sum_against_profile_cap(self) -> None:
        """A3: PERF-03 sums decision-engine max_bytes (or ledger_sum_bytes fallback) against profile cap. @task-072a @entry-perf-20270101-01"""
        live_res = perf_validators.check_memory_ledger(REPO_ROOT)
        self.assertEqual(live_res.errors, (), f"Live memory-ledger.yaml failed PERF-03: {live_res.errors}")

        with tempfile.TemporaryDirectory(prefix="unpolar-072a-a3-") as td:
            ws = Path(td) / "ledger_ws"
            (ws / "perf").mkdir(parents=True)
            raw = (REPO_ROOT / "perf/memory-ledger.yaml").read_text(encoding="utf-8")

            mutated = raw.replace("max_bytes: 115343360", "max_bytes: null", 1)
            (ws / "perf/memory-ledger.yaml").write_text(mutated, encoding="utf-8")
            foundation_res = perf_validators.check_memory_ledger(
                ws, mode=perf_validators.BudgetValidationMode.FOUNDATION
            )
            self.assertEqual(foundation_res.errors, (), f"Foundation fallback failed: {foundation_res.errors}")

            release_res = perf_validators.check_memory_ledger(ws, mode=perf_validators.BudgetValidationMode.RELEASE)
            self.assertTrue(len(release_res.errors) > 0)

            over_cap = raw.replace("max_bytes: 115343360", "max_bytes: 129000000", 1)
            (ws / "perf/memory-ledger.yaml").write_text(over_cap, encoding="utf-8")
            over_res = perf_validators.check_memory_ledger(ws)
            self.assertTrue(len(over_res.errors) > 0)
            self.assertTrue(any("exceeds" in e or "cap" in e for e in over_res.errors), f"Errors: {over_res.errors}")

    def test_a4_moving_decisionkit_pin_requires_maintainer_approval(self) -> None:
        """A4: Moving Package.resolved triggers protected-path policy maintainer approval. @task-072a"""
        patterns, errors = policy.load_protected_patterns(REPO_ROOT)
        self.assertEqual(errors, [])
        matched = policy.match_protected_paths(["Package.resolved"], patterns)
        self.assertEqual(matched, ["Package.resolved"])

    def test_a5_acknowledgements_include_decisionkit_and_llamacpp_without_drift(self) -> None:
        """A5: gen-acknowledgements includes DecisionKit and llama.cpp notices with zero drift (GEN-01). @task-072a @entry-platform-apple-20270101-01"""
        errors, _ = licenses.generate_acknowledgements(REPO_ROOT, check=True)
        self.assertEqual(errors, [], f"ACKNOWLEDGEMENTS.md drifted: {errors}")
        ack_text = (REPO_ROOT / "platform/apple/shared/legal/ACKNOWLEDGEMENTS.md").read_text(encoding="utf-8")
        self.assertIn("unpolar-inference", ack_text)
        self.assertIn("DecisionKit", ack_text)
        self.assertIn("llama-cpp", ack_text)
        self.assertIn("b12110", ack_text)


if __name__ == "__main__":
    unittest.main()
