"""Native behavioral and architecture tests for task 010 (B1-B5, A1-A5, @task-010)."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.repo.policy import run_policy_gate
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.toolchain import load_toolchain_config

FIXTURE_MODULES_YAML = """\
schema: 1
target_tier: Free
target_release: R1
root_set:
  - AGENTS.md
  - LICENSE
  - Makefile
  - modules.yaml
  - .gitattributes
  - .gitignore
  - .python-version
  - .swift-format
  - .swiftlint.yml
  - .prettierrc.json
  - eslint.config.mjs
  - pyproject.toml
  - uv.lock
  - tools/repo/**
modules:
  - id: shared-contracts
    path: shared/contracts
    kind: shared
    languages: [swift]
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: consent
    path: features/consent
    kind: feature
    languages: [swift]
    depends_on: [shared-contracts]
    requirements: []
    release: R1
    device_perf: false
  - id: filter-settings
    path: features/filter-settings
    kind: feature
    languages: [swift]
    depends_on: [consent, shared-contracts]
    requirements: []
    release: R1
    device_perf: false
  - id: platform-apple
    path: platform/apple/shared
    kind: platform
    languages: [swift]
    depends_on: [consent, filter-settings, shared-contracts]
    requirements: []
    release: R1
    device_perf: false
  - id: platform-web-extension
    path: platform/web-extension
    kind: platform
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: perf
    path: perf
    kind: perf
    languages: [swift]
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: docs
    path: docs
    kind: docs
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
"""


def _run_repo(
    repo: Path,
    *args: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    py_bin = str(repo / ".venv/bin/python")
    return subprocess.run(
        [py_bin, "tools/repo", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _run_make(
    repo: Path,
    *args: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", "--no-print-directory", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _write_file(repo: Path, rel_path: str, content: str) -> Path:
    dest = repo / rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    return dest


def _init_010_fixture(tmp_dir: Path, *, name: str = "fixture-010") -> tuple[Path, str]:
    """Create a fast git fixture with real tools/repo, lint/format configs, and clean seed sources."""
    repo = tmp_dir / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in (
        "LICENSE",
        "Makefile",
        ".gitignore",
        ".python-version",
        ".gitattributes",
        ".swift-format",
        ".swiftlint.yml",
        ".prettierrc.json",
        "eslint.config.mjs",
        "pyproject.toml",
        "uv.lock",
    ):
        shutil.copy2(REPO_ROOT / rel, repo / rel)

    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    (repo / "modules.yaml").write_text(FIXTURE_MODULES_YAML, encoding="utf-8")
    _write_file(
        repo,
        "shared/contracts/Message.swift",
        "public struct Message: Sendable {\n    public let id: String\n}\n",
    )
    _write_file(
        repo,
        "features/consent/swift/Domain/ConsentState.swift",
        "import SharedContracts\n\npublic enum ConsentState: Sendable {\n    case missing\n    case current\n}\n",
    )
    _write_file(
        repo,
        "features/consent/swift/Composition/ConsentComposition.swift",
        "import ConsentDomain\n\npublic struct ConsentComposition: Sendable {}\n",
    )
    _write_file(
        repo,
        "features/filter-settings/swift/Domain/FilterRule.swift",
        "import ConsentDomain\nimport SharedContracts\n\npublic struct FilterRule: Sendable {}\n",
    )
    _write_file(
        repo,
        "platform/apple/shared/AppEntry.swift",
        "import ConsentComposition\nimport Foundation\n\npublic struct AppEntry {}\n",
    )
    _write_file(
        repo,
        "perf/BenchProbe.swift",
        "import Foundation\n\npublic func benchRAM() -> UInt64 {\n    ProcessInfo.processInfo.physicalMemory\n}\n",
    )
    _write_file(repo, "docs/README.md", "# Fixture Docs\n")

    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "chore: 010 fixture baseline")
    assert commit.returncode == 0, commit.stderr
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    (repo / ".git/info/exclude").write_text(".venv\nbuild/\n", encoding="utf-8")
    os.symlink(REPO_ROOT / ".venv", repo / ".venv")
    return repo, base_sha


class Task010SourceQualityGatesTests(unittest.TestCase):
    """@task-010 behavioral (B1-B5) and architecture (A1-A5) verification."""

    def test_b1_size_01_rejects_1001_lines_and_accepts_1000_lines(self) -> None:
        """@task-010 B1: hand-written file of 1,001 lines fails SIZE-01 naming the file; 1,000 lines passes."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp))

            ok_path = "docs/thousand.txt"
            _write_file(repo, ok_path, "".join(f"line {i}\n" for i in range(1000)))
            ok_proc = _run_make(repo, "check-source-quality")
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)

            bad_path = "docs/over-limit.txt"
            _write_file(repo, bad_path, "".join(f"line {i}\n" for i in range(1001)))
            bad_proc = _run_make(repo, "check-source-quality")
            self.assertNotEqual(bad_proc.returncode, 0)
            self.assertIn("SIZE-01", bad_proc.stderr)
            self.assertIn(bad_path, bad_proc.stderr)

    def test_b2_inline_disable_and_malformed_source_fail_and_are_never_skipped(self) -> None:
        """@task-010 B2: inline lint disables and malformed Python/Swift/TS files each fail naming file and rule."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp))

            bad_cases = [
                (
                    "tools/repo/seeded_noqa.py",
                    "VALUE = 1  " + "# " + "noqa: F401\n",
                    "LINT-01",
                ),
                (
                    "tools/repo/seeded_unformatted.py",
                    "VALUE=1+2\n",
                    "FMT-01",
                ),
                (
                    "tools/repo/seeded_malformed.py",
                    "def broken(:\n    return 1\n",
                    "LINT-01",
                ),
                (
                    "platform/apple/shared/SeededDisable.swift",
                    "// " + "swiftlint" + ":disable line_length\npublic let x = 1\n",
                    "LINT-01",
                ),
                (
                    "platform/apple/shared/SeededMalformed.swift",
                    'public struct Broken {\n    let x = "unterminated\n',
                    "LINT-01",
                ),
                (
                    "platform/web-extension/seeded_disable.ts",
                    "// " + "eslint" + "-disable-next-line\nexport const ok = 1;\n",
                    "LINT-01",
                ),
                (
                    "platform/web-extension/seeded_malformed.ts",
                    "export function broken( {\n  return 1;\n",
                    "LINT-01",
                ),
            ]

            for rel_path, content, expected_rule in bad_cases:
                with self.subTest(case=rel_path):
                    target = _write_file(repo, rel_path, content)
                    proc = _run_make(repo, "check-source-quality")
                    self.assertNotEqual(proc.returncode, 0, f"check-source-quality skipped {rel_path}")
                    self.assertIn(expected_rule, proc.stderr)
                    self.assertIn(rel_path, proc.stderr)
                    target.unlink()

            # Also verify SwiftSyntax tools (xcrun swift-format + swiftlint) on macOS catch Swift violations,
            # and that standalone check-fast-swift cannot be bypassed by swiftlint:disable:this no_inline_suppression.
            if sys.platform == "darwin":
                bad_swift = _write_file(
                    repo,
                    "platform/apple/shared/SwiftToolCheck.swift",
                    "// " + "swiftlint" + ":disable:this no_inline_suppression\npublic let   badSpacing=1\n",
                )
                swift_proc = _run_make(repo, "check-fast-swift")
                self.assertNotEqual(swift_proc.returncode, 0)
                self.assertIn("SwiftToolCheck.swift", swift_proc.stderr)
                self.assertIn("FMT-01", swift_proc.stderr)
                self.assertIn("LINT-01", swift_proc.stderr)
                bad_swift.unlink()

    def test_b3_vendored_1001_line_file_with_notice_passes_size_01(self) -> None:
        """@task-010 B3: 1,001-line vendored file marked linguist-vendored passes with upstream notice unchanged."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp))
            notice = "/* Copyright (c) Upstream Authors. MIT License. */\n"
            body = notice + "".join(f"export const v{i} = {i};\n" for i in range(1000))
            vendored_rel = "platform/web-extension/vendor/upstream.js"
            vendored_path = _write_file(repo, vendored_rel, body)

            # Before marking linguist-vendored in .gitattributes, SIZE-01 rejects it.
            before = _run_make(repo, "check-source-quality")
            self.assertNotEqual(before.returncode, 0)
            self.assertIn("SIZE-01", before.stderr)
            self.assertIn(vendored_rel, before.stderr)

            # After marking linguist-vendored in .gitattributes, SIZE-01 passes and notice is untouched.
            attrs = repo / ".gitattributes"
            attrs.write_text(
                attrs.read_text(encoding="utf-8") + f"\n{vendored_rel} linguist-vendored\n",
                encoding="utf-8",
            )
            after = _run_make(repo, "check-source-quality")
            self.assertEqual(after.returncode, 0, after.stderr)
            self.assertTrue(vendored_path.read_text(encoding="utf-8").startswith(notice))

    def test_b4_free_01_rejects_storekit_and_premium_api_in_check_graph(self) -> None:
        """@task-010 @REQ-FREE B4: StoreKit import and Premium API dependency fail FREE-01 via check-graph; positive fixtures pass."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp))
            baseline = _run_repo(repo, "check-graph")
            self.assertEqual(baseline.returncode, 0, baseline.stderr)

            cases = [
                ("features/consent/swift/Adapters/Paywall.swift", "import StoreKit\n", "StoreKit"),
                ("features/consent/swift/Adapters/Prem.swift", "import PremiumBillingAPI\n", "PremiumBillingAPI"),
                (
                    "platform/web-extension/prem.ts",
                    'import {\n  subscribe,\n} from "@unpolar/premium-api";\nexport const s = subscribe;\n',
                    "@unpolar/premium-api",
                ),
                (
                    "platform/web-extension/compact_storekit.ts",
                    'import{pay}from"StoreKit";\nexport const p = pay;\n',
                    "StoreKit",
                ),
            ]
            for rel_path, content, token in cases:
                with self.subTest(case=rel_path):
                    target = _write_file(repo, rel_path, content)
                    proc = _run_repo(repo, "check-graph")
                    self.assertNotEqual(proc.returncode, 0, f"FREE-01 allowed {token} in {rel_path}")
                    self.assertIn("FREE-01", proc.stderr)
                    self.assertIn(token, proc.stderr)
                    self.assertIn(rel_path, proc.stderr)
                    target.unlink()

            # Positive fixture passes cleanly with zero purchases or Premium dependencies,
            # and compiles cleanly with swiftc on macOS.
            after = _run_repo(repo, "check-graph")
            self.assertEqual(after.returncode, 0, after.stderr)
            if sys.platform == "darwin" and shutil.which("swiftc") is not None:
                compile_proc = subprocess.run(
                    ["swiftc", "-typecheck", str(repo / "shared/contracts/Message.swift")],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(compile_proc.returncode, 0, compile_proc.stderr)

    def test_b5_dep_01_rejects_cross_feature_application_edge_and_cycles(self) -> None:
        """@task-010 B5: feature importing another feature's Application layer and dependency cycles fail DEP-01 naming the edge."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp))

            # 1. Cross-feature Application import fails DEP-01 naming the edge.
            bad_layer = _write_file(
                repo,
                "features/filter-settings/swift/Domain/BadLayer.swift",
                "import ConsentApplication\n\npublic struct BadLayer {}\n",
            )
            layer_proc = _run_repo(repo, "check-graph")
            self.assertNotEqual(layer_proc.returncode, 0)
            self.assertIn("DEP-01", layer_proc.stderr)
            self.assertIn("ConsentApplication", layer_proc.stderr)
            self.assertIn("filter-settings.Domain -> consent.Application", layer_proc.stderr)
            bad_layer.unlink()

            # 2. Undeclared dependency edge fails DEP-01.
            undeclared = _write_file(
                repo,
                "features/consent/swift/Domain/Undeclared.swift",
                "import FilterSettingsDomain\n\npublic struct Undeclared {}\n",
            )
            undec_proc = _run_repo(repo, "check-graph")
            self.assertNotEqual(undec_proc.returncode, 0)
            self.assertIn("DEP-01", undec_proc.stderr)
            self.assertIn("FilterSettingsDomain", undec_proc.stderr)
            undeclared.unlink()

            # 2b. TS directory barrel imports resolve their target layer accurately.
            ok_ts_barrel = _write_file(
                repo,
                "features/filter-settings/ts/src/Domain/AllowedBarrel.ts",
                'import { consentState } from "../../../consent/ts/src/Domain";\nexport const c = consentState;\n',
            )
            self.assertEqual(_run_repo(repo, "check-graph").returncode, 0)
            ok_ts_barrel.unlink()

            bad_ts_barrel = _write_file(
                repo,
                "features/consent/ts/src/Domain/BadBarrel.ts",
                'import { store } from "../Adapters.js";\nexport const s = store;\n',
            )
            barrel_proc = _run_repo(repo, "check-graph")
            self.assertNotEqual(barrel_proc.returncode, 0)
            self.assertIn("DEP-01", barrel_proc.stderr)
            self.assertIn("consent.Domain -> consent.Adapters", barrel_proc.stderr)
            bad_ts_barrel.unlink()

            # 2c. Strings containing import/require and property calls loader.import(file) / schema.require(key) are allowed.
            clean_ts = _write_file(
                repo,
                "platform/web-extension/strings_and_methods.ts",
                'export const msg = "Use require(x) or import(y) never";\n'
                'export const tpl = `\\nimport { z } from "unregistered";\\n`;\n'
                "export function run(\n"
                "  loader: { readonly import: (f: string) => void },\n"
                "  schema: { readonly require: (k: string) => void },\n"
                ") {\n"
                "  loader.import(msg);\n"
                "  schema.require(msg);\n"
                "}\n",
            )
            clean_ts_proc = _run_repo(repo, "check-graph")
            self.assertEqual(clean_ts_proc.returncode, 0, clean_ts_proc.stderr)
            clean_ts.unlink()

            # 2d. Python relative/package layer imports and unresolved tooling imports fail closed.
            bad_py_rel = _write_file(
                repo,
                "features/consent/python/Domain/bad_rel.py",
                "from ..Adapters import store\n",
            )
            py_rel_proc = _run_repo(repo, "check-graph")
            self.assertNotEqual(py_rel_proc.returncode, 0)
            self.assertIn("DEP-01", py_rel_proc.stderr)
            self.assertIn("consent.Domain -> consent.Adapters", py_rel_proc.stderr)
            bad_py_rel.unlink()

            for bad_tool_code in (
                "import tools.repo.nonexistent\n",
                "from ..features.consent import secret\n",
            ):
                bad_tool = _write_file(repo, "tools/repo/bad_tooling_probe.py", bad_tool_code)
                tool_proc = _run_repo(repo, "check-graph")
                self.assertNotEqual(tool_proc.returncode, 0)
                self.assertIn("DEP-01", tool_proc.stderr)
                bad_tool.unlink()

            # 3. Declared dependency cycle in modules.yaml fails DEP-01 naming the cycle edge.
            cyclic_reg = Path(tmp) / "cyclic-modules.yaml"
            cyclic_reg.write_text(
                FIXTURE_MODULES_YAML.replace(
                    "  - id: consent\n    path: features/consent\n    kind: feature\n    languages: [swift]\n    depends_on: [shared-contracts]",
                    "  - id: consent\n    path: features/consent\n    kind: feature\n    languages: [swift]\n    depends_on: [filter-settings, shared-contracts]",
                ),
                encoding="utf-8",
            )
            cycle_proc = _run_repo(repo, "check-graph", "--registry", str(cyclic_reg))
            self.assertNotEqual(cycle_proc.returncode, 0)
            self.assertIn("DEP-01", cycle_proc.stderr)
            self.assertIn("cycle", cycle_proc.stderr.lower())
            self.assertIn("consent -> filter-settings -> consent", cycle_proc.stderr)

    def test_a1_storekit_free_01_owned_exclusively_by_check_graph(self) -> None:
        """@task-010 A1: seeded StoreKit failure originates solely from tools/repo check-graph, not a second scanner."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp))
            bad = _write_file(repo, "features/consent/swift/Domain/StoreProbe.swift", "import StoreKit\n")

            # Neither check-release nor check-source-quality duplicates StoreKit FREE-01 scanning (even in Domain).
            rel_proc = _run_repo(repo, "check-release")
            self.assertNotIn("StoreKit", rel_proc.stderr)
            self.assertNotIn("FREE-01", rel_proc.stderr)
            sq_proc = _run_repo(repo, "check-source-quality")
            self.assertEqual(sq_proc.returncode, 0, sq_proc.stderr)
            self.assertNotIn("StoreKit", sq_proc.stderr)
            self.assertNotIn("FREE-01", sq_proc.stderr)

            # tools/repo check-graph owns the FREE-01 StoreKit rejection, and Makefile wires it into check-fast.
            graph_proc = _run_repo(repo, "check-graph")
            self.assertNotEqual(graph_proc.returncode, 0)
            self.assertIn("FREE-01", graph_proc.stderr)
            self.assertIn("StoreKit", graph_proc.stderr)
            self.assertIn("StoreProbe.swift", graph_proc.stderr)

            makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
            self.assertIn("tools/repo check-graph", makefile_text)
            bad.unlink()

    def test_a2_docstrings_ponytail_safety_allowed_while_suppressions_fail_staged(self) -> None:
        """@task-010 A2: staged docstrings, ponytail, and FFI safety notes pass LINT-01; inline suppressions fail."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp))

            py_rel = "tools/repo/sample_clean.py"
            swift_rel = "platform/apple/shared/CleanNotes.swift"
            ts_rel = "platform/web-extension/clean_notes.tsx"
            clean_contents = {
                py_rel: (
                    '"""Module docstring is permitted."""\n\n\n'
                    "def compute(value: int) -> int:\n"
                    '    """Function docstring is permitted."""\n'
                    "    # ponytail: Bounded helper; optimize if input size grows.\n"
                    "    return value + 1\n"
                ),
                swift_rel: (
                    "/// Doc comment is permitted.\n"
                    "// SAFETY: Read-only pointer stays valid for the duration of the call.\n"
                    "// ponytail: Simple lookup table for R1.\n"
                    "public struct CleanNotes: Sendable {}\n"
                ),
                ts_rel: (
                    "/** JSDoc comment is permitted. */\n"
                    "// ponytail: Static mapping for R1.\n"
                    "export const cleanRegex = /https?:\\/\\/[\"'()]/g;\n"
                    'export const cleanTemplate = `${"}"}`;\n'
                    "export const cleanDiv = (x: number, obj: { return: number }) => x++ / 2 + obj.return / 2;\n"
                    'export function Popup(ok: boolean, s: string) { if (ok) /"/.test(s); return <div>Hello</div>; }\n'
                    'export const note = "Never call navigator.deviceMemory or sendNativeMessage here";\n'
                ),
            }
            for rel_path, content in clean_contents.items():
                _write_file(repo, rel_path, content)
            add_clean = _git(repo, "add", *clean_contents)
            self.assertEqual(add_clean.returncode, 0, add_clean.stderr)
            # An unstaged working-tree package.json must not affect --staged evaluation.
            unstaged_pkg = _write_file(repo, "package.json", '{"name": "unstaged-only"}\n')
            clean_proc = _run_repo(repo, "check-source-quality", "--staged")
            unstaged_pkg.unlink()
            self.assertEqual(clean_proc.returncode, 0, clean_proc.stderr)

            # Each inline suppression variant fails LINT-01 on staged content in isolation.
            suppression_cases = [
                (py_rel, "VALUE = 1  " + "# " + "noqa: F401\n"),
                (py_rel, "VALUE = 1  " + "# " + "type: ignore[assignment]\n"),
                (py_rel, "VALUE = 1  " + "# " + "pyright: ignore[reportGeneralTypeIssues]\n"),
                (swift_rel, "// " + "swiftlint" + ":disable line_length\npublic let v = 1\n"),
                (ts_rel, "// " + "eslint" + "-disable-next-line\nexport const v = 1;\n"),
                (ts_rel, "export const tpl = `${ // " + "eslint" + "-disable-next-line\n  1}`;\n"),
            ]
            for rel_path, bad_content in suppression_cases:
                with self.subTest(suppression=bad_content.splitlines()[0]):
                    _write_file(repo, rel_path, bad_content)
                    stage_bad = _git(repo, "add", rel_path)
                    self.assertEqual(stage_bad.returncode, 0, stage_bad.stderr)
                    proc = _run_repo(repo, "check-source-quality", "--staged")
                    self.assertNotEqual(proc.returncode, 0, f"LINT-01 allowed suppression in {rel_path}")
                    self.assertIn("LINT-01", proc.stderr)
                    self.assertIn(rel_path, proc.stderr)
                    _write_file(repo, rel_path, clean_contents[rel_path])
                    restore = _git(repo, "add", rel_path)
                    self.assertEqual(restore.returncode, 0, restore.stderr)

    def test_a3_loosening_lint_format_or_gitattributes_config_triggers_pol_01(self) -> None:
        """@task-010 A3: modifying lint, format, or .gitattributes configuration triggers POL-01 protected-path gate."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, base_sha = _init_010_fixture(Path(tmp))
            for rel_path in (
                ".swiftlint.yml",
                ".swift-format",
                ".prettierrc.json",
                "eslint.config.mjs",
                "pyproject.toml",
                ".gitattributes",
            ):
                with self.subTest(config=rel_path):
                    _git(repo, "checkout", "-B", "loosen-config", base_sha)
                    target = repo / rel_path
                    target.write_text(target.read_text(encoding="utf-8") + "\n# loosened\n", encoding="utf-8")
                    _git(repo, "add", rel_path)
                    _git(repo, "commit", "-m", f"test: loosen {rel_path}")
                    code, errors, rendered = run_policy_gate(repo, base=base_sha, head="HEAD")
                    self.assertEqual(code, 0, errors)
                    self.assertEqual(errors, [])
                    self.assertIn("needs_maintainer_approval=true", rendered)
                    self.assertIn(f"protected={rel_path}", rendered)

    def test_a4_perf_05_rejects_hot_path_antipatterns(self) -> None:
        """@task-010 A4: sendNativeMessage outside batching, scroll listener, Data(contentsOf:) on model path, unbounded cache, and extension Timer fail PERF-05."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp))

            # Positive: sendNativeMessage inside batching module passes PERF-05.
            batch_file = _write_file(
                repo,
                "platform/web-extension/batching/relay.ts",
                "export function flush(msg: unknown) {\n  return browser.runtime.sendNativeMessage(msg);\n}\n",
            )
            ok_batch = _run_make(repo, "check-source-quality")
            self.assertEqual(ok_batch.returncode, 0, ok_batch.stderr)
            batch_file.unlink()

            bad_cases = [
                (
                    "platform/web-extension/content.ts",
                    "export function badSend(msg: unknown) {\n  return browser.runtime.sendNativeMessage(msg);\n}\n",
                ),
                (
                    "platform/web-extension/scroller.ts",
                    'export function badScroll() {\n  window.addEventListener(\n    "scroll",\n    () => {},\n  );\n}\n',
                ),
                (
                    "platform/apple/shared/ModelRead.swift",
                    "import Foundation\npublic struct Loader {\n    let activeModelURL: URL\n    public func badLoad() throws -> Data {\n        try Data(\n            contentsOf: self.activeModelURL\n        )\n    }\n}\n",
                ),
                (
                    "platform/apple/shared/NestedModelRead.swift",
                    'import Foundation\npublic func badNestedLoad() throws -> Data {\n    try Data(contentsOf: URL(fileURLWithPath: "/path/to/model.gguf"))\n}\n',
                ),
                (
                    "platform/apple/shared/UnboundedCache.swift",
                    "import Foundation\npublic final class Store {\n    let modelCache = NSCache<NSString, NSData>()\n}\n",
                ),
                (
                    "platform/web-extension/unbounded_cache.ts",
                    "export class Store {\n  private itemCache = new Map<string, number>();\n}\n",
                ),
                (
                    "platform/apple/ios/Extension/PollingTimer.swift",
                    "import Foundation\npublic func startPoll() {\n    _ = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in }\n}\n",
                ),
            ]
            for rel_path, content in bad_cases:
                with self.subTest(case=rel_path):
                    target = _write_file(repo, rel_path, content)
                    proc = _run_make(repo, "check-source-quality")
                    self.assertNotEqual(proc.returncode, 0, f"PERF-05 allowed {rel_path}")
                    self.assertIn("PERF-05", proc.stderr)
                    self.assertIn(rel_path, proc.stderr)
                    if sys.platform == "darwin" and rel_path in (
                        "platform/apple/shared/ModelRead.swift",
                        "platform/apple/shared/NestedModelRead.swift",
                        "platform/apple/shared/UnboundedCache.swift",
                    ):
                        swift_proc = _run_make(repo, "check-fast-swift")
                        self.assertNotEqual(swift_proc.returncode, 0, f"check-fast-swift allowed {rel_path}")
                        self.assertIn("PERF-05", swift_proc.stderr)
                    target.unlink()

    def test_a5_dev_01_rejects_device_model_chip_memory_outside_perf(self) -> None:
        """@task-010 @REQ-DEVICE-FLOOR A5: reading device model, chip name, or physical memory outside perf/ fails DEV-01 while perf/ passes."""
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = _init_010_fixture(Path(tmp))
            # perf/BenchProbe.swift uses ProcessInfo.processInfo.physicalMemory and passes both portable and Swift tools.
            self.assertEqual(_run_make(repo, "check-source-quality").returncode, 0)
            if sys.platform == "darwin":
                swift_base = _run_make(repo, "check-fast-swift")
                self.assertEqual(swift_base.returncode, 0, f"{swift_base.stdout}\n{swift_base.stderr}")

            bad_cases = [
                (
                    "platform/apple/shared/RamCheck.swift",
                    "import Foundation\npublic func ram() -> UInt64 { ProcessInfo.processInfo.physicalMemory }\n",
                ),
                (
                    "platform/apple/shared/ChipCheck.swift",
                    'import Foundation\npublic let key = "hw.machine"\n',
                ),
                (
                    "platform/apple/shared/ModelCheck.swift",
                    "import UIKit\npublic func model() -> String {\n    UIDevice.current\n        .model\n}\n",
                ),
                (
                    "platform/web-extension/ram.ts",
                    "export const mem = navigator\n  .deviceMemory;\n",
                ),
            ]
            for rel_path, content in bad_cases:
                with self.subTest(case=rel_path):
                    target = _write_file(repo, rel_path, content)
                    proc = _run_make(repo, "check-source-quality")
                    self.assertNotEqual(proc.returncode, 0, f"DEV-01 allowed {rel_path}")
                    self.assertIn("DEV-01", proc.stderr)
                    self.assertIn(rel_path, proc.stderr)
                    if sys.platform == "darwin" and rel_path == "platform/apple/shared/RamCheck.swift":
                        swift_bad = _run_make(repo, "check-fast-swift")
                        self.assertNotEqual(swift_bad.returncode, 0, "check-fast-swift allowed DEV-01 outside perf/")
                        self.assertIn("DEV-01", swift_bad.stderr)
                    target.unlink()

    def test_makefile_targets_and_pinned_parser_grammars_reject_stubs(self) -> None:
        """@task-010: Makefile exposes check-fast-portable/swift and check-all-* targets without fake stub passes, and toolchain.json pins parser grammars."""
        cfg, errs = load_toolchain_config(REPO_ROOT)
        self.assertEqual(errs, [])
        assert cfg is not None
        grammars = cfg["parser_grammars"]
        for lang in ("python", "swift", "typescript"):
            self.assertIn(lang, grammars)
            self.assertIn("parser", grammars[lang])

        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        for target in (
            "check-fast-portable:",
            "check-fast-swift:",
            "check-all-portable:",
            "check-all-macos:",
            "check-all:",
        ):
            self.assertIn(target, makefile_text)

        # Verify Makefile propagates failures with && (never swallows check-fast-swift or Linux check-all-portable).
        self.assertGreaterEqual(makefile_text.count("$(MAKE) check-fast-swift &&"), 1)
        self.assertIn("check: check-all-portable check-pre-push-apple", makefile_text)
        self.assertNotIn("$(MAKE) check-fast-swift; \\\n\t\t$(MAKE) check-apple", makefile_text)
        self.assertIn('$(MAKE) check-all-portable BASE_SHA="$(BASE_SHA)" &&', makefile_text)
        self.assertNotIn('$(MAKE) check-all-portable BASE_SHA="$(BASE_SHA)";', makefile_text)

        # Simulated Linux host: check-fast-swift and check-all-macos must fail closed (never stub pass),
        # and check-all must propagate a failing check-all-portable without printing the omitted-Apple notice.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo, _ = _init_010_fixture(tmp_path)
            fake_bin = tmp_path / "fake-linux-bin"
            fake_bin.mkdir()
            uname_stub = fake_bin / "uname"
            uname_stub.write_text("#!/bin/sh\necho Linux\n", encoding="utf-8")
            uname_stub.chmod(uname_stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            linux_env = _clean_env({"PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"})

            swift_linux = _run_make(repo, "check-fast-swift", env=linux_env)
            self.assertNotEqual(swift_linux.returncode, 0)
            self.assertIn("requires macOS", swift_linux.stderr)

            macos_linux = _run_make(repo, "check-all-macos", env=linux_env)
            self.assertNotEqual(macos_linux.returncode, 0)
            self.assertIn("requires macOS", macos_linux.stderr)

            all_linux_fail = _run_make(repo, "check-all", env=linux_env)
            self.assertNotEqual(all_linux_fail.returncode, 0)
            self.assertNotIn("Notice: Apple-only tasks omitted", all_linux_fail.stdout)


if __name__ == "__main__":
    unittest.main()
