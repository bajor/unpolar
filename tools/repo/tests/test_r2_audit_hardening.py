"""Regression tests for R2 REL-01 release scope, nm -g/iOS Metal audits, and perf-sync safeguards."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.repo import apple_verify
from tools.repo.apple_audit_policy import scan_binary_links, scan_binary_symbols
from tools.repo.ownership import VALID_RELEASES
from tools.repo.release_cut import RELEASE_ORDER
from tools.repo.tests.test_008_registry_and_release_scope import (
    MINIMAL_VALID_REGISTRY,
    _init_minimal_fixture,
    _run_cli,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env
from tools.repo.tests.test_p03d_performance_sync_skill import SCRIPT_PATH as PERF_SYNC_SCRIPT
from tools.repo.tests.test_p03d_performance_sync_skill import (
    _create_perf_fixture,
    _create_product_fixture,
)


class R2ReleaseScopeHardeningTests(unittest.TestCase):
    """B-11: R1..R5 release support + CloudKit/<all_urls>/optional_host_permissions/NLTagger enforcement in R2."""

    def test_valid_releases_and_order_cover_r1_through_r5(self) -> None:
        self.assertEqual(VALID_RELEASES, frozenset({"R1", "R2", "R3", "R4", "R5"}))
        self.assertEqual(RELEASE_ORDER, {"R1": 1, "R2": 2, "R3": 3, "R4": 4, "R5": 5})

    def test_r2_release_still_forbids_cloudkit_all_urls_optional_hosts_and_nltagger(self) -> None:
        with tempfile.TemporaryDirectory(prefix="r2-rel01-") as tmp:
            tmp_path = Path(tmp)
            fixture = _init_minimal_fixture(
                tmp_path,
                registry_yaml=MINIMAL_VALID_REGISTRY.replace("target_release: R1", "target_release: R2"),
            )
            cases = (
                ("features/consent/Cloud.swift", "import CloudKit\n", "CloudKit"),
                ("features/consent/Tag.swift", "let t = NLTagger(tagSchemes: [])\n", "NLTagger"),
                (
                    "features/consent/manifest.json",
                    '{"optional_host_permissions":["https://*/*"]}\n',
                    "optional_host_permissions",
                ),
                ("features/consent/all.json", '{"host_permissions":["<all_urls>"]}\n', "<all_urls>"),
            )
            for rel, body, needle in cases:
                with self.subTest(rel=rel):
                    target = fixture / rel
                    target.write_text(body, encoding="utf-8")
                    try:
                        res = _run_cli(fixture, "check-release")
                        self.assertNotEqual(res.returncode, 0, f"REL-01 allowed {rel} under target_release: R2")
                        self.assertIn("REL-01", res.stderr)
                        self.assertIn(needle, res.stderr)
                    finally:
                        target.unlink()

    def test_r3_release_still_forbids_cloudkit_and_all_urls_but_allows_optional_host_permissions(self) -> None:
        with tempfile.TemporaryDirectory(prefix="r3-rel01-") as tmp:
            tmp_path = Path(tmp)
            fixture = _init_minimal_fixture(
                tmp_path,
                registry_yaml=MINIMAL_VALID_REGISTRY.replace("target_release: R1", "target_release: R3"),
            )
            opt = fixture / "features/consent/manifest.json"
            opt.write_text('{"optional_host_permissions":["https://example.com/*"]}\n', encoding="utf-8")
            ok = _run_cli(fixture, "check-release")
            self.assertEqual(ok.returncode, 0, ok.stderr)
            opt.unlink()

            for rel, body, needle in (
                ("features/consent/Cloud.swift", "import CloudKit\n", "CloudKit"),
                ("features/consent/all.json", '{"host_permissions":["<all_urls>"]}\n', "<all_urls>"),
            ):
                target = fixture / rel
                target.write_text(body, encoding="utf-8")
                try:
                    bad = _run_cli(fixture, "check-release")
                    self.assertNotEqual(bad.returncode, 0, f"REL-01 allowed {rel} under target_release: R3")
                    self.assertIn(needle, bad.stderr)
                finally:
                    target.unlink()


class AppleBinaryAuditHardeningTests(unittest.TestCase):
    """I-06: nm -g defined+undefined symbol audit + iOS Metal framework ban."""

    def test_scan_binary_symbols_catches_defined_static_llama_and_ignores_rust_llama_bpe(self) -> None:
        defined_llama = "0000000100004000 T _llama_decode\n0000000100004100 T _llama_model_load_from_file\n"
        errs_r2 = scan_binary_symbols("UnpolarSafariExtension", defined_llama, forbid_llama_symbols=True)
        self.assertTrue(any("llama.cpp C API symbol" in e for e in errs_r2), errs_r2)

        errs_r1 = scan_binary_symbols("UnpolarSafariExtension", defined_llama, forbid_llama_symbols=False)
        self.assertEqual(errs_r1, [])

        rust_type = "0000000100004200 T __ZN17unpolar_tokenizer8LlamaBpe6encode17h1234E\n"
        self.assertEqual(
            scan_binary_symbols("UnpolarSafariExtension", rust_type, forbid_llama_symbols=True),
            [],
        )

    def test_scan_binary_links_forbids_metal_on_ios_only(self) -> None:
        otool_metal = (
            "UnpolarSafariExtension:\n"
            "\t/System/Library/Frameworks/Accelerate.framework/Accelerate\n"
            "\t/System/Library/Frameworks/Metal.framework/Metal\n"
            "\t/System/Library/Frameworks/MetalKit.framework/MetalKit\n"
        )
        ios_errs = scan_binary_links("UnpolarSafariExtension", otool_metal, forbid_metal=True)
        self.assertEqual(len(ios_errs), 2, ios_errs)
        self.assertTrue(all("PERF-08" in e for e in ios_errs), ios_errs)
        self.assertEqual(scan_binary_links("UnpolarSafariExtension", otool_metal, forbid_metal=False), [])

    def test_inspect_binary_uses_nm_g_to_catch_statically_linked_llama_and_ios_metal(self) -> None:
        with tempfile.TemporaryDirectory(prefix="apple-audit-mock-") as tmp:
            fake_bin = Path(tmp) / "UnpolarSafariExtension"
            fake_bin.write_bytes(b"\xcf\xfa\xed\xfe")
            seen_cmds: list[list[str]] = []

            def _fake_run(cmd: list[str], *, cwd: Path, timeout: int = 360) -> subprocess.CompletedProcess[str]:
                seen_cmds.append(cmd)
                if cmd[:2] == ["otool", "-L"]:
                    return subprocess.CompletedProcess(
                        cmd, 0, stdout="\t/System/Library/Frameworks/Metal.framework/Metal\n", stderr=""
                    )
                if cmd[:2] == ["nm", "-g"]:
                    return subprocess.CompletedProcess(cmd, 0, stdout="0000000100004000 T _llama_decode\n", stderr="")
                return subprocess.CompletedProcess(cmd, 0, stdout="Mach-O 64-bit executable arm64\n", stderr="")

            with mock.patch.object(apple_verify, "_run", side_effect=_fake_run):
                errs = apple_verify._inspect_binary_linkage_and_arch(
                    fake_bin,
                    expect_arm64_only=False,
                    forbid_metal=True,
                    forbid_llama_symbols=True,
                )

            self.assertIn(["nm", "-g", str(fake_bin)], seen_cmds)
            self.assertTrue(any("PERF-08" in e and "Metal.framework" in e for e in errs), errs)
            self.assertTrue(any("llama.cpp C API symbol" in e for e in errs), errs)


class PerformanceSyncHardeningTests(unittest.TestCase):
    """B-17: architecture.lock.json mismatch scoping, GIT_* env scrubbing, and CI sibling skip flag."""

    def test_links_defers_arch_docs_when_architecture_lock_lags_perf_meta_but_checks_unpolar_links(self) -> None:
        with tempfile.TemporaryDirectory(prefix="perf-sync-lock-") as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None)
            (repo / "architecture.lock.json").write_text(
                json.dumps({"commit": "1111111111111111111111111111111111111111"}) + "\n",
                encoding="utf-8",
            )
            (repo / "docs/architecture").mkdir(parents=True, exist_ok=True)
            (perf / "src/silnik-r2.html").write_text(
                '<a href="https://github.com/bajor/unpolar-architecture/blob/main/docs/adr/0088-new.md">ADR</a>\n',
                encoding="utf-8",
            )

            res = subprocess.run(
                [sys.executable, str(PERF_SYNC_SCRIPT), "links", "--repo-root", str(repo), "--perf-root", str(perf)],
                cwd=repo,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("deferring cross-repo unpolar-architecture doc links", res.stdout)

            # Broken unpolar link MUST still fail even when architecture.lock.json lags.
            (perf / "src/silnik-r2.html").write_text(
                '<a href="https://github.com/bajor/unpolar/blob/main/does/not/exist.md">Bad</a>\n',
                encoding="utf-8",
            )
            bad = subprocess.run(
                [sys.executable, str(PERF_SYNC_SCRIPT), "links", "--repo-root", str(repo), "--perf-root", str(perf)],
                cwd=repo,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertNotEqual(bad.returncode, 0, bad.stdout)
            self.assertIn("broken unpolar file link", bad.stdout)

    def test_allow_missing_sibling_in_ci_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory(prefix="perf-sync-ci-") as tmp:
            missing = Path(tmp) / "missing-unpolar-performance"
            res = subprocess.run(
                [
                    sys.executable,
                    str(PERF_SYNC_SCRIPT),
                    "all",
                    "--repo-root",
                    str(REPO_ROOT),
                    "--perf-root",
                    str(missing),
                    "--allow-missing-sibling-in-ci",
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("--allow-missing-sibling-in-ci", res.stdout)


if __name__ == "__main__":
    unittest.main()
