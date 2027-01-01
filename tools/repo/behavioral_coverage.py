"""Changelog-to-behavioral-test coverage and BDD-01 enforcement (P08)."""

from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

from .affected import select_affected
from .behavioral_runners import (
    BEHAVIORAL_RESULTS_FILENAME,
    DEFAULT_RESULTS_DIR,
    OUTCOME_SEVERITY,
    PYTHON_RESULTS_FILENAME,
    RESULT_SCHEMA_VERSION,
    ResultBundle,
    TestExecutionRecord,
    TestOutcomeStatus,
    compute_worktree_state,
    load_result_bundle,
    resolve_commit_sha,
    run_python_pytest,
    run_python_unittest_parallel,
    run_swift_tests,
    run_vitest_tests,
    write_result_bundle,
)
from .behavioral_tags import (
    BehavioralTest,
    ScopeTag,
    TestLanguage,
    TestRunner,
    classify_test_file_language,
    discover_tests_in_tree,
    parse_test_source,
)
from .changelog import (
    ChangelogEntry,
    ParsedChangelog,
    collect_new_unreleased_entries,
    load_all_changelogs,
    resolve_merge_base,
)
from .git_ops import list_changed_files, list_diff_paths, run_git
from .import_graph import PACKAGE_SWIFT_REL
from .ownership import (
    ModuleRegistry,
    OwnerKind,
    classify_path,
    load_module_registry,
)

TASKS_DIR_REL = "docs/architecture/r1-delivery/tasks"
ACTIVE_CARD_STATUSES: frozenset[str] = frozenset({"Planned", "Done", "In Progress"})
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.DOTALL)
PINNED_IDENTITY_PREFIX = "unpolar-"


class CoverageMode(Enum):
    """Execution mode for check-behavioral-coverage."""

    HOST = "host"
    RELEASE = "release"


@dataclass(frozen=True)
class CoverageCheckResult:
    """Structured result of running BDD-01 check-behavioral-coverage."""

    errors: list[str]
    results_file: Path | None
    stats: dict[str, int]


def _parse_card_frontmatter(text: str) -> tuple[str | None, str | None]:
    match = FRONTMATTER_RE.match(text)
    if match is None:
        return None, None
    try:
        data: Any = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return None, None
    if not isinstance(data, dict):
        return None, None
    card_id = data.get("id")
    status = data.get("status")
    return (
        str(card_id).strip() if isinstance(card_id, str) and card_id.strip() else None,
        str(status).strip() if isinstance(status, str) and status.strip() else None,
    )


def _iter_task_card_texts(root: Path, *, head: str, use_git_blob: bool) -> list[str]:
    if use_git_blob:
        ls_proc = run_git(root, ["ls-tree", "-r", "--name-only", head, TASKS_DIR_REL], check=False)
        if ls_proc.returncode != 0:
            return []
        texts: list[str] = []
        for rel in ls_proc.stdout.decode("utf-8", errors="replace").splitlines():
            if not rel.endswith(".md"):
                continue
            blob = run_git(root, ["show", f"{head}:{rel}"], check=False)
            if blob.returncode == 0:
                texts.append(blob.stdout.decode("utf-8", errors="replace"))
        return texts
    tasks_dir = root / TASKS_DIR_REL
    if not tasks_dir.is_dir():
        return []
    return [p.read_text(encoding="utf-8", errors="replace") for p in sorted(tasks_dir.glob("*.md"))]


def load_active_task_ids(
    root: Path,
    *,
    head: str = "HEAD",
    use_git_blob: bool = False,
) -> tuple[frozenset[str], list[str]]:
    """Load active R1 card IDs (Planned/Done/In Progress) from synced docs/architecture tasks."""
    texts = _iter_task_card_texts(root, head=head, use_git_blob=use_git_blob)
    if not texts:
        return frozenset(), [f"BDD-01: missing active R1 task cards under '{TASKS_DIR_REL}'"]
    active: set[str] = set()
    for text in texts:
        card_id, status = _parse_card_frontmatter(text)
        if card_id and status in ACTIVE_CARD_STATUSES:
            active.add(card_id)
    if not active:
        return frozenset(), [f"BDD-01: no active R1 task cards parsed from '{TASKS_DIR_REL}'"]
    return frozenset(active), []


