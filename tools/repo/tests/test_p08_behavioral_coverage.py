"""Native behavioral and architecture tests for P08 (B1-B5, B7-B8, A1-A3, @task-P08)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.repo.behavioral_coverage import check_behavioral_coverage
from tools.repo.behavioral_runners import (
    BEHAVIORAL_RESULTS_FILENAME,
    RESULT_SCHEMA_VERSION,
    ResultBundle,
    TestExecutionRecord,
    TestOutcomeStatus,
    write_result_bundle,
)
from tools.repo.policy import PROTECTED_PATHS_REL, run_policy_gate
from tools.repo.skills_sync import SKILLS_LOCK_FILENAME
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.tests.test_p07_component_changelogs import (
    _init_p07_fixture_repo,
    _minimal_changelog,
)

SCENARIO_SKILL_DIR = ".agents/skills/scenario-coverage"
SCENARIO_SKILL_REL = f"{SCENARIO_SKILL_DIR}/SKILL.md"


def _init_p08_fixture_repo(tmp_dir: Path, *, with_hooks: bool = False) -> tuple[Path, str]:
    """Create a clean P08 fixture repository with changelogs, scenario-coverage skill, and origin/main."""
    repo, _ = _init_p07_fixture_repo(tmp_dir, with_hooks=with_hooks)
    skill_src = REPO_ROOT / SCENARIO_SKILL_DIR
    skill_dst = repo / SCENARIO_SKILL_DIR
    added: list[str] = []
    if skill_src.is_dir() and not skill_dst.exists():
        shutil.copytree(skill_src, skill_dst)
        lock_path = repo / SKILLS_LOCK_FILENAME
        lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
        local_skills = list(lock_data.get("local_skills", []))
        if SCENARIO_SKILL_DIR not in local_skills:
            local_skills.append(SCENARIO_SKILL_DIR)
        lock_data["local_skills"] = sorted(local_skills)
        lock_path.write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")
        added.extend([SCENARIO_SKILL_REL, SKILLS_LOCK_FILENAME])

    # Tag the inherited fixture ownership test so host BDD-01 sees only valid behavioral tests.
    (repo / "tools/repo/tests/test_fixture_ownership.py").write_text(
        "import unittest\n"
        "from pathlib import Path\n"
        "from tools.repo.ownership import check_ownership\n\n"
        "class FixtureOwnershipTest(unittest.TestCase):\n"
        '    def test_clean_tree(self) -> None:\n'
        '        """@task-P02 baseline ownership test."""\n'
        "        self.assertEqual(check_ownership(Path(__file__).resolve().parents[3])[0], [])\n",
        encoding="utf-8",
    )
    added.append("tools/repo/tests/test_fixture_ownership.py")
    _git(repo, "add", *added)
    commit = _git(repo, "commit", "-m", "chore: seed P08 fixture baseline")
    assert commit.returncode == 0, commit.stderr
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert _git(repo, "update-ref", "refs/remotes/origin/main", base_sha).returncode == 0
    return repo, base_sha


def _write_consent_entry(repo: Path, entry_id: str, summary: str = "Add consent behavior.") -> None:
    (repo / "features/consent/CHANGELOG.md").write_text(
        _minimal_changelog("consent", f"\n### Added\n\n- [{entry_id}] (cap-consent) {summary}\n"),
        encoding="utf-8",
    )


def _run_cli_coverage(
    repo: Path,
    *extra_args: str,
) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, "-m", "tools.repo", "--root", str(repo), "check-behavioral-coverage", *extra_args]
    return subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=False,
    )


def _commit_all(repo: Path, message: str) -> str:
    assert _git(repo, "add", ".").returncode == 0
    proc = _git(repo, "commit", "-m", message)
    assert proc.returncode == 0, proc.stderr
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


class P08BehavioralCoverageTests(unittest.TestCase):
    """@task-P08 behavioral (B1-B5, B7-B8) and architecture (A1-A3) verification."""

    def test_b1_new_changelog_entry_without_linked_test_fails_naming_entry(self) -> None:
        """@task-P08 B1: a new changelog entry with no linked native test fails naming the entry and reason."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            entry_id = "consent-20261211-01"
            (fixture / "features/consent/state.py").write_text("VALUE = 1\n", encoding="utf-8")
            _write_consent_entry(fixture, entry_id)
            _commit_all(fixture, "feat: add consent entry without linked test")

            proc = _run_cli_coverage(fixture, "--base", base_sha)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(entry_id, proc.stderr)
            self.assertIn("no linked native behavioral test", proc.stderr)

    def test_b2_malformed_or_unknown_tag_fails_across_python_swift_and_vitest(self) -> None:
        """@task-P08 B2: malformed or unknown test tags fail naming the entry, test, and tag."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            entry_id = "consent-20261211-01"
            _write_consent_entry(fixture, entry_id)

            tests_dir = fixture / "features/consent/tests"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_bad_tag.py").write_text(
                "import unittest\n"
                "class BadTagTest(unittest.TestCase):\n"
                "    def test_unknown_tag(self) -> None:\n"
                f'        """@task-P08 @entry-{entry_id} @bogustag checks consent."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            (tests_dir / "ConsentTests.swift").write_text(
                "import Testing\n"
                "struct ConsentTests {\n"
                '    @Test("@task-P08 @entry-badformat swift tag")\n'
                "    func badSwiftTag() {}\n"
                "}\n",
                encoding="utf-8",
            )
            (tests_dir / "consent.test.ts").write_text(
                'import { describe, it } from "vitest";\n'
                'describe("@task-P08 suite", () => {\n'
                f'  it("@entry-{entry_id} @unknownvitest checks consent", () => {{}});\n'
                "});\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "test: seed malformed tags across Python, Swift, and Vitest")

            result = check_behavioral_coverage(fixture, base=base_sha, verify_results=True)
            joined = "\n".join(result.errors)
            self.assertIn("@bogustag", joined)
            self.assertIn(entry_id, joined)
            self.assertIn("test_unknown_tag", joined)
            self.assertIn("@entry-badformat", joined)
            self.assertIn("badSwiftTag", joined)
            self.assertIn("@unknownvitest", joined)

    def test_b2_failing_native_test_fails_naming_entry_test_and_state(self) -> None:
        """@task-P08 B2: failing linked Python unittest and Swift/Vitest/pytest results fail naming entry, test, and failed."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            entry_id = "consent-20261211-01"
            _write_consent_entry(fixture, entry_id)
            tests_dir = fixture / "features/consent/tests"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_failing_consent.py").write_text(
                "import unittest\n"
                "class FailingConsentTest(unittest.TestCase):\n"
                "    def test_consent_fails(self) -> None:\n"
                f'        """@task-P08 @entry-{entry_id} fails intentionally."""\n'
                "        self.assertEqual(1, 2)\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "test: failing linked unittest")

            proc = _run_cli_coverage(fixture, "--base", base_sha)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(entry_id, proc.stderr)
            self.assertIn("test_consent_fails", proc.stderr)
            self.assertIn("state=failed", proc.stderr)

            # Also verify Swift Testing, Vitest, and pytest failing results in --verify-results mode.
            (tests_dir / "ConsentTests.swift").write_text(
                "import Testing\n"
                "struct ConsentSuite {\n"
                f'    @Test("@task-P08 @entry-{entry_id} swift check")\n'
                "    func swiftConsentCheck() {}\n"
                "}\n",
                encoding="utf-8",
            )
            (tests_dir / "consent.test.ts").write_text(
                f'it("@task-P08 @entry-{entry_id} vitest check", () => {{}});\n',
                encoding="utf-8",
            )
            (tests_dir / "test_pytest_style.py").write_text(
                "import pytest\n"
                '@pytest.mark.task("P08")\n'
                f'@pytest.mark.entry("{entry_id}")\n'
                "def test_pytest_consent() -> None:\n"
                "    assert False\n",
                encoding="utf-8",
            )
            head_sha = _commit_all(fixture, "test: add Swift, Vitest, and pytest linked tests")
            results_dir = fixture / "build/results"
            write_result_bundle(
                results_dir / "multi.json",
                ResultBundle(
                    schema_version=RESULT_SCHEMA_VERSION,
                    commit=head_sha,
                    dirty=False,
                    worktree_fingerprint="clean",
                    runner="ci",
                    mode="host",
                    results=(
                        TestExecutionRecord(
                            "features/consent/tests/test_failing_consent.py::FailingConsentTest::test_consent_fails",
                            "features/consent/tests/test_failing_consent.py",
                            "test_consent_fails", "unittest", TestOutcomeStatus.PASSED, ("P08",), (entry_id,),
                        ),
                        TestExecutionRecord(
                            "features/consent/tests/ConsentTests.swift::ConsentSuite::swiftConsentCheck",
                            "features/consent/tests/ConsentTests.swift",
                            "swiftConsentCheck", "swift-test", TestOutcomeStatus.FAILED, ("P08",), (entry_id,), "expectation failed",
                        ),
                        TestExecutionRecord(
                            f"features/consent/tests/consent.test.ts::@task-P08 @entry-{entry_id} vitest check",
                            "features/consent/tests/consent.test.ts",
                            f"@task-P08 @entry-{entry_id} vitest check", "vitest", TestOutcomeStatus.FAILED, ("P08",), (entry_id,), "assertion failed",
                        ),
                        TestExecutionRecord(
                            "features/consent/tests/test_pytest_style.py::test_pytest_consent",
                            "features/consent/tests/test_pytest_style.py",
                            "test_pytest_consent", "pytest", TestOutcomeStatus.FAILED, ("P08",), (entry_id,), "assert False",
                        ),
                    ),
                ),
            )
            res = check_behavioral_coverage(
                fixture, base=base_sha, verify_results=True, commit=head_sha, results_dir=results_dir
            )
            joined = "\n".join(res.errors)
            for name in ("swiftConsentCheck", "vitest check", "test_pytest_consent"):
                self.assertIn(name, joined)
            self.assertIn("state=failed", joined)
            self.assertIn(entry_id, joined)

    def test_b2_skipped_native_test_fails_naming_entry_test_and_state(self) -> None:
        """@task-P08 B2: skipped linked native tests fail naming the entry, test, and skipped state."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            entry_id = "consent-20261211-01"
            _write_consent_entry(fixture, entry_id)
            tests_dir = fixture / "features/consent/tests"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_skipped_consent.py").write_text(
                "import unittest\n"
                "class SkippedConsentTest(unittest.TestCase):\n"
                "    def test_runtime_skip(self) -> None:\n"
                f'        """@task-P08 @entry-{entry_id} skips at runtime."""\n'
                '        self.skipTest("not allowed to skip")\n',
                encoding="utf-8",
            )
            _commit_all(fixture, "test: runtime skipped linked test")

            proc = _run_cli_coverage(fixture, "--base", base_sha)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(entry_id, proc.stderr)
            self.assertIn("test_runtime_skip", proc.stderr)
            self.assertIn("state=skipped", proc.stderr)

            # Also verify static skips across Swift Testing, Vitest, and pytest.
            (tests_dir / "SkippedTests.swift").write_text(
                "import Testing\n"
                "struct SkippedSuite {\n"
                f'    @Test("@task-P08 @entry-{entry_id} swift disabled", .disabled("nope"))\n'
                "    func swiftSkipped() {}\n"
                "}\n",
                encoding="utf-8",
            )
            (tests_dir / "skipped.test.ts").write_text(
                f'it.skip("@task-P08 @entry-{entry_id} vitest skipped", () => {{}});\n',
                encoding="utf-8",
            )
            (tests_dir / "test_pytest_skipped.py").write_text(
                "import pytest\n"
                '@pytest.mark.skip(reason="nope")\n'
                '@pytest.mark.task("P08")\n'
                f'@pytest.mark.entry("{entry_id}")\n'
                "def test_pytest_skip() -> None:\n"
                "    assert True\n",
                encoding="utf-8",
            )
            head_sha = _commit_all(fixture, "test: static skips across Swift, Vitest, and pytest")
            res = check_behavioral_coverage(fixture, base=base_sha, verify_results=True, commit=head_sha)
            joined = "\n".join(res.errors)
            for name in ("swiftSkipped", "vitest skipped", "test_pytest_skip"):
                self.assertIn(name, joined)
            self.assertIn("state=skipped", joined)

    def test_b3_passing_linked_test_writes_exact_commit_results_and_rejects_parent_commit(self) -> None:
        """@task-P08 B3: passing linked test passes writing exact commit SHA, and parent-commit results fail."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            entry_id = "consent-20261211-01"
            _write_consent_entry(fixture, entry_id)
            tests_dir = fixture / "features/consent/tests"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_passing_consent.py").write_text(
                "import unittest\n"
                "class PassingConsentTest(unittest.TestCase):\n"
                "    def test_consent_passes(self) -> None:\n"
                f'        """@task-P08 @entry-{entry_id} passes cleanly."""\n'
                "        self.assertEqual(2 + 2, 4)\n",
                encoding="utf-8",
            )
            commit_c1 = _commit_all(fixture, "feat: passing linked behavioral test")

            results_dir = fixture / "build/results"
            proc_c1 = _run_cli_coverage(fixture, "--base", base_sha, "--results-dir", str(results_dir))
            self.assertEqual(proc_c1.returncode, 0, proc_c1.stderr)
            self.assertIn("BDD-01: OK", proc_c1.stdout)

            result_file = results_dir / BEHAVIORAL_RESULTS_FILENAME
            self.assertTrue(result_file.is_file())
            written = json.loads(result_file.read_text(encoding="utf-8"))
            self.assertEqual(written["commit"], commit_c1)
            self.assertFalse(written["dirty"])

            # Verify-results passes on C1 itself.
            verify_c1 = _run_cli_coverage(
                fixture, "--base", base_sha, "--verify-results", "--commit", commit_c1, "--results-dir", str(results_dir)
            )
            self.assertEqual(verify_c1.returncode, 0, verify_c1.stderr)

            # Advance to child commit C2 while keeping C1's results: must fail naming commit mismatch.
            (fixture / "features/consent/notes.md").write_text("# Note on child commit\n", encoding="utf-8")
            commit_c2 = _commit_all(fixture, "docs: child commit reusing parent results")
            verify_c2 = _run_cli_coverage(
                fixture, "--base", base_sha, "--verify-results", "--commit", commit_c2, "--results-dir", str(results_dir)
            )
            self.assertNotEqual(verify_c2.returncode, 0)
            self.assertIn(commit_c1, verify_c2.stderr)
            self.assertIn(commit_c2, verify_c2.stderr)

    def test_b4_test_tagged_with_unknown_changelog_entry_fails_naming_tag(self) -> None:
        """@task-P08 B4: a native test tagged with a changelog entry ID held by no changelog fails naming the tag."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            ghost_entry = "consent-20261211-99"
            tests_dir = fixture / "features/consent/tests"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_ghost_entry.py").write_text(
                "import unittest\n"
                "class GhostEntryTest(unittest.TestCase):\n"
                "    def test_ghost(self) -> None:\n"
                f'        """@task-P08 @entry-{ghost_entry} points to nonexistent entry."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "test: unknown changelog entry tag")

            proc = _run_cli_coverage(fixture, "--base", base_sha)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(f"@entry-{ghost_entry}", proc.stderr)
            self.assertIn("unknown changelog entry", proc.stderr)

    def test_b5_failing_existing_task_test_in_affected_closure_fails(self) -> None:
        """@task-P08 B5: a failing pre-existing task-tagged test in the affected closure fails even when its entry is not new."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p08_fixture_repo(Path(tmp))
            entry_id = "consent-20261210-01"
            _write_consent_entry(fixture, entry_id, "Prior released behavior.")
            (fixture / "features/consent/logic.py").write_text("def is_allowed() -> bool:\n    return True\n", encoding="utf-8")
            tests_dir = fixture / "features/consent/tests"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_existing_consent.py").write_text(
                "import unittest\n"
                "from pathlib import Path\n"
                "class ExistingConsentTest(unittest.TestCase):\n"
                "    def test_existing_behavior(self) -> None:\n"
                f'        """@task-P08 @entry-{entry_id} verifies existing consent behavior."""\n'
                '        src = (Path(__file__).resolve().parents[1] / "logic.py").read_text(encoding="utf-8")\n'
                '        self.assertIn("return True", src)\n',
                encoding="utf-8",
            )
            old_base = _commit_all(fixture, "feat: baseline existing behavior and test")

            # Now break logic.py without adding any new changelog entry (entry_id is NOT new).
            (fixture / "features/consent/logic.py").write_text("def is_allowed() -> bool:\n    return False\n", encoding="utf-8")
            _commit_all(fixture, "refactor: break consent logic\n\nNo-Behavior-Change: consent: internal edit")

            proc = _run_cli_coverage(fixture, "--base", old_base)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("test_existing_behavior", proc.stderr)
            self.assertIn("state=failed", proc.stderr)

    def test_b5_task_tag_naming_no_active_card_fails_naming_tag(self) -> None:
        """@task-P08 B5: a task tag naming an unknown or Deferred card fails naming the tag."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            tests_dir = fixture / "features/consent/tests"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_bad_cards.py").write_text(
                "import unittest\n"
                "class BadCardTest(unittest.TestCase):\n"
                "    def test_unknown_card(self) -> None:\n"
                '        """@task-999Z unknown task card."""\n'
                "        self.assertTrue(True)\n"
                "    def test_deferred_card(self) -> None:\n"
                '        """@task-047 deferred R2 card must not be active in R1."""\n'
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "test: inactive and unknown task tags")

            proc = _run_cli_coverage(fixture, "--base", base_sha)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("@task-999Z", proc.stderr)
            self.assertIn("@task-047", proc.stderr)
            self.assertIn("names no active R1 card", proc.stderr)

    def test_b7_host_check_runs_only_plain_test_and_excludes_device_agent_release(self) -> None:
        """@task-P08 B7: host check runs only plain tests and skips device, agent, and release tests."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            entry_id = "consent-20261211-01"
            _write_consent_entry(fixture, entry_id)
            tests_dir = fixture / "features/consent/tests"
            tests_dir.mkdir(parents=True)
            marker_dir = fixture / "build/sentinels"
            (tests_dir / "test_scopes.py").write_text(
                "import unittest\n"
                "from pathlib import Path\n"
                "MARKER_DIR = Path(__file__).resolve().parents[3] / 'build/sentinels'\n"
                "class ScopeTests(unittest.TestCase):\n"
                "    def test_plain_behavior(self) -> None:\n"
                f'        """@task-P08 @entry-{entry_id} plain host behavioral check."""\n'
                "        MARKER_DIR.mkdir(parents=True, exist_ok=True)\n"
                "        (MARKER_DIR / 'plain.ran').write_text('ok', encoding='utf-8')\n"
                "        self.assertTrue(True)\n"
                "    def test_device_only(self) -> None:\n"
                '        """@task-P08 @device must not run on host."""\n'
                "        MARKER_DIR.mkdir(parents=True, exist_ok=True)\n"
                "        (MARKER_DIR / 'device.ran').write_text('bad', encoding='utf-8')\n"
                "        self.fail('device test executed during host check')\n"
                "    def test_agent_only(self) -> None:\n"
                '        """@task-P08 @agent must not run on host."""\n'
                "        MARKER_DIR.mkdir(parents=True, exist_ok=True)\n"
                "        (MARKER_DIR / 'agent.ran').write_text('bad', encoding='utf-8')\n"
                "        self.fail('agent test executed during host check')\n"
                "    def test_release_only(self) -> None:\n"
                '        """@task-P08 @release must not run on host."""\n'
                "        MARKER_DIR.mkdir(parents=True, exist_ok=True)\n"
                "        (MARKER_DIR / 'release.ran').write_text('ok', encoding='utf-8')\n"
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "feat: add plain plus device, agent, and release tests")

            proc = _run_cli_coverage(fixture, "--base", base_sha)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue((marker_dir / "plain.ran").is_file())
            self.assertFalse((marker_dir / "device.ran").exists())
            self.assertFalse((marker_dir / "agent.ran").exists())
            self.assertFalse((marker_dir / "release.ran").exists())

            # Verify explicit release mode selects the release-tagged test.
            payload_dir = fixture / "build/release"
            payload_dir.mkdir(parents=True, exist_ok=True)
            rel_proc = _run_cli_coverage(
                fixture,
                "--base",
                base_sha,
                "--mode",
                "release",
                "--tag",
                "@release",
                "--payload",
                str(payload_dir),
            )
            self.assertNotEqual(rel_proc.returncode, 0)  # entry_id has no release-tagged test
            self.assertTrue((marker_dir / "release.ran").is_file())

    def test_b8_pinned_repository_with_unknown_task_tag_fails_naming_tag_and_repo(self) -> None:
        """@task-P08 B8: a pinned repository whose task tag names no active card fails naming tag and repo."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture, base_sha = _init_p08_fixture_repo(tmp_path)

            # Create a fixture pinned unpolar-inference git repo.
            pinned_repo = tmp_path / "unpolar-inference"
            pinned_repo.mkdir()
            _git(pinned_repo, "init", "-b", "main")
            _git(pinned_repo, "config", "user.name", "Fixture User")
            _git(pinned_repo, "config", "user.email", "fixture@unpolar.invalid")
            (pinned_repo / "Tests/DecisionKitTests").mkdir(parents=True)
            (pinned_repo / "Tests/DecisionKitTests/EngineTests.swift").write_text(
                "import Testing\n"
                "struct EngineTests {\n"
                '    @Test("@task-UNKNOWN99 verifies engine")\n'
                "    func invalidPinnedTaskTag() {}\n"
                "}\n",
                encoding="utf-8",
            )
            bad_rev = _commit_all(pinned_repo, "test: unknown task tag in pinned inference repo")

            (fixture / "Package.resolved").write_text(
                json.dumps(
                    {
                        "pins": [
                            {
                                "identity": "unpolar-inference",
                                "kind": "remoteSourceControl",
                                "location": str(pinned_repo),
                                "state": {"revision": bad_rev, "version": "0.1.0"},
                            }
                        ],
                        "version": 2,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "chore: pin unpolar-inference with bad task tag")

            proc = _run_cli_coverage(fixture, "--base", base_sha)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("@task-UNKNOWN99", proc.stderr)
            self.assertIn("unpolar-inference", proc.stderr)

            # Fix the tag in pinned repo, bump pin, and confirm pass.
            (pinned_repo / "Tests/DecisionKitTests/EngineTests.swift").write_text(
                "import Testing\n"
                "struct EngineTests {\n"
                '    @Test("@task-066c verifies engine")\n'
                "    func validPinnedTaskTag() {}\n"
                "}\n",
                encoding="utf-8",
            )
            good_rev = _commit_all(pinned_repo, "test: valid active R1 task tag in inference repo")
            (fixture / "Package.resolved").write_text(
                json.dumps(
                    {
                        "pins": [
                            {
                                "identity": "unpolar-inference",
                                "kind": "remoteSourceControl",
                                "location": str(pinned_repo),
                                "state": {"revision": good_rev, "version": "0.1.1"},
                            }
                        ],
                        "version": 2,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            _commit_all(fixture, "chore: bump pin to valid task tag")
            ok_proc = _run_cli_coverage(fixture, "--base", base_sha)
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
            self.assertIn("pinned_repos=1", ok_proc.stdout)

    def test_a1_unqualified_test_runner_in_lockfile_triggers_protected_path_policy_gate(self) -> None:
        """@task-P08 A1: adding an unqualified test runner to a lock file is flagged as protected (PKG-01)."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            lock_path = fixture / "uv.lock"
            lock_path.write_text(
                lock_path.read_text(encoding="utf-8") + '\n[[package]]\nname = "unqualified-gherkin-runner"\n',
                encoding="utf-8",
            )
            _commit_all(fixture, "test: add unqualified runner to uv.lock")

            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual((code, errors), (0, []))
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn("protected=uv.lock", rendered)

    def test_a2_scenario_coverage_skill_mixed_edit_blocks_policy_gate_not_pre_commit(self) -> None:
        """@task-P08 A2: editing scenario-coverage skill with a product file passes pre-commit and blocks POL-01."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp), with_hooks=True)
            skill_path = fixture / SCENARIO_SKILL_REL
            skill_path.write_text(
                skill_path.read_text(encoding="utf-8") + "\nAdditional audit note.\n",
                encoding="utf-8",
            )
            product_rel = "features/consent/note.txt"
            (fixture / product_rel).write_text("product edit with skill\n", encoding="utf-8")
            _git(fixture, "add", SCENARIO_SKILL_REL, product_rel)

            commit = _git(fixture, "commit", "-m", "test: edit scenario-coverage skill with product file")
            self.assertEqual(
                commit.returncode,
                0,
                f"Local pre-commit unexpectedly blocked mixed skill edit:\n{commit.stdout}\n{commit.stderr}",
            )

            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual((code, errors), (0, []))
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={SCENARIO_SKILL_REL}", rendered)
            self.assertIn(f"verification_skill={SCENARIO_SKILL_REL}", rendered)
            self.assertTrue((REPO_ROOT / PROTECTED_PATHS_REL).is_file())

    def test_a3_section_11_states_native_tag_rule_once_and_bdd01_names_native_runners(self) -> None:
        """@task-P08 A3: native tag rule lives once in section 11 and BDD-01 names native runners without external BDD."""
        arch_root = REPO_ROOT / "docs/architecture"
        tag_rule_homes: list[str] = []
        for md_file in sorted(arch_root.rglob("*.md")):
            rel = md_file.relative_to(arch_root).as_posix()
            if rel.startswith(("r1-delivery/", "r2-delivery/", "optimization-delivery/")):
                continue
            text = md_file.read_text(encoding="utf-8")
            if "Per-language native test syntax" in text or "@entry-<entry-id>" in text:
                tag_rule_homes.append(rel)
        self.assertEqual(tag_rule_homes, ["11-versioning-architecture.md"])

        enforcement = (arch_root / "20-enforcement.md").read_text(encoding="utf-8")
        bdd_lines = [line for line in enforcement.splitlines() if line.startswith("| BDD-01 |")]
        self.assertEqual(len(bdd_lines), 1)
        bdd_row = bdd_lines[0]
        for token in ("make check", "@Test", "Vitest", "XCUITest", "pytest", "tools/repo check-behavioral-coverage"):
            self.assertIn(token, bdd_row)
        self.assertIn("replacing the unqualified Swift 6 Gherkin", bdd_row)

        root_agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(".agents/skills/scenario-coverage/SKILL.md", root_agents)

    def test_missing_origin_main_without_base_fails_closed(self) -> None:
        """@task-P08 regression: omitting --base when origin/main is absent fails closed."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p08_fixture_repo(Path(tmp))
            assert _git(fixture, "update-ref", "-d", "refs/remotes/origin/main").returncode == 0
            proc = _run_cli_coverage(fixture)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("origin/main", proc.stderr)


if __name__ == "__main__":
    unittest.main()
