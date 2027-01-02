"""Native behavioral and architecture tests for P01 (B1-B5, A1-A4, @task-P01)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.repo.apple_verify import resolve_apple_build_root
from tools.repo.architecture_sync import (
    check_architecture_sync,
    compute_tree_sha256,
    load_architecture_lock,
)
from tools.repo.docs_check import check_docs
from tools.repo.governance import (
    APPROVED_YAML_PARSER,
    check_runtime_pins,
    list_locked_yaml_parsers,
    run_hygiene,
)
from tools.repo.policy import (
    PROTECTED_PATHS_REL,
    load_protected_patterns,
    run_policy_gate,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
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
)


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in SENSITIVE_ENV_KEYS}
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra:
        env.update(extra)
    return env


def _git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _init_fixture_repo(tmp_dir: Path, *, include_hooks: bool = False) -> Path:
    repo = tmp_dir / "fixture-repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture User")
    _git(repo, "config", "user.email", "fixture@unpolar.invalid")

    for rel in ("LICENSE", "pyproject.toml", "uv.lock", ".python-version", "Makefile"):
        shutil.copy2(REPO_ROOT / rel, repo / rel)

    (repo / "docs/architecture/specs").mkdir(parents=True)
    shutil.copy2(
        REPO_ROOT / "docs/architecture/02-product-business-architecture.md",
        repo / "docs/architecture/02-product-business-architecture.md",
    )
    (repo / "docs/architecture/specs/sample.json").write_text('{"ok": true}\n', encoding="utf-8")
    (repo / "docs/architecture/specs/sample.yaml").write_text("ok: true\n", encoding="utf-8")
    (repo / "README.md").write_text("# Fixture\n\n## Valid Heading\n", encoding="utf-8")

    files_map: dict[str, str] = {}
    arch_root = repo / "docs/architecture"
    for path in sorted(arch_root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(arch_root).as_posix()
            files_map[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    lock = {
        "schema_version": 1,
        "repository": "https://github.com/bajor/unpolar-architecture.git",
        "commit": "a" * 40,
        "source_dir": "docs",
        "target_dir": "docs/architecture",
        "file_count": len(files_map),
        "tree_sha256": compute_tree_sha256(files_map),
        "upstream_external_targets": [],
        "files": [{"path": rel_path, "sha256": files_map[rel_path]} for rel_path in sorted(files_map)],
    }
    (repo / "architecture.lock.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")

    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    if include_hooks:
        shutil.copytree(REPO_ROOT / ".githooks", repo / ".githooks")
        os.symlink(REPO_ROOT / ".venv", repo / ".venv")

    _git(repo, "add", ".")
    commit = _git(repo, "commit", "-m", "chore: fixture baseline")
    assert commit.returncode == 0, commit.stderr
    return repo


class P01FoundationTests(unittest.TestCase):
    """@task-P01 behavioral (B1-B5) and architecture (A1-A4) verification."""

    def test_b1_architecture_lock_and_sync_check(self) -> None:
        """@task-P01 B1: architecture.lock.json pins one SHA and sync-architecture --check passes."""
        lock_data, errors = load_architecture_lock(REPO_ROOT)
        self.assertEqual(errors, [])
        assert lock_data is not None
        self.assertEqual(
            lock_data["repository"],
            "https://github.com/bajor/unpolar-architecture.git",
        )
        self.assertRegex(lock_data["commit"], SHA40_RE)
        self.assertTrue((REPO_ROOT / "docs/architecture/02-product-business-architecture.md").is_file())
        self.assertTrue((REPO_ROOT / "docs/architecture/r1-delivery/README.md").is_file())
        self.assertEqual(check_architecture_sync(REPO_ROOT), [])

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_fixture_repo(Path(tmp))
            self.assertEqual(check_architecture_sync(fixture), [])
            target = fixture / "docs/architecture/specs/sample.json"
            target.write_text('{"tampered": true}\n', encoding="utf-8")
            tamper_errors = check_architecture_sync(fixture)
            self.assertTrue(any("GEN-01" in err and "sample.json" in err for err in tamper_errors))

    def test_b2_pre_commit_and_check_docs_reject_broken_link_anchor_and_req(self) -> None:
        """@task-P01 B2: staged broken link, broken anchor, and undefined REQ fail pre-commit and check-docs."""
        cases = [
            ("broken-link.md", "See [missing](does-not-exist.md).\n", "DOCS-LINK"),
            ("broken-anchor.md", "See [bad](README.md#missing-anchor).\n", "DOCS-ANCHOR"),
            ("undef-req.md", "Covers REQ-NONEXISTENT-P01.\n", "DOCS-REQ"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_fixture_repo(Path(tmp), include_hooks=True)
            install = subprocess.run(
                [sys.executable, "tools/repo", "install-hooks"],
                cwd=fixture,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(install.returncode, 0, install.stderr)

            for filename, content, expected_rule in cases:
                with self.subTest(case=expected_rule):
                    md_path = fixture / filename
                    md_path.write_text(content, encoding="utf-8")
                    _git(fixture, "add", filename)

                    commit = _git(fixture, "commit", "-m", f"test: seed {expected_rule}")
                    combined_hook = f"{commit.stdout}\n{commit.stderr}"
                    self.assertNotEqual(commit.returncode, 0, f"pre-commit unexpectedly allowed {expected_rule}")
                    self.assertIn(filename, combined_hook)
                    self.assertIn(expected_rule, combined_hook)

                    doc_errors, _ = check_docs(fixture)
                    self.assertTrue(
                        any(filename in err and expected_rule in err for err in doc_errors),
                        f"Expected {filename} and {expected_rule} in {doc_errors}",
                    )

                    _git(fixture, "reset", "HEAD", "--", filename)
                    md_path.unlink()

            # Staged link pointing to an untracked working-tree file must be rejected by pre-commit.
            untracked = fixture / "untracked-only.md"
            untracked.write_text("# Untracked\n", encoding="utf-8")
            staged_ref = fixture / "ref-untracked.md"
            staged_ref.write_text("See [untracked](untracked-only.md).\n", encoding="utf-8")
            _git(fixture, "add", "ref-untracked.md")
            commit = _git(fixture, "commit", "-m", "test: link to untracked file")
            combined_hook = f"{commit.stdout}\n{commit.stderr}"
            self.assertNotEqual(commit.returncode, 0, "pre-commit allowed link to untracked file")
            self.assertIn("ref-untracked.md", combined_hook)
            self.assertIn("DOCS-LINK", combined_hook)
            staged_errors, _ = check_docs(fixture, staged=True)
            self.assertTrue(
                any("ref-untracked.md" in err and "DOCS-LINK" in err for err in staged_errors),
                staged_errors,
            )

    def test_b2_diff_scoped_base_catches_deleted_target_and_renamed_heading(self) -> None:
        """@task-P01 B2: diff-scoped --base catches links broken by target deletion or heading rename."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_fixture_repo(Path(tmp))
            (fixture / "target.md").write_text("# Target\n\n## Stable Section\n", encoding="utf-8")
            (fixture / "index.md").write_text("See [target](target.md#stable-section).\n", encoding="utf-8")
            _git(fixture, "add", "target.md", "index.md")
            _git(fixture, "commit", "-m", "chore: add linked docs")
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            # Case 1: rename heading in target.md without touching index.md.
            (fixture / "target.md").write_text("# Target\n\n## Renamed Section\n", encoding="utf-8")
            _git(fixture, "add", "target.md")
            _git(fixture, "commit", "-m", "test: rename heading")
            rename_errors, _ = check_docs(fixture, base=base_sha)
            self.assertTrue(
                any("index.md" in err and "DOCS-ANCHOR" in err for err in rename_errors),
                rename_errors,
            )

            # Case 2: delete target.md without touching index.md.
            _git(fixture, "checkout", "-B", "delete-target", base_sha)
            (fixture / "target.md").unlink()
            _git(fixture, "add", "-u", "target.md")
            _git(fixture, "commit", "-m", "test: delete link target")
            delete_errors, _ = check_docs(fixture, base=base_sha)
            self.assertTrue(
                any("index.md" in err and "DOCS-LINK" in err for err in delete_errors),
                delete_errors,
            )

            # Case 3: rename a non-Markdown link target (git mv) without touching referencing .md.
            _git(fixture, "checkout", "-B", "rename-json", base_sha)
            (fixture / "data.json").write_text('{"v": 1}\n', encoding="utf-8")
            (fixture / "doc-ref.md").write_text("See [data](data.json).\n", encoding="utf-8")
            _git(fixture, "add", "data.json", "doc-ref.md")
            _git(fixture, "commit", "-m", "chore: add json target")
            json_base = _git(fixture, "rev-parse", "HEAD").stdout.strip()
            _git(fixture, "mv", "data.json", "moved.json")
            _git(fixture, "commit", "-m", "test: rename json target")
            rename_json_errors, _ = check_docs(fixture, base=json_base)
            self.assertTrue(
                any("doc-ref.md" in err and "DOCS-LINK" in err for err in rename_json_errors),
                rename_json_errors,
            )

    def test_b3_invalid_spec_json_and_yaml_fail_check_docs(self) -> None:
        """@task-P01 B3: unparseable JSON or YAML under docs/architecture/specs/ fails naming the file."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_fixture_repo(Path(tmp))

            bad_json = fixture / "docs/architecture/specs/broken.json"
            bad_json.write_text("{not valid json", encoding="utf-8")
            json_errors, _ = check_docs(fixture)
            self.assertTrue(
                any("broken.json" in err and "DOCS-SPEC-JSON" in err for err in json_errors),
                json_errors,
            )
            bad_json.unlink()

            bad_yaml = fixture / "docs/architecture/specs/broken.yaml"
            bad_yaml.write_text("key: [unclosed\n", encoding="utf-8")
            yaml_errors, _ = check_docs(fixture)
            self.assertTrue(
                any("broken.yaml" in err and "DOCS-SPEC-YAML" in err for err in yaml_errors),
                yaml_errors,
            )

    def test_b4_policy_gate_flags_lockfiles_and_workflows(self) -> None:
        """@task-P01 B4: diff changing lockfile or workflow triggers protected-path maintainer approval."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_fixture_repo(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            cases = [
                ("uv.lock", "# lock bump\n", True),
                ("architecture.lock.json", "{}\n", True),
                (".github/workflows/ci.yml", "name: CI\n", True),
                ("notes.md", "# Non-protected note\n", False),
            ]
            for rel_path, body, expected_protected in cases:
                with self.subTest(path=rel_path):
                    _git(fixture, "checkout", "-B", "candidate", base_sha)
                    target = fixture / rel_path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(body, encoding="utf-8")
                    _git(fixture, "add", rel_path)
                    _git(fixture, "commit", "-m", f"test: touch {rel_path}")

                    out_file = Path(tmp) / f"out-{rel_path.replace('/', '_')}.txt"
                    code, errors, rendered = run_policy_gate(
                        fixture,
                        base=base_sha,
                        head="HEAD",
                        github_output=str(out_file),
                    )
                    self.assertEqual(code, 0, errors)
                    self.assertEqual(errors, [])
                    expected_flag = "true" if expected_protected else "false"
                    self.assertIn(f"needs_maintainer_approval={expected_flag}", rendered)
                    self.assertIn(
                        f"needs_maintainer_approval={expected_flag}",
                        out_file.read_text(encoding="utf-8"),
                    )
                    if expected_protected:
                        self.assertIn(f"protected={rel_path}", rendered)

            # Renaming a protected lockfile out of its protected path must still require approval.
            _git(fixture, "checkout", "-B", "rename-lock", base_sha)
            _git(fixture, "mv", "uv.lock", "tooling-snapshot.txt")
            _git(fixture, "commit", "-m", "test: rename protected lockfile")
            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual(code, 0, errors)
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn("protected=uv.lock", rendered)

            # Non-empty root commit must still be scanned by HYG-01 even when local refs/entire/ exist.
            secret_repo = Path(tmp) / "secret-root"
            secret_repo.mkdir()
            _git(secret_repo, "init", "-b", "main")
            _git(secret_repo, "config", "user.name", "Fixture User")
            _git(secret_repo, "config", "user.email", "fixture@unpolar.invalid")
            synthetic_token = "ghp_" + "1234567890abcdef" * 2 + "1234"
            (secret_repo / "leak.txt").write_text(f"token={synthetic_token}\n", encoding="utf-8")
            _git(secret_repo, "add", "leak.txt")
            _git(secret_repo, "commit", "-m", "chore: non-empty root commit with synthetic secret")
            root_sha = _git(secret_repo, "rev-parse", "HEAD").stdout.strip()
            _git(secret_repo, "update-ref", "refs/entire/checkpoints/Y1/test", root_sha)
            hyg_code, _ = run_hygiene(secret_repo)
            self.assertNotEqual(
                hyg_code,
                0,
                "HYG-01 skipped non-empty root commit when refs/entire/ existed",
            )

    def test_b5_clean_clone_bootstrap_and_check_without_credentials(self) -> None:
        """@task-P01 @REQ-OPEN-SOURCE B5: clean public clone runs make bootstrap and make check without credentials."""
        if os.environ.get("UNPOLAR_IN_B5_CLEAN_CLONE") == "1":
            return
        with tempfile.TemporaryDirectory() as tmp:
            clone_dir = Path(tmp) / "unpolar-clean"
            clone_proc = subprocess.run(
                ["git", "clone", "--quiet", "--no-hardlinks", str(REPO_ROOT), str(clone_dir)],
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(clone_proc.returncode, 0, clone_proc.stderr)
            head_sha = _git(REPO_ROOT, "rev-parse", "HEAD").stdout.strip()
            fetch_proc = _git(clone_dir, "fetch", "--quiet", str(REPO_ROOT), head_sha)
            self.assertEqual(fetch_proc.returncode, 0, fetch_proc.stderr)
            checkout_proc = _git(clone_dir, "checkout", "--quiet", "FETCH_HEAD")
            self.assertEqual(checkout_proc.returncode, 0, checkout_proc.stderr)
            if _git(clone_dir, "rev-parse", "--verify", "origin/main").returncode != 0:
                ref_proc = _git(clone_dir, "update-ref", "refs/remotes/origin/main", head_sha)
                self.assertEqual(ref_proc.returncode, 0, ref_proc.stderr)

            clean_env = _clean_env({"UNPOLAR_IN_B5_CLEAN_CLONE": "1"})
            external_build_root = resolve_apple_build_root(clone_dir).parent
            try:
                boot = subprocess.run(
                    ["make", "bootstrap"],
                    cwd=clone_dir,
                    capture_output=True,
                    text=True,
                    env=clean_env,
                    check=False,
                )
                self.assertEqual(boot.returncode, 0, f"bootstrap failed:\n{boot.stdout}\n{boot.stderr}")

                check = subprocess.run(
                    ["make", "check"],
                    cwd=clone_dir,
                    capture_output=True,
                    text=True,
                    env=clean_env,
                    check=False,
                )
                self.assertEqual(check.returncode, 0, f"check failed:\n{check.stdout}\n{check.stderr}")
            finally:
                is_clone_subpath = external_build_root.is_relative_to(clone_dir)
                is_hashed_build_dir = external_build_root.parent.name == "builds" and bool(
                    re.fullmatch(r"[0-9a-f]{16}", external_build_root.name)
                )
                if is_clone_subpath or is_hashed_build_dir:
                    shutil.rmtree(external_build_root, ignore_errors=True)

    def test_a1_root_repository_files_and_makefile_targets(self) -> None:
        """@task-P01 A1: root holds Apache-2.0 LICENSE, AGENTS.md, CLAUDE.md importing AGENTS.md, and Makefile."""
        license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("Apache License", license_text)
        self.assertIn("Version 2.0, January 2004", license_text)

        self.assertTrue((REPO_ROOT / "AGENTS.md").is_file())
        claude_text = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip()
        self.assertEqual(claude_text, "@AGENTS.md")

        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        for target in ("bootstrap:", "check-fast:", "check:"):
            self.assertIn(target, makefile_text)

        self.assertTrue((REPO_ROOT / ".python-version").is_file())
        runtime_errors, _ = check_runtime_pins(REPO_ROOT)
        self.assertEqual(runtime_errors, [])

    def test_a2_single_maintained_yaml_parser_in_uv_lock(self) -> None:
        """@task-P01 A2: uv.lock pins exactly one maintained YAML parser (pyyaml)."""
        parsers, errors = list_locked_yaml_parsers(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(parsers, [APPROVED_YAML_PARSER])

    def test_a3_protected_paths_listed_only_in_authoritative_yaml(self) -> None:
        """@task-P01 A3: tools/repo/protected-paths.yaml is the sole hook/pipeline/tool source of protected patterns."""
        patterns, errors = load_protected_patterns(REPO_ROOT)
        self.assertEqual(errors, [])
        for must_have in (
            "architecture.lock.json",
            "uv.lock",
            ".python-version",
            ".github/workflows/**",
            "tools/repo/**",
        ):
            self.assertIn(must_have, patterns)

        # Only files that legitimately open a specific config/lock as their own runtime input.
        allowed_direct_refs: dict[str, set[str]] = {
            "tools/repo/agents_catalog.py": {"AGENTS.md"},
            "tools/repo/apple_verify.py": {"project.yml", "package.json"},
            "tools/repo/arch_diagram.py": {"Package.swift", "package.json", "pyproject.toml"},
            "tools/repo/architecture_sync.py": {"architecture.lock.json"},
            "tools/repo/behavioral_coverage.py": {"Package.resolved"},
            "tools/repo/docs_check.py": {"docs/architecture/02-product-business-architecture.md"},
            "tools/repo/e2e_runner.py": {
                "e2e.config.ts",
                "package.json",
                "pnpm-lock.yaml",
                "Makefile",
                "project.yml",
                "Package.swift",
                "Package.resolved",
                ".swift-format",
                ".swiftlint.yml",
                "perf/bundled-models.lock.json",
                "*.xcodeproj/**",
            },
            "tools/repo/harness_check.py": {
                "Makefile",
                ".claude/settings.json",
                ".codex/hooks.json",
                ".agents/hooks.json",
                "docs/harness-safeguards-and-verification.md",
            },
            "tools/repo/hooks_audit.py": {"Makefile", "e2e.config.ts"},
            "tools/repo/import_graph.py": {"Package.swift", "project.yml", "e2e.config.ts"},
            "tools/repo/licenses.py": {
                "LICENSE",
                "NOTICE",
                "licenses.yaml",
                "uv.lock",
                "skills.lock.json",
                "Package.resolved",
                "package.json",
                "perf/bundled-models.lock.json",
            },
            "tools/repo/module_check.py": {"Package.swift", "package.json"},
            "tools/repo/mutation.py": {"Package.swift", "Package.resolved"},
            "tools/repo/ownership.py": {"modules.yaml"},
            "tools/repo/cli.py": {"tools/device-lock"},
            "tools/repo/device_lab.py": {"tools/device-lock"},
            "tools/repo/perf_runner.py": {"tools/device-lock"},
            "tools/repo/perf_validators.py": {"perf/budgets.yaml", "perf/memory-ledger.yaml"},
            "tools/repo/r1_performance.py": {"perf/budgets.yaml", "perf/memory-ledger.yaml"},
            "tools/repo/security_check.py": {"project.yml"},
            "tools/repo/skills_sync.py": {"skills.lock.json"},
            "tools/repo/source_lexers.py": {".gitattributes"},
            "tools/repo/source_quality.py": {
                ".swift-format",
                ".swiftlint.yml",
                ".prettierrc.json",
                "eslint.config.mjs",
                "pyproject.toml",
                "package.json",
            },
            "tools/repo/governance.py": {
                "LICENSE",
                "Makefile",
                "project.yml",
                "pyproject.toml",
                "uv.lock",
                ".python-version",
                "architecture.lock.json",
                "skills.lock.json",
                "Package.swift",
                "Package.resolved",
                "package.json",
                "pnpm-lock.yaml",
                "licenses.yaml",
                "perf/bundled-models.lock.json",
            },
            "tools/repo/web_extension.py": {
                "package.json",
                "pnpm-lock.yaml",
                "perf/budgets.yaml",
            },
        }
        pattern_regexes = {
            pat: re.compile(rf"(?<![A-Za-z0-9_./-]){re.escape(pat)}(?![A-Za-z0-9_./-])") for pat in patterns
        }

        scan_files: list[Path] = []
        for directory in (".githooks", ".github/workflows", "tools/repo"):
            base = REPO_ROOT / directory
            if not base.is_dir():
                continue
            for path in sorted(base.rglob("*")):
                if not path.is_file():
                    continue
                rel = path.relative_to(REPO_ROOT)
                if rel == PROTECTED_PATHS_REL or "tests" in rel.parts or "__pycache__" in rel.parts:
                    continue
                scan_files.append(path)

        for path in scan_files:
            rel_str = path.relative_to(REPO_ROOT).as_posix()
            text = path.read_text(encoding="utf-8", errors="replace")
            allowed = allowed_direct_refs.get(rel_str, set())
            for pat, regex in pattern_regexes.items():
                if pat in allowed:
                    continue
                self.assertIsNone(
                    regex.search(text),
                    f"Protected pattern '{pat}' duplicated in {rel_str}",
                )
            self.assertNotRegex(
                text,
                r"(?m)^\s*protected_paths\s*[:=]",
                f"Duplicate protected_paths definition found in {rel_str}",
            )

    def test_a4_agents_md_names_simplicity_and_reuse_before_trail(self) -> None:
        """@task-P01 A4: root AGENTS.md pre-trail instructions require simplicity-and-reuse."""
        agents_text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Before you say you are done", agents_text)
        self.assertIn("simplicity-and-reuse", agents_text)
        self.assertRegex(agents_text, r"simplicity-and-reuse[^\n]*trail")


if __name__ == "__main__":
    unittest.main()
