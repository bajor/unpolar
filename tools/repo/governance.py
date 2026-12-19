"""Open-source verification (OSS-01), YAML parser boundary check, and HYG-01 wrapper."""

from __future__ import annotations

import fcntl
import importlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

from .git_ops import list_index_files, list_repo_files, read_staged_blobs_batch

TOMLLIB: Any = importlib.import_module("tomllib") if sys.version_info >= (3, 11) else None
TOML_SECTION_RE = re.compile(r"^\s*\[\[?([^\[\]]+)\]\]?\s*$")
LOCK_NAME_RE = re.compile(r'(?m)^\s*name\s*=\s*"([^"]+)"')
LOCK_VER_RE = re.compile(r'(?m)^\s*version\s*=\s*"([^"]+)"')
LOCK_VIRTUAL_RE = re.compile(r'(?m)^\s*source\s*=\s*\{[^}]*\bvirtual\s*=')

GITHUB_WORKFLOWS_URL = "https://github.com/bajor/github-workflows.git"
GITHUB_WORKFLOWS_TAG = "v1.0.0"
GITHUB_WORKFLOWS_SHA = "c8900ca9b264b6e2b0e16f14fa84e06e940b85b1"
APPROVED_YAML_PARSER = "pyyaml"
PEP508_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
KNOWN_YAML_PARSERS = frozenset(
    {
        "pyyaml",
        "ruamel-yaml",
        "ruamel.yaml",
        "strictyaml",
        "oyaml",
        "yamlcore",
        "pyaml",
    }
)
FORBIDDEN_OSS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("unpolar-premium", re.compile(r"unpolar[-_]premium", re.IGNORECASE)),
    ("entire://", re.compile(r"entire://", re.IGNORECASE)),
    (
        "premium credential",
        re.compile(
            r"\b(?:UNPOLAR_PREMIUM_[A-Z0-9_]+|"
            r"PREMIUM_[A-Z0-9_]*(?:TOKEN|SECRET|API_KEY|KEY|PASSWORD|AUTH|CREDENTIAL[S]?|PAT))\b",
            re.IGNORECASE,
        ),
    ),
)
OSS_LOCK_SUFFIXES: tuple[str, ...] = (".lock", ".lock.json", ".lock.yaml", ".resolved", ".pbxproj")
OSS_ROOT_SCAN_FILES: tuple[str, ...] = (
    "Makefile",
    "project.yml",
    "pyproject.toml",
    "uv.lock",
    "architecture.lock.json",
    "skills.lock.json",
    "Package.swift",
    "Package.resolved",
    "package.json",
    "pnpm-workspace.yaml",
    "pnpm-lock.yaml",
    "licenses.yaml",
    "perf/bundled-models.lock.json",
)
OSS_PIPELINE_PREFIXES: tuple[str, ...] = (".github/workflows/", ".githooks/")
OSS_DEFAULT_MODULE_PREFIXES: tuple[str, ...] = ("features/", "platform/", "shared/", "perf/")
OSS_NON_CODE_EXCLUDED_SEGMENTS: frozenset[str] = frozenset({".agents", ".claude", ".codex", ".git"})
APACHE_2_REQUIRED_MARKERS: tuple[str, ...] = (
    "Apache License",
    "Version 2.0, January 2004",
    "http://www.apache.org/licenses/",
    "TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION",
)


def normalize_package_name(name: str) -> str:
    """Normalize a Python package name per PEP 503."""
    return re.sub(r"[-_.]+", "-", name.strip().lower())


def read_python_version_pin(root: Path) -> tuple[str | None, str | None]:
    """Read the pinned Python minor version from .python-version."""
    pin_path = root / ".python-version"
    if not pin_path.is_file():
        return None, "BOOTSTRAP: .python-version is missing (expected pinned Python 3.12)"
    pinned = pin_path.read_text(encoding="utf-8").strip()
    if not pinned:
        return None, "BOOTSTRAP: .python-version is empty (expected pinned Python 3.12)"
    return pinned, None


