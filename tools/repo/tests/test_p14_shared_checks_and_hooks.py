"""Native behavioral and architecture tests for P14 (B1-B4, A1-A3, @task-P14)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.agents_catalog import CATALOG_REL_PATH, check_agents_catalog
from tools.repo.architecture_sync import compute_tree_sha256
from tools.repo.docs_check import check_docs
from tools.repo.gen_steps import write_generated_workflows
from tools.repo.hooks_audit import check_hooks_and_ci
from tools.repo.install_hooks import (
    ENTIRE_SHIM_MARKER,
    UNPOLAR_HOOK_MARKER,
    install_hooks,
)
from tools.repo.licenses import generate_acknowledgements
from tools.repo.skills_sync import compute_grouped_catalog_sha256

REPO_ROOT = Path(__file__).resolve().parents[3]
SENSITIVE_ENV_KEYS = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "GIT_ASKPASS",
    "BASE_SHA",
    "BEFORE_SHA",
    "COMMIT",
    "REUSE_RESULTS",
    "HEAD_REF",
    "DEVICE_CLASS",
    "EVENT_NAME",
    "REF_NAME",
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "STAGED",
    "UNPOLAR_RELEASE",
    "GITHUB_EVENT_NAME",
    "GITHUB_REF",
    "GITHUB_STEP_SUMMARY",
    "GITHUB_OUTPUT",
    "ENTIRE_CHAINING_PRE_PUSH",
    "UNPOLAR_HOOK_NO_CHAIN",
)


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in SENSITIVE_ENV_KEYS}
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra:
        env.update(extra)
    return env


def _git(
    cwd: Path,
    *args: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _build_minimal_arch_lock(repo: Path) -> None:
    files_map: dict[str, str] = {}
    arch_root = repo / "docs/architecture"
    for path in sorted(arch_root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(arch_root).as_posix()
            files_map[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    lock = {
        "schema_version": 1,
        "repository": "https://github.com/bajor/unpolar-architecture.git",
        "commit": "b" * 40,
        "source_dir": "docs",
        "target_dir": "docs/architecture",
        "file_count": len(files_map),
        "tree_sha256": compute_tree_sha256(files_map),
        "upstream_external_targets": [],
        "files": [{"path": p, "sha256": files_map[p]} for p in sorted(files_map)],
    }
    (repo / "architecture.lock.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")


def _write_minimal_skills_and_registry(repo: Path) -> None:
    skill_dir = repo / ".agents/skills/simplicity-and-reuse"
    skill_dir.mkdir(parents=True, exist_ok=True)
    skill_md = skill_dir / "SKILL.md"
    skill_md.write_text("# simplicity-and-reuse\n", encoding="utf-8")
    skill_bytes = skill_md.read_bytes()
    digest = hashlib.sha256(skill_bytes).hexdigest()
    catalog_sha = compute_grouped_catalog_sha256({"SKILL.md": skill_bytes})
    tree_hash = compute_tree_sha256({"SKILL.md": digest})
    notices_dir = repo / ".agents/LICENSES"
    notices_dir.mkdir(parents=True, exist_ok=True)
    notice_file = notices_dir / "fixture-MIT.txt"
    notice_file.write_text("MIT License\n", encoding="utf-8")
    notice_digest = hashlib.sha256(notice_file.read_bytes()).hexdigest()
    notices_hash = compute_tree_sha256({"fixture-MIT.txt": notice_digest})
    skills_lock = {
        "schema_version": 1,
        "source": {
            "repository": "https://github.com/bajor/skills",
            "commit": "c" * 40,
        },
        "destination": ".agents/skills",
        "harness_links": {".claude/skills": "../.agents/skills"},
        "notices": {
            "destination": ".agents/LICENSES",
            "tree_sha256": notices_hash,
            "files": [{"path": "fixture-MIT.txt", "sha256": notice_digest, "mode": "100644"}],
        },
        "skills": {
            "simplicity-and-reuse": {
                "source_path": "skills/simplicity-and-reuse",
                "catalog_sha256": catalog_sha,
                "tree_sha256": tree_hash,
                "files": [{"path": "SKILL.md", "sha256": digest, "mode": "100644"}],
            }
        },
        "local_skills": [],
    }
    (repo / "skills.lock.json").write_text(json.dumps(skills_lock, indent=2) + "\n", encoding="utf-8")
    claude_dir = repo / ".claude"
    claude_dir.mkdir(exist_ok=True)
    os.symlink("../.agents/skills", claude_dir / "skills")

    modules_yaml = """schema: 1
