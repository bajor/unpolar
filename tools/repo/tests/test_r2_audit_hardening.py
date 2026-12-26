"""Regression tests for R2 REL-01 release scope, nm/iOS Metal/framework audits, and perf-sync safeguards."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.repo import apple_verify
from tools.repo.apple_audit_policy import (
    XCODE_DEBUG_TEST_FRAMEWORKS,
    embedded_framework_binaries,
    scan_binary_links,
    scan_binary_symbols,
)
from tools.repo.ownership import RELEASE_ORDER as OWNERSHIP_RELEASE_ORDER
from tools.repo.ownership import VALID_RELEASES
from tools.repo.release_cut import RELEASE_ORDER
from tools.repo.tests.test_008_registry_and_release_scope import (
    MINIMAL_VALID_REGISTRY,
    _init_minimal_fixture,
    _run_cli,
)
from tools.repo.tests.test_p01_foundation import _clean_env, _git
from tools.repo.tests.test_p03d_performance_sync_skill import SCRIPT_PATH as PERF_SYNC_SCRIPT
from tools.repo.tests.test_p03d_performance_sync_skill import (
    _create_perf_fixture,
    _create_product_fixture,
)


class R2ReleaseScopeHardeningTests(unittest.TestCase):
    """B-11: R1..R6 single-source releases + CloudKit/NLTagger/<all_urls>/site/traceability enforcement."""

    def test_valid_releases_and_order_share_single_source_r1_through_r6(self) -> None:
        self.assertIs(RELEASE_ORDER, OWNERSHIP_RELEASE_ORDER)
        self.assertEqual(VALID_RELEASES, frozenset({"R1", "R2", "R3", "R4", "R5", "R6"}))
        self.assertEqual(RELEASE_ORDER, {"R1": 1, "R2": 2, "R3": 3, "R4": 4, "R5": 5, "R6": 6})

        with tempfile.TemporaryDirectory(prefix="r6-rel01-") as tmp:
            tmp_path = Path(tmp)
            fixture = _init_minimal_fixture(tmp_path)
            for rel in ("R4", "R5", "R6"):
                reg_path = tmp_path / f"reg-{rel.lower()}.yaml"
                reg_path.write_text(
                    MINIMAL_VALID_REGISTRY.replace("target_release: R1", f"target_release: {rel}"),
                    encoding="utf-8",
                )
                ok = _run_cli(fixture, "check-release", "--registry", str(reg_path))
                self.assertEqual(ok.returncode, 0, f"{rel} rejected: {ok.stderr}")

            bad_reg = tmp_path / "reg-r7.yaml"
            bad_reg.write_text(
                MINIMAL_VALID_REGISTRY.replace("target_release: R1", "target_release: R7"), encoding="utf-8"
            )
            bad = _run_cli(fixture, "check-release", "--registry", str(bad_reg))
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("REL-01", bad.stderr)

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

    def test_r3_release_forbids_cloudkit_nltagger_all_urls_and_allows_optional_hosts(self) -> None:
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
                ("features/consent/Tag.swift", "let t = NLTagger(tagSchemes: [])\n", "NLTagger"),
                ("features/consent/all.json", '{"host_permissions":["<all_urls>"]}\n', "<all_urls>"),
            ):
                with self.subTest(rel=rel):
                    target = fixture / rel
                    target.write_text(body, encoding="utf-8")
                    try:
                        bad = _run_cli(fixture, "check-release")
                        self.assertNotEqual(bad.returncode, 0, f"REL-01 allowed {rel} under target_release: R3")
                        self.assertIn(needle, bad.stderr)
                    finally:
                        target.unlink()

    def test_r2_rejects_non_r1_site_tagged_as_r1_and_future_r3_requirement(self) -> None:
        with tempfile.TemporaryDirectory(prefix="r2-site-req-") as tmp:
            tmp_path = Path(tmp)
            fixture = _init_minimal_fixture(tmp_path)
            bad_site_reg = tmp_path / "bad-site.yaml"
            bad_site_reg.write_text(
                MINIMAL_VALID_REGISTRY.replace("target_release: R1", "target_release: R2")
                + "  - id: content-filtering\n"
                + "    path: features/content-filtering\n"
                + "    kind: feature\n"
                + "    languages: []\n"
                + "    depends_on: []\n"
                + "    requirements: []\n"
                + "    release: R1\n"
                + "    device_perf: false\n"
                + "    sites:\n"
                + "      - id: youtube\n"
                + "        release: R1\n",
                encoding="utf-8",
            )
            site_res = _run_cli(fixture, "check-release", "--registry", str(bad_site_reg))
            self.assertNotEqual(site_res.returncode, 0)
            self.assertIn("youtube", site_res.stderr)

            bad_req_reg = tmp_path / "r2-future-req.yaml"
            bad_req_reg.write_text(
                MINIMAL_VALID_REGISTRY.replace("target_release: R1", "target_release: R2").replace(
                    "requirements: [REQ-AGENCY]",
                    "requirements: [REQ-AGENCY, REQ-USER-MODELS]",
                ),
                encoding="utf-8",
            )
            req_res = _run_cli(fixture, "check-release", "--registry", str(bad_req_reg))
            self.assertNotEqual(req_res.returncode, 0)
            self.assertIn("REQ-USER-MODELS", req_res.stderr)


class AppleBinaryAuditHardeningTests(unittest.TestCase):
    """I-06: full nm hidden-symbol audit, llama.cpp/LlamaRuntime ban, iOS Metal ban, and embedded framework scans."""

    def test_scan_binary_symbols_catches_hidden_llama_metal_and_core_symbols_without_rust_fp(self) -> None:
        hidden_llama = (
            "0000000100004000 t _llama_decode\n"
            "0000000100004100 t _llama_init_from_model\n"
            "0000000100004200 t _ggml_backend_metal_init\n"
        )
        errs_r2 = scan_binary_symbols(
            "UnpolarSafariExtension", hidden_llama, forbid_metal=True, forbid_llama_symbols=True
        )
        self.assertTrue(any("llama.cpp C API symbol" in e for e in errs_r2), errs_r2)
        self.assertTrue(any("ggml Metal backend symbol" in e for e in errs_r2), errs_r2)

        errs_r1_mac = scan_binary_symbols(
            "UnpolarSafariExtension", hidden_llama, forbid_metal=False, forbid_llama_symbols=False
        )
        self.assertEqual(errs_r1_mac, [])

        core_forbidden = (
            "                 U _OBJC_CLASS_$_NSURLSession\n"
            "                 U _SKPaymentQueue\n"
            "                 U _nw_connection_create\n"
        )
        core_errs = scan_binary_symbols("Unpolar", core_forbidden)
        self.assertEqual(len(core_errs), 3, core_errs)

        rust_type = "0000000100004200 t __ZN17unpolar_tokenizer8LlamaBpe6encode17h1234E\n"
        self.assertEqual(
            scan_binary_symbols("UnpolarSafariExtension", rust_type, forbid_metal=True, forbid_llama_symbols=True),
            [],
        )

    def test_scan_binary_links_forbids_ios_metal_and_post_r1_llama_while_allowing_libswift_metal(self) -> None:
        otool_output = (
            "UnpolarSafariExtension:\n"
            "\t/System/Library/Frameworks/Accelerate.framework/Accelerate\n"
            "\t/usr/lib/swift/libswiftMetal.dylib\n"
            "\t/System/Library/Frameworks/Metal.framework/Metal\n"
            "\t/System/Library/Frameworks/MetalKit.framework/MetalKit\n"
            "\t@rpath/LlamaRuntime.framework/LlamaRuntime\n"
        )
        ios_r2_errs = scan_binary_links("UnpolarSafariExtension", otool_output, forbid_metal=True, forbid_llama=True)
        self.assertTrue(any("PERF-08" in e and "/Metal.framework" in e for e in ios_r2_errs), ios_r2_errs)
        self.assertTrue(any("PERF-08" in e and "/MetalKit.framework" in e for e in ios_r2_errs), ios_r2_errs)
        self.assertTrue(any("LlamaRuntime" in e for e in ios_r2_errs), ios_r2_errs)

        swift_metal_only = "\t/usr/lib/swift/libswiftMetal.dylib\n"
        self.assertEqual(
            scan_binary_links("UnpolarSafariExtension", swift_metal_only, forbid_metal=True, forbid_llama=True),
            [],
        )
        self.assertEqual(scan_binary_links("Unpolar", otool_output, forbid_metal=False, forbid_llama=False), [])

    def test_resolve_forbid_llama_policy_fails_closed_when_registry_missing_or_corrupt(self) -> None:
        with tempfile.TemporaryDirectory(prefix="apple-policy-") as tmp:
            bad_root = Path(tmp)
            forbid, errs = apple_verify.resolve_forbid_llama_policy(bad_root)
            self.assertTrue(forbid)
            self.assertTrue(errs, "Missing modules.yaml must emit an error instead of silently disabling audit")

    def test_inspect_ios_products_runs_full_nm_and_audits_embedded_frameworks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="apple-ios-fw-") as tmp:
            products = Path(tmp) / "Release-iphonesimulator"
            app = products / "Unpolar.app"
            ext = app / "PlugIns" / "UnpolarSafariExtension.appex"
            fw = app / "Frameworks" / "UnpolarBundledModel.framework"
            extra_fw = app / "Frameworks" / "LlamaRuntime.framework"
            for d in (app, ext, fw, extra_fw, app / "en.lproj", app / "pl.lproj"):
                d.mkdir(parents=True, exist_ok=True)
            for bin_path in (
                app / "Unpolar",
                ext / "UnpolarSafariExtension",
                fw / "UnpolarBundledModel",
                extra_fw / "LlamaRuntime",
            ):
                bin_path.write_bytes(b"\xcf\xfa\xed\xfe")
            (fw / "BundledModelManifest.json").write_text("{}\n", encoding="utf-8")
            for p in (app / "PrivacyInfo.xcprivacy", ext / "PrivacyInfo.xcprivacy", fw / "PrivacyInfo.xcprivacy"):
                p.write_text("<plist/>", encoding="utf-8")

            seen_cmds: list[list[str]] = []

            def _fake_run(cmd: list[str], *, cwd: Path, timeout: int = 360) -> subprocess.CompletedProcess[str]:
                seen_cmds.append(cmd)
                if cmd[:2] == ["otool", "-L"]:
                    out = "\t@rpath/UnpolarBundledModel.framework/UnpolarBundledModel\n"
                    if cmd[-1].endswith("LlamaRuntime"):
                        out += "\t/System/Library/Frameworks/Metal.framework/Metal\n"
                    return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
                if cmd[0] == "nm":
                    out = "0000000100004000 t _llama_init_from_model\n" if cmd[-1].endswith("LlamaRuntime") else ""
                    return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

            with (
                mock.patch.object(apple_verify, "_run", side_effect=_fake_run),
                mock.patch.object(apple_verify, "_inspect_macho_entitlements", return_value=[]),
                mock.patch.object(apple_verify, "inspect_plist_values", return_value=[]),
                mock.patch.object(apple_verify, "audit_apple_appex_web_extension", return_value=[]),
            ):
                errs = apple_verify._inspect_ios_products(products, is_release=True, forbid_llama_symbols=True)

            self.assertIn(["nm", str(fw / "UnpolarBundledModel")], seen_cmds)
            self.assertIn(["nm", str(extra_fw / "LlamaRuntime")], seen_cmds)
            self.assertFalse(any(cmd[:2] == ["nm", "-g"] for cmd in seen_cmds), seen_cmds)
            self.assertTrue(any("PERF-08" in e and "/Metal.framework" in e for e in errs), errs)
            self.assertTrue(any("llama.cpp C API symbol" in e for e in errs), errs)

    def test_embedded_framework_binaries_skips_xcode_test_frameworks_in_debug_only_and_supports_shallow_macos(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="apple-fw-skip-") as tmp:
            fw_dir = Path(tmp) / "Frameworks"
            xctest_bin = fw_dir / "XCTest.framework" / "Versions" / "A" / "XCTest"
            shallow_bin = fw_dir / "ShallowVendor.framework" / "ShallowVendor"
            for path in (xctest_bin, shallow_bin):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"\xcf\xfa\xed\xfe")

            debug_bins = embedded_framework_binaries(fw_dir, macos=True, skip_names=XCODE_DEBUG_TEST_FRAMEWORKS)
            self.assertEqual(debug_bins, [shallow_bin])
            release_bins = embedded_framework_binaries(fw_dir, macos=True)
            self.assertEqual(release_bins, [shallow_bin, xctest_bin])


class PerformanceSyncHardeningTests(unittest.TestCase):
    """B-17: GIT_* env scrubbing, architecture.lock.json matching/null/lagging, and CI-gated sibling skip."""

    def test_git_env_vars_are_scrubbed_so_foreign_git_dir_cannot_hijack_perf_sync(self) -> None:
        with tempfile.TemporaryDirectory(prefix="perf-sync-env-") as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=True)
            repo_head = _git(repo, "rev-parse", "HEAD").stdout.strip()
            perf = _create_perf_fixture(tmp_path, unpolar_commit=repo_head)

            foreign = tmp_path / "foreign-repo"
            foreign.mkdir()
            _git(foreign, "init", "-b", "not-main")
            _git(foreign, "config", "user.name", "Foreign")
            _git(foreign, "config", "user.email", "foreign@unpolar.invalid")
            (foreign / "README.md").write_text("foreign\n", encoding="utf-8")
            _git(foreign, "add", ".")
            _git(foreign, "commit", "-m", "foreign")

            poisoned_env = _clean_env()
            poisoned_env["GIT_DIR"] = str(foreign / ".git")
            poisoned_env["GIT_WORK_TREE"] = str(foreign)

            # 1. Clean repo on main pinned to repo_head (absent in foreign/.git) MUST pass detect.
            ok = subprocess.run(
                [sys.executable, str(PERF_SYNC_SCRIPT), "detect", "--repo-root", str(repo), "--perf-root", str(perf)],
                cwd=repo,
                capture_output=True,
                text=True,
                env=poisoned_env,
                check=False,
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

            # 2. Uncommitted watched-file edit on repo's main MUST still fail detect --branch-safe
            #    (proving foreign's 'not-main' branch did not hijack current_branch_name via GIT_DIR).
            budgets = repo / "perf/budgets.yaml"
            budgets.write_text(budgets.read_text(encoding="utf-8") + "# drift\n", encoding="utf-8")
            bad = subprocess.run(
                [
                    sys.executable,
                    str(PERF_SYNC_SCRIPT),
                    "detect",
                    "--branch-safe",
                    "--repo-root",
                    str(repo),
                    "--perf-root",
                    str(perf),
                ],
                cwd=repo,
                capture_output=True,
                text=True,
                env=poisoned_env,
                check=False,
            )
            self.assertNotEqual(bad.returncode, 0, bad.stdout + bad.stderr)
            self.assertIn("perf/budgets.yaml", bad.stdout)

    def test_links_checks_arch_docs_when_lock_matches_or_null_and_defers_only_when_lagging(self) -> None:
        with tempfile.TemporaryDirectory(prefix="perf-sync-lock-") as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            perf = _create_perf_fixture(tmp_path, unpolar_commit=None)
            meta_path = perf / "data/meta.json"
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            full_arch_sha = "abcdef1234567890abcdef1234567890abcdef12"
            meta["source_commit"] = "abcdef1"
            meta["source_commits"] = {"unpolar-architecture": full_arch_sha}
            meta_path.write_text(json.dumps(meta) + "\n", encoding="utf-8")

            (repo / "docs/architecture").mkdir(parents=True, exist_ok=True)
            (perf / "src/silnik-r2.html").write_text(
                '<a href="https://github.com/bajor/unpolar-architecture/blob/main/docs/adr/0088-missing.md">ADR</a>\n',
                encoding="utf-8",
            )

            # 1. Matching 40-char lock MUST fail on missing synced architecture doc.
            (repo / "architecture.lock.json").write_text(json.dumps({"commit": full_arch_sha}) + "\n", encoding="utf-8")
            matched_bad = subprocess.run(
                [sys.executable, str(PERF_SYNC_SCRIPT), "links", "--repo-root", str(repo), "--perf-root", str(perf)],
                cwd=repo,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertNotEqual(matched_bad.returncode, 0, matched_bad.stdout)
            self.assertIn("synced architecture doc missing", matched_bad.stdout)

            # 2. JSON null commit MUST fail closed (never convert None -> "None" to defer checks).
            (repo / "architecture.lock.json").write_text(json.dumps({"commit": None}) + "\n", encoding="utf-8")
            null_bad = subprocess.run(
                [sys.executable, str(PERF_SYNC_SCRIPT), "links", "--repo-root", str(repo), "--perf-root", str(perf)],
                cwd=repo,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertNotEqual(null_bad.returncode, 0, null_bad.stdout)
            self.assertIn("synced architecture doc missing", null_bad.stdout)

            # 3. Genuine lagging valid hex SHA defers architecture links, while broken unpolar links still fail.
            (repo / "architecture.lock.json").write_text(
                json.dumps({"commit": "1111111111111111111111111111111111111111"}) + "\n",
                encoding="utf-8",
            )
            lag_ok = subprocess.run(
                [sys.executable, str(PERF_SYNC_SCRIPT), "links", "--repo-root", str(repo), "--perf-root", str(perf)],
                cwd=repo,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(lag_ok.returncode, 0, lag_ok.stdout + lag_ok.stderr)
            self.assertIn("deferring cross-repo unpolar-architecture doc links", lag_ok.stdout)

            (perf / "src/silnik-r2.html").write_text(
                '<a href="https://github.com/bajor/unpolar/blob/main/does/not/exist.md">Bad</a>\n',
                encoding="utf-8",
            )
            unpolar_bad = subprocess.run(
                [sys.executable, str(PERF_SYNC_SCRIPT), "links", "--repo-root", str(repo), "--perf-root", str(perf)],
                cwd=repo,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertNotEqual(unpolar_bad.returncode, 0, unpolar_bad.stdout)
            self.assertIn("broken unpolar file link", unpolar_bad.stdout)

    def test_allow_missing_sibling_in_ci_fails_locally_and_writes_evidence_in_ci(self) -> None:
        with tempfile.TemporaryDirectory(prefix="perf-sync-ci-") as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path, with_budgets=False)
            missing = tmp_path / "missing-unpolar-performance"
            evidence_dir = tmp_path / "evidence"

            # 1. Local non-CI run MUST fail closed even with --allow-missing-sibling-in-ci.
            local_env = _clean_env()
            local_env.pop("CI", None)
            local_env.pop("GITHUB_ACTIONS", None)
            local_res = subprocess.run(
                [
                    sys.executable,
                    str(PERF_SYNC_SCRIPT),
                    "all",
                    "--repo-root",
                    str(repo),
                    "--perf-root",
                    str(missing),
                    "--allow-missing-sibling-in-ci",
                ],
                cwd=repo,
                capture_output=True,
                text=True,
                env=local_env,
                check=False,
            )
            self.assertNotEqual(local_res.returncode, 0, local_res.stdout)
            self.assertIn("only permitted when CI=true", local_res.stderr)

            # 2. CI run without the flag MUST still fail closed.
            ci_env = _clean_env()
            ci_env["CI"] = "true"
            no_flag_res = subprocess.run(
                [
                    sys.executable,
                    str(PERF_SYNC_SCRIPT),
                    "all",
                    "--repo-root",
                    str(repo),
                    "--perf-root",
                    str(missing),
                ],
                cwd=repo,
                capture_output=True,
                text=True,
                env=ci_env,
                check=False,
            )
            self.assertNotEqual(no_flag_res.returncode, 0, no_flag_res.stdout)

            # 3. CI run with --allow-missing-sibling-in-ci exits 0 and writes evidence artifacts.
            ci_res = subprocess.run(
                [
                    sys.executable,
                    str(PERF_SYNC_SCRIPT),
                    "all",
                    "--repo-root",
                    str(repo),
                    "--perf-root",
                    str(missing),
                    "--allow-missing-sibling-in-ci",
                    "--evidence-dir",
                    str(evidence_dir),
                ],
                cwd=repo,
                capture_output=True,
                text=True,
                env=ci_env,
                check=False,
            )
            self.assertEqual(ci_res.returncode, 0, ci_res.stdout + ci_res.stderr)
            self.assertTrue((evidence_dir / "report.json").is_file())
            self.assertTrue((evidence_dir / "summary.md").is_file())


if __name__ == "__main__":
    unittest.main()