def _scan_lock_packages_pre311(text: str, *, include_virtual: bool) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for block in re.split(r"(?m)^\s*\[\[package\]\]\s*$", text)[1:]:
        if not include_virtual and LOCK_VIRTUAL_RE.search(block):
            continue
        name_match = LOCK_NAME_RE.search(block)
        if name_match is None:
            continue
        ver_match = LOCK_VER_RE.search(block)
        found.append(
            (normalize_package_name(name_match.group(1)), ver_match.group(1).strip() if ver_match else "")
        )
    return sorted(set(found))


def _strip_toml_comment(line: str) -> str:
    quote: str | None = None
    escaped = False
    for idx, ch in enumerate(line):
        if quote is None:
            if ch == "#":
                return line[:idx]
            if ch in ('"', "'"):
                quote = ch
        elif quote == '"' and escaped:
            escaped = False
        elif quote == '"' and ch == "\\":
            escaped = True
        elif ch == quote:
            quote = None
    return line


def _scan_toml_array_chunk(chunk: str, depth: int) -> tuple[list[str], int]:
    strings: list[str] = []
    quote: str | None = None
    escaped = False
    buf: list[str] = []
    for ch in chunk:
        if quote is None:
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth = max(0, depth - 1)
                if depth == 0:
                    break
            elif ch in ('"', "'"):
                quote = ch
                buf = []
        elif quote == '"' and escaped:
            buf.append(ch)
            escaped = False
        elif quote == '"' and ch == "\\":
            escaped = True
        elif ch == quote:
            if depth >= 1:
                strings.append("".join(buf))
            quote = None
        else:
            buf.append(ch)
    return strings, depth


def _scan_pyproject_deps_pre311(text: str) -> list[str]:
    section = ""
    depth = 0
    raw_items: list[str] = []
    for raw_line in text.splitlines():
        line = _strip_toml_comment(raw_line).strip()
        if not line:
            continue
        sec_match = TOML_SECTION_RE.match(line)
        if depth == 0 and sec_match is not None:
            section = sec_match.group(1).strip()
            continue
        chunk: str | None = line if depth > 0 else None
        if depth == 0:
            starts_project_deps = section == "project" and bool(re.match(r"^dependencies\s*=\s*\[", line))
            starts_group_deps = section in ("project.optional-dependencies", "dependency-groups") and bool(
                re.match(r"^[^=\[]+=\s*\[", line)
            )
            if starts_project_deps or starts_group_deps:
                chunk = line.split("=", 1)[1]
        if chunk is not None:
            items, depth = _scan_toml_array_chunk(chunk, depth)
            raw_items.extend(items)
    return sorted(set(_extract_dep_names(raw_items)))


def list_locked_packages(
    root: Path,
    *,
    include_virtual: bool = False,
    staged: bool = False,
) -> tuple[list[tuple[str, str]], list[str]]:
    """Return sorted (normalized_name, version) pairs locked in uv.lock."""
    if staged:
        raw = read_staged_blobs_batch(root, ["uv.lock"]).get("uv.lock")
        if raw is None:
            return [], ["OSS-01: uv.lock is missing from the git index"]
        text = raw.decode("utf-8", errors="replace")
    else:
        lock_path = root / "uv.lock"
        if not lock_path.is_file():
            return [], ["OSS-01: uv.lock is missing at repository root"]
        text = lock_path.read_text(encoding="utf-8")
    if TOMLLIB is None:
        return _scan_lock_packages_pre311(text, include_virtual=include_virtual), []
    try:
        data = TOMLLIB.loads(text)
    except TOMLLIB.TOMLDecodeError as exc:
        return [], [f"OSS-01: uv.lock failed to parse ({exc})"]

    packages = data.get("package", [])
    if not isinstance(packages, list):
        return [], ["OSS-01: uv.lock 'package' table is malformed"]

    found: list[tuple[str, str]] = []
    for pkg in packages:
        if not isinstance(pkg, dict):
            continue
        source = pkg.get("source")
        if not include_virtual and isinstance(source, dict) and "virtual" in source:
            continue
        raw_name = str(pkg.get("name", "")).strip()
        if not raw_name:
            continue
        found.append((normalize_package_name(raw_name), str(pkg.get("version", "")).strip()))
    return sorted(set(found)), []


