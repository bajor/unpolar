"""Native behavioral and architecture tests for task 041b (B2-B3, A1-A2, @task-041b)."""

from __future__ import annotations

import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.e2e_runner import (
    check_staged_apple_project,
    run_e2e_ios,
    select_e2e_platforms,
    select_pre_push_apple_checks,
)
from tools.repo.hooks_audit import check_hooks_and_ci
from tools.repo.import_graph import check_import_graph
from tools.repo.licenses import check_licenses
from tools.repo.ownership import check_ownership, load_module_registry
from tools.repo.policy import load_policy_config, run_policy_gate
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _git
from tools.repo.web_extension import build_and_check_web_extension, check_workspace_dependencies


def _init_minimal_hooks_fixture(tmp_path: Path) -> Path:
    repo = tmp_path / "hooks-041b"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")
    for rel in (
        "Makefile",
        "modules.yaml",
        "tools/repo/protected-paths.yaml",
        "tools/repo/toolchain.json",
    ):
        dest = repo / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, dest)
    shutil.copytree(REPO_ROOT / ".githooks", repo / ".githooks")
    shutil.copytree(REPO_ROOT / ".github/workflows", repo / ".github/workflows")
    return repo


class Task041bIosE2eAndPrePushHookTests(unittest.TestCase):
    """@task-041b @entry-e2e-20270101-01 verification for B2, B3, A1, and A2."""

    def test_b2_suite_selection_triggers_ios_on_app_changes_and_skips_docs_or_unrelated_root_set(self) -> None:
        """@task-041b @entry-e2e-20270101-01 @REQ-AGENCY @REQ-SITE-CHOICE B2: select_e2e_platforms triggers iOS on iOS-affecting/harness changes and skips docs-only or unrelated root_set pushes cleanly."""
        # iOS-affecting changes select iOS.
        for path in (
            "platform/apple/ios/App/UnpolarIOSApp.swift",
            "platform/apple/shared/UI/UnpolarAppShellView.swift",
            "features/consent/swift/Domain/ConsentState.swift",
            "features/filter-settings/swift/Domain/FilterSettingsStoreTypes.swift",
            "tests/e2e/ios/group-e-shell.e2e.ts",
            "tests/e2e/helpers/iosLaunch.ts",
            "e2e.config.ts",
            "project.yml",
            "Unpolar.xcodeproj/project.pbxproj",
            "Package.swift",
            "Package.resolved",
        ):
            with self.subTest(ios_trigger=path):
                sel, errs = select_e2e_platforms(REPO_ROOT, changed_files=[path])
                self.assertEqual(errs, [])
                assert sel is not None
                self.assertTrue(sel.run_ios, f"Expected iOS E2E selection for '{path}'")
                self.assertTrue(sel.ios_reasons)

        # Docs-only, unrelated root_set, tooling/build-script, and macOS-only paths skip iOS cleanly.
        for path in (
            "AGENTS.md",
            "README.md",
            "Makefile",
            "package.json",
            "pnpm-lock.yaml",
            ".githooks/pre-push",
            "licenses.yaml",
            ".agents/skills/verify-unpolar/SKILL.md",
            "docs/agents-rules-catalog.yaml",
            "platform/apple/macos/App/UnpolarMacOSApp.swift",
            "tools/repo/docs_check.py",
        ):
            with self.subTest(ios_skip=path):
                sel, errs = select_e2e_platforms(REPO_ROOT, changed_files=[path])
                self.assertEqual(errs, [])
                assert sel is not None
                self.assertFalse(sel.run_ios, f"Expected iOS E2E skip for '{path}', got {sel.ios_reasons}")

        # Pre-push Apple/Swift/model checks also scope strictly to affected changes.
        docs_sel, errs = select_pre_push_apple_checks(
            REPO_ROOT, changed_files=["AGENTS.md", "tools/repo/docs_check.py"]
        )
        self.assertEqual(errs, [])
        assert docs_sel is not None
        self.assertFalse(docs_sel.run_swift)
        self.assertFalse(docs_sel.run_apple)
        self.assertFalse(docs_sel.run_models)

        e2e_only_sel, errs = select_pre_push_apple_checks(
            REPO_ROOT, changed_files=["tests/e2e/ios/group-e-shell.e2e.ts", "e2e.config.ts"]
        )
        self.assertEqual(errs, [])
        assert e2e_only_sel is not None
        self.assertFalse(e2e_only_sel.run_swift)
        self.assertFalse(e2e_only_sel.run_apple)
        self.assertFalse(e2e_only_sel.run_models)

        ios_sel, errs = select_pre_push_apple_checks(
            REPO_ROOT, changed_files=["platform/apple/ios/App/UnpolarIOSApp.swift"]
        )
        self.assertEqual(errs, [])
        assert ios_sel is not None
        self.assertTrue(ios_sel.run_swift)
        self.assertTrue(ios_sel.run_apple)
        self.assertFalse(ios_sel.run_models)

        ext_sel, errs = select_pre_push_apple_checks(REPO_ROOT, changed_files=["platform/web-extension/manifest.json"])
        self.assertEqual(errs, [])
        assert ext_sel is not None
        self.assertTrue(ext_sel.run_apple)

        model_sel, errs = select_pre_push_apple_checks(REPO_ROOT, changed_files=["perf/bundled-models.lock.json"])
        self.assertEqual(errs, [])
        assert model_sel is not None
        self.assertFalse(model_sel.run_swift)
        self.assertFalse(model_sel.run_apple)
        self.assertTrue(model_sel.run_models)

        # Verify check_staged_apple_project decodes bytes status and flags untracked/unstaged Xcode project files.
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "staged-xcode"
            repo.mkdir()
            _git(repo, "init", "-b", "main")
            _git(repo, "config", "user.name", "Fixture User")
            _git(repo, "config", "user.email", "fixture@unpolar.invalid")
            (repo / "project.yml").write_text("name: Unpolar\n", encoding="utf-8")
            (repo / "Unpolar.xcodeproj").mkdir()
            (repo / "Unpolar.xcodeproj/project.pbxproj").write_text("// stub\n", encoding="utf-8")
            _git(repo, "add", "project.yml", "Unpolar.xcodeproj/project.pbxproj")
            _git(repo, "commit", "-m", "seed")
            (repo / "project.yml").write_text("name: Unpolar\n# edit\n", encoding="utf-8")
            _git(repo, "add", "project.yml")
            (repo / "Unpolar.xcodeproj/extra.xcscheme").write_text("<Scheme/>\n", encoding="utf-8")
            staged_errs = check_staged_apple_project(repo, ["project.yml"])
            self.assertTrue(any("unstaged or untracked" in err for err in staged_errs), staged_errs)

    def test_b3_missing_doctor_prerequisites_fail_closed_with_actionable_diagnostics(self) -> None:
        """@task-041b @entry-e2e-20270101-01 @REQ-INFORMED-CONSENT B3: failing npx e2e doctor exits non-zero (fail-closed) with actionable diagnostics and never executes specs."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_app = tmp_path / "Unpolar.app"
            fake_app.mkdir()
            fake_e2e = tmp_path / "fake-e2e.sh"
            marker = tmp_path / "run-called.txt"
            fake_e2e.write_text(
                "#!/bin/sh\n"
                'if [ "$1" = "doctor" ]; then\n'
                '  echo "✗ simulator  SIMULATOR_UNAVAILABLE: missing iOS runtime" >&2\n'
                "  exit 2\n"
                "fi\n"
                f'echo called > "{marker}"\n'
                "exit 0\n",
                encoding="utf-8",
            )
            fake_e2e.chmod(fake_e2e.stat().st_mode | stat.S_IXUSR)

            code, msg = run_e2e_ios(
                REPO_ROOT,
                device_override="iPad Air 11-inch (M3)",
                app_path_override=str(fake_app),
                e2e_cmd_override=[str(fake_e2e)],
            )
            if sys.platform != "darwin":
                self.assertNotEqual(code, 0)
                self.assertIn("requires macOS", msg)
            else:
                self.assertEqual(code, 2, msg)
                self.assertIn("doctor preflight failed", msg)
                self.assertIn("SIMULATOR_UNAVAILABLE", msg)
            self.assertFalse(marker.exists(), "e2e run must not execute when e2e doctor fails")

    def test_a1_hooks_and_ci_forbid_smk02_in_github_actions_and_delegate_pre_push(self) -> None:
        """@task-041b @entry-e2e-20270101-01 @REQ-CONFIG-SYNC A1: GEN-01 enforces SMK-02 CI exclusion and .githooks/pre-push delegation via make check-e2e; seeded make check-e2e in ci.yml fails."""
        errors, _ = check_hooks_and_ci(REPO_ROOT)
        self.assertEqual(errors, [])

        pre_push_text = (REPO_ROOT / ".githooks/pre-push").read_text(encoding="utf-8")
        self.assertIn("make check-e2e", pre_push_text)

        for wf in (REPO_ROOT / ".github/workflows").glob("*.yml"):
            text = wf.read_text(encoding="utf-8")
            self.assertNotIn("check-e2e", text, f"{wf.name} must never invoke check-e2e")
            self.assertNotIn("npx e2e", text, f"{wf.name} must never invoke npx e2e")

        # Seeded deviation: adding `make check-e2e` into `.github/workflows/ci.yml` fails A1.
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_minimal_hooks_fixture(Path(tmp))
            ci_path = fixture / ".github/workflows/ci.yml"
            ci_doc = yaml.safe_load(ci_path.read_text(encoding="utf-8"))
            ci_doc["jobs"]["ci-gate"]["steps"].append({"name": "Seeded E2E leak", "run": "make check-e2e"})
            ci_path.write_text(yaml.safe_dump(ci_doc, sort_keys=False), encoding="utf-8")
            seeded_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("SMK-02" in err and "check-e2e" in err for err in seeded_errs),
                seeded_errs,
            )

            # Removing make check-e2e from .githooks/pre-push also fails A1.
            ci_path.write_text((REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"), encoding="utf-8")
            pre_push = fixture / ".githooks/pre-push"
            pre_push.write_text(
                pre_push.read_text(encoding="utf-8").replace("make check-e2e\n", ""),
                encoding="utf-8",
            )
            # Deleting .githooks/pre-push when e2e.config.ts exists also fails A1.
            shutil.copy2(REPO_ROOT / "e2e.config.ts", fixture / "e2e.config.ts")
            pre_push.unlink()
            deleted_hook_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("pre-push" in err and "check-e2e" in err for err in deleted_hook_errs), deleted_hook_errs
            )

    def test_a2_dev_only_pinning_ownership_protection_and_zero_bundle_leakage(self) -> None:
        """@task-041b @entry-e2e-20270101-01 @REQ-FREE @REQ-SENSITIVE-BY-DEFAULT A2: e2e and @e2e-dev/mobile are Apache-2.0 devDependencies, e2e.config.ts is owned/protected, tests/e2e is a dedicated tool module, and zero e2e code enters built bundles."""
        pkg = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertNotIn("e2e", pkg.get("dependencies", {}))
        self.assertNotIn("@e2e-dev/mobile", pkg.get("dependencies", {}))
        self.assertIn("e2e", pkg.get("devDependencies", {}))
        self.assertIn("@e2e-dev/mobile", pkg.get("devDependencies", {}))

        self.assertEqual(check_workspace_dependencies(REPO_ROOT), [])
        lic_errs, _ = check_licenses(REPO_ROOT)
        self.assertEqual(lic_errs, [])

        licenses_doc = yaml.safe_load((REPO_ROOT / "licenses.yaml").read_text(encoding="utf-8"))
        by_pkg = {item.get("package"): item for item in licenses_doc["inputs"] if isinstance(item, dict)}
        for name in ("e2e", "@e2e-dev/mobile"):
            entry = by_pkg.get(name)
            self.assertIsNotNone(entry, f"Missing licenses.yaml entry for {name}")
            assert entry is not None
            self.assertEqual(entry["license"], "Apache-2.0")
            self.assertFalse(entry["shipped"])
            self.assertEqual(entry["status"], "approved")

        own_errs, _ = check_ownership(REPO_ROOT)
        self.assertEqual(own_errs, [])
        reg, reg_errs = load_module_registry(REPO_ROOT)
        self.assertEqual(reg_errs, [])
        assert reg is not None
        self.assertIn("e2e.config.ts", reg.root_set)
        by_id = {m.id: m for m in reg.modules}
        self.assertIn("e2e", by_id)
        self.assertEqual(by_id["e2e"].path, "tests/e2e")
        self.assertEqual(by_id["e2e"].kind, "tool")
        self.assertEqual(by_id["e2e"].languages, ("typescript",))
        self.assertEqual(by_id["e2e"].depends_on, ())
        self.assertFalse(by_id["e2e"].device_perf)
        self.assertEqual(by_id["platform-apple-ios"].languages, ("swift",))

        policy, pol_errs = load_policy_config(REPO_ROOT)
        self.assertEqual(pol_errs, [])
        assert policy is not None
        self.assertIn("e2e.config.ts", policy.all_protected_patterns)

        # Verify vitest.config.ts excludes *.e2e.ts from Vitest CI runs.
        vitest_cfg = (REPO_ROOT / "vitest.config.ts").read_text(encoding="utf-8")
        self.assertIn("tests/e2e/**/*.e2e.ts", vitest_cfg)
        self.assertIn("tests/e2e/helpers/**/*.test.ts", vitest_cfg)

        # Verify DEP-01 passes cleanly and zero e2e code enters built Safari Web Extension bundle.
        graph_report = check_import_graph(REPO_ROOT)
        self.assertTrue(graph_report.ok, graph_report.errors)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dist"
            rep_dir = Path(tmp) / "report"
            ext_res = build_and_check_web_extension(REPO_ROOT, out_dir=out_dir, report_dir=rep_dir)
            self.assertTrue(ext_res.ok, ext_res.errors)
            meta = (rep_dir / "metafile.json").read_text(encoding="utf-8")
            self.assertNotIn("@e2e-dev/mobile", meta)
            self.assertNotIn("@e2e-dev/desktop", meta)
            self.assertNotIn("node_modules/e2e/", meta)

        # Verify native Xcode project and SwiftPM manifest never bundle or reference e2e tooling.
        for native_rel in ("project.yml", "Unpolar.xcodeproj/project.pbxproj", "Package.swift"):
            native_text = (REPO_ROOT / native_rel).read_text(encoding="utf-8")
            for forbidden in ("@e2e-dev/mobile", "@e2e-dev/desktop", "node_modules/e2e", "tests/e2e", "e2e.config.ts"):
                self.assertNotIn(forbidden, native_text, f"{native_rel} must not reference '{forbidden}'")

        # Seeded deviation: removing e2e.config.ts from protected-paths.yaml fails POL-01 protection check.
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "pol-041b"
            repo.mkdir()
            _git(repo, "init", "-b", "main")
            _git(repo, "config", "user.name", "Fixture User")
            _git(repo, "config", "user.email", "fixture@unpolar.invalid")
            (repo / "tools/repo").mkdir(parents=True)
            shutil.copy2(REPO_ROOT / "tools/repo/protected-paths.yaml", repo / "tools/repo/protected-paths.yaml")
            shutil.copy2(REPO_ROOT / "modules.yaml", repo / "modules.yaml")
            shutil.copy2(REPO_ROOT / "e2e.config.ts", repo / "e2e.config.ts")
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "seed")
            base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
            (repo / "e2e.config.ts").write_text(
                (repo / "e2e.config.ts").read_text(encoding="utf-8") + "\n", encoding="utf-8"
            )
            _git(repo, "add", "e2e.config.ts")
            _git(repo, "commit", "-m", "edit e2e.config.ts")
            code, errs, rendered = run_policy_gate(repo, base=base_sha, head="HEAD")
            self.assertEqual(code, 0, errs)
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn("protected=e2e.config.ts", rendered)

            # Removing e2e.config.ts from protected-paths.yaml drops protection (seeded deviation).
            pp = repo / "tools/repo/protected-paths.yaml"
            pp.write_text(pp.read_text(encoding="utf-8").replace("  - e2e.config.ts\n", ""), encoding="utf-8")
            policy_seeded, _ = load_policy_config(repo)
            assert policy_seeded is not None
            self.assertNotIn("e2e.config.ts", policy_seeded.all_protected_patterns)
            self.assertFalse(os.path.exists(repo / ".e2e/cache"))


if __name__ == "__main__":
    unittest.main()
