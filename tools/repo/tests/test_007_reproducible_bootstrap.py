"""Native behavioral and architecture tests for task 007 (B1-B4, A1-A3, @task-007)."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.governance import (
    APPROVED_YAML_PARSER,
    GITHUB_WORKFLOWS_SHA,
    GITHUB_WORKFLOWS_TAG,
    list_declared_python_dependencies,
    list_locked_packages,
    list_locked_yaml_parsers,
)
from tools.repo.toolchain import TOOLCHAIN_CONFIG_REL, load_toolchain_config
from tools.repo.workflows_check import ACTIONLINT_VERSION

REPO_ROOT = Path(__file__).resolve().parents[3]
TOOLCHAIN_DOC_REL = Path("docs/toolchain-and-bootstrap.md")
MAKEFILE_TARGET_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)\s*:", re.MULTILINE)
MAKE_CALL_RE = re.compile(r"^make\s+([A-Za-z0-9][A-Za-z0-9_.-]*)\b")
SHA40_USES_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
SENSITIVE_ENV_KEYS = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "GIT_ASKPASS",
    "BASE_SHA",
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "STAGED",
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


def _run(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _init_bootstrap_fixture(tmp_dir: Path, *, name: str = "fixture-007", link_venv: bool = False) -> Path:
    repo = tmp_dir / name
    repo.mkdir()
    _run(["git", "init", "-b", "main"], cwd=repo)
    _run(["git", "config", "user.name", "Fixture User"], cwd=repo)
    _run(["git", "config", "user.email", "fixture@unpolar.invalid"], cwd=repo)

    for rel in (
        "LICENSE",
        "pyproject.toml",
        "uv.lock",
        ".python-version",
        ".gitignore",
        "Makefile",
        "README.md",
    ):
        shutil.copy2(REPO_ROOT / rel, repo / rel)

    shutil.copytree(
        REPO_ROOT / "tools/repo",
        repo / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    shutil.copytree(REPO_ROOT / ".githooks", repo / ".githooks")

    _run(["git", "add", "."], cwd=repo)
    commit = _run(["git", "commit", "-m", "chore: fixture baseline"], cwd=repo)
    assert commit.returncode == 0, commit.stderr
    (repo / ".git/info/exclude").write_text(".venv\nbuild/\n", encoding="utf-8")
    if link_venv and (REPO_ROOT / ".venv").is_dir():
        os.symlink(REPO_ROOT / ".venv", repo / ".venv")
    return repo


def _snapshot_tree_mtimes(root: Path) -> list[tuple[str, int]]:
    return sorted(
        (path.relative_to(root).as_posix(), path.stat().st_mtime_ns)
        for path in root.rglob("*")
        if path.is_file() and not path.is_symlink()
    )


def _extract_version_block(stdout: str) -> str:
    lines = stdout.splitlines()
    start = next((idx for idx, line in enumerate(lines) if line.startswith("BOOTSTRAP: OK")), None)
    if start is None:
        return ""
    end = next(
        (
            idx
            for idx in range(start + 1, len(lines))
            if lines[idx].startswith(("Installed ", "Hooks already installed"))
        ),
        len(lines),
    )
    return "\n".join(lines[start:end])


def _write_executable(path: Path, body: str) -> None:
    path.write_text(body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _build_isolated_bin(
    bin_dir: Path,
    *,
    include: tuple[str, ...],
    stubs: dict[str, str] | None = None,
) -> None:
    bin_dir.mkdir(parents=True, exist_ok=True)
    for name in include:
        if stubs and name in stubs:
            continue
        resolved = sys.executable if name == "python3" else shutil.which(name)
        if resolved is not None:
            target = bin_dir / name
            if not target.exists():
                os.symlink(resolved, target)
    if stubs:
        for name, script in stubs.items():
            _write_executable(bin_dir / name, script)


def _real_uv_cache_dir() -> str:
    configured = os.environ.get("UV_CACHE_DIR", "").strip()
    if configured:
        return configured
    proc = subprocess.run(["uv", "cache", "dir"], capture_output=True, text=True, check=False)
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return str(Path.home() / ".cache" / "uv")


class ReproducibleBootstrapTests(unittest.TestCase):
    """@task-007 behavioral (B1-B4) and architecture (A1-A3) verification."""

    def test_b1_bootstrap_twice_is_idempotent_and_reports_identical_versions(self) -> None:
        """@task-007 B1: given a clean environment, running make bootstrap twice changes nothing on the second run and reports identical tool versions."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_bootstrap_fixture(Path(tmp), link_venv=False)
            env = _clean_env({"UV_OFFLINE": "1", "UV_CACHE_DIR": _real_uv_cache_dir()})

            first = _run(["make", "bootstrap"], cwd=fixture, env=env)
            self.assertEqual(first.returncode, 0, f"first bootstrap failed:\n{first.stdout}\n{first.stderr}")
            first_versions = _extract_version_block(first.stdout)
            self.assertIn("BOOTSTRAP: OK", first_versions)

            venv_before = _snapshot_tree_mtimes(fixture / ".venv")
            hooks_before = _snapshot_tree_mtimes(fixture / ".git/hooks")

            second = _run(["make", "bootstrap"], cwd=fixture, env=env)
            self.assertEqual(second.returncode, 0, f"second bootstrap failed:\n{second.stdout}\n{second.stderr}")
            second_versions = _extract_version_block(second.stdout)

            self.assertEqual(second_versions, first_versions)
            self.assertIn("unchanged", second.stdout)
            self.assertEqual(_snapshot_tree_mtimes(fixture / ".venv"), venv_before)
            self.assertEqual(_snapshot_tree_mtimes(fixture / ".git/hooks"), hooks_before)
            status = _run(["git", "status", "--porcelain"], cwd=fixture, env=env)
            self.assertEqual(status.stdout.strip(), "")

    def test_b2_missing_and_incompatible_tools_fail_before_any_validation_passes(self) -> None:
        """@task-007 B2: given a missing required tool or an incompatible version, bootstrap preflight fails naming tool and expected version before any validation passes."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            clean_repo = _init_bootstrap_fixture(tmp_path, name="clean-007", link_venv=False)
            linked_repo = _init_bootstrap_fixture(tmp_path, name="linked-007", link_venv=True)
            py_bin = str(linked_repo / ".venv/bin/python")

            # Clean-checkout Case 1: healthy make preflight exits 0 without creating .venv (and works on stock /usr/bin/python3 if present).
            clean_env = _clean_env({"UV_OFFLINE": "1", "UV_CACHE_DIR": _real_uv_cache_dir()})
            healthy_pre = _run(["make", "preflight"], cwd=clean_repo, env=clean_env)
            self.assertEqual(
                healthy_pre.returncode,
                0,
                f"clean make preflight failed:\n{healthy_pre.stdout}\n{healthy_pre.stderr}",
            )
            self.assertIn("BOOTSTRAP: OK", healthy_pre.stdout)
            self.assertFalse((clean_repo / ".venv").exists())

            stock_py = Path("/usr/bin/python3")
            if stock_py.is_file() and os.access(stock_py, os.X_OK):
                stock_pre = _run(
                    ["make", "preflight", f"HOST_PY={stock_py}"],
                    cwd=clean_repo,
                    env=clean_env,
                )
                self.assertEqual(
                    stock_pre.returncode,
                    0,
                    f"stock python3 preflight failed:\n{stock_pre.stdout}\n{stock_pre.stderr}",
                )
                self.assertIn("BOOTSTRAP: OK", stock_pre.stdout)
                self.assertFalse((clean_repo / ".venv").exists())

            # Clean-checkout Case 2: missing 'uv' on make preflight and make bootstrap fails cleanly without invoking uv or creating .venv.
            no_uv_dir = tmp_path / "bin-no-uv"
            _build_isolated_bin(no_uv_dir, include=("sh", "env", "make", "git", "python3"))
            for target in ("preflight", "bootstrap"):
                with self.subTest(clean_missing_uv=target):
                    proc = _run(["make", target], cwd=clean_repo, env=_clean_env({"PATH": str(no_uv_dir)}))
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn("uv", proc.stderr)
                    self.assertIn(">=0.11.7,<0.12.0", proc.stderr)
                    self.assertNotIn("command not found", proc.stderr)
                    self.assertNotIn("No such file or directory", proc.stderr)
                    self.assertEqual(proc.stdout.strip(), "")
                    self.assertFalse((clean_repo / ".venv").exists())

            # Clean-checkout Case 3: incompatible 'uv' (0.9.0) and 'git' (2.30.0) fail preflight, bootstrap, and check-fast-portable BEFORE uv sync creates .venv.
            bad_uv_clean = tmp_path / "bin-bad-uv-clean"
            _build_isolated_bin(
                bad_uv_clean,
                include=("sh", "env", "make", "git", "python3"),
                stubs={"uv": "#!/bin/sh\necho 'uv 0.9.0'\n"},
            )
            for target in ("preflight", "bootstrap", "check-fast-portable"):
                with self.subTest(clean_bad_uv=target):
                    uv_proc = _run(["make", target], cwd=clean_repo, env=_clean_env({"PATH": str(bad_uv_clean)}))
                    self.assertNotEqual(uv_proc.returncode, 0)
                    self.assertIn("uv", uv_proc.stderr)
                    self.assertIn("0.9.0", uv_proc.stderr)
                    self.assertIn(">=0.11.7,<0.12.0", uv_proc.stderr)
                    self.assertEqual(uv_proc.stdout.strip(), "")
                    self.assertFalse((clean_repo / ".venv").exists())

            bad_git_clean = tmp_path / "bin-bad-git-clean"
            _build_isolated_bin(
                bad_git_clean,
                include=("sh", "env", "make", "uv", "python3"),
                stubs={"git": "#!/bin/sh\necho 'git version 2.30.0'\n"},
            )
            for target in ("preflight", "bootstrap"):
                with self.subTest(clean_bad_git=target):
                    git_proc = _run(["make", target], cwd=clean_repo, env=_clean_env({"PATH": str(bad_git_clean)}))
                    self.assertNotEqual(git_proc.returncode, 0)
                    self.assertIn("git", git_proc.stderr)
                    self.assertIn("2.30.0", git_proc.stderr)
                    self.assertIn(">=2.39.0", git_proc.stderr)
                    self.assertEqual(git_proc.stdout.strip(), "")
                    self.assertFalse((clean_repo / ".venv").exists())

            # Case 3: incompatible 'uv' fails make check-fast-portable with ZERO stdout before any validation passes.
            bad_uv_dir = tmp_path / "bin-bad-uv"
            _build_isolated_bin(
                bad_uv_dir,
                include=("sh", "env", "make", "git", "python3"),
                stubs={"uv": "#!/bin/sh\necho 'uv 0.9.0'\n"},
            )
            bad_uv = _run(
                ["make", "check-fast-portable"],
                cwd=linked_repo,
                env=_clean_env({"PATH": f"{bad_uv_dir}:{os.environ.get('PATH', '')}"}),
            )
            self.assertNotEqual(bad_uv.returncode, 0)
            self.assertIn("uv", bad_uv.stderr)
            self.assertIn("0.9.0", bad_uv.stderr)
            self.assertIn(">=0.11.7,<0.12.0", bad_uv.stderr)
            self.assertEqual(bad_uv.stdout.strip(), "")

            # Case 4: non-GNU Make and prefix-less xcodebuild/swift outputs are rejected (no false positives).
            bsd_make_dir = tmp_path / "bin-bsd-make"
            _build_isolated_bin(
                bsd_make_dir,
                include=("sh", "git", "uv"),
                stubs={"make": "#!/bin/sh\necho 'BSD Make 14.0'\n"},
            )
            bsd_proc = _run(
                [py_bin, "tools/repo", "preflight", "--platform", "linux"],
                cwd=linked_repo,
                env=_clean_env({"PATH": str(bsd_make_dir)}),
            )
            self.assertNotEqual(bsd_proc.returncode, 0)
            self.assertIn("make", bsd_proc.stderr)
            self.assertIn("GNU Make >=3.81", bsd_proc.stderr)
            self.assertEqual(bsd_proc.stdout.strip(), "")

            bad_apple_dir = tmp_path / "bin-bad-apple"
            _build_isolated_bin(
                bad_apple_dir,
                include=("sh", "make", "git", "uv"),
                stubs={
                    "xcodebuild": (
                        "#!/bin/sh\n"
                        'if [ "$1" = "-version" ]; then echo "Command Line Tools 26.5"; exit 0; fi\n'
                        'echo "iOS 26.5 -sdk iphoneos26.5"\n'
                        'echo "Simulator - iOS 26.5 -sdk iphonesimulator26.5"\n'
                        'echo "macOS 26.5 -sdk macosx26.5"\n'
                    ),
                    "swift": "#!/bin/sh\necho 'swift-driver version: 6.3.1 (no prefix)'\n",
                    "xcode-select": "#!/bin/sh\necho '/Applications/Xcode.app/Contents/Developer'\n",
                    "xcrun": (
                        "#!/bin/sh\n"
                        'if [ "$1" = "swift-format" ]; then echo "6.3.0"; exit 0; fi\n'
                        'echo "/Applications/Xcode.app/Contents/Developer/usr/bin/$2"\n'
                    ),
                },
            )
            bad_apple = _run(
                [py_bin, "tools/repo", "preflight", "--platform", "darwin"],
                cwd=linked_repo,
                env=_clean_env({"PATH": str(bad_apple_dir)}),
            )
            self.assertNotEqual(bad_apple.returncode, 0)
            self.assertIn("xcodebuild", bad_apple.stderr)
            self.assertIn("swift", bad_apple.stderr)
            self.assertEqual(bad_apple.stdout.strip(), "")

            # Case 5: exact X.Y.Z .python-version passes, drifted minor fails, unsupported OS reports true platform.
            py_pin = linked_repo / ".python-version"
            orig_pin = py_pin.read_text(encoding="utf-8")
            actual_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
            py_pin.write_text(actual_ver + "\n", encoding="utf-8")
            exact_ok = _run([py_bin, "tools/repo", "preflight", "--platform", "linux"], cwd=linked_repo)
            self.assertEqual(exact_ok.returncode, 0, exact_ok.stderr)

            py_pin.write_text("3.13\n", encoding="utf-8")
            drift_fail = _run([py_bin, "tools/repo", "preflight", "--platform", "linux"], cwd=linked_repo)
            self.assertNotEqual(drift_fail.returncode, 0)
            self.assertIn("pinned_minor", drift_fail.stderr)
            self.assertEqual(drift_fail.stdout.strip(), "")
            py_pin.write_text(orig_pin, encoding="utf-8")

            unsup = _run(
                [
                    py_bin,
                    "-m",
                    "tools.repo.toolchain",
                    "--root",
                    str(linked_repo),
                    "--platform",
                    "freebsd",
                    "--json",
                ],
                cwd=linked_repo,
            )
            self.assertNotEqual(unsup.returncode, 0)
            unsup_json = json.loads(unsup.stderr)
            self.assertFalse(unsup_json["ok"])
            self.assertEqual(unsup_json["platform"], "freebsd")

    def test_b3_linux_preflight_runs_portable_and_marks_apple_unavailable_never_passed(self) -> None:
        """@task-007 B3: given a Linux environment without Xcode, preflight runs portable checks and lists Apple-only checks as not available on this platform, never as passed."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture = _init_bootstrap_fixture(tmp_path, link_venv=True)
            linux_bin = tmp_path / "bin-linux-no-xcode"
            _build_isolated_bin(
                linux_bin,
                include=("sh", "make", "git", "uv", "node"),
                stubs={"pnpm": "#!/bin/sh\necho '11.9.0'\n"},
            )
            env = _clean_env({"PATH": str(linux_bin)})
            py_bin = str(fixture / ".venv/bin/python")

            text_proc = _run(
                [py_bin, "tools/repo", "preflight", "--platform", "linux"],
                cwd=fixture,
                env=env,
            )
            self.assertEqual(text_proc.returncode, 0, f"{text_proc.stdout}\n{text_proc.stderr}")
            self.assertIn("BOOTSTRAP: OK (platform=linux", text_proc.stdout)
            self.assertIn("Apple-only checks (not available on this platform: linux):", text_proc.stdout)

            apple_section = text_proc.stdout.split("Apple-only checks", 1)[1].split("Deferred toolchains", 1)[0]
            for apple_tool in (
                "xcodebuild",
                "swift",
                "swift-format",
                "swiftlint",
                "xcode-select",
                "apple-sdks",
                "xcrun-tools",
            ):
                self.assertIn(f"- {apple_tool}: not available on this platform", apple_section)
            self.assertNotIn("[PASS]", apple_section)
            self.assertNotIn("passed", apple_section.lower())

            json_proc = _run(
                [py_bin, "tools/repo", "preflight", "--platform", "linux", "--json"],
                cwd=fixture,
                env=env,
            )
            self.assertEqual(json_proc.returncode, 0, json_proc.stderr)
            payload = json.loads(json_proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["platform"], "linux")
            self.assertTrue(all(item["status"] == "pass" for item in payload["portable"]))
            self.assertTrue(payload["apple"])
            for item in payload["apple"]:
                self.assertEqual(item["status"], "not_available_on_platform")
                self.assertIn("not available on this platform", item["detail"])

            # Omitting optional max_exclusive on an Apple entry must not crash Linux preflight with KeyError.
            cfg_path = fixture / TOOLCHAIN_CONFIG_REL
            cfg_data = json.loads(cfg_path.read_text(encoding="utf-8"))
            cfg_data["apple"]["xcodebuild"].pop("max_exclusive", None)
            cfg_path.write_text(json.dumps(cfg_data, indent=2) + "\n", encoding="utf-8")
            no_max = _run([py_bin, "tools/repo", "preflight", "--platform", "linux"], cwd=fixture, env=env)
            self.assertEqual(no_max.returncode, 0, no_max.stderr)

    def test_b4_bootstrap_installs_no_r2_packages_and_preserves_host_configs(self) -> None:
        """@task-007 B4: given a clean environment, make bootstrap installs no training/conversion/Premium package (REL-01) and leaves global Git, selected Xcode, and personal harness config unchanged."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture = _init_bootstrap_fixture(tmp_path, name="clean-ok", link_venv=False)

            fake_home = tmp_path / "home"
            fake_home.mkdir()
            apple_dev_cfg = Path.home() / ".config/apple-dev"
            if apple_dev_cfg.is_dir():
                (fake_home / ".config").mkdir(parents=True, exist_ok=True)
                shutil.copytree(apple_dev_cfg, fake_home / ".config/apple-dev")
            global_git_cfg = fake_home / ".gitconfig"
            global_git_cfg.write_text("[user]\n\tname = Stable Owner\n", encoding="utf-8")
            harness_files = {
                fake_home / ".claude/settings.json": '{"permissions": {"defaultMode": "default"}}\n',
                fake_home / ".codex/config.toml": 'model = "stable"\n',
                fake_home / ".gemini/settings.json": '{"theme": "stable"}\n',
            }
            for path, content in harness_files.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")

            xcode_before = (
                _run(["xcode-select", "--print-path"], cwd=fixture).stdout.strip()
                if shutil.which("xcode-select") is not None
                else None
            )

            env = _clean_env(
                {
                    "HOME": str(fake_home),
                    "GIT_CONFIG_GLOBAL": str(global_git_cfg),
                    "UV_OFFLINE": "1",
                    "UV_CACHE_DIR": _real_uv_cache_dir(),
                }
            )
            boot = _run(["make", "bootstrap"], cwd=fixture, env=env)
            self.assertEqual(boot.returncode, 0, f"{boot.stdout}\n{boot.stderr}")

            # Verify installed packages in .venv contain zero excluded R1 packages.
            config, cfg_errs = load_toolchain_config(REPO_ROOT)
            self.assertEqual(cfg_errs, [])
            assert config is not None
            excluded = {str(p).lower() for p in config["excluded_r1_packages"]}
            dist_code = (
                "import importlib.metadata, json; "
                "print(json.dumps(sorted(d.metadata['Name'].lower() "
                "for d in importlib.metadata.distributions())))"
            )
            dist_proc = _run(
                [str(fixture / ".venv/bin/python"), "-c", dist_code],
                cwd=fixture,
                env=env,
            )
            self.assertEqual(dist_proc.returncode, 0, dist_proc.stderr)
            installed = set(json.loads(dist_proc.stdout))
            self.assertEqual(installed & excluded, set(), f"Forbidden R1 packages installed: {installed & excluded}")
            self.assertEqual(installed, {"pyyaml", "ruff", "tree-sitter", "tree-sitter-swift"})

            # Verify global Git config, personal harness configs, and selected Xcode are unchanged.
            self.assertEqual(global_git_cfg.read_text(encoding="utf-8"), "[user]\n\tname = Stable Owner\n")
            for path, expected_content in harness_files.items():
                self.assertEqual(path.read_text(encoding="utf-8"), expected_content)
            if xcode_before is not None:
                self.assertEqual(_run(["xcode-select", "--print-path"], cwd=fixture).stdout.strip(), xcode_before)

            # Seeded deviation #2: pinning a model-conversion package fails make bootstrap BEFORE .venv is created.
            seeded_repo = _init_bootstrap_fixture(tmp_path, name="seeded-r2", link_venv=False)
            pyproject = seeded_repo / "pyproject.toml"
            orig_pyproject = pyproject.read_text(encoding="utf-8")
            pyproject.write_text(
                orig_pyproject.replace(
                    '"pyyaml>=6.0.2,<7",',
                    '"pyyaml>=6.0.2,<7",\n    "coremltools>=8.0,<9",',
                ),
                encoding="utf-8",
            )
            seeded = _run(["make", "bootstrap"], cwd=seeded_repo, env=env)
            self.assertNotEqual(seeded.returncode, 0)
            self.assertIn("REL-01", seeded.stderr)
            self.assertIn("coremltools", seeded.stderr)
            self.assertEqual(seeded.stdout.strip(), "")
            self.assertFalse((seeded_repo / ".venv").exists())

            stock_py = Path("/usr/bin/python3")
            if stock_py.is_file() and os.access(stock_py, os.X_OK):
                pyproject.write_text(
                    orig_pyproject.replace(
                        '"pyyaml>=6.0.2,<7",',
                        '"pyyaml>=6.0.2,<7",\n'
                        '    "requests[socks]>=2.0",\n'
                        '    "coremltools[all]>=8.0,<9",\n'
                        '    "torch @ https://example.invalid/torch.whl#sha256=deadbeef",',
                    ),
                    encoding="utf-8",
                )
                seeded_stock = _run(["make", "bootstrap", f"HOST_PY={stock_py}"], cwd=seeded_repo, env=env)
                self.assertNotEqual(seeded_stock.returncode, 0)
                self.assertIn("REL-01", seeded_stock.stderr)
                self.assertIn("coremltools", seeded_stock.stderr)
                self.assertIn("torch", seeded_stock.stderr)
                self.assertEqual(seeded_stock.stdout.strip(), "")
                self.assertFalse((seeded_repo / ".venv").exists())

    def test_a1_sole_approved_yaml_parser_and_second_parser_rejected(self) -> None:
        """@task-007 A1: tooling lock contains exactly one YAML parser (pyyaml from P01), and adding a second parser fails preflight and OSS-01."""
        parsers, errors = list_locked_yaml_parsers(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(parsers, [APPROVED_YAML_PARSER])

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_bootstrap_fixture(Path(tmp), link_venv=True)
            lock_path = fixture / "uv.lock"
            lock_path.write_text(
                lock_path.read_text(encoding="utf-8") + '\n[[package]]\nname = "ruamel-yaml"\nversion = "0.18.6"\n'
                'source = { registry = "https://pypi.org/simple" }\n',
                encoding="utf-8",
            )
            py_bin = str(fixture / ".venv/bin/python")
            pre = _run([py_bin, "tools/repo", "preflight", "--platform", "linux"], cwd=fixture)
            self.assertNotEqual(pre.returncode, 0)
            self.assertIn("OSS-01", pre.stderr)
            self.assertIn("ruamel-yaml", pre.stderr)
            self.assertEqual(pre.stdout.strip(), "")

            oss = _run([py_bin, "tools/repo", "check-open-source"], cwd=fixture)
            self.assertNotEqual(oss.returncode, 0)
            self.assertIn("OSS-01", oss.stderr)
            self.assertIn("ruamel-yaml", oss.stderr)

    def test_a2_every_pinned_dependency_is_used_by_a_current_check(self) -> None:
        """@task-007 A2: every pinned dependency in pyproject.toml, uv.lock, and active toolchain pins is actively used by current sources or make targets."""
        declared, decl_errs = list_declared_python_dependencies(REPO_ROOT)
        locked_pairs, lock_errs = list_locked_packages(REPO_ROOT)
        self.assertEqual(decl_errs, [])
        self.assertEqual(lock_errs, [])
        expected_py_deps = sorted([APPROVED_YAML_PARSER, "ruff", "tree-sitter", "tree-sitter-swift"])
        self.assertEqual(declared, expected_py_deps)
        self.assertEqual([name for name, _ in locked_pairs], expected_py_deps)

        # Verify pyyaml, ruff, and tree-sitter-swift are actively used in current tools/repo sources
        # and locked versions match toolchain.json.
        repo_sources = "\n".join(
            path.read_text(encoding="utf-8") for path in sorted((REPO_ROOT / "tools/repo").glob("*.py"))
        )
        self.assertRegex(repo_sources, r"(?m)^import yaml\b")
        self.assertIn('"ruff"', repo_sources)
        self.assertRegex(repo_sources, r"(?m)^import tree_sitter\b")
        self.assertRegex(repo_sources, r"(?m)^import tree_sitter_swift\b")

        config, cfg_errs = load_toolchain_config(REPO_ROOT)
        self.assertEqual(cfg_errs, [])
        assert config is not None
        locked_by_name = dict(locked_pairs)
        self.assertEqual(locked_by_name[APPROVED_YAML_PARSER], config["portable"]["pyyaml"]["locked"])
        self.assertEqual(locked_by_name["ruff"], config["portable"]["ruff"]["locked"])
        self.assertEqual(locked_by_name["tree-sitter"], config["portable"]["tree_sitter"]["locked"])
        self.assertEqual(locked_by_name["tree-sitter-swift"], config["portable"]["tree_sitter_swift"]["locked"])

        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        make_targets = set(MAKEFILE_TARGET_RE.findall(makefile_text))

        pinned_tools = config["pinned_check_tools"]
        self.assertEqual(pinned_tools["actionlint"]["exact"], ACTIONLINT_VERSION)
        self.assertEqual(pinned_tools["github_workflows"]["tag"], GITHUB_WORKFLOWS_TAG)
        self.assertEqual(pinned_tools["github_workflows"]["commit"], GITHUB_WORKFLOWS_SHA)

        for tool_name, spec in pinned_tools.items():
            used_by = str(spec["used_by"])
            match = MAKE_CALL_RE.match(used_by)
            self.assertIsNotNone(match, f"{tool_name} used_by '{used_by}' must name a make target")
            assert match is not None
            self.assertIn(match.group(1), make_targets, f"Makefile missing target '{match.group(1)}'")

    def test_a3_every_ci_step_maps_to_documented_local_equivalent_or_policy_gate(self) -> None:
        """@task-007 A3: every current CI step under .github/workflows/ calls a documented local make target, pinned shared check with documented local equivalent, or GitHub-only policy-gate."""
        doc_path = REPO_ROOT / TOOLCHAIN_DOC_REL
        self.assertTrue(doc_path.is_file(), f"Missing {TOOLCHAIN_DOC_REL}")
        doc_text = doc_path.read_text(encoding="utf-8")
        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        make_targets = set(MAKEFILE_TARGET_RE.findall(makefile_text))

        wf_dir = REPO_ROOT / ".github/workflows"
        wf_files = sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml")))
        self.assertTrue(wf_files)

        for wf_path in wf_files:
            loaded = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
            self.assertIsInstance(loaded, dict)
            jobs = loaded.get("jobs", {})
            self.assertTrue(jobs)
            for job_id, job in jobs.items():
                self.assertIn(f"`{job_id}`", doc_text, f"CI job '{job_id}' missing from {TOOLCHAIN_DOC_REL}")
                job_uses = job.get("uses")
                if isinstance(job_uses, str):
                    self.assertRegex(job_uses, SHA40_USES_RE)
                    self.assertIn(GITHUB_WORKFLOWS_SHA, job_uses)
                    self.assertIn("make check-hygiene", doc_text)
                    self.assertIn("check-hygiene", make_targets)
                    continue

                for step in job.get("steps", []):
                    uses = step.get("uses")
                    if isinstance(uses, str):
                        self.assertRegex(uses, SHA40_USES_RE)
                    run_cmd = step.get("run")
                    if not isinstance(run_cmd, str):
                        continue
                    for raw_line in run_cmd.splitlines():
                        line = raw_line.strip()
                        if not line or line.startswith("#"):
                            continue
                        if line in ("else", "fi") or line.startswith(("if ", "base_ref=")):
                            continue
                        if line.startswith("uv sync --frozen --no-install-project"):
                            self.assertIn("make bootstrap", doc_text)
                            continue
                        if job_id == "policy-approval" and "Protected-path change approved" in line:
                            self.assertIn("GitHub Actions-only", doc_text)
                            continue
                        make_match = MAKE_CALL_RE.match(line)
                        self.assertIsNotNone(
                            make_match,
                            f"{wf_path.name} job '{job_id}' has undocumented non-make command: {line}",
                        )
                        assert make_match is not None
                        target = make_match.group(1)
                        self.assertIn(target, make_targets, f"Makefile missing CI target '{target}'")
                        self.assertIn(
                            f"make {target}",
                            doc_text,
                            f"Local equivalent 'make {target}' missing from {TOOLCHAIN_DOC_REL}",
                        )


if __name__ == "__main__":
    unittest.main()
