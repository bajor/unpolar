"""Behavioral & architectural tests for Task 072a (B1, B2, A1-A5).

@task-072a @REQ-LOCAL-INFERENCE @REQ-MODEL-CHOICE @REQ-MODEL-ATOMIC @REQ-ONE-TRAINING
@entry-perf-20270101-01 @entry-platform-apple-20270101-01
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.repo import import_graph, model_checks, perf_validators, pins

REPO_ROOT = Path(__file__).resolve().parents[3]


def _write_executable_stub(path: Path, body: str) -> Path:
    path.write_text(f"#!/usr/bin/env python3\n{body}", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _seed_minimal_workspace(ws: Path) -> tuple[Path, Path]:
    ws.mkdir(parents=True, exist_ok=True)
    for rel in (
        "Package.swift",
        "Package.resolved",
        "package.json",
        "pnpm-lock.yaml",
        "licenses.yaml",
        "perf/bundled-models.lock.json",
        "perf/budgets.yaml",
    ):
        dst = ws / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, dst)
    if (REPO_ROOT / "node_modules").is_dir():
        os.symlink(REPO_ROOT / "node_modules", ws / "node_modules")

    staged = ws / "build/bundled-models"
    contract_dir = ws / "fake-contract"
    contract_dir.mkdir(parents=True, exist_ok=True)
    (contract_dir / "profiles.yaml").write_text(
        "profiles:\n"
        "  ios-decision:\n"
        "    max_active_questions_per_item: 3\n"
        "    min_post_token_allowance: 600\n"
        "  macos-decision:\n"
        "    max_active_questions_per_item: 9\n"
        "    min_post_token_allowance: 600\n",
        encoding="utf-8",
    )
    for profile, manifest_name in (
        ("ios-decision", "ios-decision.release.json"),
        ("macos-decision", "macos-decision.release.json"),
    ):
        pdir = staged / profile
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "model.gguf").write_bytes(b"GGUF-stub")
        (pdir / "BundledModelManifest.json").write_text(
            json.dumps({"release_manifest": manifest_name, "model_id": profile}),
            encoding="utf-8",
        )
        (pdir / manifest_name).write_text(
            json.dumps({"blobs": [{"path": "model.gguf", "bytes": 9, "sha256": "a" * 64}]}),
            encoding="utf-8",
        )
    return staged, contract_dir


class Task072aEnginePinAndModelChecksTests(unittest.TestCase):
    """@task-072a @entry-perf-20270101-01 @entry-platform-apple-20270101-01"""

    def test_b1_check_pins_accepts_qualified_tag_and_rejects_mismatched_revision_and_untagged(self) -> None:
        """B1: check-pins accepts qualified DecisionKit tag and rejects tag-to-commit mismatch or untagged pin. @task-072a"""
        live = pins.check_pins(REPO_ROOT)
        self.assertTrue(live.ok, f"Expected live check-pins OK, got: {live.errors}")
        self.assertIsNotNone(live.decision_kit_pin)
        assert live.decision_kit_pin is not None
        self.assertEqual(live.decision_kit_pin.tag, "v7.1.0")
        self.assertEqual(live.decision_kit_pin.contract_version, 7)

        with tempfile.TemporaryDirectory(prefix="unpolar-072a-b1-") as td:
            ws = Path(td) / "ws"
            _seed_minimal_workspace(ws)
            resolved_path = ws / "Package.resolved"

            # Seeded B1-a: retain version "7.1.0" while mutating ONLY state.revision -> must fail MODEL-08!
            doc_mismatch = json.loads(resolved_path.read_text(encoding="utf-8"))
            for pin in doc_mismatch["pins"]:
                if pin["identity"] == "unpolar-inference":
                    pin["state"]["revision"] = "f" * 40
            resolved_path.write_text(json.dumps(doc_mismatch, indent=2), encoding="utf-8")
            bad_rev = pins.check_pins(ws)
            self.assertFalse(bad_rev.ok, "Expected tag-to-commit mismatch to fail MODEL-08")
            self.assertTrue(
                any("MODEL-08" in err and "revision" in err for err in bad_rev.errors),
                f"Expected MODEL-08 revision mismatch error, got: {bad_rev.errors}",
            )

            # Seeded B1-b: untagged revision (version removed) -> must fail MODEL-08!
            doc_untagged = json.loads(resolved_path.read_text(encoding="utf-8"))
            for pin in doc_untagged["pins"]:
                if pin["identity"] == "unpolar-inference":
                    pin["state"].pop("version", None)
            resolved_path.write_text(json.dumps(doc_untagged, indent=2), encoding="utf-8")
            bad_untagged = pins.check_pins(ws)
            self.assertFalse(bad_untagged.ok, "Expected untagged DecisionKit revision to fail MODEL-08")
            self.assertTrue(
                any("MODEL-08" in err and "untagged" in err for err in bad_untagged.errors),
                f"Expected MODEL-08 untagged error, got: {bad_untagged.errors}",
            )

            # Seeded B1-c: forbidden entire:// URL -> must fail MODEL-08!
            shutil.copy2(REPO_ROOT / "Package.resolved", resolved_path)
            pkg_text = (ws / "Package.swift").read_text(encoding="utf-8")
            (ws / "Package.swift").write_text(
                pkg_text.replace(
                    "https://github.com/bajor/unpolar-inference.git", "entire://et/bajor/unpolar-inference"
                ),
                encoding="utf-8",
            )
            bad_entire = pins.check_pins(ws)
            self.assertFalse(bad_entire.ok)
            self.assertTrue(any("entire://" in err for err in bad_entire.errors))

            # Seeded B1-d: missing licenses.yaml breaks offline MODEL-08 tag/revision binding!
            shutil.copy2(REPO_ROOT / "Package.swift", ws / "Package.swift")
            (ws / "licenses.yaml").unlink()
            missing_lic = pins.check_pins(ws)
            self.assertFalse(missing_lic.ok)
            self.assertTrue(any("MODEL-08" in err and "licenses.yaml" in err for err in missing_lic.errors))

    def test_b2_cli_check_models_and_artifact_boundary_pass_fail_headless_and_path_containment(self) -> None:
        """B2: CLI check-models/check-artifact drive pinned decisions check (incl. headless --reference-bin) and reject traversal. @task-072a"""
        with tempfile.TemporaryDirectory(prefix="unpolar-072a-b2-") as td:
            root_tmp = Path(td)
            ws = root_tmp / "ws"
            staged, contract_dir = _seed_minimal_workspace(ws)
            log_file = root_tmp / "invocations.jsonl"
            fake_ref = _write_executable_stub(root_tmp / "decisions-reference", "import sys\nsys.exit(0)\n")
            fake_decisions = _write_executable_stub(
                root_tmp / "decisions",
                "import json, os, sys\n"
                "args = sys.argv[1:]\n"
                f"with open({str(log_file)!r}, 'a', encoding='utf-8') as fh:\n"
                "    fh.write(json.dumps(args) + '\\n')\n"
                "fail_prof = os.environ.get('FAKE_FAIL_PROFILE', '')\n"
                "if fail_prof and fail_prof in args:\n"
                "    sys.stderr.write(f'REFUSED: digest mismatch for {fail_prof}\\n')\n"
                "    sys.exit(1)\n"
                "sys.exit(0)\n",
            )
            cli = [sys.executable, str(REPO_ROOT / "tools/repo"), "--root", str(ws)]

            # 1. Passing `tools/repo --root <ws> check-models --skip-fetch` drives `decisions check` for both profiles.
            proc_models = subprocess.run(
                [
                    *cli,
                    "check-models",
                    "--skip-fetch",
                    "--staged-dir",
                    str(staged),
                    "--decisions-bin",
                    str(fake_decisions),
                    "--reference-bin",
                    str(fake_ref),
                    "--contract-dir",
                    str(contract_dir),
                ],
                cwd=ws,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_models.returncode, 0, f"check-models failed: {proc_models.stderr}")
            calls = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(calls), 2)
            self.assertTrue(all(c[0] == "check" and "--reference-bin" in c for c in calls))
            self.assertEqual({c[c.index("--profile") + 1] for c in calls}, {"ios-decision", "macos-decision"})

            # 2. Headless CI=true `tools/repo --root <ws> check-artifact` keeps `decisions check` as driver.
            log_file.unlink()
            proc_art = subprocess.run(
                [
                    *cli,
                    "check-artifact",
                    "--profile",
                    "ios-decision",
                    "--payload",
                    str(staged / "ios-decision"),
                    "--decisions-bin",
                    str(fake_decisions),
                    "--reference-bin",
                    str(fake_ref),
                    "--contract-dir",
                    str(contract_dir),
                ],
                cwd=ws,
                env=dict(os.environ, CI="true"),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_art.returncode, 0, f"headless check-artifact failed: {proc_art.stderr}")
            art_calls = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(art_calls), 1)
            self.assertEqual(art_calls[0][0], "check")
            self.assertIn("--reference-bin", art_calls[0])
            self.assertEqual(art_calls[0][art_calls[0].index("--reference-bin") + 1], str(fake_ref))

            # 3. Profile rejection propagates non-zero failure for each profile through CLI runner.
            for reject_profile in ("ios-decision", "macos-decision"):
                env = dict(os.environ, FAKE_FAIL_PROFILE=reject_profile)
                proc = subprocess.run(
                    [
                        *cli,
                        "check-artifact",
                        "--profile",
                        reject_profile,
                        "--payload",
                        str(staged / reject_profile),
                        "--decisions-bin",
                        str(fake_decisions),
                        "--reference-bin",
                        str(fake_ref),
                        "--contract-dir",
                        str(contract_dir),
                    ],
                    cwd=ws,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(proc.returncode, 0, f"Expected non-zero exit for {reject_profile}")
                self.assertIn("REFUSED", proc.stderr)

            # 4. Path traversal inside candidate manifest is rejected before staging mutates disk.
            bad_payload = root_tmp / "bad-payload"
            bad_payload.mkdir()
            secret = root_tmp / "outside-secret.txt"
            secret.write_text("do-not-read", encoding="utf-8")
            (bad_payload / "BundledModelManifest.json").write_text(
                json.dumps({"release_manifest": "ios-decision.release.json"}),
                encoding="utf-8",
            )
            (bad_payload / "ios-decision.release.json").write_text(
                json.dumps({"blobs": [{"path": "../outside-secret.txt", "bytes": 11, "sha256": "a" * 64}]}),
                encoding="utf-8",
            )
            bad_trav = model_checks.check_artifact(
                ws,
                profile="ios-decision",
                payload=bad_payload,
                decisions_bin=fake_decisions,
                reference_bin=fake_ref,
                contract_dir=contract_dir,
            )
            self.assertFalse(bad_trav.ok)
            self.assertTrue(any("unsafe" in err or "escapes" in err for err in bad_trav.errors))

    def test_b2_conformance_starts_decisions_serve_with_no_calibration_and_runs_selfcheck(self) -> None:
        """B2: DEC-01 check-conformance passes --no-calibration to decisions serve and runs basal-selfcheck. @task-072a"""
        with tempfile.TemporaryDirectory(prefix="unpolar-072a-conformance-") as td:
            root_tmp = Path(td)
            ws = root_tmp / "ws"
            staged, contract_dir = _seed_minimal_workspace(ws)
            log_file = root_tmp / "serve_calls.jsonl"
            sc_log_file = root_tmp / "selfcheck_calls.jsonl"
            mac_ref = root_tmp / "mac.ref.json"
            ios_ref = root_tmp / "ios.ref.json"
            mac_ref.write_text('{"requests": []}\n', encoding="utf-8")
            ios_ref.write_text('{"requests": []}\n', encoding="utf-8")
            fake_ref = _write_executable_stub(root_tmp / "decisions-reference", "import sys\nsys.exit(0)\n")
            fake_decisions = _write_executable_stub(
                root_tmp / "decisions",
                "import http.server, json, signal, sys\n"
                "args = sys.argv[1:]\n"
                f"with open({str(log_file)!r}, 'a', encoding='utf-8') as fh:\n"
                "    fh.write(json.dumps(args) + '\\n')\n"
                "if args and args[0] == 'check':\n"
                "    sys.exit(0)\n"
                "if args and args[0] == 'serve':\n"
                "    port = int(args[args.index('--port') + 1])\n"
                "    class Handler(http.server.BaseHTTPRequestHandler):\n"
                "        def log_message(self, *a): pass\n"
                "        def do_GET(self):\n"
                "            self.send_response(200)\n"
                "            self.send_header('Content-Type', 'application/json')\n"
                "            self.end_headers()\n"
                '            self.wfile.write(b\'{"models": [{"id": "stub"}]}\')\n'
                "        def do_POST(self):\n"
                "            length = int(self.headers.get('Content-Length', '0'))\n"
                "            _ = self.rfile.read(length)\n"
                "            self.send_response(200)\n"
                "            self.send_header('Content-Type', 'application/json')\n"
                "            self.end_headers()\n"
                '            self.wfile.write(b\'{"answers": {"q": {"probabilities": {"a": 0.7, "b": 0.3}}}}\')\n'
                "    srv = http.server.HTTPServer(('127.0.0.1', port), Handler)\n"
                "    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))\n"
                "    srv.serve_forever()\n"
                "sys.exit(1)\n",
            )
            fake_selfcheck = _write_executable_stub(
                root_tmp / "basal-selfcheck",
                "import json, sys\n"
                f"with open({str(sc_log_file)!r}, 'a', encoding='utf-8') as fh:\n"
                "    fh.write(json.dumps(sys.argv[1:]) + '\\n')\n"
                "sys.exit(0)\n",
            )
            prev_bin = os.environ.get("BASAL_SELFCHECK_BIN")
            os.environ["BASAL_SELFCHECK_BIN"] = str(fake_selfcheck)
            try:
                res = model_checks.check_conformance(
                    REPO_ROOT,
                    staged_dir=staged,
                    decisions_bin=fake_decisions,
                    reference_bin=fake_ref,
                    contract_dir=contract_dir,
                    macos_reference=mac_ref,
                    ios_reference=ios_ref,
                    skip_fetch=True,
                )
            finally:
                if prev_bin is None:
                    os.environ.pop("BASAL_SELFCHECK_BIN", None)
                else:
                    os.environ["BASAL_SELFCHECK_BIN"] = prev_bin

            self.assertTrue(res.ok, f"Expected DEC-01 conformance OK, got: {res.errors}")
            self.assertIn("DEC-01: OK", res.summary)
            self.assertIn("serve=basal-selfcheck", res.summary)
            calls = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
            serve_calls = [c for c in calls if c and c[0] == "serve"]
            self.assertEqual(len(serve_calls), 2)
            for sc in serve_calls:
                self.assertIn("--no-calibration", sc)
            sc_calls = [json.loads(line) for line in sc_log_file.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(sc_calls), 2)
            self.assertEqual(
                {c[c.index("--reference") + 1] for c in sc_calls},
                {str(mac_ref), str(ios_ref)},
            )

    def test_a1_dep01_rejects_decisionkit_outside_model_management_and_basalruntime_in_domain(self) -> None:
        """A1: DEP-01 fails DecisionKit imports outside model-management and BasalRuntime in Domain. @task-072a"""
        with tempfile.TemporaryDirectory(prefix="unpolar-072a-a1-") as td:
            ws = Path(td) / "ws"
            ws.mkdir(parents=True)
            shutil.copy2(REPO_ROOT / "Package.swift", ws / "Package.swift")
            shutil.copy2(REPO_ROOT / "Package.resolved", ws / "Package.resolved")
            shutil.copy2(REPO_ROOT / "modules.yaml", ws / "modules.yaml")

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
        self.assertIn("https://github.com/bajor/unpolar-inference.git", pkg_text)
        self.assertNotIn("llama.cpp", pkg_text.lower())
        self.assertNotIn("ggml", pkg_text.lower())
        self.assertNotIn("entire://", pkg_text.lower())
        for path in (REPO_ROOT / "features").rglob("*.swift"):
            if "model-management" in path.parts:
                continue
            src = path.read_text(encoding="utf-8")
            self.assertNotIn("import DecisionKit", src, f"Unexpected DecisionKit import in {path}")
            self.assertNotIn("import BasalRuntime", src, f"Unexpected BasalRuntime import in {path}")

    def test_a3_memory_ledger_zeroes_handler_baseline_and_accounts_engine_and_cache(self) -> None:
        """A3: PERF-03 memory ledger includes decision-engine + 2 MiB cache with handler-baseline.max_bytes == 0. @task-072a"""
        res = perf_validators.check_memory_ledger(REPO_ROOT)
        self.assertEqual(res.errors, (), f"Expected PERF-03 OK, got: {res.errors}")
        ledger_text = (REPO_ROOT / "perf/memory-ledger.yaml").read_text(encoding="utf-8")
        self.assertIn("id: decision-engine", ledger_text)
        self.assertIn("id: result-cache", ledger_text)
        self.assertIn("BoundedProbabilityLRUCache", ledger_text)
        self.assertIn("max_bytes: 0", ledger_text)
        self.assertIn("measured_standalone_bytes:", ledger_text)
        self.assertIn("perf/evidence/072a-ios-appex-3pid-footprint.json", ledger_text)
        self.assertTrue((REPO_ROOT / "perf/evidence/072a-ios-appex-3pid-footprint.json").is_file())

        # Removing decision-engine while DecisionKit is pinned or handler-baseline is 0 must fail PERF-03!
        with tempfile.TemporaryDirectory(prefix="unpolar-072a-a3-") as td:
            ws = Path(td) / "ws"
            ws.mkdir()
            for rel in ("Package.resolved", "modules.yaml"):
                shutil.copy2(REPO_ROOT / rel, ws / rel)
            (ws / "perf").mkdir()
            (ws / "perf/memory-ledger.yaml").write_text(
                "schema: 1\n"
                "memory_unit: MiB\n"
                "profiles:\n"
                "  ios-decision:\n"
                "    peak_cap_mib: 124\n"
                "    entries:\n"
                "      - id: handler-baseline\n"
                "        owner_module: platform-apple\n"
                "        kind: code\n"
                "        charge: steady\n"
                "        max_bytes: 0\n"
                "        source: zeroed\n"
                "  macos-decision:\n"
                "    peak_cap_mib: 730\n"
                "    entries:\n"
                "      - id: handler-baseline\n"
                "        owner_module: platform-apple\n"
                "        kind: code\n"
                "        charge: steady\n"
                "        max_bytes: 0\n"
                "        source: zeroed\n",
                encoding="utf-8",
            )
            bad_ledger = perf_validators.check_memory_ledger(ws)
            self.assertTrue(bad_ledger.errors, "Expected PERF-03 failure when decision-engine is missing")
            self.assertTrue(any("decision-engine" in err for err in bad_ledger.errors), bad_ledger.errors)

            # Marking decision-engine charge='mapped' (bypassing cap sum) must also fail PERF-03!
            shutil.copy2(REPO_ROOT / "perf/memory-ledger.yaml", ws / "perf/memory-ledger.yaml")
            (ws / "perf/evidence").mkdir(parents=True, exist_ok=True)
            shutil.copy2(
                REPO_ROOT / "perf/evidence/072a-ios-appex-3pid-footprint.json",
                ws / "perf/evidence/072a-ios-appex-3pid-footprint.json",
            )
            mapped_text = (
                (ws / "perf/memory-ledger.yaml")
                .read_text(encoding="utf-8")
                .replace(
                    "        kind: runtime\n        charge: steady",
                    "        kind: runtime\n        charge: mapped",
                    1,
                )
            )
            (ws / "perf/memory-ledger.yaml").write_text(mapped_text, encoding="utf-8")
            bad_mapped = perf_validators.check_memory_ledger(ws)
            self.assertTrue(bad_mapped.errors, "Expected PERF-03 failure when decision-engine.charge == mapped")
            self.assertTrue(any("steady" in err for err in bad_mapped.errors), bad_mapped.errors)

    def test_a4_no_format2_prompt_rules_copied_into_unpolar(self) -> None:
        """A4: Format-2 prompt templates and llama.cpp sources live only in DecisionKit, never copied here. @task-072a"""
        forbidden = ("<|im_start|>", "<|im_end|>", "llama_init_from_model", "llama_decode")
        for rel_dir in ("shared/contracts/swift/Sources", "features", "platform/apple/shared"):
            root_dir = REPO_ROOT / rel_dir
            if not root_dir.is_dir():
                continue
            for path in root_dir.rglob("*.swift"):
                if "Tests" in path.parts or "UITests" in path.parts:
                    continue
                src = path.read_text(encoding="utf-8")
                for marker in forbidden:
                    self.assertNotIn(marker, src, f"Forbidden engine/format-2 rule '{marker}' copied into {path}")

    def test_a5_acknowledgements_lists_decisionkit_and_llamacpp_mit_notice(self) -> None:
        """A5: Generated ACKNOWLEDGEMENTS.md lists DecisionKit Apache-2.0 and llama.cpp verbatim MIT notice. @task-072a"""
        ack_path = REPO_ROOT / "platform/apple/shared/legal/ACKNOWLEDGEMENTS.md"
        text = ack_path.read_text(encoding="utf-8")
        self.assertIn("unpolar-inference", text)
        self.assertIn("Apache-2.0", text)
        self.assertIn("llama.cpp", text)
        self.assertIn("MIT", text)
        self.assertIn("Permission is hereby granted, free of charge", text)


if __name__ == "__main__":
    unittest.main()