def _discover_tests_at_ref(root: Path, ref: str) -> tuple[list[BehavioralTest], list[str]]:
    ls_proc = run_git(root, ["ls-tree", "-r", "--name-only", ref], check=False)
    if ls_proc.returncode != 0:
        err = ls_proc.stderr.decode("utf-8", errors="replace").strip()
        return [], [f"BDD-01: failed to list files at '{ref}': {err}"]
    tests: list[BehavioralTest] = []
    errors: list[str] = []
    for rel_path in sorted(ls_proc.stdout.decode("utf-8", errors="replace").splitlines()):
        lang = classify_test_file_language(rel_path)
        if lang is None:
            continue
        blob = run_git(root, ["show", f"{ref}:{rel_path}"], check=False)
        if blob.returncode != 0:
            continue
        parsed, parse_errs = parse_test_source(rel_path, lang, blob.stdout.decode("utf-8", errors="replace"))
        tests.extend(parsed)
        errors.extend(parse_errs)
    return tests, errors


def _format_entry_prefix(test: BehavioralTest) -> str:
    if test.entry_ids:
        return f"entry {', '.join(test.entry_ids)} / "
    if test.task_ids:
        return f"task {', '.join('@task-' + t for t in test.task_ids)} / "
    return ""


def _validate_test_tags(
    tests: list[BehavioralTest],
    active_task_ids: frozenset[str],
    all_known_entry_ids: frozenset[str],
) -> list[str]:
    errors: list[str] = []
    for test in tests:
        loc = f"{test.file_path}:{test.line}"
        prefix = _format_entry_prefix(test)
        for bad_tag in test.malformed_tags:
            errors.append(f"BDD-01: {prefix}test '{test.test_id}' ({loc}): malformed or unknown tag '{bad_tag}'")
        for task_id in test.task_ids:
            if task_id not in active_task_ids:
                errors.append(
                    f"BDD-01: {prefix}test '{test.test_id}' ({loc}): tag '@task-{task_id}' names no active R1 card"
                )
        for entry_id in test.entry_ids:
            if entry_id not in all_known_entry_ids:
                errors.append(
                    f"BDD-01: test '{test.test_id}' ({loc}): tag '@entry-{entry_id}' names an unknown changelog entry"
                )
    return errors


def _matches_scope(test: BehavioralTest, *, mode: CoverageMode, tag_filter: str | None) -> bool:
    if tag_filter is not None:
        normalized = tag_filter if tag_filter.startswith("@") else f"@{tag_filter}"
        return any(scope.value == normalized for scope in test.scope_tags)
    if mode is CoverageMode.RELEASE:
        return ScopeTag.RELEASE in test.scope_tags
    return test.is_plain_host_test


def _validate_new_entry_links(
    new_entries: list[ChangelogEntry],
    tests: list[BehavioralTest],
    *,
    mode: CoverageMode,
    tag_filter: str | None,
) -> tuple[dict[str, list[BehavioralTest]], list[str]]:
    by_entry: dict[str, list[BehavioralTest]] = {}
    for test in tests:
        if not _matches_scope(test, mode=mode, tag_filter=tag_filter):
            continue
        for entry_id in test.entry_ids:
            by_entry.setdefault(entry_id, []).append(test)

    errors: list[str] = []
    for entry in new_entries:
        linked = by_entry.get(entry.entry_id, [])
        valid_linked = [t for t in linked if t.task_ids and not t.malformed_tags]
        if not linked:
            errors.append(
                f"BDD-01: {entry.rel_path}:{entry.line}: new changelog entry '{entry.entry_id}' "
                f"has no linked native behavioral test"
            )
        elif not valid_linked:
            errors.append(
                f"BDD-01: {entry.rel_path}:{entry.line}: new changelog entry '{entry.entry_id}' "
                f"has no valid @task-<ID>-tagged native behavioral test"
            )
    return by_entry, errors


def compute_affected_closure(
    changed_files: list[str],
    registry: ModuleRegistry,
    new_entries: list[ChangelogEntry],
) -> tuple[frozenset[str], bool]:
    """Compute affected module IDs via tools/repo/affected (single source of truth)."""
    all_mod_ids = frozenset(mod.id for mod in registry.modules)
    if not changed_files:
        return all_mod_ids, True
    combined_paths = [*changed_files, *(entry.rel_path for entry in new_entries)]
    selection, errors = select_affected(combined_paths, registry)
    if errors or selection is None or selection.all_modules_selected:
        return all_mod_ids, True
    return frozenset(selection.selected_module_ids), False


