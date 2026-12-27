"""Native behavioral and architecture tests for task 016 (B1-B6, A1-A2, @task-016)."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.ci_gate import evaluate_ci_gate
from tools.repo.docs_check import DOCS_02_REL
from tools.repo.hooks_audit import CI_WORKFLOW_REL, check_hooks_and_ci
from tools.repo.ownership import REGISTRY_FILENAME
from tools.repo.tests._p08_fixtures import _create_pinned_inference_repo
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.tests.test_p14_shared_checks_and_hooks import _init_p14_fixture
from tools.repo.traceability import check_traceability

FIXTURE_REGISTRY_BASE = """\
schema: 1
target_tier: Free
target_release: R1
root_set:
  - LICENSE
  - Makefile
  - modules.yaml
  - pyproject.toml
  - uv.lock
  - .python-version
  - Package.resolved
  - tools/repo/**
modules:
  - id: consent
    path: features/consent
    kind: feature
    languages: [swift]
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: filter-settings
    path: features/filter-settings
    kind: feature
    languages: [swift]
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: content-filtering
    path: features/content-filtering
    kind: feature
    languages: [typescript]
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: model-management
    path: features/model-management
    kind: feature
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: true
  - id: platform-apple
    path: platform/apple/shared
    kind: platform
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


def _commit_all(repo: Path, message: str) -> str:
    add = _git(repo, "add", "-A")
    assert add.returncode == 0, add.stderr
    commit = _git(repo, "commit", "-m", message)
    assert commit.returncode == 0, commit.stderr
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _init_016_fixture(tmp_dir: Path, registry_yaml: str = FIXTURE_REGISTRY_BASE) -> tuple[Path, str]:
    """Create a fast self-contained git repo with synced docs/02, contract, and tools/repo."""
    repo = tmp_dir / "fixture-016"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in ("LICENSE", "Makefile", "pyproject.toml", "uv.lock", ".python-version"):
        shutil.copy2(REPO_ROOT / rel, repo / rel)

    (repo / "docs/architecture/specs").mkdir(parents=True)
    shutil.copy2(REPO_ROOT / DOCS_02_REL, repo / DOCS_02_REL)
    shutil.copy2(
        REPO_ROOT / "docs/architecture/specs/r1-delivery-contract.yaml",
        repo / "docs/architecture/specs/r1-delivery-contract.yaml",
    )
    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    for mod_dir in (
        "features/consent",
        "features/filter-settings",
        "features/content-filtering",
        "features/model-management",
        "platform/apple/shared",
    ):
        (repo / mod_dir).mkdir(parents=True, exist_ok=True)
        (repo / mod_dir / "README.md").write_text(f"# {mod_dir}\n", encoding="utf-8")

    (repo / REGISTRY_FILENAME).write_text(registry_yaml, encoding="utf-8")
    base_sha = _commit_all(repo, "chore: initial 016 fixture")
    (repo / ".git/info/exclude").write_text(".venv\nbuild/\n", encoding="utf-8")
    os.symlink(REPO_ROOT / ".venv", repo / ".venv")
    return repo, base_sha


def _run_repo(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(repo / ".venv/bin/python"), "tools/repo", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )


def _run_make(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", "--no-print-directory", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )


def _set_module_requirements(
    repo: Path, updates: dict[str, list[str]], *, languages: dict[str, list[str]] | None = None
) -> None:
    doc = yaml.safe_load((repo / REGISTRY_FILENAME).read_text(encoding="utf-8"))
    for mod in doc["modules"]:
        if mod["id"] in updates:
            mod["requirements"] = updates[mod["id"]]
        if languages and mod["id"] in languages:
            mod["languages"] = languages[mod["id"]]
    (repo / REGISTRY_FILENAME).write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")


class Task016TraceabilityAndTestInventoryTests(unittest.TestCase):
    """@task-016 behavioral (B1-B6), architecture (A1-A2), and seeded-deviation verification."""

    def test_b1_unknown_req_tag_fails_trace01_and_seeded_accept_deviation_breaks_b1(self) -> None:
        """@task-016 B1: a test tagged with an undefined REQ ID fails TRACE-01 naming tag and file; seeded acceptance breaks B1."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_016_fixture(Path(tmp))
            bad_test = fixture / "features/consent/tests/test_unknown_req.py"
            bad_test.parent.mkdir(parents=True)
            bad_test.write_text(
                "import unittest\n"
                "class UnknownReqTest(unittest.TestCase):\n"
                "    def test_unknown_tag(self) -> None:\n"
                '        """@task-016 @REQ-NOT-IN-DOCS02 checks unknown tag."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            swift_bad = fixture / "features/filter-settings/Tests/BadReqTests.swift"
            swift_bad.parent.mkdir(parents=True)
            swift_bad.write_text(
                "import Testing\n"
                "struct BadReqTests {\n"
                '    @Test("@task-016 @REQ-PHANTOM-SWIFT unknown tag") func phantom() {}\n'
                "}\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "test: seed undefined REQ tags")

            proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(proc.returncode, 0, "TRACE-01 allowed undefined REQ tags")
            self.assertIn("TRACE-01", proc.stderr)
            self.assertIn("REQ-NOT-IN-DOCS02", proc.stderr)
            self.assertIn("features/consent/tests/test_unknown_req.py", proc.stderr)
            self.assertIn("REQ-PHANTOM-SWIFT", proc.stderr)
            self.assertIn("features/filter-settings/Tests/BadReqTests.swift", proc.stderr)

            # Seeded deviation #1: accepting undefined REQ tags makes B1's failure check pass unexpectedly.
            trace_py = fixture / "tools/repo/traceability.py"
            orig_src = trace_py.read_text(encoding="utf-8")
            mutated_src = orig_src.replace(
                "            if req_id not in defined_reqs:",
                "            if False and req_id not in defined_reqs:",
                1,
            )
            self.assertNotEqual(orig_src, mutated_src)
            trace_py.write_text(mutated_src, encoding="utf-8")
            deviated = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertEqual(
                deviated.returncode,
                0,
                f"Expected seeded deviation accepting unknown REQ tags to pass:\n{deviated.stderr}",
            )

    def test_b2_implemented_portion_without_tagged_test_fails_and_real_test_passes(self) -> None:
        """@task-016 B2: an implemented portion with no non-skipped tagged test fails TRACE-01 naming the portion; adding a real tagged test passes."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_016_fixture(Path(tmp))
            _set_module_requirements(fixture, {"consent": ["REQ-INFORMED-CONSENT"]})
            _commit_all(fixture, "feat(consent): declare implemented portion without tests")

            missing_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(missing_proc.returncode, 0, "TRACE-01 allowed uncovered portion")
            self.assertIn("TRACE-01", missing_proc.stderr)
            self.assertIn("REQ-INFORMED-CONSENT", missing_proc.stderr)
            self.assertIn("R1 local-inference mandatory agreement before first use", missing_proc.stderr)

            # A statically skipped test carrying @REQ-INFORMED-CONSENT must NOT satisfy coverage.
            skipped_test = fixture / "features/consent/tests/test_consent.py"
            skipped_test.parent.mkdir(parents=True)
            skipped_test.write_text(
                "import unittest\n"
                "class ConsentTests(unittest.TestCase):\n"
                '    @unittest.skip("not enabled")\n'
                "    def test_agreement_gate(self) -> None:\n"
                '        """@task-016 @REQ-INFORMED-CONSENT skipped test."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            skip_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(skip_proc.returncode, 0, "Skipped test falsely counted as TRACE-01 coverage")
            self.assertIn("REQ-INFORMED-CONSENT", skip_proc.stderr)

            # Real active native test satisfies coverage through actual inventory extraction.
            skipped_test.write_text(
                "import unittest\n"
                "class ConsentTests(unittest.TestCase):\n"
                "    def test_agreement_gate(self) -> None:\n"
                '        """@task-016 @REQ-INFORMED-CONSENT enforces mandatory agreement."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            ok_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
            self.assertIn("TRACE-01/TINV-01: OK", ok_proc.stdout)
            self.assertIn("declared_portions=1", ok_proc.stdout)
            self.assertIn("inventory_tests=1", ok_proc.stdout)

    def test_b3_unshipped_r2_and_group_i_portions_need_no_test_and_declaring_either_fails(self) -> None:
        """@task-016 B3: undelivered R2 and Group I portions need no tests, and declaring either delivered fails naming the portion."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture, base_sha = _init_016_fixture(tmp_path)

            # Neither R2 portions (REQ-IMPORTED-SITES) nor Group I portions (REQ-LOCAL-INFERENCE) are declared -> passes with zero tests for them.
            clean_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertEqual(clean_proc.returncode, 0, clean_proc.stderr)

            # Seed covering tests so failure is strictly due to declaring unshipped portions delivered, not missing tags.
            tests_dir = fixture / "features/model-management/tests"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_future_tags.py").write_text(
                "import unittest\n"
                "class FutureTagTests(unittest.TestCase):\n"
                "    def test_future_tags(self) -> None:\n"
                '        """@task-016 @REQ-IMPORTED-SITES @REQ-LOCAL-INFERENCE tags exist."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )

            # 1. Declaring an R2 portion delivered under target_release=R1 fails naming the R2 portion.
            _set_module_requirements(fixture, {"consent": ["REQ-IMPORTED-SITES"]})
            r2_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(r2_proc.returncode, 0, "TRACE-01 allowed R2 portion declared delivered in R1")
            self.assertIn("REQ-IMPORTED-SITES", r2_proc.stderr)
            self.assertIn("user-pasted declarative site documents", r2_proc.stderr)

            # 2. Declaring a Group I portion delivered before Group I ships (unpolar-inference unpinned) fails naming the Group I portion.
            _set_module_requirements(
                fixture,
                {"consent": [], "model-management": ["REQ-LOCAL-INFERENCE"]},
                languages={"model-management": ["swift"]},
            )
            (fixture / "features/model-management/Adapter.swift").write_text("struct Adapter {}\n", encoding="utf-8")
            gi_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(gi_proc.returncode, 0, "TRACE-01 allowed Group I portion before unpolar-inference pin")
            self.assertIn("REQ-LOCAL-INFERENCE", gi_proc.stderr)
            self.assertIn("on-device inference failing open when unavailable", gi_proc.stderr)

            # 3. Once Group I ships (Package.resolved pins unpolar-inference with tagged tests), Group I portion passes
            #    and undefined REQ tags inside the pinned repo fail TRACE-01.
            (tests_dir / "test_future_tags.py").unlink()
            pin_ok_dir = tmp_path / "pin-ok"
            pin_ok_dir.mkdir()
            _create_pinned_inference_repo(
                pin_ok_dir,
                fixture,
                "Tests/DecisionTests.swift",
                'import Testing\nstruct DecisionTests {\n    @Test("@task-016 @REQ-LOCAL-INFERENCE runs locally") func local() {}\n}\n',
                commit_msg="test: valid pinned REQ tag",
                include_version=True,
            )
            shipped_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertEqual(shipped_proc.returncode, 0, shipped_proc.stderr)

            pin_bad_dir = tmp_path / "pin-bad"
            pin_bad_dir.mkdir()
            _create_pinned_inference_repo(
                pin_bad_dir,
                fixture,
                "Tests/BadPinnedTests.swift",
                'import Testing\nstruct BadPinnedTests {\n    @Test("@task-016 @REQ-BOGUS-INFERENCE bad") func bad() {}\n}\n',
                commit_msg="test: invalid pinned REQ tag",
                include_version=True,
            )
            bad_pin_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(bad_pin_proc.returncode, 0)
            self.assertIn("REQ-BOGUS-INFERENCE", bad_pin_proc.stderr)
            self.assertIn("unpolar-inference", bad_pin_proc.stderr)

    def test_b4_removed_test_reported_by_tinv01_and_held_for_maintainer_by_pol01(self) -> None:
        """@task-016 B4: removing a test against merge base is reported by TINV-01 and sets POL-01 needs_maintainer_approval=true."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_016_fixture(Path(tmp))
            test_rel = "features/consent/tests/test_consent_inventory.py"
            test_path = fixture / test_rel
            test_path.parent.mkdir(parents=True)
            test_path.write_text(
                "import unittest\n"
                "class ConsentInventoryTest(unittest.TestCase):\n"
                "    def test_keep_me(self) -> None:\n"
                '        """@task-016 @REQ-INFORMED-CONSENT kept test."""\n'
                "        self.assertTrue(True)\n\n"
                "    def test_remove_me(self) -> None:\n"
                '        """@task-016 removed test."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            base_sha = _commit_all(fixture, "test: baseline consent tests")

            # Remove one test method on a feature branch (touching zero protected paths in protected-paths.yaml).
            test_path.write_text(
                "import unittest\n"
                "class ConsentInventoryTest(unittest.TestCase):\n"
                "    def test_keep_me(self) -> None:\n"
                '        """@task-016 @REQ-INFORMED-CONSENT kept test."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "test: remove one consent test")

            removed_id = f"{test_rel}::ConsentInventoryTest::test_remove_me"
            trace_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertEqual(trace_proc.returncode, 0, trace_proc.stderr)
            self.assertIn("TINV-01", trace_proc.stdout)
            self.assertIn(removed_id, trace_proc.stdout)
            self.assertIn("removed_tests=1", trace_proc.stdout)

            gh_out = Path(tmp) / "gh-output.txt"
            policy_proc = _run_repo(
                fixture,
                "policy-gate",
                "--base",
                base_sha,
                "--github-output",
                str(gh_out),
            )
            self.assertEqual(policy_proc.returncode, 0, policy_proc.stderr)
            self.assertIn("needs_maintainer_approval=true", policy_proc.stdout)
            self.assertIn(f"removed_test={removed_id}", policy_proc.stdout)
            self.assertIn("needs_maintainer_approval=true", gh_out.read_text(encoding="utf-8"))

            # ci-gate holds the build until policy-approval succeeds.
            needs_waiting = {
                "plan": {"result": "success"},
                "check-fast-portable": {"result": "success"},
                "hygiene": {"result": "success"},
                "policy-gate": {"result": "success"},
                "policy-approval": {"result": "skipped"},
                "check-changelog": {"result": "success"},
                "check-behavioral-coverage": {"result": "success"},
                "check-traceability": {"result": "success"},
                "check-r1-performance": {"result": "success"},
            }
            held_errs = evaluate_ci_gate(
                needs=needs_waiting,
                plan_outputs={"run_actionlint": "false", "run_device_lab": "false"},
                policy_outputs={"needs_maintainer_approval": "true"},
            )
            self.assertTrue(any("policy-approval" in err for err in held_errs), held_errs)
            self.assertEqual(
                evaluate_ci_gate(
                    needs={**needs_waiting, "policy-approval": {"result": "success"}},
                    plan_outputs={"run_actionlint": "false", "run_device_lab": "false"},
                    policy_outputs={"needs_maintainer_approval": "true"},
                ),
                [],
            )

    def test_b5_native_behavioral_tests_in_swift_vitest_pytest_xcuitest_count_and_removal_reported(self) -> None:
        """@task-016 B5: Swift Testing, Vitest, pytest, and XCUITest behavioral tests enter inventory, cover REQs, and report removal; seeded omission breaks B5."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_016_fixture(Path(tmp))
            _set_module_requirements(
                fixture,
                {
                    "consent": ["REQ-INFORMED-CONSENT"],
                    "filter-settings": ["REQ-AGENCY", "REQ-SENSITIVE-BY-DEFAULT"],
                    "content-filtering": ["REQ-SITE-CHOICE"],
                    "platform-apple": ["REQ-FREE"],
                },
            )
            swift_test_rel = "features/filter-settings/Tests/FilterBehaviorTests.swift"
            vitest_rel = "features/content-filtering/ts/site_choice.test.ts"
            pytest_rel = "features/consent/tests/test_consent_pytest.py"
            xcuitest_rel = "platform/apple/shared/UITests/FreeFlowUITests.swift"

            (fixture / swift_test_rel).parent.mkdir(parents=True)
            (fixture / swift_test_rel).write_text(
                "import Testing\n"
                '@Suite("Filter behavior", .tags(.task016, .reqSensitiveByDefault))\n'
                "struct FilterBehaviorTests {\n"
                '    @Test("@task-016 @REQ-AGENCY user controls filters")\n'
                "    func userControlsFilters() {}\n"
                "}\n",
                encoding="utf-8",
            )
            (fixture / vitest_rel).parent.mkdir(parents=True)
            (fixture / vitest_rel).write_text(
                'describe("Site choice", () => {\n'
                '  it("@task-016 @REQ-SITE-CHOICE reveals dimmed items on off", () => {\n'
                "    expect(true).toBe(true);\n"
                "  });\n"
                "});\n",
                encoding="utf-8",
            )
            (fixture / pytest_rel).parent.mkdir(parents=True)
            (fixture / pytest_rel).write_text(
                "import pytest\n\n"
                '@pytest.mark.task("016")\n'
                '@pytest.mark.req("REQ-INFORMED-CONSENT")\n'
                "def test_consent_required() -> None:\n"
                "    assert True\n",
                encoding="utf-8",
            )
            (fixture / xcuitest_rel).parent.mkdir(parents=True)
            (fixture / xcuitest_rel).write_text(
                "import XCTest\n"
                "final class FreeFlowUITests: XCTestCase {\n"
                "    /// @task-016 @REQ-FREE\n"
                "    func testFreeFilteringJourney() {}\n"
                "}\n",
                encoding="utf-8",
            )
            base_sha = _commit_all(fixture, "test: add Swift @Test, Vitest, pytest, and XCUITest behavioral suites")

            # Positive inventory extraction verifies all 4 runners cover all 5 declared R1 core requirements.
            result = check_traceability(fixture, base=base_sha)
            self.assertEqual(result.errors, (), result.errors)
            self.assertEqual(result.inventory_count, 4)
            self.assertTrue(
                {"REQ-AGENCY", "REQ-SENSITIVE-BY-DEFAULT", "REQ-SITE-CHOICE", "REQ-INFORMED-CONSENT", "REQ-FREE"}
                <= result.covered_reqs
            )

            # Removing Swift @Test and Vitest tests reports both in TINV-01, triggers POL-01, and fails TRACE-01 coverage.
            (fixture / swift_test_rel).unlink()
            (fixture / vitest_rel).unlink()
            _commit_all(fixture, "test: remove Swift @Test and Vitest behavioral tests")

            removed_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(removed_proc.returncode, 0, "Removing last REQ-covering tests must fail TRACE-01")
            self.assertIn(f"{swift_test_rel}::FilterBehaviorTests::userControlsFilters", removed_proc.stdout)
            self.assertIn(
                f"{vitest_rel}::Site choice > @task-016 @REQ-SITE-CHOICE reveals dimmed items on off",
                removed_proc.stdout,
            )
            self.assertIn("REQ-AGENCY", removed_proc.stderr)
            self.assertIn("REQ-SITE-CHOICE", removed_proc.stderr)

            pol_proc = _run_repo(fixture, "policy-gate", "--base", base_sha)
            self.assertEqual(pol_proc.returncode, 0, pol_proc.stderr)
            self.assertIn("needs_maintainer_approval=true", pol_proc.stdout)
            self.assertIn(f"removed_test={swift_test_rel}::FilterBehaviorTests::userControlsFilters", pol_proc.stdout)
            self.assertIn(
                f"removed_test={vitest_rel}::Site choice > @task-016 @REQ-SITE-CHOICE reveals dimmed items on off",
                pol_proc.stdout,
            )

            # Seeded deviation #2: leaving native Swift @Test and Vitest tests out of inventory fails B5.
            _git(fixture, "checkout", base_sha)
            tags_py = fixture / "tools/repo/behavioral_tags.py"
            orig_tags = tags_py.read_text(encoding="utf-8")
            mutated_tags = orig_tags.replace(
                "    if language is TestLanguage.SWIFT:\n        return parse_swift_tests(rel_path, source)\n    return parse_typescript_tests(rel_path, source)",
                "    if language in (TestLanguage.SWIFT, TestLanguage.TYPESCRIPT):\n        return [], []",
                1,
            )
            self.assertNotEqual(orig_tags, mutated_tags)
            tags_py.write_text(mutated_tags, encoding="utf-8")
            deviated = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(
                deviated.returncode,
                0,
                "Expected omitting Swift @Test / Vitest from inventory to fail B5 coverage",
            )
            self.assertIn("REQ-AGENCY", deviated.stderr)
            self.assertIn("REQ-SITE-CHOICE", deviated.stderr)

    def test_b6_malformed_req_table_and_unreadable_test_file_fail_naming_input(self) -> None:
        """@task-016 B6: a malformed REQ table and an unreadable test file each fail naming the exact input."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_016_fixture(Path(tmp))
            docs02_path = fixture / DOCS_02_REL
            original_docs02 = docs02_path.read_text(encoding="utf-8")

            # 1. Malformed REQ tables: missing separator, broken row, duplicate REQ ID, empty table.
            malformed_tables = {
                "missing-separator": "### Stable requirement references\n\n| ID | Required behavior |\n| REQ-AGENCY | User controls filters. |\n",
                "broken-row": "### Stable requirement references\n\n| ID | Required behavior |\n|---|---|\n| REQ-AGENCY | missing closing pipe\n",
                "duplicate-id": "### Stable requirement references\n\n| ID | Required behavior |\n|---|---|\n| REQ-AGENCY | First. |\n| REQ-AGENCY | Duplicate. |\n",
                "empty-table": "### Stable requirement references\n\n| ID | Required behavior |\n|---|---|\n\n## Next\n",
            }
            for case_name, content in malformed_tables.items():
                with self.subTest(malformed_req_table=case_name):
                    docs02_path.write_text(content, encoding="utf-8")
                    proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
                    self.assertNotEqual(proc.returncode, 0, f"Malformed table '{case_name}' passed")
                    self.assertIn(DOCS_02_REL, proc.stderr)
            docs02_path.write_text(original_docs02, encoding="utf-8")

            # 2a. Unreadable test file: invalid UTF-8 binary bytes.
            bad_utf8_rel = "features/consent/tests/test_corrupt_utf8.py"
            bad_utf8 = fixture / bad_utf8_rel
            bad_utf8.parent.mkdir(parents=True, exist_ok=True)
            bad_utf8.write_bytes(b"\xff\xfe\x00invalid utf8 test file\n")
            utf8_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(utf8_proc.returncode, 0)
            self.assertIn(bad_utf8_rel, utf8_proc.stderr)
            bad_utf8.unlink()

            # 2b. Unreadable test file: broken symlink.
            broken_rel = "features/consent/tests/test_broken_link.py"
            os.symlink("does-not-exist.py", fixture / broken_rel)
            link_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(link_proc.returncode, 0)
            self.assertIn(broken_rel, link_proc.stderr)
            (fixture / broken_rel).unlink()

            # 2c. Unreadable test file: permission denied (when running as non-root user).
            if os.geteuid() != 0:
                noperm_rel = "features/consent/tests/test_unreadable_perm.py"
                noperm = fixture / noperm_rel
                noperm.write_text("import unittest\n", encoding="utf-8")
                noperm.chmod(0)
                try:
                    perm_proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
                    self.assertNotEqual(perm_proc.returncode, 0)
                    self.assertIn(noperm_rel, perm_proc.stderr)
                finally:
                    noperm.chmod(stat.S_IRUSR | stat.S_IWUSR)
                    noperm.unlink()

    def test_a1_make_check_and_unconditional_ci_traceability_step_report_identical_result(self) -> None:
        """@task-016 A1: make check (via check-repo) and the unconditional CI traceability step run the same check with identical results."""
        # Verify live CI workflow defines unconditional check-traceability wired into ci-gate.
        ci_doc = yaml.safe_load((REPO_ROOT / CI_WORKFLOW_REL).read_text(encoding="utf-8"))
        trace_job = ci_doc["jobs"]["check-traceability"]
        self.assertNotIn("if", trace_job, "CI check-traceability job must run unconditionally")
        self.assertIn("check-traceability", ci_doc["jobs"]["ci-gate"]["needs"])
        ci_run_script = trace_job["steps"][-1]["run"]
        self.assertIn("make check-traceability", ci_run_script)

        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("check-repo: check-changelog check-behavioral-coverage check-traceability", makefile_text)

        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p14_fixture(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()
            ci_path = fixture / CI_WORKFLOW_REL
            ci_before = ci_path.read_text(encoding="utf-8")

            # Making check-traceability conditional fails hooks_audit (GEN-01).
            mutated_ci = yaml.safe_load(ci_before)
            mutated_ci["jobs"]["check-traceability"]["if"] = "github.event_name == 'workflow_dispatch'"
            ci_path.write_text(yaml.safe_dump(mutated_ci, sort_keys=False), encoding="utf-8")
            cond_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("check-traceability" in err and "unconditionally" in err for err in cond_errs),
                cond_errs,
            )
            ci_path.write_text(ci_before, encoding="utf-8")

            # Positive parity: make check-repo (invoked by make check) and CI check-traceability command both pass.
            local_ok = _run_make(fixture, "check-repo", f"BASE_SHA={base_sha}")
            ci_ok = _run_make(fixture, "check-traceability", f"BASE_SHA={base_sha}")
            self.assertEqual(local_ok.returncode, 0, local_ok.stdout + local_ok.stderr)
            self.assertEqual(ci_ok.returncode, 0, ci_ok.stdout + ci_ok.stderr)
            self.assertIn("TRACE-01/TINV-01: OK", local_ok.stdout)
            self.assertIn("TRACE-01/TINV-01: OK", ci_ok.stdout)

            # Negative parity: seed an undefined REQ tag; both make check (via check-all-portable -> check-repo) and CI step fail identically.
            bad_test = fixture / "tools/repo/tests/test_a1_unknown.py"
            bad_test.write_text(
                '"""Fixture test for task 016 A1 parity."""\n\n'
                "import unittest\n\n\n"
                "class A1UnknownReqTest(unittest.TestCase):\n"
                '    """Seed unknown REQ tag."""\n\n'
                "    def test_bad_req(self) -> None:\n"
                '        """@task-P14 @REQ-A1-UNDEFINED checks parity."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            local_fail = _run_make(fixture, "check-all-portable", f"BASE_SHA={base_sha}")
            ci_fail = _run_make(fixture, "check-traceability", f"BASE_SHA={base_sha}")
            self.assertNotEqual(local_fail.returncode, 0)
            self.assertNotEqual(ci_fail.returncode, 0)
            local_trace_lines = [line for line in local_fail.stderr.splitlines() if "TRACE-01:" in line]
            ci_trace_lines = [line for line in ci_fail.stderr.splitlines() if "TRACE-01:" in line]
            self.assertTrue(ci_trace_lines)
            self.assertEqual(local_trace_lines, ci_trace_lines)

    def test_a2_req_id_defined_outside_docs_02_counts_as_undefined_and_seeded_second_table_breaks_a2(self) -> None:
        """@task-016 A2: a REQ ID defined only in a table outside docs/02 counts as undefined; seeded second-table read breaks A2."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_016_fixture(Path(tmp))
            second_table = fixture / "docs/extra-requirements.md"
            second_table.write_text(
                "# Extra Requirements\n\n"
                "### Stable requirement references\n\n"
                "| ID | Required behavior |\n"
                "|---|---|\n"
                "| REQ-SECOND-TABLE-ONLY | Defined outside docs/02 and must never count. |\n",
                encoding="utf-8",
            )
            test_file = fixture / "features/consent/tests/test_second_table.py"
            test_file.parent.mkdir(parents=True)
            test_file.write_text(
                "import unittest\n"
                "class SecondTableReqTest(unittest.TestCase):\n"
                "    def test_outside_req(self) -> None:\n"
                '        """@task-016 @REQ-SECOND-TABLE-ONLY references outside table."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "test: define REQ ID outside docs/02")

            proc = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertNotEqual(proc.returncode, 0, "TRACE-01 accepted REQ ID defined outside docs/02")
            self.assertIn("TRACE-01", proc.stderr)
            self.assertIn("REQ-SECOND-TABLE-ONLY", proc.stderr)
            self.assertIn("features/consent/tests/test_second_table.py", proc.stderr)

            # Seeded deviation #3: reading requirement definitions from a second table breaks A2.
            trace_py = fixture / "tools/repo/traceability.py"
            orig_src = trace_py.read_text(encoding="utf-8")
            mutated_src = orig_src.replace(
                "    return parse_authoritative_req_table(text, DOCS_02_REL)",
                "    reqs, errs = parse_authoritative_req_table(text, DOCS_02_REL)\n"
                '    extra = root / "docs/extra-requirements.md"\n'
                "    if not errs and extra.is_file():\n"
                '        extra_reqs, _ = parse_authoritative_req_table(extra.read_text(encoding="utf-8"), "docs/extra-requirements.md")\n'
                "        reqs = reqs | extra_reqs\n"
                "    return reqs, errs",
                1,
            )
            self.assertNotEqual(orig_src, mutated_src)
            trace_py.write_text(mutated_src, encoding="utf-8")
            deviated = _run_repo(fixture, "check-traceability", "--base", base_sha)
            self.assertEqual(
                deviated.returncode,
                0,
                f"Expected seeded deviation reading second REQ table to pass:\n{deviated.stderr}",
            )


if __name__ == "__main__":
    unittest.main()
