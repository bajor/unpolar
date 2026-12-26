#!/usr/bin/env python3
"""Verify that ../unpolar-performance is in sync with github.com/bajor/unpolar before pushing."""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import importlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple

PERF_WATCHED_PATHS: tuple[str, ...] = (
    "perf/budgets.yaml",
    "perf/memory-ledger.yaml",
    "perf/bundled-models.lock.json",
    "performance/measurements/",
    "docs/architecture/29-*",
    "docs/architecture/30-*",
    "docs/architecture/33-*",
    "docs/architecture/34-*",
    "Package.resolved",
    "pnpm-lock.yaml",
)
INITIALIZED_PERF_MARKERS: tuple[str, ...] = (
    "perf/budgets.yaml",
    "perf/memory-ledger.yaml",
    "perf/bundled-models.lock.json",
    "performance/measurements",
)
HOT_PATH_EXTENSIONS: frozenset[str] = frozenset({".swift", ".ts", ".tsx", ".mts", ".cts"})
TEST_DIR_SEGMENTS: frozenset[str] = frozenset({"tests", "test", "__tests__"})
TEST_FILE_SUFFIXES: tuple[str, ...] = (
    "tests.swift",
    ".test.ts",
    ".test.tsx",
    ".spec.ts",
    ".spec.tsx",
)

PROD_FILE_LINK_RE = re.compile(r"https://github\.com/bajor/unpolar/blob/main/([^\"#?\s<>]+)")
ARCH_DOCS_LINK_RE = re.compile(r"https://github\.com/bajor/unpolar-architecture/blob/main/docs/([^\"#?\s<>]+)")
LEGACY_LINK_RE = re.compile(r"https://entire\.com/et/unpolar/", re.IGNORECASE)
EXTERNAL_URL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
STALE_STORAGE_PHRASES: tuple[tuple[str, str], ...] = (
    ("item_text_byte_cap: 1400", "stale `item_text_byte_cap: 1400`"),
    (
        "dla okna stanu to <strong>1&#8239;200 znaków / 1&#8239;400&#8239;B</strong>",
        "stale candidate `1 400 B` for storage window",
    ),
    ("wartość finalna pozostaje <code>null</code>", "falsely claims storage window remains `null`"),
)


class SyncState(NamedTuple):
    """Cached change-detection result relative to `meta.json`'s `source_commits.unpolar`."""

    src_commit: str | None
    watched_hits: list[str]
    errors: list[str]
    initialized: bool


SCRUBBED_GIT_ENV_VARS: tuple[str, ...] = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_COMMON_DIR",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_PREFIX",
)


def sanitized_subprocess_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ if base_env is None else base_env)
    for var in SCRUBBED_GIT_ENV_VARS:
        env.pop(var, None)
    return env


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd, cwd=str(cwd), env=sanitized_subprocess_env(), capture_output=True, text=True, check=False
    )


def _has_pyyaml() -> bool:
    return importlib.util.find_spec("yaml") is not None