def _is_xcode_target_swift_test(root: Path, test: BehavioralTest) -> bool:
    """Return True for Swift Testing/XCUITest targets owned by Unpolar.xcodeproj (executed by make check-apple)."""
    return (
        test.language is TestLanguage.SWIFT
        and test.file_path.startswith(("platform/apple/", "perf/benchmarks/"))
        and (root / "Unpolar.xcodeproj").is_dir()
    )


def _is_swiftpm_deferred_without_toolchain(root: Path, test: BehavioralTest) -> bool:
    """Return True for SwiftPM tests on non-macOS hosts under R1 advisory macOS CI."""
    return (
        test.language is TestLanguage.SWIFT
        and test.runner is TestRunner.SWIFT_TEST
        and sys.platform != "darwin"
        and (root / PACKAGE_SWIFT_REL).is_file()
    )


def _select_required_tests(
    tests: list[BehavioralTest],
    registry: ModuleRegistry,
    affected_modules: frozenset[str],
    include_root: bool,
    new_entry_ids: frozenset[str],
    *,
    mode: CoverageMode,
    tag_filter: str | None,
) -> list[BehavioralTest]:
    selected: list[BehavioralTest] = []
    for test in tests:
        if not (test.task_ids or test.entry_ids):
            continue
        if not _matches_scope(test, mode=mode, tag_filter=tag_filter):
            continue
        if any(eid in new_entry_ids for eid in test.entry_ids):
            selected.append(test)
            continue
        classification, _ = classify_path(test.file_path, registry)
        if classification is None:
            selected.append(test)
        elif classification.owner_kind is OwnerKind.ROOT:
            if include_root:
                selected.append(test)
        elif classification.module_id in affected_modules:
            selected.append(test)
    return selected


def _repo_has_commit_tree(repo_dir: Path, revision: str) -> bool:
    if not revision:
        return True
    return run_git(repo_dir, ["ls-tree", "--name-only", revision], check=False).returncode == 0