def _extract_dep_names(raw_items: object) -> list[str]:
    if not isinstance(raw_items, list):
        return []
    names: list[str] = []
    for item in raw_items:
        if not isinstance(item, str):
            continue
        match = PEP508_NAME_RE.match(item)
        if match is not None:
            names.append(normalize_package_name(match.group(1)))
    return names


def list_declared_python_dependencies(root: Path) -> tuple[list[str], list[str]]:
    """Return sorted normalized dependency names declared across pyproject.toml."""
    pyproject_path = root / "pyproject.toml"
    if not pyproject_path.is_file():
        return [], ["BOOTSTRAP: pyproject.toml is missing at repository root"]
    text = pyproject_path.read_text(encoding="utf-8")
    if TOMLLIB is None:
        return _scan_pyproject_deps_pre311(text), []
    try:
        data = TOMLLIB.loads(text)
    except TOMLLIB.TOMLDecodeError as exc:
        return [], [f"BOOTSTRAP: pyproject.toml failed to parse ({exc})"]

    project = data.get("project", {})
    names: list[str] = []
    if isinstance(project, dict):
        names.extend(_extract_dep_names(project.get("dependencies")))
        opt_deps = project.get("optional-dependencies", {})
        if isinstance(opt_deps, dict):
            for group_items in opt_deps.values():
                names.extend(_extract_dep_names(group_items))
    dep_groups = data.get("dependency-groups", {})
    if isinstance(dep_groups, dict):
        for group_items in dep_groups.values():
            names.extend(_extract_dep_names(group_items))
    return sorted(set(names)), []


def list_locked_yaml_parsers(
    root: Path,
    *,
    staged: bool = False,
) -> tuple[list[str], list[str]]:
    """Return YAML parser package names declared in uv.lock."""
    packages, lock_errors = list_locked_packages(root, staged=staged)
    if lock_errors:
        return [], lock_errors

    found = [
        name
        for name, _ in packages
        if name in KNOWN_YAML_PARSERS or ("yaml" in name and name != "unpolar-repo-tools")
    ]
    return sorted(set(found)), []


def _resolve_oss_module_prefixes(
    root: Path,
    all_paths: list[str],
    *,
    staged: bool,
) -> tuple[str, tuple[str, ...], list[str]]:
    from .ownership import REGISTRY_FILENAME, load_module_registry

    registry_present = (
        REGISTRY_FILENAME in list_index_files(root)
        if staged
        else (root / REGISTRY_FILENAME).is_file()
    )
    if not registry_present:
        return REGISTRY_FILENAME, OSS_DEFAULT_MODULE_PREFIXES, []
    registry, reg_errors = load_module_registry(root, staged=staged, check_deps=False)
    if reg_errors or registry is None:
        return (
            REGISTRY_FILENAME,
            OSS_DEFAULT_MODULE_PREFIXES,
            [f"OSS-01: {REGISTRY_FILENAME} failed to load ({err})" for err in reg_errors],
        )
    prefixes = tuple(f"{mod.path}/" for mod in registry.modules if mod.kind != "docs")
    return REGISTRY_FILENAME, prefixes, []


