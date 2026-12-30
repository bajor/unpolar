"""Native behavioral and architecture tests for P03e (B1-B2, A1, @task-P03e)."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.repo.architecture_sync import compute_tree_sha256
from tools.repo.policy import load_verification_skill_patterns, match_protected_paths
from tools.repo.skills_sync import (
    check_skill_links,
    check_skills,
    is_executable_file,
    load_skills_lock,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

SKILL_REL_DIR = ".agents/skills/verify-r1-boundaries"
SKILL_MD_REL = f"{SKILL_REL_DIR}/SKILL.md"
SCRIPT_PATH = REPO_ROOT / SKILL_REL_DIR / "scripts/verify_r1_boundaries.py"

PROJECT_YML_APPEX_FORMS: tuple[tuple[str, str], ...] = (
    (
        "block-after-type",
        (
            "targets:\n  UnpolarSafariExtension:\n    type: app-extension\n"
            "    sources:\n      - features/content-filtering/Handler\n"
        ),
    ),
    (
        "inline-list",
        (
            "targets:\n  UnpolarSafariExtension:\n    type: app-extension\n"
            "    sources: [features/content-filtering/Handler]\n"
        ),
    ),
    (
        "scalar",
        (
            "targets:\n  UnpolarSafariExtension:\n    type: app-extension\n"
            "    sources: features/content-filtering/Handler\n"
        ),
    ),
    (
        "sources-before-type",
        (
            "targets:\n  UnpolarSafariExtension:\n    sources:\n"
            "      - path: features/content-filtering/Handler\n    type: app-extension\n"
        ),
    ),
    (
        "dot-slash-inline",
        (
            "targets:\n  UnpolarSafariExtension:\n    type: app-extension\n"
            "    sources: [./features/content-filtering/Handler]\n"
        ),
    ),
    (
        "four-space-indent",
        (
            "targets:\n    UnpolarSafariExtension:\n        type: app-extension\n"
            "        sources:\n            - features/content-filtering/Handler\n"
        ),
    ),
)

PROJECT_YML_UNPARSED_APPEX_FORMS: tuple[tuple[str, str], ...] = (
    ("missing-sources", "targets:\n  UnpolarSafariExtension:\n    type: app-extension\n"),
    (
        "flow-map-item",
        (
            "targets:\n  UnpolarSafariExtension:\n    type: app-extension\n"
            "    sources:\n      - {path: features/content-filtering/Handler}\n"
        ),
    ),
    (
        "multiline-flow-list",
        (
            "targets:\n  UnpolarSafariExtension:\n    type: app-extension\n"
            "    sources: [features/content-filtering/Handler,\n      platform/apple/ios/Shared]\n"
        ),
    ),
    (
        "flow-mapping-target",
        "targets:\n  UnpolarSafariExtension: {type: app-extension, sources: [features/content-filtering/Handler]}\n",
    ),
)


def _init_git_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.name", "Fixture User")
    _git(path, "config", "user.email", "fixture@unpolar.invalid")


def _commit_all(repo: Path, message: str) -> str:
    add = _git(repo, "add", "-A")
    assert add.returncode == 0, add.stderr
    commit = _git(repo, "commit", "-m", message)
    assert commit.returncode == 0, commit.stderr
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _write_arch_lock_fixture(repo: Path) -> None:
    arch_dir = repo / "docs/architecture"
    arch_dir.mkdir(parents=True, exist_ok=True)
    sample = arch_dir / "01-overview.md"
    sample.write_text("# Overview\n", encoding="utf-8")
    file_sha = hashlib.sha256(sample.read_bytes()).hexdigest()
    files_map = {"01-overview.md": file_sha}
    lock = {
        "schema_version": 1,
        "repository": "https://github.com/bajor/unpolar-architecture.git",
        "commit": "a" * 40,
        "source_dir": "docs",
        "target_dir": "docs/architecture",
        "file_count": 1,
        "tree_sha256": compute_tree_sha256(files_map),
        "upstream_external_targets": [],
        "files": [{"path": "01-overview.md", "sha256": file_sha}],
    }
    (repo / "architecture.lock.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")


def _create_product_fixture(tmp_dir: Path) -> Path:
    """Create a minimal disposable github.com/bajor/unpolar fixture repo."""
    repo = tmp_dir / "unpolar-fixture"
    _init_git_repo(repo)
    shutil.copy2(REPO_ROOT / "modules.yaml", repo / "modules.yaml")
    _write_arch_lock_fixture(repo)
    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    _commit_all(repo, "chore: init product fixture")
    return repo


def _run_verifier(
    command: str,
    *,
    repo_root: Path,
    evidence_dir: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    cmd = [
        sys.executable,
        str(SCRIPT_PATH),
        command,
        "--repo-root",
        str(repo_root),
    ]
    if evidence_dir is not None:
        cmd.extend(["--evidence-dir", str(evidence_dir)])
    return subprocess.run(cmd, cwd=repo_root, capture_output=True, text=True, env=_clean_env(), check=False)


def _write_fixture_file(repo: Path, rel_path: str, content: str) -> None:
    target = repo / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


class P03eR1BoundarySkillTests(unittest.TestCase):
    """@task-P03e behavioral (B1-B2), architecture (A1), and core invariant tests."""

    def test_b1_clean_pre_008_repo_passes_with_evidence(self) -> None:
        """@task-P03e B1: Given clean pre-008/018 R1 tree with valid arch lock, all exits 0, PASS, and writes evidence."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path)
            evidence_dir = tmp_path / "proof"

            res = _run_verifier("all", repo_root=repo, evidence_dir=evidence_dir)
            self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
            self.assertIn("not-yet-initialized", res.stdout)
            self.assertIn("[arch-lock] OK (errors=0)", res.stdout)
            self.assertIn("Overall: PASS (total_errors=0)", res.stdout)
            report = json.loads((evidence_dir / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["total_errors"], 0)
            self.assertTrue((evidence_dir / "summary.md").is_file())

    def test_b2_cloudkit_import_fails(self) -> None:
        """@task-P03e B2: Given import CloudKit in first-party Swift code, all exits non-zero naming file and rule."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(repo, "features/consent/Sync.swift", "import CloudKit\n")

            res = _run_verifier("all", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("features/consent/Sync.swift", res.stdout)
            self.assertIn("CloudKit", res.stdout)

    def test_b2_optional_host_permissions_fails(self) -> None:
        """@task-P03e B2: Given invalid optional_host_permissions in manifest.json (deviating from ADR-0098 exact ['https://*/*']), all exits non-zero naming file and rule."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            manifest = '{"manifest_version": 3, "optional_host_permissions": ["http://*/*"]}\n'
            _write_fixture_file(repo, "platform/web-extension/manifest.json", manifest)

            res = _run_verifier("all", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("platform/web-extension/manifest.json", res.stdout)
            self.assertIn("optional_host_permissions", res.stdout)

    def test_b2_local_sites_plugin_manifest_fails(self) -> None:
        """@task-P03e B2: Given a forbidden local features/content-filtering/sites/ manifest, all exits non-zero."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(repo, "features/content-filtering/sites/x/plugin.json", '{"id": "x"}\n')

            res = _run_verifier("all", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("features/content-filtering/sites/x/plugin.json", res.stdout)
            self.assertIn("ADR-0068", res.stdout)

    def test_b2_local_sites_plugin_symlink_fails(self) -> None:
        """@task-P03e B2 regression: Given a symlink under features/content-filtering/sites/, r1-scope exits non-zero."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _create_product_fixture(tmp_path)
            external_plugin = tmp_path / "external-x"
            external_plugin.mkdir()
            (external_plugin / "plugin.json").write_text('{"id": "x"}\n', encoding="utf-8")
            sites_dir = repo / "features/content-filtering/sites"
            sites_dir.mkdir(parents=True, exist_ok=True)
            os.symlink(external_plugin, sites_dir / "x")

            res = _run_verifier("r1-scope", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("features/content-filtering/sites/x", res.stdout)
            self.assertIn("ADR-0068", res.stdout)

    def test_b2_entire_sites_pin_fails(self) -> None:
        """@task-P03e B2: Given an entire:// @unpolar/sites pin in package.json, all exits non-zero naming file and rule."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            pkg = '{"dependencies": {"@unpolar/sites": "entire://bajor/unpolar-sites#v1.0.0"}}\n'
            _write_fixture_file(repo, "package.json", pkg)

            res = _run_verifier("all", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("package.json", res.stdout)
            self.assertIn("entire://", res.stdout)

    def test_b2_metrickit_in_appex_fails(self) -> None:
        """@task-P03e B2: Given MetricKit inside an .appex fixture, all exits non-zero naming file and rule."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "platform/apple/ios/UnpolarExtension.appex/Handler.swift",
                "import MetricKit\n",
            )

            res = _run_verifier("all", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("UnpolarExtension.appex/Handler.swift", res.stdout)
            self.assertIn("MetricKit", res.stdout)

    def test_r1_scope_metrickit_in_extension_source_dir_fails(self) -> None:
        """@task-P03e Deliver #1 regression: MetricKit under platform/apple/ios/UnpolarExtension/ (real source layout) fails."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "platform/apple/ios/UnpolarExtension/RevisionStore.swift",
                "import MetricKit\n",
            )

            res = _run_verifier("r1-scope", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("platform/apple/ios/UnpolarExtension/RevisionStore.swift", res.stdout)
            self.assertIn("MetricKit", res.stdout)

    def test_r1_scope_metrickit_in_project_yml_app_extension_source_fails(self) -> None:
        """@task-P03e Deliver #1 regression: MetricKit in project.yml app-extension sources fails across YAML forms."""
        for label, project_yml in PROJECT_YML_APPEX_FORMS:
            with self.subTest(form=label), tempfile.TemporaryDirectory() as tmp:
                repo = _create_product_fixture(Path(tmp))
                _write_fixture_file(repo, "project.yml", project_yml)
                _write_fixture_file(
                    repo,
                    "features/content-filtering/Handler/Metrics.swift",
                    "import MetricKit\n",
                )
                res = _run_verifier("r1-scope", repo_root=repo)
                self.assertNotEqual(res.returncode, 0, res.stdout)
                self.assertIn("features/content-filtering/Handler/Metrics.swift", res.stdout)
                self.assertIn("MetricKit", res.stdout)

    def test_r1_scope_project_yml_unparsed_app_extension_fails_closed(self) -> None:
        """@task-P03e Deliver #1 regression: unparsed project.yml app-extension forms fail closed instead of fail-open."""
        for label, project_yml in PROJECT_YML_UNPARSED_APPEX_FORMS:
            with self.subTest(form=label), tempfile.TemporaryDirectory() as tmp:
                repo = _create_product_fixture(Path(tmp))
                _write_fixture_file(repo, "project.yml", project_yml)
                res = _run_verifier("r1-scope", repo_root=repo)
                self.assertNotEqual(res.returncode, 0, res.stdout)
                self.assertIn("unparsed app-extension target 'UnpolarSafariExtension'", res.stdout)

    def test_r1_scope_project_yml_excludes_not_treated_as_appex_sources(self) -> None:
        """@task-P03e Deliver #1 regression: nested excludes: under app-extension sources are not scanned as appex."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "project.yml",
                (
                    "targets:\n  UnpolarSafariExtension:\n    type: app-extension\n"
                    "    sources:\n      - path: features/content-filtering/Handler\n"
                    "        excludes:\n          - platform/apple/ios/UnpolarApp\n"
                ),
            )
            _write_fixture_file(
                repo,
                "platform/apple/ios/UnpolarApp/Metrics.swift",
                "import MetricKit\n",
            )
            ok = _run_verifier("r1-scope", repo_root=repo)
            self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_r1_scope_metrickit_allowed_in_containing_app_extension_named_files(self) -> None:
        """@task-P03e Deliver #1 regression: containing-app MetricKit files named Extension* or under Extensions/ pass."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "platform/apple/ios/UnpolarApp/ExtensionMemoryDiagnostics.swift",
                "import MetricKit\n",
            )
            _write_fixture_file(
                repo,
                "platform/apple/macos/UnpolarApp/Extensions/MXMetricManager+Subscribe.swift",
                "import MetricKit\n",
            )
            ok = _run_verifier("r1-scope", repo_root=repo)
            self.assertEqual(ok.returncode, 0, ok.stdout)

            _write_fixture_file(
                repo,
                "project.yml",
                (
                    "targets:\n  UnpolarApp:\n    type: application\n"
                    "    sources: [platform/apple/ios/UnpolarApp]\n"
                    "  UnpolarSafariExtension:\n    type: app-extension\n"
                    "    sources: [platform/apple/ios/UnpolarExtension]\n"
                ),
            )
            ok_with_yml = _run_verifier("r1-scope", repo_root=repo)
            self.assertEqual(ok_with_yml.returncode, 0, ok_with_yml.stdout)

    def test_r1_scope_sqlite_wal_in_extension_source_fails(self) -> None:
        """@task-P03e Deliver #1: Given SQLITE_OPEN_WAL in an extension source file, r1-scope exits non-zero."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "platform/apple/ios/UnpolarExtension/RevisionStore.swift",
                "let flags = SQLITE_OPEN_WAL\n",
            )

            res = _run_verifier("r1-scope", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("platform/apple/ios/UnpolarExtension/RevisionStore.swift", res.stdout)
            self.assertIn("SQLITE_OPEN_WAL", res.stdout)

    def test_r1_scope_rejects_remaining_r2_constructs(self) -> None:
        """@task-P03e Deliver #1: CKContainer, StoreKit, NLTagger, <all_urls>, and App-Prefs: each fail r1-scope."""
        cases: tuple[tuple[str, str, str], ...] = (
            ("features/consent/Cloud.swift", "let c = CKContainer.default()\n", "CKContainer"),
            ("features/consent/Pay.swift", "import StoreKit\n", "StoreKit"),
            ("features/content-filtering/Tag.swift", "let t = NLTagger(tagSchemes: [])\n", "NLTagger"),
            ("platform/web-extension/manifest.json", '{"host_permissions": ["<all_urls>"]}\n', "<all_urls>"),
            ("platform/apple/ios/Prefs.swift", 'let url = "App-Prefs:root=Safari"\n', "App-Prefs:"),
        )
        for rel_path, content, token in cases:
            with self.subTest(token=token), tempfile.TemporaryDirectory() as tmp:
                repo = _create_product_fixture(Path(tmp))
                _write_fixture_file(repo, rel_path, content)
                res = _run_verifier("r1-scope", repo_root=repo)
                self.assertNotEqual(res.returncode, 0, res.stdout)
                self.assertIn(rel_path, res.stdout)
                self.assertIn(token, res.stdout)

    def test_b2_direct_architecture_doc_edit_fails(self) -> None:
        """@task-P03e B2: Given a direct hand edit inside docs/architecture/, all exits non-zero naming the file."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            doc = repo / "docs/architecture/01-overview.md"
            doc.write_text("# Overview\nDirect hand edit.\n", encoding="utf-8")

            res = _run_verifier("all", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("docs/architecture/01-overview.md", res.stdout)
            self.assertIn("ARCH-LOCK", res.stdout)

    def test_b2_python_type_ignore_comment_fails(self) -> None:
        """@task-P03e B2: Given a real # type: ignore comment in Python code, all exits non-zero naming file and LINT-01."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            suppression = "# type: " + "ignore"
            _write_fixture_file(repo, "tools/repo/sample.py", f"x: int = 'bad'  {suppression}\n")

            res = _run_verifier("all", repo_root=repo)
            self.assertNotEqual(res.returncode, 0, res.stdout)
            self.assertIn("Overall: FAIL", res.stdout)
            self.assertIn("tools/repo/sample.py", res.stdout)
            self.assertIn("LINT-01", res.stdout)

    def test_guards_filter_01_allows_comparison_inside_filter_gate_covers(self) -> None:
        """@task-P03e Deliver #1: FILTER-01 allows probability vs threshold inside FilterGate.covers."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "features/content-filtering/FilterGate.swift",
                "struct FilterGate {\n    static func covers(probability: Double, threshold: Double) -> Bool {\n"
                "        return probability > threshold\n    }\n}\n",
            )
            ok = _run_verifier("guards", repo_root=repo)
            self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_guards_filter_01_rejects_comparison_outside_filter_gate_covers(self) -> None:
        """@task-P03e Deliver #1: FILTER-01 rejects probability vs threshold outside FilterGate.covers."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "features/content-filtering/Evaluator.swift",
                "func shouldHide(probability: Double, threshold: Double) -> Bool {\n"
                "    return probability >= threshold\n}\n",
            )
            fail = _run_verifier("guards", repo_root=repo)
            self.assertNotEqual(fail.returncode, 0, fail.stdout)
            self.assertIn("FILTER-01", fail.stdout)
            self.assertIn("features/content-filtering/Evaluator.swift", fail.stdout)

    def test_guards_filter_01_ignores_typescript_arrow_function(self) -> None:
        """@task-P03e Deliver #1 regression: FILTER-01 does not treat TypeScript => arrow as a > comparison."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "platform/web-extension/helper.ts",
                "export const keep = (probs: number[], threshold: number) => probs.length;\n",
            )
            ok = _run_verifier("guards", repo_root=repo)
            self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_guards_filter_01_ignores_generic_type_signatures(self) -> None:
        """@task-P03e Deliver #1 regression: FILTER-01 does not treat generic <Type> angle brackets as comparisons."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "platform/web-extension/schedule.ts",
                "export function schedule(probs: ReadonlyArray<number>, threshold: number): void {}\n",
            )
            _write_fixture_file(
                repo,
                "features/content-filtering/swift/Application/Ranker.swift",
                "func rank<T>(probabilities: Array<Float>, threshold: Float) {}\n",
            )
            ok = _run_verifier("guards", repo_root=repo)
            self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_guards_dev_01_allows_inspection_inside_perf_dir(self) -> None:
        """@task-P03e Deliver #1: DEV-01 allows physical memory probing under perf/."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "perf/Probe.swift",
                "let ram = ProcessInfo.processInfo.physicalMemory\n",
            )
            ok = _run_verifier("guards", repo_root=repo)
            self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_guards_dev_01_rejects_inspection_outside_perf_dir(self) -> None:
        """@task-P03e Deliver #1: DEV-01 rejects physical memory probing outside perf/."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "platform/apple/ios/DeviceCheck.swift",
                "let ram = ProcessInfo.processInfo.physicalMemory\n",
            )
            fail = _run_verifier("guards", repo_root=repo)
            self.assertNotEqual(fail.returncode, 0, fail.stdout)
            self.assertIn("DEV-01", fail.stdout)
            self.assertIn("platform/apple/ios/DeviceCheck.swift", fail.stdout)

    def test_guards_lint_01_ignores_python_suppression_string_literals(self) -> None:
        """@task-P03e Deliver #1: LINT-01 does not flag suppression markers inside Python string literals."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "tools/repo/literal_ok.py",
                'MARKER = "# " + "noqa"\nDIRECT = "# type: " + "ignore"\n',
            )
            ok = _run_verifier("guards", repo_root=repo)
            self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_guards_lint_01_rejects_swiftlint_disable_comment(self) -> None:
        """@task-P03e Deliver #1: LINT-01 rejects swiftlint:disable comments in Swift files."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "features/consent/View.swift",
                "// " + "swiftlint:disable" + " line_length\nstruct View {}\n",
            )
            fail = _run_verifier("guards", repo_root=repo)
            self.assertNotEqual(fail.returncode, 0, fail.stdout)
            self.assertIn("LINT-01", fail.stdout)
            self.assertIn("features/consent/View.swift", fail.stdout)

    def test_guards_lint_01_rejects_eslint_disable_comment(self) -> None:
        """@task-P03e Deliver #1: LINT-01 rejects eslint-disable comments in TypeScript files."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _create_product_fixture(Path(tmp))
            _write_fixture_file(
                repo,
                "platform/web-extension/content.ts",
                "// " + "eslint-disable" + "-next-line\nexport const x = 1;\n",
            )
            fail = _run_verifier("guards", repo_root=repo)
            self.assertNotEqual(fail.returncode, 0, fail.stdout)
            self.assertIn("LINT-01", fail.stdout)
            self.assertIn("platform/web-extension/content.ts", fail.stdout)

    def test_a1_skill_registered_in_verification_skills(self) -> None:
        """@task-P03e A1: SKILL.md is protected by verification_skills in tools/repo/protected-paths.yaml (SKL-02/POL-01)."""
        patterns, errors = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(match_protected_paths([SKILL_MD_REL], patterns), [SKILL_MD_REL])

    def test_skill_registered_in_local_skills_lock(self) -> None:
        """@task-P03e Deliver #2: skill directory is declared in skills.lock.json local_skills and passes SKL-01/GEN-01."""
        lock_data, lock_errors = load_skills_lock(REPO_ROOT)
        self.assertEqual(lock_errors, [])
        assert lock_data is not None
        self.assertIn(SKILL_REL_DIR, lock_data.get("local_skills", []))
        self.assertEqual(check_skills(REPO_ROOT)[0], [])
        self.assertEqual(check_skill_links(REPO_ROOT)[0], [])

    def test_verifier_script_uses_stdlib_only_imports(self) -> None:
        """@task-P03e Stop conditions: verify_r1_boundaries.py imports only Python stdlib modules."""
        tree = ast.parse(SCRIPT_PATH.read_text(encoding="utf-8"))
        imported_roots = {
            node.module.split(".", 1)[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module is not None
        } | {
            alias.name.split(".", 1)[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        non_stdlib = sorted(imported_roots - sys.stdlib_module_names)
        self.assertEqual(non_stdlib, [], f"verify_r1_boundaries.py must stay stdlib-only: {non_stdlib}")

    def test_skill_follows_create_verification_skill_layout(self) -> None:
        """@task-P03e Deliver #1: skill ships executable script, 6 SKILL.md sections, and 4-H2 features/*.md."""
        self.assertTrue(is_executable_file(SCRIPT_PATH))
        skill_text = (REPO_ROOT / SKILL_MD_REL).read_text(encoding="utf-8")
        for section in ("## Launch", "## Doctor", "## Drive", "## Evidence", "## Cleanup", "## Helpers"):
            self.assertIn(section, skill_text)

        features_dir = REPO_ROOT / SKILL_REL_DIR / "features"
        feature_docs = [p for p in sorted(features_dir.glob("*.md")) if p.name != "README.md"]
        self.assertGreaterEqual(len(feature_docs), 3)
        for doc_path in feature_docs:
            text = doc_path.read_text(encoding="utf-8")
            for heading in (
                "## Sub-features",
                "## How to get to it (user POV)",
                "## Driving it with",
                "## Gotchas",
            ):
                self.assertIn(heading, text, f"{doc_path.name} missing {heading}")

    def test_agents_md_mandates_verify_r1_boundaries(self) -> None:
        """@task-P03e A1 & Deliver #3: root AGENTS.md mandates running verify-r1-boundaries as active before every push."""
        agents_text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        normalized = " ".join(agents_text.split())
        self.assertIn(".agents/skills/verify-r1-boundaries/SKILL.md", normalized)
        self.assertIn("verify_r1_boundaries.py all", normalized)
        self.assertIn("**active, mandatory before every push**, task `P03e`", normalized)
        if "Once added by their cards:" in normalized:
            active_idx = normalized.index(".agents/skills/verify-r1-boundaries/SKILL.md")
            once_added_idx = normalized.index("Once added by their cards:")
            self.assertLess(active_idx, once_added_idx)


if __name__ == "__main__":
    unittest.main()