def _ensure_cached_bajor_repo(identity: str, location: str, revision: str) -> Path | None:
    """Fetch an immutable pinned github.com/bajor/* mirror into a local bare cache when no sibling checkout exists."""
    if not location.startswith("https://github.com/bajor/"):
        return None
    cache_root = Path(
        os.environ.get("UNPOLAR_PINNED_REPOS_CACHE", str(Path.home() / ".cache" / "unpolar" / "pinned-repos"))
    )
    cache_root.mkdir(parents=True, exist_ok=True)
    bare_dir = cache_root / f"{identity}.git"
    lock_path = cache_root / f".{identity}.lock"
    with lock_path.open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        if (bare_dir / "HEAD").is_file() and revision and not _repo_has_commit_tree(bare_dir, revision):
            fetch_proc = subprocess.run(
                [
                    "git",
                    "-C",
                    str(bare_dir),
                    "fetch",
                    "--tags",
                    "--force",
                    "origin",
                    "+refs/heads/*:refs/heads/*",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if fetch_proc.returncode != 0 and not _repo_has_commit_tree(bare_dir, revision):
                shutil.rmtree(bare_dir, ignore_errors=True)
        if not (bare_dir / "HEAD").is_file():
            clone_proc = subprocess.run(
                ["git", "clone", "--bare", location, str(bare_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            if clone_proc.returncode != 0:
                return None
    return bare_dir if (bare_dir / "HEAD").is_file() else None


def _resolve_pinned_repo_dir(
    root: Path,
    identity: str,
    location: str,
    overrides: dict[str, Path],
    revision: str = "",
) -> Path | None:
    if identity in overrides:
        return overrides[identity]
    candidates: list[Path] = []
    raw_loc = location.removeprefix("file://")
    if raw_loc and not raw_loc.startswith(("http://", "https://", "ssh://", "git@")):
        candidate = Path(raw_loc)
        if not candidate.is_absolute():
            candidate = (root / candidate).resolve()
        candidates.append(candidate)
    candidates.append((root.parent / identity).resolve())
    candidates.append((root / ".build" / "checkouts" / identity).resolve())
    common_proc = run_git(root, ["rev-parse", "--path-format=absolute", "--git-common-dir"], check=False)
    if common_proc.returncode == 0:
        common_dir = Path(common_proc.stdout.decode("utf-8", errors="replace").strip())
        candidates.append((common_dir.parent.parent / identity).resolve())
    fallback_existing: Path | None = None
    for candidate in candidates:
        if (candidate / ".git").exists() or (candidate / "HEAD").is_file():
            if _repo_has_commit_tree(candidate, revision):
                return candidate
            if fallback_existing is None:
                fallback_existing = candidate
    cached = _ensure_cached_bajor_repo(identity, location, revision)
    if cached is not None:
        return cached
    return fallback_existing


def _read_package_resolved_pins(
    root: Path,
    *,
    head: str,
    use_git_blob: bool,
) -> tuple[list[tuple[str, str, str]], list[str]]:
    if use_git_blob:
        blob = run_git(root, ["show", f"{head}:Package.resolved"], check=False)
        if blob.returncode != 0:
            return [], []
        raw_text = blob.stdout.decode("utf-8", errors="replace")
    else:
        resolved_path = root / "Package.resolved"
        if not resolved_path.is_file():
            return [], []
        raw_text = resolved_path.read_text(encoding="utf-8", errors="replace")
    try:
        doc: Any = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        return [], [f"BDD-01: Package.resolved failed to parse ({exc})"]
    if not isinstance(doc, dict) or not isinstance(doc.get("pins"), list):
        return [], ["BDD-01: Package.resolved must be a JSON object with a 'pins' list"]
    out: list[tuple[str, str, str]] = []
    errors: list[str] = []
    for pin in doc["pins"]:
        if not isinstance(pin, dict):
            continue
        identity = str(pin.get("identity", "")).strip()
        if not identity.startswith(PINNED_IDENTITY_PREFIX):
            continue
        location = str(pin.get("location", "")).strip()
        state = pin.get("state")
        revision = str(state.get("revision", "")).strip() if isinstance(state, dict) else ""
        if not re.match(r"^[0-9a-f]{40}$", revision):
            errors.append(f"BDD-01: Package.resolved pin '{identity}' is missing a valid 40-char state.revision")
            continue
        out.append((identity, location, revision))
    return out, errors


def _check_single_pinned_repo(
    identity: str,
    repo_dir: Path | None,
    revision: str,
    active_task_ids: frozenset[str],
) -> list[str]:
    if repo_dir is None or not repo_dir.is_dir():
        return [f"BDD-01: pinned repository '{identity}' at revision '{revision}' is not available locally"]
    verify = run_git(repo_dir, ["cat-file", "-e", f"{revision}^{{commit}}"], check=False)
    if verify.returncode != 0:
        return [f"BDD-01: pinned repository '{identity}' does not contain pinned revision '{revision}'"]
    tests, parse_errs = _discover_tests_at_ref(repo_dir, revision)

    errors = [f"BDD-01: pinned repository '{identity}': {err}" for err in parse_errs]
    for test in tests:
        for bad_tag in test.malformed_tags:
            if bad_tag.startswith(("@task", ".task", "@pytest.mark.task")):
                errors.append(
                    f"BDD-01: pinned repository '{identity}' ({test.file_path}:{test.line}): "
                    f"malformed task tag '{bad_tag}'"
                )
        for task_id in test.task_ids:
            if task_id not in active_task_ids:
                errors.append(
                    f"BDD-01: pinned repository '{identity}' ({test.file_path}:{test.line}): "
                    f"tag '@task-{task_id}' names no active R1 card"
                )
    return errors


def check_pinned_repositories(
    root: Path,
    active_task_ids: frozenset[str],
    *,
    head: str,
    use_git_blob: bool,
    pinned_overrides: dict[str, Path],
) -> tuple[int, list[str]]:
    """Inspect pinned external repositories (Package.resolved / overrides) for valid @task- tags."""
    pins, errors = _read_package_resolved_pins(root, head=head, use_git_blob=use_git_blob)
    checked: set[str] = set()
    for identity, location, revision in pins:
        repo_dir = _resolve_pinned_repo_dir(root, identity, location, pinned_overrides, revision=revision)
        errors.extend(_check_single_pinned_repo(identity, repo_dir, revision, active_task_ids))
        checked.add(identity)
    for identity, repo_dir in sorted(pinned_overrides.items()):
        if identity in checked:
            continue
        head_sha, sha_err = resolve_commit_sha(repo_dir, "HEAD")
        if sha_err is not None or head_sha is None:
            errors.append(
                f"BDD-01: pinned repository override '{identity}' ('{repo_dir}') is not a valid git commit: {sha_err}"
            )
            checked.add(identity)
            continue
        errors.extend(_check_single_pinned_repo(identity, repo_dir, head_sha, active_task_ids))
        checked.add(identity)
    return len(checked), errors


def _execute_selected_tests(
    root: Path,
    selected: list[BehavioralTest],
) -> tuple[list[TestExecutionRecord], list[str]]:
    by_runner: dict[TestRunner, list[BehavioralTest]] = {}
    for test in selected:
        by_runner.setdefault(test.runner, []).append(test)

    records: list[TestExecutionRecord] = []
    errors: list[str] = []
    records.extend(run_python_unittest_parallel(root, by_runner.get(TestRunner.UNITTEST, []), isolate_single=True))

    for runner_key, runner_fn in (
        (TestRunner.PYTEST, run_python_pytest),
        (TestRunner.SWIFT_TEST, run_swift_tests),
        (TestRunner.XCUITEST, run_swift_tests),
        (TestRunner.VITEST, run_vitest_tests),
    ):
        subset = by_runner.get(runner_key, [])
        if subset:
            recs, errs = runner_fn(root, subset)
            records.extend(recs)
            errors.extend(errs)
    return records, errors


def _merge_records(records: list[TestExecutionRecord]) -> dict[str, TestExecutionRecord]:
    merged: dict[str, TestExecutionRecord] = {}
    for rec in records:
        prev = merged.get(rec.test_id)
        if prev is None or OUTCOME_SEVERITY[rec.status] > OUTCOME_SEVERITY[prev.status]:
            merged[rec.test_id] = rec
    return merged


def _evaluate_outcomes(
    selected: list[BehavioralTest],
    outcomes: dict[str, TestExecutionRecord],
) -> list[str]:
    errors: list[str] = []
    for test in selected:
        prefix = _format_entry_prefix(test)
        if test.statically_skipped:
            errors.append(
                f"BDD-01: {prefix}test '{test.test_id}' ({test.file_path}:{test.line}): "
                f"state=skipped (skipped native behavioral tests are forbidden)"
            )
            continue
        rec = outcomes.get(test.test_id)
        if rec is None:
            errors.append(
                f"BDD-01: {prefix}test '{test.test_id}' ({test.file_path}:{test.line}): "
                f"state=missing (no execution result recorded)"
            )
            continue
        if rec.status is TestOutcomeStatus.FAILED:
            detail = f" ({rec.message.splitlines()[-1]})" if rec.message else ""
            errors.append(f"BDD-01: {prefix}test '{test.test_id}' ({test.file_path}:{test.line}): state=failed{detail}")
        elif rec.status is TestOutcomeStatus.SKIPPED:
            detail = f" ({rec.message})" if rec.message else ""
            errors.append(
                f"BDD-01: {prefix}test '{test.test_id}' ({test.file_path}:{test.line}): state=skipped{detail}"
            )
    selected_ids = {t.test_id for t in selected}
    for test_id, rec in sorted(outcomes.items()):
        if test_id in selected_ids or rec.status is TestOutcomeStatus.PASSED:
            continue
        detail = f" ({rec.message.splitlines()[-1]})" if rec.message else ""
        errors.append(f"BDD-01: fixture/lifecycle error '{test_id}': state={rec.status.value}{detail}")
    return errors


def _validate_module_check_record(
    path: Path,
    expected_commit: str,
) -> tuple[bool, list[str]]:
    """Validate optional module-check JSON artifact emitted by make module-check."""
    if not path.name.startswith("module-check-"):
        return False, []
    try:
        loaded: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return True, [f"BDD-01: {path.name}: failed to parse module-check JSON ({exc})"]
    if not isinstance(loaded, dict):
        return True, [f"BDD-01: {path.name}: module-check payload must be a JSON object"]
    errors: list[str] = []
    commit = loaded.get("commit")
    if commit != expected_commit:
        errors.append(
            f"BDD-01: {path.name}: module-check results are for commit '{commit}', "
            f"expected exact commit '{expected_commit}'"
        )
    if loaded.get("dirty"):
        errors.append(
            f"BDD-01: {path.name}: module-check results were produced from a dirty working tree, "
            f"not exact commit '{expected_commit}'"
        )
    if loaded.get("status") != "pass":
        errors.append(f"BDD-01: {path.name}: module-check status is '{loaded.get('status')}' (expected 'pass')")
    return True, errors


def _load_verified_results(
    results_dir: Path,
    expected_commit: str,
    has_selected_tests: bool,
    *,
    smoke_dir: Path | None = None,
) -> tuple[dict[str, TestExecutionRecord], list[str]]:
    json_files = sorted(results_dir.rglob("*.json")) if results_dir.is_dir() else []
    if smoke_dir is not None and smoke_dir.is_dir():
        json_files = sorted({*json_files, *smoke_dir.rglob("*.json")})
    if not json_files:
        if has_selected_tests:
            return {}, [f"BDD-01: no test result files found under '{results_dir}' for commit {expected_commit}"]
        return {}, []

    errors: list[str] = []
    all_records: list[TestExecutionRecord] = []
    for path in json_files:
        handled, mod_errs = _validate_module_check_record(path, expected_commit)
        if handled:
            errors.extend(mod_errs)
            continue
        bundle, load_errs = load_result_bundle(path)
        errors.extend(load_errs)
        if bundle is None:
            continue
        if bundle.commit != expected_commit:
            errors.append(
                f"BDD-01: {path.name}: results are for commit '{bundle.commit}', "
                f"expected exact commit '{expected_commit}'"
            )
            continue
        if bundle.dirty:
            errors.append(
                f"BDD-01: {path.name}: results were produced from a dirty working tree, "
                f"not exact commit '{expected_commit}'"
            )
            continue
        all_records.extend(bundle.results)
    return _merge_records(all_records), errors


def _empty_coverage_result(errors: list[str]) -> CoverageCheckResult:
    return CoverageCheckResult(
        errors=errors,
        results_file=None,
        stats={"discovered": 0, "selected": 0, "new_entries": 0, "pinned_repos": 0},
    )


def _load_changelogs_and_entries(
    root: Path,
    registry: ModuleRegistry,
    *,
    merge_base: str,
    head: str,
    committed_mode: bool,
) -> tuple[frozenset[str], list[ChangelogEntry], list[str]]:
    non_docs = [mod for mod in registry.modules if mod.kind != "docs"]
    parsed_by_id: dict[str, ParsedChangelog]
    parsed_by_id, chg_errs = load_all_changelogs(root, non_docs, head=head, use_git_blob=committed_mode)
    all_known = frozenset(entry.entry_id for parsed in parsed_by_id.values() for entry in parsed.all_entries)
    new_entries = collect_new_unreleased_entries(root, merge_base, non_docs, parsed_by_id)
    return all_known, new_entries, chg_errs


def _resolve_coverage_prereqs(
    root: Path,
    *,
    base: str | None,
    head: str,
    commit: str | None,
    verify_results: bool,
    mode: CoverageMode,
    payload: Path | None,
    committed_mode: bool,
) -> tuple[tuple[ModuleRegistry, str, str, frozenset[str]] | None, list[str]]:
    registry, reg_errors = load_module_registry(root)
    if reg_errors or registry is None:
        return None, reg_errors
    if payload is not None and mode is CoverageMode.RELEASE and not payload.exists():
        return None, [f"BDD-01: release payload path '{payload}' does not exist"]

    head_sha, head_err = resolve_commit_sha(root, head)
    if head_err is not None or head_sha is None:
        return None, [head_err or "BDD-01: failed to resolve head commit SHA"]
    checked_out_sha, co_err = resolve_commit_sha(root, "HEAD")
    if co_err is not None or checked_out_sha is None:
        return None, [co_err or "BDD-01: failed to resolve checked-out HEAD SHA"]

    if commit is not None:
        if not re.match(r"^[0-9a-f]{40}$", commit):
            return None, [f"BDD-01: --commit must be a 40-character commit SHA, got '{commit}'"]
        if commit != head_sha:
            return None, [f"BDD-01: --commit '{commit}' does not match resolved '{head}' commit '{head_sha}'"]
    if not verify_results and head_sha != checked_out_sha:
        return None, [
            (
                f"BDD-01: cannot execute working-tree tests for '{head}' ({head_sha}) while HEAD is "
                f"at '{checked_out_sha}'; check out that commit or pass --verify-results"
            )
        ]
    if verify_results and head_sha == checked_out_sha:
        is_dirty, _ = compute_worktree_state(root)
        if is_dirty:
            return None, [
                (
                    f"BDD-01: --verify-results cannot verify exact commit '{head_sha}' while the working "
                    "tree has uncommitted edits"
                )
            ]

    merge_base, mb_err = resolve_merge_base(root, base=base, head=head, gate_id="BDD-01")
    if mb_err is not None or merge_base is None:
        return None, [mb_err or "BDD-01: failed to resolve merge base"]
    active_task_ids, task_errs = load_active_task_ids(root, head=head, use_git_blob=committed_mode)
    if task_errs:
        return None, task_errs
    return (registry, head_sha, merge_base, active_task_ids), []


def _load_reusable_clean_records(
    reuse_results: Path | None,
    *,
    expected_commit: str,
    is_dirty: bool,
) -> dict[str, TestExecutionRecord]:
    if reuse_results is None or is_dirty or not reuse_results.is_file():
        return {}
    bundle, errs = load_result_bundle(reuse_results)
    if errs or bundle is None or bundle.dirty or bundle.commit != expected_commit:
        return {}
    if any(rec.status is not TestOutcomeStatus.PASSED for rec in bundle.results):
        return {}
    return _merge_records(list(bundle.results))


def _collect_execution_outcomes(
    root: Path,
    selected: list[BehavioralTest],
    *,
    resolved_results_dir: Path,
    expected_commit: str,
    verify_results: bool,
    reuse_results: Path | None,
    mode: CoverageMode,
) -> tuple[dict[str, TestExecutionRecord], Path | None, list[str]]:
    if verify_results:
        outcomes, verify_errs = _load_verified_results(
            resolved_results_dir,
            expected_commit,
            bool(selected),
            smoke_dir=root / "build/smoke",
        )
        return outcomes, None, verify_errs
    is_dirty, fingerprint = compute_worktree_state(root)
    reusable = _load_reusable_clean_records(reuse_results, expected_commit=expected_commit, is_dirty=is_dirty)
    reused_records = [reusable[t.test_id] for t in selected if t.test_id in reusable]
    remaining = [t for t in selected if t.test_id not in reusable]
    fresh_records, exec_errs = _execute_selected_tests(root, remaining)
    combined_records = [*reused_records, *fresh_records]
    bundle = ResultBundle(
        schema_version=RESULT_SCHEMA_VERSION,
        commit=expected_commit,
        dirty=is_dirty,
        worktree_fingerprint=fingerprint,
        runner="behavioral-coverage",
        mode=mode.value,
        results=tuple(combined_records),
    )
    results_file = resolved_results_dir / BEHAVIORAL_RESULTS_FILENAME
    write_result_bundle(results_file, bundle)
    return _merge_records(combined_records), results_file, exec_errs


def check_behavioral_coverage(
    root: Path,
    *,
    base: str | None = None,
    head: str = "HEAD",
    results_dir: Path | None = None,
    verify_results: bool = False,
    reuse_results: Path | None = None,
    commit: str | None = None,
    mode: CoverageMode = CoverageMode.HOST,
    tag_filter: str | None = None,
    payload: Path | None = None,
    pinned_overrides: dict[str, Path] | None = None,
) -> CoverageCheckResult:
    """Run BDD-01: verify changelog entry links, @task- tags, pinned repos, and exact-commit test runs."""
    committed_mode = verify_results
    prereqs, prereq_errs = _resolve_coverage_prereqs(
        root,
        base=base,
        head=head,
        commit=commit,
        verify_results=verify_results,
        mode=mode,
        payload=payload,
        committed_mode=committed_mode,
    )
    if prereq_errs or prereqs is None:
        return _empty_coverage_result(prereq_errs)
    registry, expected_commit, merge_base, active_task_ids = prereqs

    all_known_entries, new_entries, chg_errs = _load_changelogs_and_entries(
        root, registry, merge_base=merge_base, head=head, committed_mode=committed_mode
    )
    tests, parse_errs = _discover_tests_at_ref(root, head) if committed_mode else discover_tests_in_tree(root)
    tag_errs = _validate_test_tags(tests, active_task_ids, all_known_entries)
    _, link_errs = _validate_new_entry_links(new_entries, tests, mode=mode, tag_filter=tag_filter)
    pinned_count, pin_errs = check_pinned_repositories(
        root, active_task_ids, head=head, use_git_blob=committed_mode, pinned_overrides=pinned_overrides or {}
    )
    changed = (
        list_diff_paths(root, base=merge_base, head=head, include_deleted=True)
        if (base is not None or head != "HEAD" or verify_results)
        else list_changed_files(root, include_deleted=True)
    )
    affected_modules, include_root = compute_affected_closure(changed, registry, new_entries)
    selected = _select_required_tests(
        tests,
        registry,
        affected_modules,
        include_root,
        frozenset(e.entry_id for e in new_entries),
        mode=mode,
        tag_filter=tag_filter,
    )
    xcode_deferred: list[BehavioralTest] = []
    executable_selected = selected
    if mode is CoverageMode.HOST and tag_filter is None:
        xcode_deferred = [
            t
            for t in selected
            if _is_xcode_target_swift_test(root, t) or _is_swiftpm_deferred_without_toolchain(root, t)
        ]
        if xcode_deferred:
            deferred_ids = {t.test_id for t in xcode_deferred}
            executable_selected = [t for t in selected if t.test_id not in deferred_ids]

    outcomes, results_file, runner_errs = _collect_execution_outcomes(
        root,
        executable_selected,
        resolved_results_dir=results_dir if results_dir is not None else (root / DEFAULT_RESULTS_DIR),
        expected_commit=expected_commit,
        verify_results=verify_results,
        reuse_results=reuse_results,
        mode=mode,
    )
    outcome_errs = _evaluate_outcomes(executable_selected, outcomes)
    for xtest in xcode_deferred:
        prefix = _format_entry_prefix(xtest)
        if xtest.statically_skipped:
            outcome_errs.append(
                f"BDD-01: {prefix}test '{xtest.test_id}' ({xtest.file_path}:{xtest.line}): "
                "state=skipped (skipped native behavioral tests are forbidden)"
            )
            continue
        recorded = outcomes.get(xtest.test_id)
        if recorded is not None and recorded.status is not TestOutcomeStatus.PASSED:
            outcome_errs.append(
                f"BDD-01: {prefix}test '{xtest.test_id}' ({xtest.file_path}:{xtest.line}): "
                f"state={recorded.status.value}"
            )
    all_errors = [*chg_errs, *parse_errs, *tag_errs, *link_errs, *pin_errs, *runner_errs, *outcome_errs]
    stats = {
        "discovered": len(tests),
        "selected": len(executable_selected),
        "apple_xcode_via_check_apple": len(xcode_deferred),
        "new_entries": len(new_entries),
        "pinned_repos": pinned_count,
    }
    return CoverageCheckResult(errors=all_errors, results_file=results_file, stats=stats)


def run_python_tests(
    root: Path,
    *,
    results_dir: Path | None = None,
) -> tuple[int, str]:
    """Run all plain host Python unittest suites and write exact-commit JSON results."""
    commit_sha, commit_err = resolve_commit_sha(root, "HEAD")
    if commit_err is not None or commit_sha is None:
        return 1, commit_err or "BDD-01: failed to resolve HEAD commit"

    tests, parse_errs = discover_tests_in_tree(root)
    if parse_errs:
        return 1, "\n".join(parse_errs)

    plain_python = [
        t
        for t in tests
        if t.language is TestLanguage.PYTHON and t.runner is TestRunner.UNITTEST and t.is_plain_host_test
    ]
    records = run_python_unittest_parallel(root, plain_python, isolate_single=False)
    by_id = _merge_records(records)
    is_dirty, fingerprint = compute_worktree_state(root)
    out_dir = results_dir if results_dir is not None else (root / DEFAULT_RESULTS_DIR)
    if out_dir.is_dir():
        for stale in out_dir.rglob("*.json"):
            stale.unlink(missing_ok=True)
    bundle = ResultBundle(
        schema_version=RESULT_SCHEMA_VERSION,
        commit=commit_sha,
        dirty=is_dirty,
        worktree_fingerprint=fingerprint,
        runner=TestRunner.UNITTEST.value,
        mode=CoverageMode.HOST.value,
        results=tuple(by_id.values()),
    )
    out_file = out_dir / PYTHON_RESULTS_FILENAME
    write_result_bundle(out_file, bundle)

    plain_ids = {test.test_id for test in plain_python}
    problems: list[str] = []
    for test in plain_python:
        rec = by_id.get(test.test_id)
        if rec is None:
            problems.append(f"MISSING: {test.test_id}\nno execution outcome recorded")
        elif rec.status is not TestOutcomeStatus.PASSED:
            problems.append(f"{rec.status.value.upper()}: {rec.test_id}\n{rec.message}")
    for rec_id, rec in sorted(by_id.items()):
        if rec_id not in plain_ids and rec.status is not TestOutcomeStatus.PASSED:
            problems.append(f"{rec.status.value.upper()}: {rec_id}\n{rec.message}")
    if problems:
        problems.append(f"TEST-01: FAILED (ran={len(plain_python)}, failed_or_skipped={len(problems)})")
        return 1, "\n".join(problems)
    return 0, f"TEST-01: OK (python_unittest={len(plain_python)}, commit={commit_sha[:12]})"
