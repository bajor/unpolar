"""Native behavioral and architecture tests for task 041c (B2-B3, A1, @task-041c)."""

from __future__ import annotations

import json
import stat
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.e2e_runner import run_e2e_macos, select_e2e_platforms
from tools.repo.hooks_audit import check_hooks_and_ci
from tools.repo.import_graph import check_import_graph
from tools.repo.licenses import check_licenses
from tools.repo.ownership import check_ownership, load_module_registry
from tools.repo.tests.test_041b_ios_e2e_and_pre_push_hook import _init_minimal_hooks_fixture
from tools.repo.tests.test_p01_foundation import REPO_ROOT
from tools.repo.web_extension import build_and_check_web_extension, check_workspace_dependencies


class Task041cMacosE2eAndPrePushHookTests(unittest.TestCase):
    """@task-041c @entry-e2e-20270102-01 verification for B2, B3, A1, and dev-only pinning."""

    def test_b2_suite_selection_triggers_macos_on_macos_changes_and_skips_ios_docs_or_unrelated_root_set(
        self,
    ) -> None:
        """@task-041c @entry-e2e-20270102-01 @REQ-AGENCY @REQ-SITE-CHOICE B2: select_e2e_platforms triggers macOS on macOS-affecting/harness changes and skips iOS-only, docs-only, or unrelated root_set pushes cleanly."""
        for path in (
            "platform/apple/macos/App/UnpolarMacOSApp.swift",
            "platform/apple/shared/UI/UnpolarAppShellView.swift",
            "features/consent/swift/Domain/ConsentState.swift",
            "features/filter-settings/swift/Domain/FilterSettingsStoreTypes.swift",
            "tests/e2e/macos/group-e-shell.e2e.ts",
            "tests/e2e/helpers/macosLaunch.ts",
            "e2e.config.ts",
            "project.yml",
            "Unpolar.xcodeproj/project.pbxproj",
            "Package.swift",
            "Package.resolved",
        ):
            with self.subTest(macos_trigger=path):
                sel, errs = select_e2e_platforms(REPO_ROOT, changed_files=[path])
                self.assertEqual(errs, [])
                assert sel is not None
                self.assertTrue(sel.run_macos, f"Expected macOS E2E selection for '{path}'")
                self.assertTrue(sel.macos_reasons)

        for path in (
            "platform/apple/ios/App/UnpolarIOSApp.swift",
            "tests/e2e/ios/group-e-shell.e2e.ts",
            "AGENTS.md",
            "README.md",
            "Makefile",
            "package.json",
            "pnpm-lock.yaml",
            ".githooks/pre-push",
            "licenses.yaml",
            "tools/repo/docs_check.py",
        ):
            with self.subTest(macos_skip=path):
                sel, errs = select_e2e_platforms(REPO_ROOT, changed_files=[path])
                self.assertEqual(errs, [])
                assert sel is not None
                self.assertFalse(sel.run_macos, f"Expected macOS E2E skip for '{path}', got {sel.macos_reasons}")

    def test_b3_missing_accessibility_or_locked_screen_fails_closed_with_actionable_diagnostics(self) -> None:
        """@task-041c @entry-e2e-20270102-01 @REQ-INFORMED-CONSENT B3: failing npx e2e doctor (missing Accessibility AX) or locked macOS GUI session exits non-zero with actionable instructions and never executes specs."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_app = tmp_path / "Unpolar.app"
            fake_app.mkdir()
            fake_e2e = tmp_path / "fake-e2e.sh"
            marker = tmp_path / "run-called.txt"
            fake_e2e.write_text(
                "#!/bin/sh\n"
                'if [ "$1" = "doctor" ]; then\n'
                '  echo "✗ accessibility  Allow the app that starts e2e in System Settings > Privacy & Security > Accessibility" >&2\n'
                "  exit 2\n"
                "fi\n"
                f'echo called > "{marker}"\n'
                "exit 0\n",
                encoding="utf-8",
            )
            fake_e2e.chmod(fake_e2e.stat().st_mode | stat.S_IXUSR)

            code, msg = run_e2e_macos(
                REPO_ROOT,
                app_path_override=str(fake_app),
                e2e_cmd_override=[str(fake_e2e)],
                screen_locked_check=lambda _root: False,
            )
            if sys.platform != "darwin":
                self.assertNotEqual(code, 0)
                self.assertIn("requires macOS", msg)
            else:
                self.assertEqual(code, 2, msg)
                self.assertIn("doctor preflight failed", msg)
                self.assertIn("Accessibility", msg)
            self.assertFalse(marker.exists(), "e2e run must not execute when e2e doctor fails")

            # Locked macOS GUI session must also fail closed before running specs.
            locked_code, locked_msg = run_e2e_macos(
                REPO_ROOT,
                app_path_override=str(fake_app),
                e2e_cmd_override=[str(fake_e2e)],
                screen_locked_check=lambda _root: True,
            )
            if sys.platform != "darwin":
                self.assertNotEqual(locked_code, 0)
            else:
                self.assertEqual(locked_code, 2, locked_msg)
                self.assertIn("screen-locked", locked_msg)
                self.assertIn("Accessibility", locked_msg)
            self.assertFalse(marker.exists(), "e2e run must not execute while Mac screen is locked")

    def test_a1_ci_excludes_check_e2e_macos_and_dev_pin_stays_out_of_shipped_bundles(self) -> None:
        """@task-041c @entry-e2e-20270102-01 @REQ-CONFIG-SYNC @REQ-FREE @REQ-SENSITIVE-BY-DEFAULT A1: CI forbids make check-e2e-macos, @e2e-dev/desktop is Apache-2.0 dev-only, platform-apple-macos stays purely Swift, and zero desktop driver code enters bundles."""
        errors, _ = check_hooks_and_ci(REPO_ROOT)
        self.assertEqual(errors, [])

        for wf in (REPO_ROOT / ".github/workflows").glob("*.yml"):
            text = wf.read_text(encoding="utf-8")
            self.assertNotIn("check-e2e-macos", text, f"{wf.name} must never invoke check-e2e-macos")
            self.assertNotIn("check-e2e", text, f"{wf.name} must never invoke check-e2e")
            self.assertNotIn("npx e2e", text, f"{wf.name} must never invoke npx e2e")

        # Seeded deviation: adding `make check-e2e-macos` into `.github/workflows/ci.yml` fails A1.
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_minimal_hooks_fixture(Path(tmp))
            ci_path = fixture / ".github/workflows/ci.yml"
            ci_doc = yaml.safe_load(ci_path.read_text(encoding="utf-8"))
            ci_doc["jobs"]["ci-gate"]["steps"].append({"name": "Seeded macOS E2E leak", "run": "make check-e2e-macos"})
            ci_path.write_text(yaml.safe_dump(ci_doc, sort_keys=False), encoding="utf-8")
            seeded_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("SMK-02" in err and "check-e2e-macos" in err for err in seeded_errs),
                seeded_errs,
            )

        pkg = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertNotIn("@e2e-dev/desktop", pkg.get("dependencies", {}))
        self.assertEqual(pkg.get("devDependencies", {}).get("@e2e-dev/desktop"), "0.1.1")
        self.assertEqual(check_workspace_dependencies(REPO_ROOT), [])

        lic_errs, _ = check_licenses(REPO_ROOT)
        self.assertEqual(lic_errs, [])
        licenses_doc = yaml.safe_load((REPO_ROOT / "licenses.yaml").read_text(encoding="utf-8"))
        by_pkg = {item.get("package"): item for item in licenses_doc["inputs"] if isinstance(item, dict)}
        entry = by_pkg.get("@e2e-dev/desktop")
        self.assertIsNotNone(entry)
        assert entry is not None
        self.assertEqual(entry["license"], "Apache-2.0")
        self.assertFalse(entry["shipped"])
        self.assertEqual(entry["status"], "approved")

        own_errs, _ = check_ownership(REPO_ROOT)
        self.assertEqual(own_errs, [])
        reg, reg_errs = load_module_registry(REPO_ROOT)
        self.assertEqual(reg_errs, [])
        assert reg is not None
        by_id = {m.id: m for m in reg.modules}
        self.assertEqual(by_id["platform-apple-macos"].languages, ("swift",))

        graph_report = check_import_graph(REPO_ROOT)
        self.assertTrue(graph_report.ok, graph_report.errors)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dist"
            rep_dir = Path(tmp) / "report"
            ext_res = build_and_check_web_extension(REPO_ROOT, out_dir=out_dir, report_dir=rep_dir)
            self.assertTrue(ext_res.ok, ext_res.errors)
            meta = (rep_dir / "metafile.json").read_text(encoding="utf-8")
            self.assertNotIn("@e2e-dev/desktop", meta)
            self.assertNotIn("node_modules/e2e/", meta)

        for native_rel in ("project.yml", "Unpolar.xcodeproj/project.pbxproj", "Package.swift"):
            native_text = (REPO_ROOT / native_rel).read_text(encoding="utf-8")
            for forbidden in ("@e2e-dev/desktop", "node_modules/e2e", "tests/e2e", "e2e.config.ts"):
                self.assertNotIn(forbidden, native_text, f"{native_rel} must not reference '{forbidden}'")


if __name__ == "__main__":
    unittest.main()