def _list_oss_candidate_paths(root: Path, *, staged: bool) -> tuple[list[str], list[str]]:
    all_paths = list_repo_files(root, staged=staged)
    if not all_paths and not staged:
        all_paths = sorted(
            p.relative_to(root).as_posix()
            for p in root.rglob("*")
            if p.is_file() and ".git" not in p.parts
        )
    registry_name, module_prefixes, reg_errors = _resolve_oss_module_prefixes(
        root, all_paths, staged=staged
    )
    root_scan_set = frozenset({registry_name, *OSS_ROOT_SCAN_FILES})
    selected: set[str] = set()
    for rel in all_paths:
        if rel.startswith("docs/"):
            continue
        parts = PurePosixPath(rel).parts
        if any(seg in OSS_NON_CODE_EXCLUDED_SEGMENTS for seg in parts):
            continue
        is_module_code = (
            any(rel.startswith(prefix) for prefix in module_prefixes)
            and not rel.lower().endswith(".md")
        )
        if (
            rel in root_scan_set
            or rel.endswith(OSS_LOCK_SUFFIXES)
            or rel.startswith(OSS_PIPELINE_PREFIXES)
            or is_module_code
        ):
            selected.add(rel)
    return sorted(selected), reg_errors


def _read_oss_text(root: Path, rel_path: str, staged_blobs: dict[str, bytes], *, staged: bool) -> str | None:
    if staged:
        raw = staged_blobs.get(rel_path)
        return raw.decode("utf-8", errors="replace") if raw is not None else None
    target = root / rel_path
    if not target.is_file() or target.is_symlink():
        return None
    return target.read_text(encoding="utf-8", errors="replace")


def check_open_source(root: Path, *, staged: bool = False) -> list[str]:
    """Verify Apache-2.0 LICENSE, single maintained YAML parser, and zero private Premium refs."""
    errors: list[str] = []
    if staged:
        lic_raw = read_staged_blobs_batch(root, ["LICENSE"]).get("LICENSE")
        license_text = lic_raw.decode("utf-8", errors="replace") if lic_raw is not None else None
    else:
        license_path = root / "LICENSE"
        license_text = license_path.read_text(encoding="utf-8", errors="replace") if license_path.is_file() else None
    if license_text is None:
        errors.append("OSS-01: LICENSE is missing at repository root")
    elif not all(marker in license_text for marker in APACHE_2_REQUIRED_MARKERS):
        errors.append("OSS-01: LICENSE must be Apache License, Version 2.0")

    yaml_parsers, lock_errors = list_locked_yaml_parsers(root, staged=staged)
    errors.extend(lock_errors)
    if not lock_errors and yaml_parsers != [APPROVED_YAML_PARSER]:
        errors.append(
            f"OSS-01: uv.lock must pin exactly one YAML parser ('{APPROVED_YAML_PARSER}'); "
            f"found {yaml_parsers}"
        )

    scan_rels, reg_errors = _list_oss_candidate_paths(root, staged=staged)
    errors.extend(reg_errors)
    staged_blobs = read_staged_blobs_batch(root, scan_rels) if staged else {}
    for rel_path in scan_rels:
        text = _read_oss_text(root, rel_path, staged_blobs, staged=staged)
        if text is None:
            continue
        for label, pattern in FORBIDDEN_OSS_PATTERNS:
            if pattern.search(text):
                errors.append(
                    f"OSS-01: {rel_path}: forbidden private/non-GitHub reference '{label}'"
                )
    return errors


