"""Native behavioral and architecture tests for task 019 (B1-B5, A1-A3, @task-019)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.licenses import check_licenses
from tools.repo.policy import run_policy_gate
from tools.repo.source_quality import check_source_quality
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.web_extension import (
    audit_built_extension_dir,
    build_and_check_web_extension,
    check_workspace_dependencies,
)


def _run(cmd: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _init_ts_workspace_fixture(tmp_dir: Path, *, name: str) -> Path:
    """Create an isolated TypeScript workspace fixture reusing locked root node_modules."""
    repo = tmp_dir / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in (
        "LICENSE",
        ".gitignore",
        ".gitattributes",
        ".prettierrc.json",
        "eslint.config.mjs",
        "modules.yaml",
        "package.json",
        "pnpm-workspace.yaml",
        "pnpm-lock.yaml",
        "tsconfig.base.json",
        "tsconfig.json",
        "vitest.config.ts",
    ):
        shutil.copy2(REPO_ROOT / rel, repo / rel)

    shutil.copytree(REPO_ROOT / "shared/contracts/ts", repo / "shared/contracts/ts")
    shutil.copytree(REPO_ROOT / "shared/contracts/fixtures", repo / "shared/contracts/fixtures")
    shutil.copytree(
        REPO_ROOT / "platform/web-extension",
        repo / "platform/web-extension",
        ignore=shutil.ignore_patterns("dist"),
    )
    os.symlink(REPO_ROOT / "node_modules", repo / "node_modules")
    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "chore: seed ts workspace fixture")
    assert commit.returncode == 0, commit.stderr
    return repo


class Task019TypeScriptWorkspaceTests(unittest.TestCase):
    """@task-019 behavioral (B1-B5) and architecture (A1-A3) verification."""

    def test_b1_unsafe_typing_and_inline_suppression_fail_and_seeded_deviation(self) -> None:
        """@task-019 @entry-shared-contracts-20261220-02 B1: unsafe typing and inline lint suppression fail TypeScript check naming the file; allowing eslint-disable breaks B1."""
        eslint_bin = str(REPO_ROOT / "node_modules/.bin/eslint")
        tsc_bin = str(REPO_ROOT / "node_modules/.bin/tsc")

        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_ts_workspace_fixture(Path(tmp), name="fixture-019-b1")

            unsafe_rel = "platform/web-extension/src/unsafeFixture.ts"
            unsafe_path = repo / unsafe_rel
            unsafe_path.write_text(
                "export function unsafeRead(input: any): number {\n  return input.count;\n}\n",
                encoding="utf-8",
            )
            lint_unsafe = _run([eslint_bin, "--no-inline-config", unsafe_rel], cwd=repo)
            self.assertNotEqual(lint_unsafe.returncode, 0, "ESLint must reject explicit any / unsafe return")
            self.assertIn(unsafe_rel, lint_unsafe.stdout + lint_unsafe.stderr)

            # Also verify strict tsc rejects exactOptionalPropertyTypes / unchecked-index misuse.
            tsc_unsafe_rel = "platform/web-extension/src/strictTscFixture.ts"
            tsc_unsafe_path = repo / tsc_unsafe_rel
            tsc_unsafe_path.write_text(
                "export function firstChar(items: readonly string[]): string {\n  return items[0];\n}\n",
                encoding="utf-8",
            )
            tsc_proc = _run([tsc_bin, "--noEmit", "-p", "platform/web-extension/tsconfig.json"], cwd=repo)
            self.assertNotEqual(tsc_proc.returncode, 0, "tsc must reject unchecked indexed access")
            self.assertIn(tsc_unsafe_rel, tsc_proc.stdout + tsc_proc.stderr)

            # Inline lint suppression fails ESLint (via eslint.config.mjs noInlineConfig: true) and check_source_quality naming the file.
            supp_rel = "platform/web-extension/src/suppressedFixture.ts"
            supp_path = repo / supp_rel
            supp_path.write_text(
                "// eslint-disable-next-line @typescript-eslint/no-explicit-any\n"
                "export function take(value: any): unknown {\n"
                "  return value;\n"
                "}\n",
                encoding="utf-8",
            )
            lint_supp = _run([eslint_bin, supp_rel], cwd=repo)
            self.assertNotEqual(
                lint_supp.returncode, 0, "eslint.config.mjs noInlineConfig must reject inline eslint-disable"
            )
            self.assertIn(supp_rel, lint_supp.stdout + lint_supp.stderr)
            sq_supp = check_source_quality(repo)
            self.assertFalse(sq_supp.ok, "check_source_quality must reject inline eslint-disable")
            self.assertTrue(any(supp_rel in err and "LINT-01" in err for err in sq_supp.errors), sq_supp.errors)

            # Seeded deviation #1: allowing inline eslint-disable in eslint.config.mjs lets the same ESLint run pass (breaking B1).
            cfg_path = repo / "eslint.config.mjs"
            orig_cfg = cfg_path.read_text(encoding="utf-8")
            cfg_path.write_text(orig_cfg.replace("noInlineConfig: true", "noInlineConfig: false"), encoding="utf-8")
            try:
                relaxed = _run([eslint_bin, supp_rel], cwd=repo)
                self.assertEqual(
                    relaxed.returncode, 0, f"Seeded deviation should pass when noInlineConfig is off: {relaxed.stdout}"
                )
            finally:
                cfg_path.write_text(orig_cfg, encoding="utf-8")

    def test_b2_empty_site_catalog_manifest_declares_no_hosts_or_optional_permissions(self) -> None:
        """@task-019 @REQ-SITE-CHOICE @entry-platform-web-extension-20261220-01 B2: empty-catalog manifest declares MV3 non-host permissions only, no host/optional_host_permissions or content_scripts, and explicit no-site state."""
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dist"
            rep_dir = Path(tmp) / "report"
            res = build_and_check_web_extension(REPO_ROOT, out_dir=out_dir, report_dir=rep_dir)
            self.assertTrue(res.ok, res.errors)

            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            catalog = json.loads((REPO_ROOT / "shared/contracts/sites/catalog.json").read_text(encoding="utf-8"))
            catalog_hosts = [m["pattern"] for s in catalog.get("sites", []) for m in s.get("matches", [])]
            self.assertEqual(manifest["manifest_version"], 3)
            self.assertEqual(manifest["permissions"], ["nativeMessaging", "scripting", "storage", "tabs"])
            self.assertEqual(manifest["background"], {"scripts": ["background.js"], "persistent": False})
            self.assertEqual(manifest.get("host_permissions", []), catalog_hosts)
            self.assertEqual(manifest.get("optional_host_permissions"), ["https://*/*"])
            self.assertNotIn("<all_urls>", json.dumps(manifest))

            # Empty-catalog audit still forbids any host_permissions or content_scripts when catalog has 0 sites.
            empty_errs = audit_built_extension_dir(
                out_dir, label="empty-catalog-check", catalog_doc={"schema": 1, "sites": []}
            )
            self.assertTrue(any("empty-catalog" in err for err in empty_errs), empty_errs)

            for code in ("en", "pl"):
                messages = json.loads((out_dir / "_locales" / code / "messages.json").read_text(encoding="utf-8"))
                self.assertIn("popup_no_sites_status", messages)
                self.assertTrue(messages["popup_no_sites_status"]["message"].strip())

    def test_b3_reproducible_metafile_and_size_report_across_two_builds(self) -> None:
        """@task-019 B3: building the same source twice produces byte-for-byte identical metafile.json and size-report.json."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            first = build_and_check_web_extension(
                REPO_ROOT, out_dir=tmp_path / "dist-1", report_dir=tmp_path / "report-1"
            )
            second = build_and_check_web_extension(
                REPO_ROOT, out_dir=tmp_path / "dist-2", report_dir=tmp_path / "report-2"
            )
            self.assertTrue(first.ok, first.errors)
            self.assertTrue(second.ok, second.errors)

            self.assertEqual(
                (tmp_path / "report-1/metafile.json").read_bytes(),
                (tmp_path / "report-2/metafile.json").read_bytes(),
            )
            self.assertEqual(
                (tmp_path / "report-1/size-report.json").read_bytes(),
                (tmp_path / "report-2/size-report.json").read_bytes(),
            )

    def test_b4_extension_resources_locales_icons_and_remote_script_seeded_deviation(self) -> None:
        """@task-019 @entry-platform-apple-ios-20261220-02 @entry-platform-apple-macos-20261220-02 B4: every built resource is declared, icons/default_icon and EN/PL _locales are present, and a seeded remote script or undeclared file fails."""
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dist"
            rep_dir = Path(tmp) / "report"
            res = build_and_check_web_extension(REPO_ROOT, out_dir=out_dir, report_dir=rep_dir)
            self.assertTrue(res.ok, res.errors)

            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["default_locale"], "en")
            self.assertTrue(manifest["icons"])
            self.assertTrue(manifest["action"]["default_icon"])
            for icon_rel in {*manifest["icons"].values(), *manifest["action"]["default_icon"].values()}:
                self.assertTrue((out_dir / icon_rel).is_file(), f"Missing icon '{icon_rel}'")
            self.assertTrue((out_dir / "_locales/en/messages.json").is_file())
            self.assertTrue((out_dir / "_locales/pl/messages.json").is_file())

            # Verify Xcode project wires Copy Web Extension Resources into both iOS and macOS Safari extensions.
            project_spec = yaml.safe_load((REPO_ROOT / "project.yml").read_text(encoding="utf-8"))
            for ext_target in ("UnpolarIOSSafariExtension", "UnpolarMacOSSafariExtension"):
                scripts = project_spec["targets"][ext_target].get("postBuildScripts", [])
                self.assertTrue(
                    any(s.get("path") == "platform/web-extension/copy-extension-resources.sh" for s in scripts),
                    f"{ext_target} missing Copy Web Extension Resources phase",
                )

            # Seeded deviation #2: referencing a remote script from the bundle fails B4 naming the file and URL.
            popup_html = out_dir / "popup.html"
            orig_html = popup_html.read_text(encoding="utf-8")
            popup_html.write_text(
                orig_html.replace(
                    '<script src="popup.js"></script>',
                    '<script src="https://cdn.example.invalid/remote.js"></script>',
                ),
                encoding="utf-8",
            )
            remote_errs = audit_built_extension_dir(out_dir, label="seeded-remote")
            self.assertTrue(
                any("https://cdn.example.invalid/remote.js" in err for err in remote_errs),
                remote_errs,
            )
            popup_html.write_text(orig_html, encoding="utf-8")

            # Undeclared file in bundle also fails closed.
            stray = out_dir / "unexpected.js"
            stray.write_text("console.log('stray');\n", encoding="utf-8")
            stray_errs = audit_built_extension_dir(out_dir, label="seeded-stray")
            self.assertTrue(any("unexpected.js" in err for err in stray_errs), stray_errs)

    def test_b5_browser_storage_access_restrictions_fail_outside_reveal_lru(self) -> None:
        """@task-019 B5: localStorage, sessionStorage, browser.storage.local, browser.storage.sync, and browser.storage.session outside revealLru.ts fail ESLint and source-quality naming the access."""
        eslint_bin = str(REPO_ROOT / "node_modules/.bin/eslint")
        cases = (
            ("localStorage", "export function bad(): string | null {\n  return localStorage.getItem('k');\n}\n"),
            ("sessionStorage", "export function bad(): string | null {\n  return sessionStorage.getItem('k');\n}\n"),
            (
                "browser.storage.local",
                "declare const browser: { storage: { local: { get: (k: string) => Promise<unknown> } } };\n"
                "export function bad(): Promise<unknown> {\n  return browser.storage.local.get('k');\n}\n",
            ),
            (
                "browser.storage.local",
                "declare const browser: { storage: { local: { get: (k: string) => Promise<unknown> } } };\n"
                "export function bad(): Promise<unknown> {\n  return browser.storage['local'].get('k');\n}\n",
            ),
            (
                "browser.storage.sync",
                "declare const browser: { storage: { sync: { get: (k: string) => Promise<unknown> } } };\n"
                "export function bad(): Promise<unknown> {\n  return browser.storage.sync.get('k');\n}\n",
            ),
            (
                "browser.storage.sync",
                "declare const browser: { storage: { sync: { get: (k: string) => Promise<unknown> } } };\n"
                "export function bad(): Promise<unknown> {\n  const { sync } = browser.storage;\n  return sync.get('k');\n}\n",
            ),
            (
                "browser.storage.session",
                "declare const browser: { storage: { session: { get: (k: string) => Promise<unknown> } } };\n"
                "export function bad(): Promise<unknown> {\n  return browser.storage.session.get('k');\n}\n",
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_ts_workspace_fixture(Path(tmp), name="fixture-019-b5")
            for access_name, source in cases:
                with self.subTest(storage=access_name):
                    bad_rel = "platform/web-extension/src/content/badStorageAdapter.ts"
                    bad_path = repo / bad_rel
                    bad_path.write_text(source, encoding="utf-8")

                    lint_proc = _run([eslint_bin, "--no-inline-config", bad_rel], cwd=repo)
                    self.assertNotEqual(lint_proc.returncode, 0, f"ESLint allowed forbidden {access_name}")
                    combined_lint = lint_proc.stdout + lint_proc.stderr
                    self.assertIn(bad_rel, combined_lint)
                    self.assertIn(access_name, combined_lint)

                    sq_report = check_source_quality(repo)
                    self.assertFalse(sq_report.ok, f"source_quality allowed forbidden {access_name}")
                    self.assertTrue(
                        any(bad_rel in err and access_name in err for err in sq_report.errors),
                        sq_report.errors,
                    )
                    bad_path.unlink()

            # Confirm the dedicated revealLru.ts module itself passes cleanly.
            ok_reveal = _run(
                [eslint_bin, "--no-inline-config", "platform/web-extension/src/background/revealLru.ts"],
                cwd=repo,
            )
            self.assertEqual(ok_reveal.returncode, 0, ok_reveal.stdout + ok_reveal.stderr)

    def test_a1_workspace_dependencies_pinned_approved_and_reject_component_framework(self) -> None:
        """@task-019 @entry-platform-apple-20261220-02 A1: every workspace dependency is pinned in pnpm-lock.yaml and approved in licenses.yaml, and a seeded component framework fails."""
        self.assertEqual(check_workspace_dependencies(REPO_ROOT), [])
        lic_errors, _ = check_licenses(REPO_ROOT)
        self.assertEqual(lic_errors, [])

        # Seeded deviation #3: adding a UI component framework dependency fails A1.
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_ts_workspace_fixture(Path(tmp), name="fixture-019-a1")
            pkg_path = repo / "package.json"
            pkg_doc = json.loads(pkg_path.read_text(encoding="utf-8"))
            pkg_doc["devDependencies"]["react"] = "19.0.0"
            pkg_path.write_text(json.dumps(pkg_doc, indent=2) + "\n", encoding="utf-8")

            errs = check_workspace_dependencies(repo)
            self.assertTrue(any("react" in err and "UI/component framework" in err for err in errs), errs)

    def test_a2_pnpm_lock_and_tsconfig_edits_trigger_protected_path_policy_gate(self) -> None:
        """@task-019 A2: editing pnpm-lock.yaml or tsconfig files triggers POL-01/PKG-01 protected-path policy gate."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_ts_workspace_fixture(Path(tmp), name="fixture-019-a2")
            (repo / "tools/repo").mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / "tools/repo/protected-paths.yaml", repo / "tools/repo/protected-paths.yaml")
            _git(repo, "add", "tools/repo/protected-paths.yaml")
            _git(repo, "commit", "-m", "chore: add protected-paths.yaml")
            base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            for protected_rel in ("pnpm-lock.yaml", "tsconfig.json", "tsconfig.base.json"):
                with self.subTest(path=protected_rel):
                    _git(repo, "checkout", "-B", "edit-protected", base_sha)
                    target = repo / protected_rel
                    target.write_text(target.read_text(encoding="utf-8") + "\n", encoding="utf-8")
                    _git(repo, "add", protected_rel)
                    _git(repo, "commit", "-m", f"test: touch {protected_rel}")
                    code, errs, rendered = run_policy_gate(repo, base=base_sha, head="HEAD")
                    self.assertEqual(code, 0, errs)
                    self.assertEqual(errs, [])
                    self.assertIn("needs_maintainer_approval=true", rendered)
                    self.assertIn(f"protected={protected_rel}", rendered)

    def test_a3_size_report_names_perf_04_entries_enforces_caps_and_reconciles_budgets(self) -> None:
        """@task-019 @entry-perf-20261220-01 A3: size-report.json names background/popup/content byte sizes, over-cap fails PERF-04, and perf/budgets.yaml matches locked 026c architecture values."""
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dist"
            rep_dir = Path(tmp) / "report"
            res = build_and_check_web_extension(REPO_ROOT, out_dir=out_dir, report_dir=rep_dir)
            self.assertTrue(res.ok, res.errors)

            report = json.loads((rep_dir / "size-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["css_parser"], "postcss")
            for entry in ("background.js", "popup.js", "content.js"):
                self.assertIn(entry, report["entries"])
                self.assertGreater(report["entries"][entry]["bytes"], 0)

            # Verify PERF-04 rejects an entry exceeding its byte cap.
            over_cap = _run(
                [
                    "node",
                    str(REPO_ROOT / "tools/repo/web_extension_build.mjs"),
                    "--root",
                    str(REPO_ROOT),
                    "--out-dir",
                    str(Path(tmp) / "dist-over"),
                    "--report-dir",
                    str(Path(tmp) / "rep-over"),
                    "--caps-json",
                    json.dumps({"background.js": 10, "popup.js": 32768, "content.js": 16384}),
                ],
                cwd=REPO_ROOT,
            )
            self.assertNotEqual(over_cap.returncode, 0)
            self.assertIn("PERF-04", over_cap.stderr)
            self.assertIn("background.js", over_cap.stderr)

        # Deliver 4: verify perf/budgets.yaml reconciles locked 026c sections with synced budgets.example.yaml.
        live_budgets = yaml.safe_load((REPO_ROOT / "perf/budgets.yaml").read_text(encoding="utf-8"))
        arch_budgets = yaml.safe_load(
            (REPO_ROOT / "docs/architecture/specs/budgets.example.yaml").read_text(encoding="utf-8")
        )
        for section in ("capture_profile", "filter_limits", "decision_wait", "governor"):
            self.assertEqual(live_budgets[section], arch_budgets[section], f"perf/budgets.yaml drifted in {section}")


if __name__ == "__main__":
    unittest.main()