def load_yaml(path: Path) -> Any:
    """Parse YAML using PyYAML when installed, falling back to `ruby -ryaml`."""
    if _has_pyyaml():
        yaml_mod = importlib.import_module("yaml")
        try:
            return yaml_mod.safe_load(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise RuntimeError(f"YAML parse error in {path}: {exc}") from exc
    proc = subprocess.run(
        [
            "ruby",
            "-ryaml",
            "-rjson",
            "-e",
            "puts JSON.generate(YAML.safe_load(File.read(ARGV[0]), aliases: true))",
            str(path),
        ],
        env=sanitized_subprocess_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"YAML parse error in {path}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def format_num_variants(val: int) -> tuple[str, ...]:
    s = str(val)
    if val >= 1000 and len(s) == 4:
        return (s, f"{s[0]}&#8239;{s[1:]}", f"{s[0]} {s[1:]}", f"{s[0]},{s[1:]}")
    return (s,)


def load_meta(perf_root: Path) -> dict[str, Any]:
    data = json.loads((perf_root / "data" / "meta.json").read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError("expected a JSON object")
    return data


def _validate_source_commits(source_commits: Any, meta_path: Path) -> list[str]:
    if source_commits is None:
        return []
    if not isinstance(source_commits, dict):
        return [f"{meta_path}: `source_commits` must be a JSON object"]
    raw_unpolar = source_commits.get("unpolar")
    if raw_unpolar is None:
        return []
    if not isinstance(raw_unpolar, str) or not raw_unpolar.strip():
        return [f"{meta_path}: `source_commits.unpolar` must be a non-empty string"]
    return []


def _validate_meta_schema(meta: dict[str, Any], meta_path: Path) -> list[str]:
    errors: list[str] = []
    if not isinstance(meta.get("source_commit"), str) or not meta["source_commit"].strip():
        errors.append(f"{meta_path}: missing non-empty `source_commit`")
    if not isinstance(meta.get("as_of"), str) or not meta["as_of"].strip():
        errors.append(f"{meta_path}: missing non-empty `as_of`")
    errors.extend(_validate_source_commits(source_commits=meta.get("source_commits"), meta_path=meta_path))
    return errors


def _check_yaml_runtime(repo_root: Path) -> str | None:
    if _has_pyyaml():
        return None
    if shutil.which("ruby") is None:
        return "missing YAML parser: install PyYAML or ensure `ruby -ryaml` is on PATH"
    proc = run_cmd(cmd=["ruby", "-ryaml", "-e", "puts :ok"], cwd=repo_root)
    return None if proc.returncode == 0 else f"`ruby -ryaml` failed: {proc.stderr.strip()}"


def _check_perf_checkout(perf_root: Path) -> list[str]:
    if not perf_root.exists():
        return [
            (f"unpolar-performance checkout not found at `{perf_root}` (set --perf-root or UNPOLAR_PERFORMANCE_REPO)")
        ]
    errors = [
        f"{perf_root / rel}: missing required unpolar-performance file"
        for rel in ("data/meta.json", "scripts/build.py", "scripts/check_site.py", "Makefile")
        if not (perf_root / rel).exists()
    ]
    meta_path = perf_root / "data" / "meta.json"
    if not meta_path.exists():
        return errors
    try:
        errors.extend(_validate_meta_schema(meta=load_meta(perf_root=perf_root), meta_path=meta_path))
    except (json.JSONDecodeError, TypeError, ValueError, OSError) as exc:
        errors.append(f"{meta_path}: invalid JSON: {exc}")
    return errors


def check_doctor(repo_root: Path, perf_root: Path) -> list[str]:
    errors = [
        f"missing required executable `{tool}` on PATH"
        for tool in ("python3", "git", "make")
        if shutil.which(tool) is None
    ]
    yaml_err = _check_yaml_runtime(repo_root=repo_root)
    if yaml_err:
        errors.append(yaml_err)
    if not (repo_root / ".git").exists():
        errors.append(f"repo root `{repo_root}` is not a git repository")
    errors.extend(_check_perf_checkout(perf_root=perf_root))
    return errors


def current_branch_name(repo_root: Path) -> str:
    proc = run_cmd(cmd=["git", "symbolic-ref", "--short", "HEAD"], cwd=repo_root)
    return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else "HEAD"


def load_device_perf_module_paths(repo_root: Path) -> tuple[str, ...]:
    """Return module path prefixes whose `device_perf` flag is true in `modules.yaml`."""
    registry_path = repo_root / "modules.yaml"
    if not registry_path.is_file():
        return ()
    data = load_yaml(path=registry_path)
    modules = data.get("modules") if isinstance(data, dict) else None
    if not isinstance(modules, list):
        return ()
    return tuple(
        item["path"].strip().strip("/")
        for item in modules
        if isinstance(item, dict)
        and item.get("device_perf") is True
        and isinstance(item.get("path"), str)
        and item["path"].strip()
    )


def _pattern_matches(norm: str, pattern: str) -> bool:
    if pattern.endswith("/"):
        return norm.startswith(pattern)
    if "*" in pattern or "?" in pattern:
        return fnmatch.fnmatchcase(norm, pattern)
    return norm == pattern


def matches_static_watched_path(rel_path: str) -> bool:
    norm = rel_path.lstrip("./")
    return any(_pattern_matches(norm=norm, pattern=pattern) for pattern in PERF_WATCHED_PATHS)


def is_device_perf_hot_path(rel_path: str, device_perf_prefixes: tuple[str, ...]) -> bool:
    norm = rel_path.lstrip("./")
    posix = PurePosixPath(norm)
    if posix.suffix.lower() not in HOT_PATH_EXTENSIONS:
        return False
    if {part.lower() for part in posix.parts[:-1]} & TEST_DIR_SEGMENTS:
        return False
    if posix.name.lower().endswith(TEST_FILE_SUFFIXES):
        return False
    return any(norm.startswith(f"{prefix}/") for prefix in device_perf_prefixes)


def _read_git_text(repo_root: Path, ref: str, rel_path: str) -> str | None:
    proc = run_cmd(cmd=["git", "show", f"{ref}:{rel_path}"], cwd=repo_root)
    return proc.stdout if proc.returncode == 0 else None


def _read_worktree_text(repo_root: Path, rel_path: str) -> str | None:
    target = repo_root / rel_path
    return target.read_text(encoding="utf-8", errors="replace") if target.is_file() else None


def _is_decision_kit_pin(pin: Any) -> bool:
    if not isinstance(pin, dict):
        return False
    haystack = " ".join(str(pin.get(key, "")) for key in ("identity", "package", "location", "repositoryURL")).lower()
    return "decisionkit" in haystack or "unpolar-inference" in haystack


def _extract_decision_kit_pins(raw: str | None) -> tuple[str, ...]:
    if raw is None:
        return ()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return ("unparseable", raw)
    if not isinstance(parsed, dict):
        return ("non-object", raw)
    raw_pins = parsed.get("pins")
    if raw_pins is None and isinstance(parsed.get("object"), dict):
        raw_pins = parsed["object"].get("pins")
    if not isinstance(raw_pins, list):
        return ()
    return tuple(sorted(json.dumps(pin, sort_keys=True) for pin in raw_pins if _is_decision_kit_pin(pin)))


def _decision_kit_pin_changed(repo_root: Path, base_ref: str | None) -> bool:
    base_raw = _read_git_text(repo_root=repo_root, ref=base_ref or "HEAD", rel_path="Package.resolved")
    cur_raw = _read_worktree_text(repo_root=repo_root, rel_path="Package.resolved")
    return _extract_decision_kit_pins(raw=base_raw) != _extract_decision_kit_pins(raw=cur_raw)


def _read_indented_block(lines: list[str], start: int) -> tuple[str, int]:
    header = lines[start]
    indent = len(header) - len(header.lstrip(" "))
    block = [header.strip()]
    idx = start + 1
    while idx < len(lines):
        nxt = lines[idx]
        if nxt.strip() and (len(nxt) - len(nxt.lstrip(" "))) <= indent:
            break
        if nxt.strip():
            block.append(nxt.strip())
        idx += 1
    return "|".join(block), idx


def _extract_sites_pin_blocks(raw: str | None) -> tuple[str, ...]:
    if raw is None:
        return ()
    blocks: list[str] = []
    lines = raw.splitlines()
    idx = 0
    while idx < len(lines):
        low = lines[idx].lower()
        if "@unpolar/sites" in low or "unpolar-sites" in low:
            block, idx = _read_indented_block(lines=lines, start=idx)
            blocks.append(block)
        else:
            idx += 1
    return tuple(blocks)


def _sites_pin_changed(repo_root: Path, base_ref: str | None) -> bool:
    base_raw = _read_git_text(repo_root=repo_root, ref=base_ref or "HEAD", rel_path="pnpm-lock.yaml")
    cur_raw = _read_worktree_text(repo_root=repo_root, rel_path="pnpm-lock.yaml")
    return _extract_sites_pin_blocks(raw=base_raw) != _extract_sites_pin_blocks(raw=cur_raw)


def _verify_commit_ancestry(repo_root: Path, src_commit: str, meta_path: Path) -> list[str]:
    verify_rev = run_cmd(cmd=["git", "rev-parse", "--verify", f"{src_commit}^{{commit}}"], cwd=repo_root)
    if verify_rev.returncode != 0:
        return [
            (
                f"`source_commits.unpolar` (`{src_commit}`) from `{meta_path}` does not resolve in `{repo_root}`: "
                f"{verify_rev.stderr.strip()}"
            )
        ]
    anc = run_cmd(cmd=["git", "merge-base", "--is-ancestor", src_commit, "HEAD"], cwd=repo_root)
    if anc.returncode != 0:
        return [
            (
                f"`source_commits.unpolar` (`{src_commit}`) from `{meta_path}` is not an ancestor of `HEAD` "
                f"in `{repo_root}`; sync or rebase before verifying performance parity"
            )
        ]
    return []


def _resolve_sync_base(repo_root: Path, perf_root: Path) -> tuple[str | None, list[str]]:
    meta_path = perf_root / "data" / "meta.json"
    if not meta_path.exists():
        return None, [f"missing `{meta_path}` (run doctor first)"]
    try:
        meta = load_meta(perf_root=perf_root)
    except (json.JSONDecodeError, TypeError, ValueError, OSError) as exc:
        return None, [f"{meta_path}: invalid JSON: {exc}"]
    schema_errors = _validate_source_commits(source_commits=meta.get("source_commits"), meta_path=meta_path)
    if schema_errors:
        return None, schema_errors
    source_commits = meta.get("source_commits")
    raw_unpolar = source_commits.get("unpolar") if isinstance(source_commits, dict) else None
    if not isinstance(raw_unpolar, str) or not raw_unpolar.strip():
        return None, []
    src_commit = raw_unpolar.strip()
    return src_commit, _verify_commit_ancestry(repo_root=repo_root, src_commit=src_commit, meta_path=meta_path)


def _resolve_unseeded_diff_base(repo_root: Path) -> str | None:
    """Use `origin/main` as an optional unpushed-diff base only when reachable and an ancestor."""
    verify = run_cmd(cmd=["git", "rev-parse", "--verify", "origin/main^{commit}"], cwd=repo_root)
    if verify.returncode != 0:
        return None
    anc = run_cmd(cmd=["git", "merge-base", "--is-ancestor", "origin/main", "HEAD"], cwd=repo_root)
    return "origin/main" if anc.returncode == 0 else None


def _parse_porcelain_z(stdout: str) -> set[str]:
    changed: set[str] = set()
    tokens = stdout.split("\0")
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        idx += 1
        if len(tok) < 4:
            continue
        changed.add(tok[3:])
        is_rename_or_copy = tok[0] in ("R", "C") or tok[1] in ("R", "C")
        if is_rename_or_copy and idx < len(tokens):
            changed.update(p for p in (tokens[idx],) if p)
            idx += 1
    return changed


def _collect_changed_paths(repo_root: Path, diff_base: str | None) -> tuple[set[str], list[str]]:
    changed: set[str] = set()
    if diff_base is not None:
        diff_proc = run_cmd(cmd=["git", "diff", "--name-only", "-z", f"{diff_base}..HEAD"], cwd=repo_root)
        if diff_proc.returncode != 0:
            return changed, [f"git diff {diff_base}..HEAD failed: {diff_proc.stderr.strip()}"]
        changed.update(p for p in diff_proc.stdout.split("\0") if p)
    status_proc = run_cmd(cmd=["git", "status", "--porcelain", "-uall", "-z"], cwd=repo_root)
    if status_proc.returncode != 0:
        return changed, [f"git status --porcelain failed: {status_proc.stderr.strip()}"]
    changed.update(_parse_porcelain_z(stdout=status_proc.stdout))
    return changed, []


def _is_watched_change(
    repo_root: Path,
    norm: str,
    diff_base: str | None,
    device_perf_prefixes: tuple[str, ...],
) -> bool:
    if matches_static_watched_path(rel_path=norm):
        if norm == "Package.resolved":
            return _decision_kit_pin_changed(repo_root=repo_root, base_ref=diff_base)
        if norm == "pnpm-lock.yaml":
            return _sites_pin_changed(repo_root=repo_root, base_ref=diff_base)
        return True
    return is_device_perf_hot_path(rel_path=norm, device_perf_prefixes=device_perf_prefixes)


def _has_initialized_perf_files(repo_root: Path) -> bool:
    return any((repo_root / marker).exists() for marker in INITIALIZED_PERF_MARKERS)


def detect_watched_changes(repo_root: Path, perf_root: Path) -> SyncState:
    """Detect watched product performance edits relative to `source_commits.unpolar`."""
    initialized = _has_initialized_perf_files(repo_root=repo_root)
    src_commit, base_errors = _resolve_sync_base(repo_root=repo_root, perf_root=perf_root)
    if base_errors:
        return SyncState(src_commit=src_commit, watched_hits=[], errors=base_errors, initialized=initialized)
    diff_base = src_commit if src_commit is not None else _resolve_unseeded_diff_base(repo_root=repo_root)
    changed, diff_errors = _collect_changed_paths(repo_root=repo_root, diff_base=diff_base)
    if diff_errors:
        return SyncState(src_commit=src_commit, watched_hits=[], errors=diff_errors, initialized=initialized)
    try:
        prefixes = load_device_perf_module_paths(repo_root=repo_root)
    except RuntimeError as exc:
        return SyncState(src_commit=src_commit, watched_hits=[], errors=[str(exc)], initialized=initialized)
    watched_hits = [
        norm
        for norm in (p.lstrip("./") for p in sorted(changed))
        if _is_watched_change(repo_root=repo_root, norm=norm, diff_base=diff_base, device_perf_prefixes=prefixes)
    ]
    return SyncState(src_commit=src_commit, watched_hits=watched_hits, errors=[], initialized=initialized)


def _format_unsynced_error(perf_root: Path, baseline_label: str, hits: list[str]) -> str:
    joined = ", ".join(hits[:10])
    suffix = f" (+{len(hits) - 10} more)" if len(hits) > 10 else ""
    return (
        f"{len(hits)} performance-related file(s) changed relative to "
        f"{baseline_label} (`{perf_root}/data/meta.json`): {joined}{suffix}. "
        "Update `unpolar-performance` using `.agents/skills/refresh-limits/SKILL.md` "
        "(updating `data/meta.json` `source_commits.unpolar` after merging to `main`), "
        "run `make build && make check`, commit/push there, then re-run `verify_performance_sync.py all`."
    )


def check_detect(
    perf_root: Path,
    sync_state: SyncState,
    feature_branch: bool = False,
    branch_name: str = "main",
) -> list[str]:
    if sync_state.errors:
        return sync_state.errors
    baseline_label = sync_state.src_commit or "unseeded `source_commits.unpolar`"
    if sync_state.watched_hits:
        if feature_branch:
            print(
                f"[detect] INFO: feature branch '{branch_name}' has {len(sync_state.watched_hits)} watched "
                f"change(s) relative to {baseline_label} — deferring detect gate until post-merge on main; "
                "run refresh-limits after merge"
            )
            return []
        return [
            _format_unsynced_error(perf_root=perf_root, baseline_label=baseline_label, hits=sync_state.watched_hits)
        ]
    if sync_state.src_commit is None:
        note = (
            "not-yet-initialized (no perf/budgets.yaml or performance/measurements/ yet; source_commits.unpolar not seeded)"
            if not sync_state.initialized
            else "source_commits.unpolar not yet seeded in data/meta.json; falling back to budget/limit parity check"
        )
        print(f"[detect] INFO: {note}")
    return []


def _check_html_links(repo_root: Path, perf_name: str, html_path: Path, has_synced_arch: bool) -> list[str]:
    text = html_path.read_text(encoding="utf-8")
    errors: list[str] = []
    if LEGACY_LINK_RE.search(text):
        errors.append(
            f"{perf_name}/src/{html_path.name}: forbidden legacy `https://entire.com/et/unpolar/` link (ADR-0070)"
        )
    errors.extend(
        f"{perf_name}/src/{html_path.name}: broken unpolar file link `{m.group(1)}`"
        for m in PROD_FILE_LINK_RE.finditer(text)
        if not (repo_root / m.group(1)).exists()
    )
    if has_synced_arch:
        errors.extend(
            f"{perf_name}/src/{html_path.name}: synced architecture doc missing `docs/architecture/{m.group(1)}`"
            for m in ARCH_DOCS_LINK_RE.finditer(text)
            if not (repo_root / "docs" / "architecture" / m.group(1)).exists()
        )
    return errors


HEX_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")


def _validated_hex_sha(raw: Any) -> str:
    if not isinstance(raw, str):
        return ""
    cleaned = raw.strip().lower()
    return cleaned if HEX_SHA_RE.match(cleaned) else ""


def _architecture_lock_matches_perf_meta(repo_root: Path, perf_root: Path) -> tuple[bool, str | None]:
    lock_path = repo_root / "architecture.lock.json"
    if not lock_path.is_file():
        return True, None
    try:
        lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
        meta = load_meta(perf_root=perf_root)
    except (json.JSONDecodeError, TypeError, ValueError, OSError):
        return True, None
    lock_commit = _validated_hex_sha(lock_data.get("commit")) if isinstance(lock_data, dict) else ""
    source_commits = meta.get("source_commits")
    raw_perf_arch = (
        source_commits.get("unpolar-architecture")
        if isinstance(source_commits, dict) and source_commits.get("unpolar-architecture") is not None
        else meta.get("source_commit")
    )
    perf_arch = _validated_hex_sha(raw_perf_arch)
    if lock_commit and perf_arch and not (lock_commit.startswith(perf_arch) or perf_arch.startswith(lock_commit)):
        return (
            False,
            f"architecture.lock.json ({lock_commit[:7]}) != unpolar-performance source_commit ({perf_arch[:7]}); "
            "deferring cross-repo unpolar-architecture doc links to unpolar-architecture verify-performance-sync",
        )
    return True, None


def check_links(
    repo_root: Path,
    perf_root: Path,
    feature_branch: bool = False,
    branch_name: str = "main",
) -> list[str]:
    if feature_branch:
        print(f"[links] INFO: feature branch '{branch_name}' — deferring link check until post-merge on main")
        return []
    src_dir = perf_root / "src"
    if not src_dir.exists():
        return [f"missing `{src_dir}`"]
    arch_synced, arch_note = _architecture_lock_matches_perf_meta(repo_root=repo_root, perf_root=perf_root)
    if arch_note:
        print(f"[links] INFO: {arch_note}")
    has_synced_arch = (repo_root / "docs" / "architecture").is_dir() and arch_synced
    errors: list[str] = []
    for html_path in sorted(src_dir.glob("*.html")):
        errors.extend(
            _check_html_links(
                repo_root=repo_root,
                perf_name=perf_root.name,
                html_path=html_path,
                has_synced_arch=has_synced_arch,
            )
        )
    return errors


def _extract_cite_strings(value: Any) -> list[str]:
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    if isinstance(value, list):
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]
    return []


def _collect_budget_citations(node: Any) -> list[str]:
    if isinstance(node, list):
        return [cite for item in node for cite in _collect_budget_citations(node=item)]
    if not isinstance(node, dict):
        return []
    found: list[str] = []
    for key, value in node.items():
        if key in ("cites", "measurement"):
            found.extend(_extract_cite_strings(value=value))
        else:
            found.extend(_collect_budget_citations(node=value))
    return found


def _check_budget_citations(repo_root: Path, budgets: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for raw_cite in sorted(set(_collect_budget_citations(node=budgets))):
        if EXTERNAL_URL_RE.match(raw_cite):
            continue
        rel_part = raw_cite.split("#", 1)[0].strip()
        if rel_part and not (repo_root / rel_part).exists():
            errors.append(f"perf/budgets.yaml: broken budget citation `{raw_cite}` (file `{rel_part}` not found)")
    return errors


def find_chart_row_limit(rows: list[dict[str, Any]], token: str) -> Any:
    for row in rows:
        if token in str(row.get("title", "")):
            return row.get("limit", {}).get("value")
    return None


def _check_storage_page_values(
    perf_name: str,
    fname: str,
    txt: str,
    char_limit: int,
    byte_cap: int,
) -> list[str]:
    errors: list[str] = []
    if not any(v in txt for v in format_num_variants(val=char_limit)):
        errors.append(f"{perf_name}/{fname}: missing locked storage_char_limit `{char_limit}` (run refresh-limits)")
    if not any(v in txt for v in format_num_variants(val=byte_cap)):
        errors.append(f"{perf_name}/{fname}: missing locked item_text_byte_cap `{byte_cap}` (run refresh-limits)")
    return errors


def _check_storage_window_parity(
    budgets: dict[str, Any],
    perf_name: str,
    kontekst: str,
    inne: str,
) -> list[str]:
    errors: list[str] = []
    cap_prof = budgets.get("capture_profile", {})
    char_limit = cap_prof.get("storage_char_limit", {}).get("value")
    byte_cap = cap_prof.get("item_text_byte_cap", {}).get("value")
    if char_limit is None or byte_cap is None:
        errors.append(
            "perf/budgets.yaml: `storage_char_limit.value` and `item_text_byte_cap.value` must not be null (ADR-0067)"
        )
    pages = (("src/kontekst.html", kontekst), ("src/inne.html", inne))
    errors.extend(
        f"{perf_name}/{fname}: {reason} (run refresh-limits)"
        for fname, txt in pages
        for phrase, reason in STALE_STORAGE_PHRASES
        if phrase in txt
    )
    if isinstance(char_limit, int) and isinstance(byte_cap, int):
        for fname, txt in pages:
            errors.extend(_check_storage_page_values(perf_name, fname, txt, char_limit, byte_cap))
    return errors


def _check_question_cap_parity(budgets: dict[str, Any], perf_name: str, q_corpus: str) -> list[str]:
    f_lim = budgets.get("filter_limits", {})
    q_ios, q_mac = f_lim.get("questions_max_ios"), f_lim.get("questions_max_macos")
    if not isinstance(q_ios, int) or not isinstance(q_mac, int):
        return ["perf/budgets.yaml: missing integer `questions_max_ios`/`questions_max_macos`"]
    errors: list[str] = []
    if f"do {q_ios}" not in q_corpus and f"{q_ios} pyta" not in q_corpus:
        errors.append(f"{perf_name}/src: missing iOS/iPadOS max question cap `{q_ios}` (run refresh-limits)")
    if f"do {q_mac}" not in q_corpus and f"{q_mac} pyta" not in q_corpus:
        errors.append(f"{perf_name}/src: missing macOS max question cap `{q_mac}` (run refresh-limits)")
    return errors


def _check_memory_parity(budgets: dict[str, Any], perf_name: str, charts_data: dict[str, Any]) -> list[str]:
    b_root = budgets.get("budgets", {})
    mob_section = b_root.get("floor-mobile", {})
    mac_section = b_root.get("floor-mac", {})
    mob_mem = (
        mob_section.get("extension_peak_memory_mib", {}).get("max")
        if "extension_peak_memory_mib" in mob_section
        else mob_section.get("extension_peak_memory_mb", {}).get("max")
    )
    mac_mem = (
        mac_section.get("xpc_service_peak_memory_mib", {}).get("max")
        if "xpc_service_peak_memory_mib" in mac_section
        else mac_section.get("extension_peak_memory_mb", {}).get("max")
    )
    mem_rows = charts_data.get("mem-budgets", {}).get("rows", [])
    pairs = (
        ("mobile peak memory cap", mob_mem, find_chart_row_limit(rows=mem_rows, token="iPad Air M3")),
        ("macOS peak memory cap", mac_mem, find_chart_row_limit(rows=mem_rows, token="Mac M4")),
    )
    return [
        f"{perf_name}/data/charts.json: {label} mismatch (expected `{expected}`, got `{actual}`; run refresh-limits)"
        for label, expected, actual in pairs
        if not isinstance(expected, int) or actual != expected
    ]


def _check_latency_parity(budgets: dict[str, Any], perf_name: str, corpus: str) -> list[str]:
    lat_ms = budgets.get("decision_runtime", {}).get("item_latency_p95_max_ms", {}).get("value")
    if not isinstance(lat_ms, int):
        return ["perf/budgets.yaml: missing integer `item_latency_p95_max_ms`"]
    lat_variants = [f"{v} ms" for v in format_num_variants(val=lat_ms)] + [
        f"{v}&#8239;ms" for v in format_num_variants(val=lat_ms)
    ]
    if any(v in corpus for v in lat_variants):
        return []
    return [
        f"{perf_name}: missing unit-qualified item latency p95 cap `{lat_ms} ms` in charts/src (run refresh-limits)"
    ]


def _load_perf_parity_inputs(perf_root: Path) -> tuple[dict[str, str], dict[str, Any], list[str]]:
    rel_paths = (
        "src/kontekst.html",
        "src/inne.html",
        "src/pytania.html",
        "src/czas.html",
        "data/charts.json",
    )
    missing = [perf_root / rel for rel in rel_paths if not (perf_root / rel).exists()]
    if missing:
        return (
            {},
            {},
            [f"missing `{p}` (run doctor first or verify UNPOLAR_PERFORMANCE_REPO)" for p in missing],
        )
    texts = {rel: (perf_root / rel).read_text(encoding="utf-8") for rel in rel_paths}
    all_src = "\n".join(p.read_text(encoding="utf-8") for p in sorted((perf_root / "src").glob("*.html")))
    texts["all_corpus"] = f"{all_src}\n{texts['data/charts.json']}"
    return texts, json.loads(texts["data/charts.json"]), []


def check_parity(
    repo_root: Path,
    perf_root: Path,
    feature_branch: bool = False,
    branch_name: str = "main",
) -> list[str]:
    if feature_branch:
        print(
            f"[parity] INFO: feature branch '{branch_name}' — deferring unmerged-branch parity check until post-merge on main"
        )
        return []
    budgets_path = repo_root / "perf" / "budgets.yaml"
    if not budgets_path.exists():
        print("[parity] INFO: not-yet-initialized (perf/budgets.yaml not created yet; skipping product budget parity)")
        return []
    try:
        budgets = load_yaml(path=budgets_path)
    except RuntimeError as exc:
        return [str(exc)]
    if not isinstance(budgets, dict):
        return ["perf/budgets.yaml: expected a YAML mapping"]
    texts, charts_data, missing_errors = _load_perf_parity_inputs(perf_root=perf_root)
    if missing_errors:
        return missing_errors
    q_corpus = f"{texts['src/kontekst.html']}\n{texts['src/pytania.html']}\n{texts['src/czas.html']}"
    return [
        *_check_budget_citations(repo_root=repo_root, budgets=budgets),
        *_check_storage_window_parity(budgets, perf_root.name, texts["src/kontekst.html"], texts["src/inne.html"]),
        *_check_question_cap_parity(budgets=budgets, perf_name=perf_root.name, q_corpus=q_corpus),
        *_check_memory_parity(budgets=budgets, perf_name=perf_root.name, charts_data=charts_data),
        *_check_latency_parity(budgets=budgets, perf_name=perf_root.name, corpus=texts["all_corpus"]),
    ]


def _check_perf_ahead(perf_root: Path, feature_branch: bool) -> list[str]:
    ahead = run_cmd(cmd=["git", "rev-list", "--count", "origin/main..HEAD"], cwd=perf_root)
    if ahead.returncode != 0:
        ahead = run_cmd(cmd=["git", "rev-list", "--count", "@{u}..HEAD"], cwd=perf_root)
    if ahead.returncode != 0:
        return []
    try:
        count = int(ahead.stdout.strip())
    except ValueError:
        return []
    if count <= 0:
        return []
    msg = f"`{perf_root}` has {count} unpushed commit(s) ahead of upstream"
    if feature_branch:
        print(f"[site] INFO: {msg}")
        return []
    return [msg]


def _check_perf_dirty(perf_root: Path, feature_branch: bool) -> list[str]:
    st = run_cmd(cmd=["git", "status", "--porcelain"], cwd=perf_root)
    if st.returncode != 0:
        return [f"`git status` in `{perf_root}` failed: {st.stderr.strip()}"]
    if not st.stdout.strip():
        return []
    dirty = ", ".join(line.strip() for line in st.stdout.splitlines()[:8])
    msg = f"`{perf_root}` working tree is dirty: {dirty}"
    if feature_branch:
        print(f"[site] WARN: {msg}")
        return []
    return [msg]


def check_site(perf_root: Path, feature_branch: bool = False) -> list[str]:
    if not perf_root.exists():
        return [f"missing `{perf_root}` (run doctor first)"]
    errors: list[str] = []
    mk = run_cmd(cmd=["make", "check"], cwd=perf_root)
    if mk.returncode != 0:
        msg = (mk.stdout + "\n" + mk.stderr).strip()
        errors.append(f"`make check` in `{perf_root}` failed (exit {mk.returncode}): {msg}")
    errors.extend(_check_perf_dirty(perf_root=perf_root, feature_branch=feature_branch))
    errors.extend(_check_perf_ahead(perf_root=perf_root, feature_branch=feature_branch))
    return errors


def _format_evidence_markdown(payload: dict[str, Any], results: dict[str, list[str]]) -> str:
    lines = [
        "# verify-performance-sync evidence (unpolar)",
        "",
        f"- Product HEAD: `{payload['repo_head']}`",
        f"- Performance HEAD: `{payload['perf_head']}`",
        f"- Generated UTC: `{payload['generated_at_utc']}`",
        f"- Total errors: `{payload['total_errors']}`",
        "",
    ]
    for name, errs in results.items():
        lines.append(f"- `{name}`: **{'OK' if not errs else 'FAIL'}** ({len(errs)} errors)")
        lines.extend(f"  - {err}" for err in errs)
    return "\n".join(lines) + "\n"


def write_evidence(
    evidence_dir: Path,
    repo_root: Path,
    perf_root: Path,
    results: dict[str, list[str]],
) -> None:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    head = run_cmd(cmd=["git", "rev-parse", "--short", "HEAD"], cwd=repo_root).stdout.strip()
    perf_head = (
        run_cmd(cmd=["git", "rev-parse", "--short", "HEAD"], cwd=perf_root).stdout.strip()
        if perf_root.exists()
        else "missing"
    )
    payload: dict[str, Any] = {
        "generated_at_utc": dt.datetime.now(dt.UTC).isoformat(),
        "repo_root": str(repo_root),
        "repo_head": head,
        "perf_root": str(perf_root),
        "perf_head": perf_head,
        "total_errors": sum(len(v) for v in results.values()),
        "checks": {
            k: {"status": "OK" if not v else "FAIL", "error_count": len(v), "errors": v} for k, v in results.items()
        },
    }
    (evidence_dir / "report.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (evidence_dir / "summary.md").write_text(
        _format_evidence_markdown(payload=payload, results=results), encoding="utf-8"
    )


def resolve_default_perf_root(repo_root: Path) -> Path:
    sibling = (repo_root.parent / "unpolar-performance").resolve()
    if sibling.exists():
        return sibling
    common_proc = run_cmd(cmd=["git", "rev-parse", "--git-common-dir"], cwd=repo_root)
    if common_proc.returncode == 0 and common_proc.stdout.strip():
        common_dir = Path(common_proc.stdout.strip())
        resolved_common = common_dir.resolve() if common_dir.is_absolute() else (repo_root / common_dir).resolve()
        worktree_sibling = (resolved_common.parent.parent / "unpolar-performance").resolve()
        if worktree_sibling.exists():
            return worktree_sibling
    return sibling


def _resolve_perf_root(repo_root: Path, perf_root_arg: Path | None) -> Path:
    if perf_root_arg is not None:
        return perf_root_arg.resolve()
    env_override = os.environ.get("UNPOLAR_PERFORMANCE_REPO")
    if env_override:
        return Path(env_override).expanduser().resolve()
    return resolve_default_perf_root(repo_root=repo_root)


def _run_suite(
    suite: str,
    repo_root: Path,
    perf_root: Path,
    feature_branch: bool,
    branch_name: str,
) -> list[str]:
    if suite == "doctor":
        return check_doctor(repo_root=repo_root, perf_root=perf_root)
    if suite == "detect":
        sync_state = detect_watched_changes(repo_root=repo_root, perf_root=perf_root)
        return check_detect(perf_root, sync_state, feature_branch=feature_branch, branch_name=branch_name)
    if suite == "links":
        return check_links(repo_root, perf_root, feature_branch=feature_branch, branch_name=branch_name)
    if suite == "parity":
        return check_parity(repo_root, perf_root, feature_branch=feature_branch, branch_name=branch_name)
    return check_site(perf_root=perf_root, feature_branch=feature_branch)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=("doctor", "detect", "links", "parity", "site", "all"),
        help="Verification check to run",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[4],
        help="Path to github.com/bajor/unpolar checkout",
    )
    parser.add_argument(
        "--perf-root",
        type=Path,
        default=None,
        help="Path to unpolar-performance checkout (default: ../unpolar-performance or UNPOLAR_PERFORMANCE_REPO)",
    )
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=None,
        help="Directory to write report.json and summary.md evidence",
    )
    parser.add_argument(
        "--branch-safe",
        action="store_true",
        help="Defer watched-path detect, links, and parity on non-main branches while running strictly on main",
    )
    parser.add_argument(
        "--allow-missing-sibling-in-ci",
        action="store_true",
        help="Exit 0 with warning when CI has no sibling unpolar-performance checkout",
    )
    return parser


def _is_ci_environment() -> bool:
    return (
        os.environ.get("CI", "").strip().lower() in {"1", "true", "yes"}
        or os.environ.get("GITHUB_ACTIONS", "").strip().lower() == "true"
    )


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    repo_root = args.repo_root.resolve()
    perf_root = _resolve_perf_root(repo_root=repo_root, perf_root_arg=args.perf_root)
    suites = ("doctor", "detect", "links", "parity", "site") if args.command == "all" else (args.command,)
    if args.allow_missing_sibling_in_ci and not perf_root.exists():
        if not _is_ci_environment():
            print(
                f"[perf-sync] ERROR: --allow-missing-sibling-in-ci is only permitted when CI=true "
                f"or GITHUB_ACTIONS=true; sibling `{perf_root}` is absent",
                file=sys.stderr,
            )
            return 1
        print(
            f"[perf-sync] WARN: skipping in CI because sibling `{perf_root}` is absent (--allow-missing-sibling-in-ci)"
        )
        if args.evidence_dir is not None:
            write_evidence(args.evidence_dir.resolve(), repo_root, perf_root, {suite: [] for suite in suites})
        return 0
    branch_name = current_branch_name(repo_root=repo_root)
    feature_branch = args.branch_safe and branch_name != "main"
    results: dict[str, list[str]] = {}
    for suite in suites:
        errs = _run_suite(suite, repo_root, perf_root, feature_branch=feature_branch, branch_name=branch_name)
        results[suite] = errs
        print(f"[{suite}] {'OK' if not errs else 'FAIL'} (errors={len(errs)})")
        for err in errs:
            print(f"  ERROR: {err}")
    if args.evidence_dir is not None:
        write_evidence(args.evidence_dir.resolve(), repo_root, perf_root, results)
    total = sum(len(v) for v in results.values())
    print(f"Overall: {'PASS' if total == 0 else 'FAIL'} (total_errors={total})")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