def _git_head_sha(repo_dir: Path) -> str | None:
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def _clone_pinned_workflows(cache_root: Path, target_dir: Path) -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="github-workflows-", dir=cache_root))
    try:
        subprocess.run(
            [
                "git",
                "clone",
                "--quiet",
                "--depth",
                "1",
                "--branch",
                GITHUB_WORKFLOWS_TAG,
                GITHUB_WORKFLOWS_URL,
                str(tmp_dir),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        actual_sha = _git_head_sha(tmp_dir)
        if actual_sha != GITHUB_WORKFLOWS_SHA:
            raise RuntimeError(
                f"HYG-01: bajor/github-workflows tag {GITHUB_WORKFLOWS_TAG} resolved to "
                f"{actual_sha}, expected {GITHUB_WORKFLOWS_SHA}"
            )
        if target_dir.exists():
            shutil.rmtree(target_dir)
        tmp_dir.rename(target_dir)
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise


def resolve_github_workflows_dir() -> Path:
    """Resolve pinned bajor/github-workflows@v1.0.0 checkout for local HYG-01 runs."""
    override = os.environ.get("UNPOLAR_GITHUB_WORKFLOWS_DIR", "").strip()
    if override:
        override_path = Path(override)
        if not (override_path / "checks" / "repo-hygiene.sh").is_file():
            raise RuntimeError(
                f"HYG-01: UNPOLAR_GITHUB_WORKFLOWS_DIR '{override_path}' missing checks/repo-hygiene.sh"
            )
        return override_path

    cache_root = Path.home() / ".cache" / "unpolar" / "github-workflows"
    cache_root.mkdir(parents=True, exist_ok=True)
    target_dir = cache_root / GITHUB_WORKFLOWS_SHA
    with (cache_root / ".clone.lock").open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        if not (
            (target_dir / "checks" / "repo-hygiene.sh").is_file()
            and _git_head_sha(target_dir) == GITHUB_WORKFLOWS_SHA
        ):
            _clone_pinned_workflows(cache_root, target_dir)
    return target_dir


def check_runtime_pins(root: Path) -> tuple[list[str], str]:
    """Qualify pinned runtime and platform toolchain prerequisites via tools/repo/toolchain.py."""
    from .toolchain import run_preflight

    report = run_preflight(root)
    return list(report.errors), report.summary_line


def _has_local_entire_refs(root: Path) -> bool:
    proc = subprocess.run(
        ["git", "-C", str(root), "for-each-ref", "--format=%(refname)", "refs/entire/"],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0 and bool(proc.stdout.strip())


def _secrets_base_excluding_entire(root: Path) -> str | None:
    """Return an ancestor ref covering full HEAD history when local refs/entire/ exist."""
    if not _has_local_entire_refs(root):
        return None
    roots = subprocess.run(
        ["git", "-C", str(root), "rev-list", "--max-parents=0", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if roots.returncode == 0:
        first_root = next((line.strip() for line in roots.stdout.splitlines() if line.strip()), "")
        if first_root:
            files = subprocess.run(
                [
                    "git",
                    "-C",
                    str(root),
                    "diff-tree",
                    "--root",
                    "--no-commit-id",
                    "--name-only",
                    "-r",
                    first_root,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if files.returncode == 0 and not files.stdout.strip():
                return first_root
    origin_main = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", "origin/main^{commit}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return origin_main.stdout.strip() if origin_main.returncode == 0 else None


def run_hygiene(
    root: Path,
    *,
    staged: bool = False,
    base: str | None = None,
) -> tuple[int, str]:
    """Run pinned bajor/github-workflows HYG-01 scripts (repo-hygiene.sh and secrets.sh)."""
    workflows_dir = resolve_github_workflows_dir()
    base_args: list[str] = ["--staged"] if staged else (["--base", base] if base else [])

    outputs: list[str] = []
    for script_name in ("repo-hygiene.sh", "secrets.sh"):
        script_args = list(base_args)
        if script_name == "secrets.sh" and not script_args:
            scoped_base = _secrets_base_excluding_entire(root)
            if scoped_base:
                script_args = ["--base", scoped_base]
        script_path = workflows_dir / "checks" / script_name
        proc = subprocess.run(
            ["bash", str(script_path), *script_args],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        combined = "\n".join(s for s in (proc.stdout.strip(), proc.stderr.strip()) if s)
        if combined:
            outputs.append(combined)
        if proc.returncode != 0:
            return proc.returncode, "\n".join(outputs)
    return 0, "\n".join(outputs)