target_tier: Free
target_release: R1
root_set:
  - AGENTS.md
  - LICENSE
  - Makefile
  - README.md
  - .gitignore
  - .python-version
  - pyproject.toml
  - uv.lock
  - modules.yaml
  - architecture.lock.json
  - skills.lock.json
  - licenses.yaml
  - platform/apple/shared/legal/ACKNOWLEDGEMENTS.md
  - .agents/**
  - .claude/**
  - .codex/**
  - .entire/**
  - .githooks/**
  - .github/workflows/**
  - .github/actionlint.yaml
  - tools/repo/**
modules:
  - id: docs
    path: docs
    kind: docs
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
"""
    (repo / "modules.yaml").write_text(modules_yaml, encoding="utf-8")


def _write_minimal_agents_and_catalog(repo: Path) -> None:
    (repo / "AGENTS.md").write_text(
        "# AGENTS.md: fixture\n\n## Rules\n\n"
        "- Keep links valid and avoid Mermaid blocks.\n"
        "- Keep code simple and cohesive.\n",
        encoding="utf-8",
    )
    catalog = {
        "schema": 1,
        "rules": [
            {
                "id": "fixture-01",
                "file": "AGENTS.md",
                "section": "Rules",
                "rule": "Keep links valid and avoid Mermaid blocks.",
                "classification": "automated",
                "gate": "DOCS-01",
                "command": "make check-fast",
                "stage": "C P B",
            },
            {
                "id": "fixture-02",
                "file": "AGENTS.md",
                "section": "Rules",
                "rule": "Keep code simple and cohesive.",
                "classification": "judgment",
                "skill": "simplicity-and-reuse",
            },
        ],
    }
    (repo / CATALOG_REL_PATH).write_text(yaml.safe_dump(catalog, sort_keys=False), encoding="utf-8")


def _init_p14_fixture(
    tmp_dir: Path,
    *,
    with_remote: bool = False,
    passing_test: bool = True,
    with_venv_symlink: bool = True,
) -> tuple[Path, Path | None]:
    repo = tmp_dir / "fixture-unpolar"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in ("LICENSE", "pyproject.toml", "uv.lock", ".python-version", ".gitignore", "Makefile"):
        shutil.copy2(REPO_ROOT / rel, repo / rel)

    (repo / "docs/architecture/r1-delivery/tasks").mkdir(parents=True)
    (repo / "docs/architecture/specs").mkdir(parents=True)
    (repo / "docs/architecture/02-product-business-architecture.md").write_text(
        "# 02. Product\n\n### Stable requirement references\n\n| ID | Required behavior |\n|---|---|\n"
        "| REQ-OPEN-SOURCE | Public repo builds free app. |\n| REQ-LOCAL-INFERENCE | On-device inference. |\n"
        "| REQ-COLLECTION-CHOICE | R2 opt-in collection. |\n",
        encoding="utf-8",
    )
    (repo / "docs/architecture/specs/r1-delivery-contract.yaml").write_text(
        "schema: 1\n"
        "r1_core_obligations: [{req_id: REQ-OPEN-SOURCE, portion: shipped, owner_module: platform-apple, owner_repositories: [github.com/bajor/unpolar]}]\n"
        "r1_group_i_obligations: [{req_id: REQ-LOCAL-INFERENCE, portion: on-device, owner_module: model-management, owner_repositories: [github.com/bajor/unpolar, github.com/bajor/unpolar-inference]}]\n"
        "excluded_r2_and_premium_obligations: [{req_id: REQ-COLLECTION-CHOICE, portion: opt-in, release: R2, tier: Free, category: collection}]\n",
        encoding="utf-8",
    )
    (repo / "docs/architecture/20-enforcement.md").write_text(
        "# 20. Enforcement\n\n| ID | Rule | Mechanism | Command | Stage |\n|---|---|---|---|---|\n"
        "| OWN-01 | Ownership | registry | `make check-fast` | C P B |\n"
        "| GEN-01 | Generators and delegation | check-hooks-and-ci | `make check-fast` | C P B |\n"
        "| DOCS-01 | Docs and catalog | check-docs | `make check-fast` | C P B |\n"
        "| SKL-01 | Skills lock | check-skills | `make check-fast` | C P B |\n"
        "| HYG-01 | Hygiene | check-hygiene | `make check-fast` | C P B |\n"
        "| OSS-01 | Open source | check-open-source | `make check-fast` | C P B |\n"
        "| TEST-01 | Unit tests | run-python-tests | `make check` | P B |\n"
        "| CHG-01 | Changelogs | check-changelog | `make check` | P B |\n"
        "| BDD-01 | Behavioral coverage | check-behavioral-coverage | `make check` | P B |\n"
        "| TRACE-01 | Traceability | check-traceability | `make check` | P B |\n"
        "| TINV-01 | Test inventory | check-traceability | `make check` | P B |\n"
        "| POL-01 | Protected paths | policy-gate | GitHub Actions | B |\n",
        encoding="utf-8",
    )
    (repo / "docs/architecture/r1-delivery/tasks/P14-shared-checks-and-hooks.md").write_text(
        '---\nid: "P14"\nstatus: Planned\n---\n# P14\n', encoding="utf-8"
    )
    (repo / "docs/architecture/specs/sample.json").write_text('{"ok": true}\n', encoding="utf-8")
    (repo / "README.md").write_text("# Fixture\n\n## Overview\n", encoding="utf-8")
    _build_minimal_arch_lock(repo)
    _write_minimal_skills_and_registry(repo)
    _write_minimal_agents_and_catalog(repo)

    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    tests_dir = repo / "tools/repo/tests"
    tests_dir.mkdir(parents=True)
    (tests_dir / "__init__.py").write_text("", encoding="utf-8")
    assertion = "self.assertTrue(True)" if passing_test else "self.assertEqual(1, 2)"
    (tests_dir / "test_fixture_contract.py").write_text(
        "import unittest\n\n\n"
        "class FixtureContractTests(unittest.TestCase):\n"
        "    def test_contract(self) -> None:\n"
        '        """@task-P14 fixture contract test."""\n'
        f"        {assertion}\n",
        encoding="utf-8",
    )

    shutil.copytree(REPO_ROOT / ".githooks", repo / ".githooks")
    for harness_rel in (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json"):
        dst_cfg = repo / harness_rel
        dst_cfg.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / harness_rel, dst_cfg)
    (repo / "docs/harness-safeguards-and-verification.md").write_text(
        "# Harness Safeguards\n\n- `make check-fast`\n- `tools/repo check-harness-safeguards`\n",
        encoding="utf-8",
    )
    (repo / ".github/workflows").mkdir(parents=True)
    wf_errors, _ = write_generated_workflows(repo)
    assert wf_errors == [], wf_errors
    shutil.copy2(REPO_ROOT / ".github/actionlint.yaml", repo / ".github/actionlint.yaml")
    fixture_licenses = (REPO_ROOT / "licenses.yaml").read_text(encoding="utf-8")
    fixture_licenses = fixture_licenses.replace("4fbd45cf0393898b627000fbf38b43a919e3b1a0", "c" * 40)
    notices = ".agents/LICENSES/pstack-MIT.txt .agents/LICENSES/dimillian-skills-MIT.txt platform/apple/shared/legal/MPL-2.0.txt"
    for notice in notices.split():
        fixture_licenses = fixture_licenses.replace(notice, ".agents/LICENSES/fixture-MIT.txt")
    (repo / "licenses.yaml").write_text(fixture_licenses, encoding="utf-8")
    ack_errors, _ = generate_acknowledgements(repo)
    assert ack_errors == [], ack_errors

    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "chore: fixture baseline")
    assert commit.returncode == 0, commit.stderr
    (repo / ".git/info/exclude").write_text(".venv\nbuild/\n", encoding="utf-8")
    # Remove symlinked .venv when testing real make bootstrap; otherwise keep fast symlink.
    if with_venv_symlink:
        os.symlink(REPO_ROOT / ".venv", repo / ".venv")

    bare: Path | None = None
    if with_remote:
        bare = tmp_dir / "origin.git"
        _git(tmp_dir, "init", "--bare", str(bare))
        _git(repo, "remote", "add", "origin", str(bare))
        push = _git(repo, "push", "-u", "origin", "main")
        assert push.returncode == 0, push.stderr
    return repo, bare


class P14SharedChecksAndHooksTests(unittest.TestCase):
    """@task-P14 behavioral (B1-B4) and architecture (A1-A3) verification."""

    def test_b1_pre_commit_blocks_staged_check_fast_violations_and_excludes_advisory(self) -> None:
        """@task-P14 B1: pre-commit refuses staged make check-fast violations while advisory STYLE-01 does not block."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p14_fixture(Path(tmp))
            code, msg = install_hooks(fixture)
            self.assertEqual(code, 0, msg)

            # Seed staged broken relative link violation.
            bad_doc = fixture / "docs/broken-link.md"
            bad_doc.write_text("# Broken\n\nSee [missing](missing-target.md).\n", encoding="utf-8")
            _git(fixture, "add", "docs/broken-link.md")
            commit = _git(fixture, "commit", "-m", "test: staged broken link")
            combined = f"{commit.stdout}\n{commit.stderr}"
            self.assertNotEqual(commit.returncode, 0, "pre-commit unexpectedly allowed broken link")
            self.assertIn("docs/broken-link.md", combined)
            self.assertIn("DOCS-LINK", combined)

            # Fix doc; ordinary commit succeeds without advisory visual-check / STYLE-01 blocking.
            bad_doc.write_text("# Valid\n\nSee [readme](../README.md#overview).\n", encoding="utf-8")
            _git(fixture, "add", "docs/broken-link.md")
            ok_commit = _git(fixture, "commit", "-m", "docs: valid link")
            self.assertEqual(ok_commit.returncode, 0, f"{ok_commit.stdout}\n{ok_commit.stderr}")
            self.assertNotIn("visual-check", f"{ok_commit.stdout}\n{ok_commit.stderr}")

    def test_b2_pre_push_blocks_failing_check_and_excludes_device_or_weekly_perf(self) -> None:
        """@task-P14 B2: pre-push refuses failing make check unit/contract test and allows docs-only push without PERF-09/PERF-12."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, bare = _init_p14_fixture(Path(tmp), with_remote=True)
            assert bare is not None
            code, msg = install_hooks(fixture)
            self.assertEqual(code, 0, msg)

            # Seed a docs-only commit: must push cleanly without PERF-09 or PERF-12.
            (fixture / "docs/note.md").write_text("# Note\n\nPlain docs update.\n", encoding="utf-8")
            _git(fixture, "add", "docs/note.md")
            self.assertEqual(_git(fixture, "commit", "-m", "docs: note").returncode, 0)
            ok_push = _git(fixture, "push", "origin", "main")
            ok_output = f"{ok_push.stdout}\n{ok_push.stderr}"
            self.assertEqual(ok_push.returncode, 0, ok_output)
            self.assertNotIn("check-r1-performance", ok_output)
            self.assertNotIn("check-perf-reports", ok_output)

            # Seed a failing contract assertion in tools/repo/tests/.
            test_file = fixture / "tools/repo/tests/test_fixture_contract.py"
            test_file.write_text(
                "import unittest\n\n\n"
                "class FixtureContractTests(unittest.TestCase):\n"
                "    def test_contract(self) -> None:\n"
                '        """@task-P14 seeded failing contract assertion."""\n'
                "        self.assertEqual(1, 2)\n",
                encoding="utf-8",
            )
            _git(fixture, "add", "tools/repo/tests/test_fixture_contract.py")
            # Commit passes pre-commit (fast checks only); push must be refused by pre-push make check.
            commit_res = _git(fixture, "commit", "-m", "test: seed failing contract assertion")
            self.assertEqual(commit_res.returncode, 0, f"{commit_res.stdout}\n{commit_res.stderr}")

            bad_push = _git(fixture, "push", "origin", "main")
            bad_output = f"{bad_push.stdout}\n{bad_push.stderr}"
            self.assertNotEqual(bad_push.returncode, 0, "pre-push unexpectedly allowed failing test")
            self.assertIn("TEST-01", bad_output)

            remote_head = _git(bare, "rev-parse", "refs/heads/main").stdout.strip()
            local_head = _git(fixture, "rev-parse", "HEAD").stdout.strip()
            self.assertNotEqual(remote_head, local_head)

    def test_b3_mermaid_and_wide_text_diagram_fail_check_fast_naming_file_and_rule(self) -> None:
        """@task-P14 B3: Mermaid block and 81-column text diagram fail make check-fast naming file and rule."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p14_fixture(Path(tmp))

            # 80-column text block must pass.
            ok_doc = fixture / "docs/ok-diagram.md"
            ok_doc.write_text(f"# OK\n\n```text\n{'a' * 80}\n```\n", encoding="utf-8")
            self.assertEqual(check_docs(fixture)[0], [])

            # Mermaid block must fail naming file and rule.
            mermaid_doc = fixture / "docs/bad-mermaid.md"
            mermaid_doc.write_text("# Bad\n\n```mermaid\ngraph TD\n  A --> B\n```\n", encoding="utf-8")
            _git(fixture, "add", "docs/bad-mermaid.md")
            run_mermaid = subprocess.run(
                ["make", "check-fast", "STAGED=1"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            out_mermaid = f"{run_mermaid.stdout}\n{run_mermaid.stderr}"
            self.assertNotEqual(run_mermaid.returncode, 0)
            self.assertIn("docs/bad-mermaid.md", out_mermaid)
            self.assertIn("DOCS-MERMAID", out_mermaid)
            _git(fixture, "reset", "HEAD", "--", "docs/bad-mermaid.md")
            mermaid_doc.unlink()

            # 81-column text diagram must fail naming file and rule.
            wide_doc = fixture / "docs/wide-text.md"
            wide_doc.write_text(f"# Wide\n\n```text\n{'x' * 81}\n```\n", encoding="utf-8")
            _git(fixture, "add", "docs/wide-text.md")
            run_wide = subprocess.run(
                ["make", "check-fast", "STAGED=1"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            out_wide = f"{run_wide.stdout}\n{run_wide.stderr}"
            self.assertNotEqual(run_wide.returncode, 0)
            self.assertIn("docs/wide-text.md", out_wide)
            self.assertIn("DOCS-DIAGRAM-WIDTH", out_wide)

    def test_b4_second_bootstrap_idempotent_preserves_entire_and_no_global_drift(self) -> None:
        """@task-P14 B4: make bootstrap run twice changes nothing, hooks run once, Entire capture runs, and global/upload config unchanged."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture, _ = _init_p14_fixture(tmp_path, with_remote=True, with_venv_symlink=False)
            hooks_dir = fixture / ".git/hooks"
            log_file = tmp_path / "hook-trace.log"
            global_git_cfg = tmp_path / "global.gitconfig"
            global_git_cfg.write_text("[user]\n\tname = Global Stable\n", encoding="utf-8")
            global_before = global_git_cfg.read_text(encoding="utf-8")

            # Seed Entire checkpoint settings + Entire chaining pre-push shim + post-commit capture hook.
            (fixture / ".entire").mkdir(exist_ok=True)
            entire_settings = fixture / ".entire/settings.json"
            entire_settings.write_text(
                json.dumps({"enabled": True, "checkpoint_push_disabled": True}, indent=2) + "\n",
                encoding="utf-8",
            )
            settings_before = entire_settings.read_text(encoding="utf-8")

            fake_bin = tmp_path / "bin"
            fake_bin.mkdir()
            fake_entire = fake_bin / "entire"
            fake_entire.write_text(
                f'#!/bin/sh\nset -eu\necho "ENTIRE:$*" >> "{log_file}"\n',
                encoding="utf-8",
            )
            fake_entire.chmod(fake_entire.stat().st_mode | stat.S_IXUSR)

            entire_pre_push = hooks_dir / "pre-push"
            entire_pre_push.write_text(
                f"#!/bin/sh\n{ENTIRE_SHIM_MARKER}\n"
                'if command -v entire >/dev/null 2>&1; then entire hooks git pre-push "$1"; fi\n'
                '_entire_hook_dir="$(dirname "$0")"\n'
                'if [ -z "${ENTIRE_CHAINING_PRE_PUSH:-}" ]; then\n'
                "  ENTIRE_CHAINING_PRE_PUSH=1\n"
                "  export ENTIRE_CHAINING_PRE_PUSH\n"
                '  if [ -x "$_entire_hook_dir/pre-push.pre-entire" ]; then\n'
                '    "$_entire_hook_dir/pre-push.pre-entire" "$@"\n'
                "  fi\n"
                "fi\n",
                encoding="utf-8",
            )
            entire_pre_push.chmod(entire_pre_push.stat().st_mode | stat.S_IXUSR)

            post_commit = hooks_dir / "post-commit"
            post_commit.write_text(
                f'#!/bin/sh\n{ENTIRE_SHIM_MARKER}\necho "CAPTURE:post-commit" >> "{log_file}"\n',
                encoding="utf-8",
            )
            post_commit.chmod(post_commit.stat().st_mode | stat.S_IXUSR)

            env = _clean_env(
                {
                    "GIT_CONFIG_GLOBAL": str(global_git_cfg),
                    "UV_OFFLINE": "1",
                    "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}",
                }
            )

            # First full make bootstrap (uv sync + check-runtime + install-hooks).
            first = subprocess.run(
                ["make", "bootstrap"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(first.returncode, 0, f"{first.stdout}\n{first.stderr}")
            self.assertIn("BOOTSTRAP: OK", first.stdout)
            self.assertTrue((hooks_dir / "pre-commit").is_file())
            self.assertTrue((hooks_dir / "pre-push.pre-entire").is_file())
            self.assertIn(UNPOLAR_HOOK_MARKER, (hooks_dir / "pre-commit").read_text(encoding="utf-8"))
            self.assertIn(ENTIRE_SHIM_MARKER, entire_pre_push.read_text(encoding="utf-8"))

            pre_commit_mtime = (hooks_dir / "pre-commit").stat().st_mtime_ns
            pre_push_mtime = (hooks_dir / "pre-push.pre-entire").stat().st_mtime_ns

            # Second full make bootstrap must be a strict no-op on installed hooks.
            second = subprocess.run(
                ["make", "bootstrap"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(second.returncode, 0, f"{second.stdout}\n{second.stderr}")
            self.assertIn("unchanged", second.stdout)
            self.assertEqual((hooks_dir / "pre-commit").stat().st_mtime_ns, pre_commit_mtime)
            self.assertEqual((hooks_dir / "pre-push.pre-entire").stat().st_mtime_ns, pre_push_mtime)

            # Commit + push: each hook and Entire shim runs exactly once; capture hook still runs.
            (fixture / "docs/b4.md").write_text("# B4\n", encoding="utf-8")
            _git(fixture, "add", "docs/b4.md", env=env)
            commit = _git(fixture, "commit", "-m", "docs: verify b4", env=env)
            commit_out = f"{commit.stdout}\n{commit.stderr}"
            self.assertEqual(commit.returncode, 0, commit_out)

            push = _git(fixture, "push", "origin", "main", env=env)
            push_out = f"{push.stdout}\n{push.stderr}"
            self.assertEqual(push.returncode, 0, push_out)

            events = log_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(commit_out.count("DOCS-01: AGENTS catalog OK"), 1, commit_out)
            self.assertEqual(events.count("CAPTURE:post-commit"), 1, events)
            self.assertEqual(push_out.count("TEST-01: OK"), 1, push_out)
            self.assertEqual(events.count("ENTIRE:hooks git pre-push origin"), 1, events)

            # Global Git config and Entire upload settings remain untouched.
            self.assertEqual(global_git_cfg.read_text(encoding="utf-8"), global_before)
            self.assertEqual(entire_settings.read_text(encoding="utf-8"), settings_before)

    def test_b4_non_chaining_entire_shim_replaced_so_pre_push_runs_and_chains_entire_once(
        self,
    ) -> None:
        """@task-P14 B4: 5-line non-chaining Entire pre-push shim is replaced so make check and entire both run once."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture, _ = _init_p14_fixture(tmp_path, with_remote=True)
            hooks_dir = fixture / ".git/hooks"
            log_file = tmp_path / "entire-non-chain.log"

            fake_bin = tmp_path / "bin"
            fake_bin.mkdir()
            fake_entire = fake_bin / "entire"
            fake_entire.write_text(
                f'#!/bin/sh\nset -eu\necho "ENTIRE:$*" >> "{log_file}"\n',
                encoding="utf-8",
            )
            fake_entire.chmod(fake_entire.stat().st_mode | stat.S_IXUSR)

            # Seed 5-line non-chaining Entire shim + stale managed pre-push.pre-entire backup.
            non_chaining_shim = hooks_dir / "pre-push"
            non_chaining_shim.write_text(
                f"#!/bin/sh\n{ENTIRE_SHIM_MARKER}\n"
                'if command -v entire >/dev/null 2>&1; then entire hooks git pre-push "$1"; else :; fi\n',
                encoding="utf-8",
            )
            non_chaining_shim.chmod(non_chaining_shim.stat().st_mode | stat.S_IXUSR)
            stale_backup = hooks_dir / "pre-push.pre-entire"
            stale_backup.write_text(f"#!/bin/sh\n{UNPOLAR_HOOK_MARKER}\n", encoding="utf-8")

            env = _clean_env({"PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"})
            code, msg = install_hooks(fixture)
            self.assertEqual(code, 0, msg)
            self.assertIn(UNPOLAR_HOOK_MARKER, non_chaining_shim.read_text(encoding="utf-8"))
            self.assertFalse(stale_backup.exists())

            (fixture / "docs/non-chain.md").write_text("# Non-chaining shim\n", encoding="utf-8")
            _git(fixture, "add", "docs/non-chain.md", env=env)
            self.assertEqual(_git(fixture, "commit", "-m", "docs: non-chain", env=env).returncode, 0)
            push = _git(fixture, "push", "origin", "main", env=env)
            push_out = f"{push.stdout}\n{push.stderr}"
            self.assertEqual(push.returncode, 0, push_out)
            self.assertEqual(push_out.count("TEST-01: OK"), 1, push_out)
            events = log_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(events.count("ENTIRE:hooks git pre-push origin"), 1, events)

    def test_stop_conditions_refuse_unfamiliar_hook_and_configured_hooks_path(self) -> None:
        """@task-P14 Stop conditions: refuse unfamiliar existing hooks and non-empty core.hooksPath without overwriting."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p14_fixture(Path(tmp))
            unfamiliar = fixture / ".git/hooks/pre-commit"
            unfamiliar_body = "#!/bin/sh\necho custom-user-hook\n"
            unfamiliar.write_text(unfamiliar_body, encoding="utf-8")

            code, msg = install_hooks(fixture)
            self.assertNotEqual(code, 0)
            self.assertIn("unfamiliar", msg.lower())
            self.assertIn("Safe next step", msg)
            self.assertEqual(unfamiliar.read_text(encoding="utf-8"), unfamiliar_body)
            self.assertFalse((fixture / ".git/hooks/pre-push").exists())

            unfamiliar.unlink()
            _git(fixture, "config", "core.hooksPath", ".githooks")
            hp_code, hp_msg = install_hooks(fixture)
            self.assertNotEqual(hp_code, 0)
            self.assertIn("core.hooksPath", hp_msg)
            self.assertIn("unset", hp_msg)

    def test_stop_condition_missing_actionlint_fails_closed(self) -> None:
        """@task-P14 Stop conditions: make check-workflows fails closed rather than silently skipping missing actionlint."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture, _ = _init_p14_fixture(tmp_path)
            empty_cache = tmp_path / "empty-actionlint-cache"
            # Strip PATH to a minimal directory without actionlint and disable auto-download.
            env = _clean_env(
                {
                    "PATH": "/usr/bin:/bin",
                    "UNPOLAR_ACTIONLINT_CACHE_DIR": str(empty_cache),
                    "UNPOLAR_ACTIONLINT_BIN": "",
                }
            )
            proc = subprocess.run(
                ["make", "check-workflows", "INSTALL_ACTIONLINT=0"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            combined = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotEqual(proc.returncode, 0, f"check-workflows silently skipped missing actionlint: {combined}")
            self.assertIn("WORKFLOW-ACTIONLINT", combined)
            self.assertIn("Safe next step", combined)

            # A mismatched actionlint version on PATH must not be used in place of pinned v1.7.12.
            fake_bin = tmp_path / "fake-path"
            fake_bin.mkdir()
            fake_al = fake_bin / "actionlint"
            fake_al.write_text("#!/bin/sh\necho 1.6.0\n", encoding="utf-8")
            fake_al.chmod(fake_al.stat().st_mode | stat.S_IXUSR)
            mismatch_env = _clean_env(
                {
                    "PATH": f"{fake_bin}:/usr/bin:/bin",
                    "UNPOLAR_ACTIONLINT_CACHE_DIR": str(empty_cache),
                    "UNPOLAR_ACTIONLINT_BIN": "",
                }
            )
            mismatch_proc = subprocess.run(
                ["make", "check-workflows", "INSTALL_ACTIONLINT=0"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=mismatch_env,
                check=False,
            )
            mismatch_out = f"{mismatch_proc.stdout}\n{mismatch_proc.stderr}"
            self.assertNotEqual(mismatch_proc.returncode, 0, mismatch_out)
            self.assertIn("1.6.0", mismatch_out)
            self.assertIn("1.7.12", mismatch_out)

    def test_a1_hooks_and_workflows_delegate_to_make_targets_and_reject_inline_mermaid_check(
        self,
    ) -> None:
        """@task-P14 A1: hooks and CI workflows hold zero check logic; inline logic in hook or ci-gate fails A1."""
        errors, stats = check_hooks_and_ci(REPO_ROOT)
        self.assertEqual(errors, [], errors)
        self.assertGreaterEqual(stats["hooks_checked"], 2)
        self.assertGreaterEqual(stats["workflows_checked"], 1)

        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p14_fixture(Path(tmp))
            self.assertEqual(check_hooks_and_ci(fixture)[0], [])

            # Seeded deviation #1: move Mermaid check directly into .githooks/pre-commit.
            hook_path = fixture / ".githooks/pre-commit"
            orig_hook = hook_path.read_text(encoding="utf-8")
            hook_path.write_text(
                orig_hook + '\ngrep -rn "```mermaid" docs/ && exit 1\n',
                encoding="utf-8",
            )
            deviated_errors, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any(".githooks/pre-commit" in err and "inline check logic" in err for err in deviated_errors),
                deviated_errors,
            )
            hook_path.write_text(orig_hook, encoding="utf-8")

            # Seeded chained one-liner in hook must also fail A1 (cannot bypass via 'make <target> && ...').
            hook_path.write_text(
                orig_hook.replace(
                    "make check-fast STAGED=1",
                    'make check-fast STAGED=1 && ! grep -rn "mermaid" docs/',
                ),
                encoding="utf-8",
            )
            chained_hook_errors, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any(".githooks/pre-commit" in err and "inline check logic" in err for err in chained_hook_errors),
                chained_hook_errors,
            )
            hook_path.write_text(orig_hook, encoding="utf-8")

            # Seeded CI deviation: inline check logic or chained one-liner in ci-gate / uv sync fails A1.
            wf_path = fixture / ".github/workflows/ci.yml"
            wf_text = wf_path.read_text(encoding="utf-8")
            wf_path.write_text(
                wf_text.replace("run: make ci-gate", 'run: make ci-gate && echo "inline"').replace(
                    "run: uv sync --frozen --no-install-project",
                    'run: uv sync --frozen --no-install-project; python3 -c "print(1)"',
                    1,
                ),
                encoding="utf-8",
            )
            ci_errors, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("ci-gate" in err and "inline check logic" in err for err in ci_errors),
                ci_errors,
            )
            self.assertTrue(
                any("uv sync" in err and "inline check logic" in err for err in ci_errors),
                ci_errors,
            )
            wf_path.write_text(wf_text, encoding="utf-8")

            # Seeded bypass routes: Make variable override (REPO_PY), non-allowlisted action, and custom shell.
            hook_path.write_text(
                orig_hook.replace("make check-fast STAGED=1", "make check-fast STAGED=1 REPO_PY=true"),
                encoding="utf-8",
            )
            var_errors, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any(".githooks/pre-commit" in err and "REPO_PY=true" in err for err in var_errors),
                var_errors,
            )
            hook_path.write_text(orig_hook, encoding="utf-8")

            wf_path.write_text(
                wf_text.replace(
                    "        run: make ci-gate",
                    '        shell: bash -c "echo inline; bash {0}"\n        run: make ci-gate\n'
                    "      - uses: actions/github-script@60a0d83039c74a4aee543508d2ffcb1c3799cdea",
                ),
                encoding="utf-8",
            )
            bypass_errors, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("disallowed shell" in err for err in bypass_errors),
                bypass_errors,
            )
            self.assertTrue(
                any("non-allowlisted action" in err and "github-script" in err for err in bypass_errors),
                bypass_errors,
            )

            # Seeded env MAKEFLAGS injection and unquoted $VAR make argument must fail A1.
            wf_path.write_text(
                wf_text.replace(
                    "  UNPOLAR_RELEASE: R1",
                    "  UNPOLAR_RELEASE: R1\n  MAKEFLAGS: REPO_PY=true",
                ).replace(
                    'EVENT_NAME="$EVENT_NAME"',
                    "EVENT_NAME=$EVENT_NAME",
                ),
                encoding="utf-8",
            )
            env_and_quote_errors, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("non-allowlisted env key 'MAKEFLAGS'" in err for err in env_and_quote_errors),
                env_and_quote_errors,
            )
            self.assertTrue(
                any("EVENT_NAME=$EVENT_NAME" in err and "inline check logic" in err for err in env_and_quote_errors),
                env_and_quote_errors,
            )

            # Mid-word '#' followed by ';' must be rejected in both hook and workflow (no shlex comment truncation).
            hook_path.write_text(
                orig_hook.replace(
                    "make check-fast STAGED=1",
                    'make check-fast STAGED=1#; ! grep -rn "mermaid" docs/',
                ),
                encoding="utf-8",
            )
            wf_path.write_text(
                wf_text.replace(
                    "run: make check-workflows",
                    "run: make check-workflows INSTALL_ACTIONLINT=0#; echo inline",
                ),
                encoding="utf-8",
            )
            hash_errors, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any(".githooks/pre-commit" in err and "inline check logic" in err for err in hash_errors),
                hash_errors,
            )
            self.assertTrue(
                any("actionlint" in err and "inline check logic" in err for err in hash_errors),
                hash_errors,
            )

    def test_a2_every_agents_rule_classified_once_and_removal_fails_catalog_check(self) -> None:
        """@task-P14 A2: every root and nested AGENTS.md rule (including preamble/unstructured) classified once; missing fails."""
        errors, stats = check_agents_catalog(REPO_ROOT)
        self.assertEqual(errors, [], errors)
        self.assertEqual(stats["agents_files"], 14)
        self.assertEqual(stats["rules_extracted"], stats["catalog_entries"])
        self.assertGreaterEqual(stats["rules_extracted"], 107)

        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p14_fixture(Path(tmp))
            self.assertEqual(check_agents_catalog(fixture)[0], [])

            # Seeded deviation #2: remove one AGENTS.md rule from the catalog list.
            cat_path = fixture / CATALOG_REL_PATH
            orig_cat = cat_path.read_text(encoding="utf-8")
            loaded = yaml.safe_load(orig_cat)
            loaded["rules"].pop()
            cat_path.write_text(yaml.safe_dump(loaded, sort_keys=False), encoding="utf-8")

            missing_errors, _ = check_agents_catalog(fixture)
            self.assertTrue(
                any("DOCS-CATALOG" in err and "unclassified rule" in err for err in missing_errors),
                missing_errors,
            )
            cat_path.write_text(orig_cat, encoding="utf-8")

            # Preamble rule added before first ## heading in root AGENTS.md must fail closed.
            root_agents = fixture / "AGENTS.md"
            orig_agents = root_agents.read_text(encoding="utf-8")
            root_agents.write_text(
                orig_agents.replace(
                    "## Rules",
                    "Never push unverified changes on Fridays.\n\n## Rules",
                ),
                encoding="utf-8",
            )
            preamble_errors, _ = check_agents_catalog(fixture)
            self.assertTrue(
                any("Preamble" in err and "unclassified rule" in err for err in preamble_errors),
                preamble_errors,
            )
            root_agents.write_text(orig_agents, encoding="utf-8")

            # Rule appended after the ## Commands table in root AGENTS.md must also fail closed.
            root_agents.write_text(
                orig_agents
                + "\n## Commands\n\n| Command | Use |\n|---|---|\n| `make check` | Check |\n\n"
                + "Never run `make check-all` on a laptop.\n\n- Always run `make impact` first.\n",
                encoding="utf-8",
            )
            cmd_sec_errors, _ = check_agents_catalog(fixture)
            self.assertTrue(
                any("Commands" in err and "Never run `make check-all`" in err for err in cmd_sec_errors),
                cmd_sec_errors,
            )
            self.assertTrue(
                any("Commands" in err and "Always run `make impact`" in err for err in cmd_sec_errors),
                cmd_sec_errors,
            )
            root_agents.write_text(orig_agents, encoding="utf-8")

            # Unknown normative key added to a nested AGENTS.md must fail closed.
            nested_agents = fixture / "docs/AGENTS.md"
            nested_agents.write_text(
                "# AGENTS.md: docs\n\n- **Module / owned path:** `docs`\n"
                "- **Extra policy:** Never skip doc validation.\n",
                encoding="utf-8",
            )
            nested_errors, _ = check_agents_catalog(fixture)
            self.assertTrue(
                any("docs/AGENTS.md" in err and "unclassified rule" in err for err in nested_errors),
                nested_errors,
            )

    def test_a3_pre_commit_hook_and_make_target_report_same_failure(self) -> None:
        """@task-P14 A3: pre-commit hook and make check-fast STAGED=1 report the identical failure."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p14_fixture(Path(tmp))
            code, msg = install_hooks(fixture)
            self.assertEqual(code, 0, msg)

            bad_doc = fixture / "docs/same-failure.md"
            bad_doc.write_text("# Failure\n\n```mermaid\ngraph LR\n  X --> Y\n```\n", encoding="utf-8")
            _git(fixture, "add", "docs/same-failure.md")

            hook_run = _git(fixture, "commit", "-m", "test: trigger pre-commit")
            make_run = subprocess.run(
                ["make", "check-fast", "STAGED=1"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertNotEqual(hook_run.returncode, 0)
            self.assertNotEqual(make_run.returncode, 0)

            hook_errs = [
                line.strip()
                for line in f"{hook_run.stdout}\n{hook_run.stderr}".splitlines()
                if line.strip().startswith("DOCS-MERMAID:")
            ]
            make_errs = [
                line.strip()
                for line in f"{make_run.stdout}\n{make_run.stderr}".splitlines()
                if line.strip().startswith("DOCS-MERMAID:")
            ]
            self.assertTrue(hook_errs, f"Missing DOCS-MERMAID in hook output: {hook_run.stderr}")
            self.assertEqual(hook_errs, make_errs)

    def test_ci_gate_enforces_unconditional_and_selected_jobs(self) -> None:
        """@task-P14 regression: make ci-gate passes when required+selected jobs succeed and fails otherwise."""
        base_needs = {
            "plan": {"result": "success"},
            "check-fast-portable": {"result": "success"},
            "check-changelog": {"result": "success"},
            "check-behavioral-coverage": {"result": "success"},
            "check-traceability": {"result": "success"},
            "hygiene": {"result": "success"},
            "policy-gate": {"result": "success"},
            "policy-approval": {"result": "skipped"},
            "actionlint": {"result": "skipped"},
            "check-r1-performance": {"result": "success"},
        }
        base_env = _clean_env(
            extra={
                "NEEDS_JSON": json.dumps(base_needs),
                "PLAN_JSON": json.dumps({"run_actionlint": "false"}),
                "POLICY_JSON": json.dumps({"needs_maintainer_approval": "false"}),
            }
        )
        ok_proc = subprocess.run(
            ["make", "ci-gate"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=base_env,
            check=False,
        )
        self.assertEqual(ok_proc.returncode, 0, ok_proc.stdout + ok_proc.stderr)

        # Selected actionlint skipped must fail ci-gate.
        bad_actionlint = subprocess.run(
            ["make", "ci-gate"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=_clean_env(
                extra={
                    "NEEDS_JSON": json.dumps(base_needs),
                    "PLAN_JSON": json.dumps({"run_actionlint": "true"}),
                    "POLICY_JSON": json.dumps({"needs_maintainer_approval": "false"}),
                }
            ),
            check=False,
        )
        self.assertNotEqual(bad_actionlint.returncode, 0)
        self.assertIn("actionlint", bad_actionlint.stdout + bad_actionlint.stderr)

        # Required policy-approval skipped must fail ci-gate.
        bad_policy = subprocess.run(
            ["make", "ci-gate"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env=_clean_env(
                extra={
                    "NEEDS_JSON": json.dumps(base_needs),
                    "PLAN_JSON": json.dumps({"run_actionlint": "false"}),
                    "POLICY_JSON": json.dumps({"needs_maintainer_approval": "true"}),
                }
            ),
            check=False,
        )
        self.assertNotEqual(bad_policy.returncode, 0)
        self.assertIn("policy-approval", bad_policy.stdout + bad_policy.stderr)


if __name__ == "__main__":
    unittest.main()
