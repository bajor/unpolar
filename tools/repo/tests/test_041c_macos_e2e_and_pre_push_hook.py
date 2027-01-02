"""Native behavioral and architecture tests for task 041c (B2-B3, A1, @task-041c)."""

from __future__ import annotations

import json
import stat
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.e2e_macos import (
    _cleanup_macos_sandbox_subdir,
    _macos_gui_session_state,
    _macos_spec_env,
    _verify_macos_app_hardened_runtime,
)
from tools.repo.e2e_runner import _check_pre_push_worktree_matches_head, run_e2e_macos, select_e2e_platforms
from tools.repo.hooks_audit import check_hooks_and_ci
from tools.repo.licenses import check_licenses
from tools.repo.ownership import load_module_registry
from tools.repo.tests.test_041b_ios_e2e_and_pre_push_hook import _init_minimal_hooks_fixture
from tools.repo.tests.test_p01_foundation import REPO_ROOT
from tools.repo.web_extension import check_workspace_dependencies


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
            "package.json",
            "pnpm-lock.yaml",
            "Makefile",
            ".githooks/pre-push",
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
            "licenses.yaml",
            "tools/repo/docs_check.py",
        ):
            with self.subTest(macos_skip=path):
                sel, errs = select_e2e_platforms(REPO_ROOT, changed_files=[path])
                self.assertEqual(errs, [])
                assert sel is not None
                self.assertFalse(sel.run_macos, f"Expected macOS E2E skip for '{path}', got {sel.macos_reasons}")

    def test_b3_missing_ax_locked_unknown_gui_or_non_hardened_bundle_fails_closed(self) -> None:
        """@task-041c @entry-e2e-20270102-01 @REQ-INFORMED-CONSENT B3: missing AX doctor, locked/unknown GUI session, non-hardened bundle, or failed sandbox cleanup exits non-zero with actionable instructions."""
        import plistlib
        import subprocess
        from unittest.mock import patch

        # ioreg failure and off-console sessions must return 'unknown'; classify ONLY active on-console session.
        unknown_state = _macos_gui_session_state(
            REPO_ROOT,
            lambda *_a, **_kw: subprocess.CompletedProcess(["ioreg"], 1, stdout="", stderr="denied"),
        )
        self.assertEqual(unknown_state, "unknown")

        multi_unlocked_plist = plistlib.dumps(
            {
                "IOConsoleUsers": [
                    {"kCGSSessionOnConsoleKey": False, "CGSSessionScreenIsLocked": True},
                    {"kCGSSessionOnConsoleKey": True, "kCGSessionLoginDoneKey": True},
                ]
            }
        ).decode("utf-8")
        self.assertEqual(
            _macos_gui_session_state(
                REPO_ROOT,
                lambda *_a, **_kw: subprocess.CompletedProcess(["ioreg"], 0, stdout=multi_unlocked_plist, stderr=""),
            ),
            "unlocked",
        )
        off_console_only_plist = plistlib.dumps(
            {"IOConsoleUsers": [{"kCGSSessionOnConsoleKey": False, "CGSSessionScreenIsLocked": False}]}
        ).decode("utf-8")
        self.assertEqual(
            _macos_gui_session_state(
                REPO_ROOT,
                lambda *_a, **_kw: subprocess.CompletedProcess(["ioreg"], 0, stdout=off_console_only_plist, stderr=""),
            ),
            "unknown",
        )

        # Missing runtime flag OR Release bundle missing fixture-canary.js must fail closed.
        def _fake_non_hardened(cmd: list[str], **_kw: object) -> subprocess.CompletedProcess[str]:
            if "--verify" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout="",
                stderr="CodeDirectory v=20400 size=426 flags=0x2(adhoc) hashes=3+7\nSignature=adhoc\n",
            )

        with tempfile.TemporaryDirectory() as bundle_tmp:
            fixture_app = Path(bundle_tmp) / "Unpolar.app"
            marker_file = (
                fixture_app / "Contents/PlugIns/UnpolarSafariExtension.appex/Contents/Resources/fixture-canary.js"
            )
            marker_file.parent.mkdir(parents=True)
            marker_file.write_text("// debug fixture marker\n", encoding="utf-8")
            host_bin = fixture_app / "Contents/MacOS/Unpolar.debug.dylib"
            host_bin.parent.mkdir(parents=True)
            host_bin.write_bytes(b"macho --unpolar-fixture-mode --unpolar-app-group-sandbox-subdir= test")

            no_host_debug_app = Path(bundle_tmp) / "NoHostDebugUnpolar.app"
            no_host_marker = (
                no_host_debug_app / "Contents/PlugIns/UnpolarSafariExtension.appex/Contents/Resources/fixture-canary.js"
            )
            no_host_marker.parent.mkdir(parents=True)
            no_host_marker.write_text("// debug fixture marker\n", encoding="utf-8")
            no_host_bin = no_host_debug_app / "Contents/MacOS/Unpolar"
            no_host_bin.parent.mkdir(parents=True)
            no_host_bin.write_bytes(b"release-compiled-host-without-debug-fixture-flags")

            release_app = Path(bundle_tmp) / "ReleaseUnpolar.app"
            release_app.mkdir()

            qual, qual_err = _verify_macos_app_hardened_runtime(REPO_ROOT, fixture_app, _fake_non_hardened)
            self.assertIsNone(qual)
            assert qual_err is not None
            self.assertIn("Hardened Runtime", qual_err)

            def _fake_hardened(cmd: list[str], **_kw: object) -> subprocess.CompletedProcess[str]:
                if "--verify" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    stdout="",
                    stderr="CodeDirectory v=20500 size=426 flags=0x10002(adhoc,runtime) hashes=3+7\nSignature=adhoc\n",
                )

            ok_qual, ok_err = _verify_macos_app_hardened_runtime(REPO_ROOT, fixture_app, _fake_hardened)
            self.assertIsNone(ok_err)
            self.assertEqual(ok_qual, "signature=adhoc, hardened_runtime=yes, fixture_debug=yes")

            def _fake_signed_hardened(cmd: list[str], **_kw: object) -> subprocess.CompletedProcess[str]:
                if "--verify" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    stdout="",
                    stderr=(
                        "CodeDirectory v=20500 size=445 flags=0x10000(runtime) hashes=3+7\n"
                        "Signature size=4790\n"
                        "Authority=Apple Development: Synthetic Fixture\n"
                    ),
                )

            signed_qual, signed_err = _verify_macos_app_hardened_runtime(REPO_ROOT, fixture_app, _fake_signed_hardened)
            self.assertIsNone(signed_err)
            self.assertEqual(signed_qual, "signature=signed, hardened_runtime=yes, fixture_debug=yes")

            rel_qual, rel_err = _verify_macos_app_hardened_runtime(REPO_ROOT, release_app, _fake_signed_hardened)
            self.assertIsNone(rel_qual)
            assert rel_err is not None
            self.assertIn("fixture-isolated Debug build", rel_err)

            no_host_qual, no_host_err = _verify_macos_app_hardened_runtime(
                REPO_ROOT, no_host_debug_app, _fake_signed_hardened
            )
            self.assertIsNone(no_host_qual)
            assert no_host_err is not None
            self.assertIn("host binary lacks compiled #if DEBUG fixture sandbox isolation", no_host_err)

        # PermissionError during lstat() cleanup inspection must be reported cleanly (even on Python 3.14).
        with patch.object(Path, "lstat", side_effect=PermissionError("denied")):
            perm_err = _cleanup_macos_sandbox_subdir("unpolar-e2e-macos-shell-12345678", container_tmp=Path("/tmp"))
            self.assertIsNotNone(perm_err)
            assert perm_err is not None
            self.assertIn("failed to inspect or remove", perm_err)

        # Pre-push worktree check must fail closed when tracked files are dirty or head_ref != HEAD.
        with tempfile.TemporaryDirectory() as wt_tmp:
            fixture_repo = _init_minimal_hooks_fixture(Path(wt_tmp))
            from tools.repo.tests.test_p01_foundation import _git

            _git(fixture_repo, "add", ".")
            _git(fixture_repo, "commit", "-m", "init")
            self.assertIsNone(_check_pre_push_worktree_matches_head(fixture_repo, "HEAD"))
            (fixture_repo / "Makefile").write_text("# dirty edit\n", encoding="utf-8")
            dirty_err = _check_pre_push_worktree_matches_head(fixture_repo, "HEAD")
            self.assertIsNotNone(dirty_err)
            assert dirty_err is not None
            self.assertIn("dirty working tree", dirty_err)

        # _macos_spec_env pins English locale even when ambient env requests Polish.
        shell_env = _macos_spec_env("tests/e2e/macos/group-e-shell.e2e.ts", {"UNPOLAR_E2E_MACOS_LANGUAGE": "pl"})
        self.assertEqual(shell_env["UNPOLAR_E2E_MACOS_LANGUAGE"], "en")
        self.assertEqual(shell_env["UNPOLAR_E2E_MACOS_SEED_TUNING_STATS"], "1")
        live_env = _macos_spec_env("tests/e2e/macos/group-e-live-catalog.e2e.ts", {"UNPOLAR_E2E_MACOS_LANGUAGE": "pl"})
        self.assertEqual(live_env["UNPOLAR_E2E_MACOS_LANGUAGE"], "en")
        self.assertEqual(live_env["UNPOLAR_E2E_MACOS_SEED_TUNING_STATS"], "0")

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
                gui_session_state_check=lambda _root: "unlocked",
                bundle_verify_check=lambda _r, _a: ("signature=adhoc, hardened_runtime=yes", None),
            )
            if sys.platform != "darwin":
                self.assertNotEqual(code, 0)
                self.assertIn("requires macOS", msg)
            else:
                self.assertEqual(code, 2, msg)
                self.assertIn("doctor preflight failed", msg)
                self.assertIn("Accessibility", msg)
            self.assertFalse(marker.exists(), "e2e run must not execute when e2e doctor fails")

            # Locked and unknown GUI sessions must both fail closed before running specs.
            for state, expected_fragment in (("locked", "screen-locked"), ("unknown", "could not verify")):
                with self.subTest(gui_state=state):
                    s_code, s_msg = run_e2e_macos(
                        REPO_ROOT,
                        app_path_override=str(fake_app),
                        e2e_cmd_override=[str(fake_e2e)],
                        gui_session_state_check=lambda _root, st=state: st,
                        bundle_verify_check=lambda _r, _a: ("signature=adhoc, hardened_runtime=yes", None),
                    )
                    if sys.platform != "darwin":
                        self.assertNotEqual(s_code, 0)
                    else:
                        self.assertEqual(s_code, 2, s_msg)
                        self.assertIn(expected_fragment, s_msg)
            self.assertFalse(marker.exists(), "e2e run must not execute when GUI session is locked/unknown")

            # Non-hardened bundle verification failure must fail closed before running doctor or specs.
            nh_code, nh_msg = run_e2e_macos(
                REPO_ROOT,
                app_path_override=str(fake_app),
                e2e_cmd_override=[str(fake_e2e)],
                gui_session_state_check=lambda _root: "unlocked",
                bundle_verify_check=lambda _r, _a: (None, "SMK-02: lacks Hardened Runtime"),
            )
            if sys.platform == "darwin":
                self.assertEqual(nh_code, 2, nh_msg)
                self.assertIn("Hardened Runtime", nh_msg)

            # Distinct per-spec --output directories and cleanup failure propagation.
            invocations_log = tmp_path / "invocations.log"
            ok_e2e = tmp_path / "ok-e2e.sh"
            ok_e2e.write_text(
                f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{invocations_log}"\nexit 0\n',
                encoding="utf-8",
            )
            ok_e2e.chmod(ok_e2e.stat().st_mode | stat.S_IXUSR)

            if sys.platform == "darwin":
                ok_code, ok_msg = run_e2e_macos(
                    REPO_ROOT,
                    app_path_override=str(fake_app),
                    e2e_cmd_override=[str(ok_e2e)],
                    gui_session_state_check=lambda _root: "unlocked",
                    bundle_verify_check=lambda _r, _a: ("signature=adhoc, hardened_runtime=yes", None),
                    sandbox_cleanup_fn=lambda _sub: None,
                )
                self.assertEqual(ok_code, 0, ok_msg)
                logged = invocations_log.read_text(encoding="utf-8")
                self.assertIn("--output .e2e/macos/group-e-live-catalog", logged)
                self.assertIn("--output .e2e/macos/group-e-shell", logged)

                clean_code, clean_msg = run_e2e_macos(
                    REPO_ROOT,
                    app_path_override=str(fake_app),
                    e2e_cmd_override=[str(ok_e2e)],
                    spec_paths=["tests/e2e/macos/group-e-shell.e2e.ts"],
                    gui_session_state_check=lambda _root: "unlocked",
                    bundle_verify_check=lambda _r, _a: ("signature=adhoc, hardened_runtime=yes", None),
                    sandbox_cleanup_fn=lambda _sub: "SMK-02: simulated cleanup failure",
                )
                self.assertEqual(clean_code, 1, clean_msg)
                self.assertIn("simulated cleanup failure", clean_msg)

    def test_a1_ci_excludes_check_e2e_macos_and_dev_pin_stays_out_of_shipped_bundles(self) -> None:
        """@task-041c @entry-e2e-20270102-01 @REQ-CONFIG-SYNC @REQ-FREE @REQ-SENSITIVE-BY-DEFAULT A1: CI forbids make check-e2e-macos, @e2e-dev/desktop is Apache-2.0 dev-only, and platform-apple-macos stays purely Swift."""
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

        reg, reg_errs = load_module_registry(REPO_ROOT)
        self.assertEqual(reg_errs, [])
        assert reg is not None
        by_id = {m.id: m for m in reg.modules}
        self.assertEqual(by_id["platform-apple-macos"].languages, ("swift",))

        # Verify macOS E2E sandbox cleanup removes only unpolar-e2e-macos-* subdirectories and rejects invalid names.
        with tempfile.TemporaryDirectory() as tmp:
            fake_tmp = Path(tmp)
            e2e_dir = fake_tmp / "unpolar-e2e-macos-shell-12345678"
            keep_dir = fake_tmp / "unrelated-dir"
            e2e_dir.mkdir()
            keep_dir.mkdir()
            self.assertIsNone(_cleanup_macos_sandbox_subdir(e2e_dir.name, container_tmp=fake_tmp))
            self.assertIsNone(_cleanup_macos_sandbox_subdir("unpolar-e2e-macos-absent", container_tmp=fake_tmp))
            self.assertIsNotNone(_cleanup_macos_sandbox_subdir(keep_dir.name, container_tmp=fake_tmp))
            self.assertFalse(e2e_dir.exists())
            self.assertTrue(keep_dir.exists())


if __name__ == "__main__":
    unittest.main()
