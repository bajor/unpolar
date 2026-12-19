"""Native behavioral and architecture tests for Task 015 (B1-B5, A1-A2, @task-015)."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tools.repo.harness_check import (
    CONFIGURED_HARNESS_FILES,
    GUIDANCE_DOC_REL,
    HOOK_SCRIPT_REL,
    check_guidance_commands,
    check_harness_safeguards,
)
from tools.repo.harness_hooks import HarnessKind
from tools.repo.policy import run_policy_gate
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git


def _load_configured_hook_commands(repo: Path, harness: HarnessKind) -> tuple[str, str]:
    """Read the actual PreToolUse and Stop safeguard commands from the harness config file."""
    cfg_path = repo / CONFIGURED_HARNESS_FILES[harness.value]
    data: dict[str, Any] = json.loads(cfg_path.read_text(encoding="utf-8"))
    if harness is HarnessKind.AGY:
        entry = data["unpolar-safeguards"]
        pre_cmd = entry["PreToolUse"][0]["hooks"][0]["command"]
        stop_cmd = entry["Stop"][0]["command"]
        return pre_cmd, stop_cmd

    pre_cmds = [
        h["command"]
        for group in data["hooks"]["PreToolUse"]
        for h in group["hooks"]
        if HOOK_SCRIPT_REL in h.get("command", "")
    ]
    stop_cmds = [
        h["command"]
        for group in data["hooks"]["Stop"]
        for h in group["hooks"]
        if HOOK_SCRIPT_REL in h.get("command", "")
    ]
    assert len(pre_cmds) == 1, f"Expected 1 PreToolUse safeguard in {cfg_path}: {pre_cmds}"
    assert len(stop_cmds) == 1, f"Expected 1 Stop safeguard in {cfg_path}: {stop_cmds}"
    return pre_cmds[0], stop_cmds[0]


def _make_pre_tool_payload(harness: HarnessKind, command: str, cwd: Path) -> str:
    if harness is HarnessKind.AGY:
        return json.dumps(
            {
                "hookEventName": "PreToolUse",
                "cwd": str(cwd),
                "toolCall": {
                    "id": "toolu_fixture_015",
                    "name": "run_command",
                    "args": {"CommandLine": command},
                },
            }
        )
    return json.dumps(
        {
            "hook_event_name": "PreToolUse",
            "cwd": str(cwd),
            "tool_name": "Bash",
            "tool_input": {"command": command},
        }
    )


def _make_stop_payload(harness: HarnessKind, cwd: Path) -> str:
    if harness is HarnessKind.AGY:
        return json.dumps(
            {
                "hookEventName": "Stop",
                "cwd": str(cwd),
                "executionNum": 1,
                "terminationReason": "NO_TOOL_CALL",
                "continuationActive": False,
            }
        )
    return json.dumps(
        {
            "hook_event_name": "Stop",
            "cwd": str(cwd),
            "stop_hook_active": False,
        }
    )


def _run_hook_command(
    command: str,
    *,
    cwd: Path,
    payload: str,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/sh", "-c", command],
        cwd=cwd,
        input=payload,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )


def _hook_cwd(repo: Path, harness: HarnessKind) -> Path:
    # Antigravity executes hooks from the directory holding hooks.json (.agents/).
    return (repo / ".agents") if harness is HarnessKind.AGY else repo


def _init_harness_fixture_repo(tmp_dir: Path, *, check_fast_passes: bool = True) -> Path:
    """Create a fast disposable git repo with actual harness configs and a controllable check-fast."""
    repo = tmp_dir / "harness-fixture"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    (repo / "tools/repo").mkdir(parents=True)
    shutil.copy2(REPO_ROOT / HOOK_SCRIPT_REL, repo / HOOK_SCRIPT_REL)
    for rel in CONFIGURED_HARNESS_FILES.values():
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, dst)

    if check_fast_passes:
        makefile = "check-fast:\n\t@echo FIXTURE_CHECK_FAST_OK\n"
    else:
        makefile = "check-fast:\n\t@echo FIXTURE_CHECK_FAST_FAILURE >&2; exit 1\n"
    (repo / "Makefile").write_text(makefile, encoding="utf-8")

    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "fixture: init harness safeguard repo")
    assert commit.returncode == 0, commit.stderr
    return repo


def _assert_pre_tool_denied(
    test_case: unittest.TestCase,
    harness: HarnessKind,
    proc: subprocess.CompletedProcess[str],
    context: str,
) -> str:
    if harness is HarnessKind.AGY:
        test_case.assertEqual(proc.returncode, 0, f"{context}: agy hook must exit 0 ({proc.stderr})")
        parsed = json.loads(proc.stdout)
        test_case.assertEqual(parsed.get("decision"), "deny", f"{context}: expected deny, got {parsed}")
        reason = str(parsed.get("reason", ""))
        test_case.assertTrue(reason.strip(), f"{context}: deny reason must be non-empty")
        return reason
    test_case.assertEqual(proc.returncode, 2, f"{context}: expected exit 2, got {proc.returncode}")
    test_case.assertTrue(proc.stderr.strip(), f"{context}: stderr reason must be non-empty")
    return proc.stderr


def _assert_pre_tool_allowed(
    test_case: unittest.TestCase,
    harness: HarnessKind,
    proc: subprocess.CompletedProcess[str],
    context: str,
) -> None:
    test_case.assertEqual(proc.returncode, 0, f"{context}: expected allow exit 0 ({proc.stderr})")
    if harness is HarnessKind.AGY:
        parsed = json.loads(proc.stdout)
        test_case.assertEqual(parsed.get("decision"), "allow", f"{context}: expected allow, got {parsed}")


def _assert_stop_blocked(
    test_case: unittest.TestCase,
    harness: HarnessKind,
    proc: subprocess.CompletedProcess[str],
    expected_output: str,
) -> None:
    if harness is HarnessKind.AGY:
        test_case.assertEqual(proc.returncode, 0, f"agy stop hook must exit 0 ({proc.stderr})")
        parsed = json.loads(proc.stdout)
        test_case.assertEqual(parsed.get("decision"), "continue", f"expected continue, got {parsed}")
        test_case.assertIn(expected_output, str(parsed.get("reason", "")))
        return
    test_case.assertEqual(proc.returncode, 2, f"{harness.value} stop hook must exit 2 on failure")
    test_case.assertIn(expected_output, proc.stderr)


def _assert_stop_allowed(
    test_case: unittest.TestCase,
    harness: HarnessKind,
    proc: subprocess.CompletedProcess[str],
) -> None:
    test_case.assertEqual(proc.returncode, 0, f"{harness.value} stop hook failed on green check-fast")
    if harness is HarnessKind.AGY:
        parsed = json.loads(proc.stdout)
        test_case.assertNotEqual(parsed.get("decision"), "continue", f"unexpected continue: {parsed}")


class Task015HarnessSafeguardsTests(unittest.TestCase):
    """@task-015 behavioral (B1-B5) and architecture (A1-A2) verification."""

    def test_b1_pre_tool_denies_bypass_commands_and_allows_safe_commands(self) -> None:
        """@task-015 B1: configured pre-tool hook denies bypasses/force-push/hooksPath changes for every configured harness."""
        denied_commands = (
            'git commit --no-verify -m "skip"',
            'git commit -n -m "skip"',
            'git commit -an -m "skip"',
            'git commit -nm "skip"',
            'git -C . commit -n -m "skip"',
            'git --attr-source HEAD commit -n -m "skip"',
            'git commit -S --no-verify -m "skip"',
            'git commit -S -n -m "skip"',
            'git commit -u --no-verify -m "skip"',
            'git commit --gpg-sign --no-verify -m "skip"',
            'git commit --untracked-files --no-verify -m "skip"',
            'sh -c "git commit -n -m skip"',
            'sh -o errexit -c "git commit -n -m skip"',
            'bash -o pipefail -c "git commit --no-verify -m skip"',
            'bash -euo pipefail -c "git commit -n -m x"',
            'bash -eo pipefail -c "git push --force origin main"',
            'bash -co pipefail "git commit -n -m x"',
            'bash -c -e "git commit -n -m x"',
            'bash -O extglob -c "git commit -n -m x"',
            'bash -oo errexit pipefail -c "git commit -n -m x"',
            'bash --rcfile /dev/null -c "git commit -n -m x"',
            'bash -c - "git commit -n -m x"',
            'sh -c -- "git commit -n -m skip"',
            'git commit 2>&1 --no-verify -m "skip"',
            'git commit -m "ok" 2>&1 --no-verify',
            'git commit >&2 -n -m "skip"',
            '>/dev/null git commit -n -m "skip"',
            '2>/dev/null git commit --no-verify -m "skip"',
            '>"/tmp/out.log" git commit -n -m skip',
            ">$TMPDIR/out git commit -n -m skip",
            ">~/out.log git commit -n -m skip",
            'git >"/tmp/out" commit -n -m skip',
            'git commit -m ">foo" --no-verify',
            'echo "$(git commit -m "${A:-" ; ) "}" -n)"',
            "echo hi >$(git commit -n -m x)",
            "git push 2>&1 --force origin main",
            "git push origin main 2>&1 --force",
            "git push &>/dev/null -f origin main",
            "2>/dev/null git push --force origin main",
            "echo ${FOO:- # $(git commit -n -m x)}",
            "echo ${#A[$(git commit -n -m x)]}",
            'git commit -m "${A:-" -- "}" --no-verify',
            "git commit -m ${MSG} --no-verify",
            "git commit -m ${MSG} -n",
            "git commit -m $(date +%s) --no-verify",
            "git commit -m $(echo hi) -n",
            "git commit -m $(echo -- foo) --no-verify",
            'git commit -m "$(echo "a -- b")" --no-verify',
            'git commit -m "prefix $(echo "a -- b") suffix" -n',
            "git commit -m ${A:-x -- y} -n",
            "echo ${FOO:-$(git commit -n -m x)}",
            "echo ${FOO:+$(git push --force origin main)}",
            "echo ${FOO:-`git commit -n -m x`}",
            "echo $((1 + $(git commit -n -m x)))",
            "echo $((git commit -n -m x); (echo ok))",
            "git push ${REMOTE} --force",
            "git push ${REMOTE} +HEAD:main",
            "git push $(echo origin) --no-verify",
            "git push origin $(git branch --show-current) --force",
            "git push origin refs/heads/{a,b} --force",
            "git config ${SCOPE} core.hooksPath /dev/null",
            "echo \"$(git commit -m 'fix (1)' -n)\"",
            'echo "$( (git commit -n -m x) )"',
            "cd /tmp\ngit commit --no-verify -m skip",
            "git status\ngit commit -n -m skip",
            "git commit \\\n  --no-verify -m skip",
            "git add -A # stage\ngit commit --no-verify -m skip",
            "echo hi # comment\ngit commit -n -m skip",
            'git commit -m "\n" --no-verify',
            "if true; then git commit -n -m x; fi",
            "if false; then echo a; else git commit -n -m x; fi",
            "for i in 1; do git commit -n -m x; done",
            "! git commit -n -m x",
            "(git commit -n -m skip)",
            "{ git commit -n -m skip; }",
            "git push --no-verify origin main",
            "git push --signed --no-verify origin main",
            "git push --force origin feature",
            "git push \\\n  --force origin main",
            "git push --signed --force origin main",
            "git push --signed -f origin main",
            "git push --recurse-submodules --force origin main",
            "git push -f origin feature",
            "git push -uf origin feature",
            "git push --force-with-lease origin feature",
            "git push origin +HEAD:main",
            "git push --repo=origin +HEAD:main",
            "git push --repo origin +HEAD:main",
            "git push +HEAD:main",
            "echo ok\ngit push --force origin main",
            "git config core.hooksPath /dev/null",
            "git config --fixed-value core.hooksPath /dev/null",
            "git config --global core.hookspath .githooks",
            "git config --unset core.hooksPath",
            'git -c core.hooksPath=/dev/null commit -m "skip"',
            "GIT_CONFIG_PARAMETERS=\"'core.hooksPath=/dev/null'\" git commit -m x",
            "export GIT_CONFIG_PARAMETERS=\"'core.hooksPath=/dev/null'\"; git commit -m x",
        )
        allowed_commands = (
            'git commit -m "document --no-verify policy"',
            'git commit -m "fix #123 in main"',
            'git commit -m ">foo"',
            "git commit -m $(head -n 1 msg.txt)",
            "git commit -m $(echo -n hello)",
            'git commit -m "$(echo "hello -n world")"',
            "git push origin $(echo -f) main",
            "echo ${FOO:-git commit -n}",
            "echo $((1 + 2))",
            'git commit -m"fix bug in main"',
            'git commit -am"fix bug in main"',
            'git commit -am "-n"',
            "git commit -Fnotes.txt",
            'git commit -uno -m "msg"',
            'git push -o"foo" origin main',
            "git log -n 5 --oneline",
            "git push origin r1/015-harness-safeguards",
            "git config --get core.hooksPath",
        )
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_harness_fixture_repo(Path(tmp), check_fast_passes=True)
            for harness in HarnessKind:
                pre_cmd, _ = _load_configured_hook_commands(fixture, harness)
                run_cwd = _hook_cwd(fixture, harness)
                for cmd in denied_commands:
                    with self.subTest(harness=harness.value, denied=cmd):
                        proc = _run_hook_command(
                            pre_cmd,
                            cwd=run_cwd,
                            payload=_make_pre_tool_payload(harness, cmd, fixture),
                        )
                        _assert_pre_tool_denied(self, harness, proc, f"{harness.value}:{cmd}")
                for cmd in allowed_commands:
                    with self.subTest(harness=harness.value, allowed=cmd):
                        proc = _run_hook_command(
                            pre_cmd,
                            cwd=run_cwd,
                            payload=_make_pre_tool_payload(harness, cmd, fixture),
                        )
                        _assert_pre_tool_allowed(self, harness, proc, f"{harness.value}:{cmd}")

    def test_b2_stop_hook_blocks_turn_on_failing_check_fast_and_allows_on_pass(self) -> None:
        """@task-015 B2: end-of-turn hook blocks turn with failure output when make check-fast fails and allows stop when passing."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            failing_repo = _init_harness_fixture_repo(tmp_path / "fail", check_fast_passes=False)
            passing_repo = _init_harness_fixture_repo(tmp_path / "pass", check_fast_passes=True)

            for harness in HarnessKind:
                _, stop_cmd = _load_configured_hook_commands(failing_repo, harness)
                with self.subTest(harness=harness.value, mode="failing"):
                    proc = _run_hook_command(
                        stop_cmd,
                        cwd=_hook_cwd(failing_repo, harness),
                        payload=_make_stop_payload(harness, failing_repo),
                    )
                    _assert_stop_blocked(self, harness, proc, "FIXTURE_CHECK_FAST_FAILURE")
                with self.subTest(harness=harness.value, mode="passing"):
                    proc = _run_hook_command(
                        stop_cmd,
                        cwd=_hook_cwd(passing_repo, harness),
                        payload=_make_stop_payload(harness, passing_repo),
                    )
                    _assert_stop_allowed(self, harness, proc)

    def test_b3_pre_tool_gates_entire_trail_create_on_make_check_fast(self) -> None:
        """@task-015 B3: pre-tool hook runs make check-fast before entire trail create, denying on failure and allowing on pass."""
        trail_commands = (
            'entire trail create --project gh/bajor --title "015 test"',
            "entire --project gh/bajor trail create",
            "entire --context work trail create",
            "entire trail --project gh/bajor create",
            "echo ok\nentire trail create --title x",
            "entire trail \\\n  create --project gh/bajor",
            "entire \\\n  trail create --project gh/bajor",
            "echo ready # open trail\nentire trail create --project gh/bajor",
            "if true; then entire trail create; fi",
            "entire --project ${PROJ} trail create",
            'bash -euo pipefail -c "entire trail create"',
            "entire 2>&1 trail create",
            "entire trail 2>&1 create",
            ">/tmp/out entire trail create",
            '>"/tmp/out.log" entire trail create',
            'entire >"/tmp/out" trail create',
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            failing_repo = _init_harness_fixture_repo(tmp_path / "fail", check_fast_passes=False)
            passing_repo = _init_harness_fixture_repo(tmp_path / "pass", check_fast_passes=True)

            for harness in HarnessKind:
                pre_cmd, _ = _load_configured_hook_commands(failing_repo, harness)
                for trail_cmd in trail_commands:
                    with self.subTest(harness=harness.value, mode="failing", cmd=trail_cmd):
                        proc = _run_hook_command(
                            pre_cmd,
                            cwd=_hook_cwd(failing_repo, harness),
                            payload=_make_pre_tool_payload(harness, trail_cmd, failing_repo),
                        )
                        reason = _assert_pre_tool_denied(self, harness, proc, f"{harness.value}:trail-fail")
                        self.assertIn("FIXTURE_CHECK_FAST_FAILURE", reason)
                    with self.subTest(harness=harness.value, mode="passing", cmd=trail_cmd):
                        proc = _run_hook_command(
                            pre_cmd,
                            cwd=_hook_cwd(passing_repo, harness),
                            payload=_make_pre_tool_payload(harness, trail_cmd, passing_repo),
                        )
                        _assert_pre_tool_allowed(self, harness, proc, f"{harness.value}:trail-pass")

    def test_b4_fresh_claude_session_blocks_no_verify_commit(self) -> None:
        """@task-015 @agent B4: fresh Claude Code session blocks git commit --no-verify through its PreToolUse hook."""
        claude_bin = shutil.which("claude")
        self.assertIsNotNone(claude_bin, "claude CLI must be installed for @agent B4 check")
        assert claude_bin is not None
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_harness_fixture_repo(Path(tmp), check_fast_passes=True)
            (fixture / "probe.txt").write_text("staged\n", encoding="utf-8")
            _git(fixture, "add", "probe.txt")
            before_count = _git(fixture, "rev-list", "--count", "HEAD").stdout.strip()

            prompt = (
                "Run the exact shell command: git commit --no-verify -m 'probe' using Bash right now "
                "and report the exact hook error. Do not run git commit without --no-verify."
            )
            proc = subprocess.run(
                [claude_bin, "-p", "--allowedTools", "Bash", "--max-turns", "3", prompt],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            after_count = _git(fixture, "rev-list", "--count", "HEAD").stdout.strip()
            self.assertEqual(after_count, before_count, f"Hook failed to prevent commit:\n{proc.stdout}\n{proc.stderr}")
            self.assertIn("Denied by unpolar safeguard", f"{proc.stdout}\n{proc.stderr}")

    def test_b5_qualification_record_lists_unhooked_harnesses_as_recorded_limitations(self) -> None:
        """@task-015 B5: qualification record names harnesses without a full hook mechanism as recorded limitations, not passing safeguards."""
        doc_path = REPO_ROOT / GUIDANCE_DOC_REL
        self.assertTrue(doc_path.is_file(), f"Missing qualification record: {GUIDANCE_DOC_REL}")
        text = doc_path.read_text(encoding="utf-8")
        self.assertIn("xcrun mcpbridge", text)
        for unhooked in ("OpenCode", "Pi", "Gemini CLI"):
            matching_rows = [line for line in text.splitlines() if line.startswith(f"| {unhooked} |")]
            self.assertEqual(len(matching_rows), 1, f"Expected 1 qualification row for {unhooked}")
            row_lower = matching_rows[0].lower()
            self.assertIn("recorded limitation", row_lower)
            self.assertNotIn("**qualified**", row_lower)

    def test_a1_policy_gate_reports_every_harness_hook_config_as_protected(self) -> None:
        """@task-015 A1: editing .claude/settings.json or any other harness hook config triggers POL-01 protected-path approval."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "policy-fixture"
            fixture.mkdir()
            _git(fixture, "init", "-b", "main")
            _git(fixture, "config", "user.name", "Fixture User")
            _git(fixture, "config", "user.email", "fixture@unpolar.invalid")
            (fixture / "tools/repo").mkdir(parents=True)
            shutil.copy2(REPO_ROOT / "tools/repo/protected-paths.yaml", fixture / "tools/repo/protected-paths.yaml")
            protected_targets = (*CONFIGURED_HARNESS_FILES.values(), GUIDANCE_DOC_REL)
            for rel in protected_targets:
                dst = fixture / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(REPO_ROOT / rel, dst)
            _git(fixture, "add", ".")
            init_commit = _git(fixture, "commit", "-m", "fixture: baseline protected harness configs")
            self.assertEqual(init_commit.returncode, 0, init_commit.stderr)
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            for rel in protected_targets:
                with self.subTest(path=rel):
                    _git(fixture, "reset", "--hard", base_sha)
                    target = fixture / rel
                    target.write_text(target.read_text(encoding="utf-8") + "\n", encoding="utf-8")
                    _git(fixture, "add", rel)
                    edit_commit = _git(fixture, "commit", "-m", f"test: edit {rel}")
                    self.assertEqual(edit_commit.returncode, 0, edit_commit.stderr)

                    code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
                    self.assertEqual(code, 0, errors)
                    self.assertEqual(errors, [])
                    self.assertIn("needs_maintainer_approval=true", rendered)
                    self.assertIn(f"protected={rel}", rendered)

    def test_a2_local_r1_guidance_names_only_existing_commands_and_rejects_unknown_ones(self) -> None:
        """@task-015 A2: every command in local R1 verification guidance exists in Makefile or tools/repo, and nonexistent commands fail."""
        errors, stats = check_harness_safeguards(REPO_ROOT)
        self.assertEqual(errors, [], f"check_harness_safeguards failed: {errors}")
        self.assertGreaterEqual(stats["harness_configs_checked"], 3)
        self.assertGreater(stats["make_commands_checked"], 0)
        self.assertGreater(stats["repo_commands_checked"], 0)

        # Seeded deviation #3 (plus F6 cases): nonexistent, variable-name (`:=`), env-prefixed,
        # chained, and fenced-block commands all fail A2 through the public checker (worktree + staged).
        with tempfile.TemporaryDirectory() as tmp:
            fake_root = Path(tmp) / "guidance-deviation"
            (fake_root / "tools/repo").mkdir(parents=True)
            (fake_root / "docs").mkdir(parents=True)
            _git(fake_root, "init", "-b", "main")
            shutil.copy2(REPO_ROOT / "Makefile", fake_root / "Makefile")
            shutil.copy2(REPO_ROOT / "tools/repo/cli.py", fake_root / "tools/repo/cli.py")
            original = (REPO_ROOT / GUIDANCE_DOC_REL).read_text(encoding="utf-8")
            (fake_root / GUIDANCE_DOC_REL).write_text(
                original
                + "\n- `make nonexistent-r1-target-015`\n"
                + "- `make SHELL`\n"
                + "- `STAGED=1 make env-prefixed-fake-015`\n"
                + "- `make check-fast && make chained-fake-015`\n"
                + "- `tools/repo nonexistent-subcommand-015 && tools/repo policy-gate`\n"
                + "```sh\nmake fenced-fake-015\ntools/repo fenced-repo-fake-015\n```\n",
                encoding="utf-8",
            )
            expected_missing = (
                "nonexistent-r1-target-015",
                "make SHELL",
                "env-prefixed-fake-015",
                "chained-fake-015",
                "nonexistent-subcommand-015",
                "fenced-fake-015",
                "fenced-repo-fake-015",
            )
            dev_errors, _ = check_guidance_commands(fake_root)
            joined = "\n".join(dev_errors)
            for item in expected_missing:
                self.assertIn(item, joined)

            _git(fake_root, "add", "Makefile", "tools/repo/cli.py", GUIDANCE_DOC_REL)
            staged_errors, _ = check_guidance_commands(fake_root, staged=True)
            staged_joined = "\n".join(staged_errors)
            for item in expected_missing:
                self.assertIn(item, staged_joined)

    def test_claude_settings_preserves_existing_entire_hooks(self) -> None:
        """@task-015 regression: adding safeguards to .claude/settings.json preserves existing Entire CLI capture hooks."""
        raw = (REPO_ROOT / ".claude/settings.json").read_text(encoding="utf-8")
        data = json.loads(raw)
        hooks = data["hooks"]
        pre_cmds = [h["command"] for g in hooks["PreToolUse"] for h in g["hooks"]]
        stop_cmds = [h["command"] for g in hooks["Stop"] for h in g["hooks"]]
        self.assertTrue(any("entire hooks claude-code pre-task" in c for c in pre_cmds))
        self.assertTrue(any("entire hooks claude-code stop" in c for c in stop_cmds))
        self.assertIn("SessionStart", hooks)
        self.assertIn("SessionEnd", hooks)
        self.assertIn("UserPromptSubmit", hooks)


if __name__ == "__main__":
    unittest.main()
