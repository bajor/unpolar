"""Requirement traceability (TRACE-01) and test-inventory removal detection (TINV-01, Task 016)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .behavioral_coverage import _read_package_resolved_pins, _resolve_pinned_repo_dir
from .behavioral_tags import (
    IGNORED_DIRS,
    REQ_ID_RE,
    BehavioralTest,
    TestRunner,
    classify_test_file_language,
    parse_test_source,
)
from .changelog import resolve_merge_base
from .docs_check import DOCS_02_REL
from .git_ops import list_diff_paths, list_staged_paths, run_git
from .ownership import REGISTRY_FILENAME, ModuleEntry, ModuleRegistry, load_module_registry, parse_module_registry
from .release_cut import RELEASE_ORDER
from .release_scope import CONTRACT_REL

REQ_SECTION_HEADING = "### Stable requirement references"
HEADING_PREFIX_RE = re.compile(r"^#{1,6}\s+")
TABLE_SEP_CELL_RE = re.compile(r"^:?-{2,}:?$")
UNPOLAR_INFERENCE_REPO = "github.com/bajor/unpolar-inference"
UNPOLAR_SITES_REPO = "github.com/bajor/unpolar-sites"
SITES_RELEASE_MANIFEST_REL = "node_modules/@unpolar/sites/release.json"
SKELETON_ONLY_SUFFIXES: frozenset[str] = frozenset({".md"})
SKELETON_ONLY_NAMES: frozenset[str] = frozenset({".gitkeep"})


class PortionGroup(Enum):
    """Contract partition of a requirement portion in r1-delivery-contract.yaml."""

    R1_CORE = "r1_core"
    R1_GROUP_I = "r1_group_i"
    EXCLUDED = "excluded"


@dataclass(frozen=True)
class ContractPortion:
    """One requirement portion mapped from docs/architecture/specs/r1-delivery-contract.yaml."""

    req_id: str
    portion: str
    group: PortionGroup
    owner_module: str | None = None
    owner_repositories: tuple[str, ...] = ()
    release: str = "R1"
    tier: str = "Free"
    category: str = ""

    @property
    def label(self) -> str:
        """Human-readable identifier combining REQ ID and portion summary."""
        return f"{self.req_id} ({self.portion})"


@dataclass(frozen=True)
class DeliveryContract:
    """Parsed R1 core, R1 Group I, and excluded R2/R3 portions."""

    r1_core: tuple[ContractPortion, ...]
    r1_group_i: tuple[ContractPortion, ...]
    excluded: tuple[ContractPortion, ...]

    @property
    def r1_core_by_req(self) -> dict[str, ContractPortion]:
        """Map R1 core REQ IDs to their contract portion."""
        return {item.req_id: item for item in self.r1_core}

    @property
    def r1_group_i_by_req(self) -> dict[str, ContractPortion]:
        """Map R1 Group I REQ IDs to their contract portion."""
        return {item.req_id: item for item in self.r1_group_i}

    @property
    def excluded_by_req(self) -> dict[str, tuple[ContractPortion, ...]]:
        """Map excluded R2/R3 REQ IDs to their excluded portions."""
        grouped: dict[str, list[ContractPortion]] = {}
        for item in self.excluded:
            grouped.setdefault(item.req_id, []).append(item)
        return {req: tuple(items) for req, items in grouped.items()}


@dataclass(frozen=True)
class RemovedTest:
    """One test present at the merge base that is absent from the candidate tree."""

    test_id: str
    file_path: str
    line: int
    runner: TestRunner
    task_ids: tuple[str, ...]
    req_ids: tuple[str, ...]


@dataclass(frozen=True)
class TraceabilityResult:
    """Structured outcome of TRACE-01 and TINV-01 evaluation."""

    errors: tuple[str, ...]
    removed_tests: tuple[RemovedTest, ...]
    defined_reqs: frozenset[str]
    covered_reqs: frozenset[str]
    inventory_count: int
    stats: dict[str, int]


def _read_text_strict(
    root: Path,
    rel_path: str,
    *,
    head: str,
    use_worktree: bool,
    gate_id: str,
    label: str,
) -> tuple[str | None, str | None]:
    if not use_worktree:
        proc = run_git(root, ["show", f"{head}:{rel_path}"], check=False)
        if proc.returncode != 0:
            return None, f"{gate_id}: missing {label} '{rel_path}' at '{head}'"
        try:
            return proc.stdout.decode("utf-8"), None
        except UnicodeDecodeError as exc:
            return None, f"{gate_id}: unreadable {label} '{rel_path}' ({exc})"

    target = root / rel_path
    if target.is_symlink() and not target.exists():
        return None, f"{gate_id}: unreadable {label} '{rel_path}' (broken symlink)"
    if not target.exists():
        return None, f"{gate_id}: missing {label} '{rel_path}'"
    try:
        return target.read_text(encoding="utf-8"), None
    except (OSError, UnicodeDecodeError) as exc:
        return None, f"{gate_id}: unreadable {label} '{rel_path}' ({exc})"


def _slice_req_section(lines: list[str]) -> list[tuple[int, str]]:
    """Return (lineno, line) pairs for the Stable requirement references section, or full file."""
    start_idx: int | None = None
    for idx, line in enumerate(lines):
        if line.strip() == REQ_SECTION_HEADING:
            start_idx = idx + 1
            break
    if start_idx is None:
        return list(enumerate(lines, start=1))

    section: list[tuple[int, str]] = []
    for idx in range(start_idx, len(lines)):
        if HEADING_PREFIX_RE.match(lines[idx]):
            break
        section.append((idx + 1, lines[idx]))
    return section


def _split_md_table_row(line: str) -> list[str] | None:
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|") or len(stripped) < 2:
        return None
    return [cell.strip() for cell in stripped[1:-1].split("|")]


def _is_separator_row(cells: list[str] | None, expected_cols: int) -> bool:
    if cells is None or len(cells) != expected_cols:
        return False
    return all(TABLE_SEP_CELL_RE.match(cell.replace(" ", "")) is not None for cell in cells)


def _find_req_table_start(
    section: list[tuple[int, str]],
    rel_path: str,
) -> tuple[int | None, list[str]]:
    for idx, (lineno, raw_line) in enumerate(section):
        stripped = raw_line.strip()
        if not stripped.startswith("|"):
            continue
        cells = _split_md_table_row(stripped)
        if cells is None or len(cells) != 2 or cells[0].strip("`") != "ID" or not cells[1]:
            return None, [f"TRACE-01: malformed REQ table header in '{rel_path}:{lineno}'"]
        if idx + 1 >= len(section):
            return None, [f"TRACE-01: malformed REQ table in '{rel_path}:{lineno}': missing separator row"]
        sep_lineno, sep_line = section[idx + 1]
        if not _is_separator_row(_split_md_table_row(sep_line), 2):
            return None, [f"TRACE-01: malformed REQ table separator in '{rel_path}:{sep_lineno}'"]
        return idx + 2, []
    return None, [f"TRACE-01: malformed REQ table in '{rel_path}': no '| ID | ... |' table found"]


def parse_authoritative_req_table(
    text: str,
    rel_path: str = DOCS_02_REL,
) -> tuple[frozenset[str], list[str]]:
    """Parse and strictly validate the sole authoritative REQ table from docs/02."""
    section = _slice_req_section(text.splitlines())
    data_start, header_errs = _find_req_table_start(section, rel_path)
    if header_errs or data_start is None:
        return frozenset(), header_errs

    defined: dict[str, int] = {}
    errors: list[str] = []
    for lineno, raw_line in section[data_start:]:
        stripped = raw_line.strip()
        if not stripped:
            break
        if not stripped.startswith("|"):
            if "REQ-" in stripped:
                errors.append(f"TRACE-01: malformed REQ table row in '{rel_path}:{lineno}'")
            break
        cells = _split_md_table_row(stripped)
        if cells is None or len(cells) != 2:
            errors.append(f"TRACE-01: malformed REQ table row in '{rel_path}:{lineno}'")
            continue
        req_id = cells[0].strip("`").strip()
        description = cells[1].strip()
        if not REQ_ID_RE.match(req_id):
            errors.append(f"TRACE-01: malformed REQ ID '{req_id}' in '{rel_path}:{lineno}'")
            continue
        if not description:
            errors.append(f"TRACE-01: empty requirement description for '{req_id}' in '{rel_path}:{lineno}'")
            continue
        if req_id in defined:
            errors.append(f"TRACE-01: duplicate REQ ID '{req_id}' in '{rel_path}:{lineno}'")
            continue
        defined[req_id] = lineno

    if not defined and not errors:
        errors.append(f"TRACE-01: malformed REQ table in '{rel_path}': no REQ-* rows found")
    return frozenset(defined), errors


def load_authoritative_reqs(
    root: Path,
    *,
    head: str = "HEAD",
    use_worktree: bool = True,
) -> tuple[frozenset[str], list[str]]:
    """Load REQ IDs exclusively from docs/architecture/02-product-business-architecture.md."""
    text, err = _read_text_strict(
        root,
        DOCS_02_REL,
        head=head,
        use_worktree=use_worktree,
        gate_id="TRACE-01",
        label="authoritative REQ table",
    )
    if err is not None or text is None:
        return frozenset(), [err or f"TRACE-01: missing authoritative REQ table '{DOCS_02_REL}'"]
    return parse_authoritative_req_table(text, DOCS_02_REL)


def _parse_portion_section(
    raw_items: Any,
    *,
    section_name: str,
    group: PortionGroup,
    defined_reqs: frozenset[str],
) -> tuple[tuple[ContractPortion, ...], list[str]]:
    if not isinstance(raw_items, list) or not raw_items:
        return (), [f"TRACE-01: {CONTRACT_REL}: missing or empty '{section_name}' list"]
    portions: list[ContractPortion] = []
    errors: list[str] = []
    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict):
            errors.append(f"TRACE-01: {CONTRACT_REL}:{section_name}[{idx}]: entry must be a YAML mapping")
            continue
        req_id = item.get("req_id")
        portion = item.get("portion")
        if not isinstance(req_id, str) or not req_id.strip():
            errors.append(f"TRACE-01: {CONTRACT_REL}:{section_name}[{idx}]: missing 'req_id'")
            continue
        if not isinstance(portion, str) or not portion.strip():
            errors.append(f"TRACE-01: {CONTRACT_REL}:{section_name}[{idx}]: missing 'portion'")
            continue
        req_clean = req_id.strip()
        if req_clean not in defined_reqs:
            errors.append(
                f"TRACE-01: {CONTRACT_REL}:{section_name}[{idx}]: requirement '{req_clean}' is not defined in {DOCS_02_REL}"
            )
            continue
        raw_repos = item.get("owner_repositories") or []
        repos = tuple(str(r).strip() for r in raw_repos if isinstance(r, str) and r.strip())
        owner_mod = item.get("owner_module")
        portions.append(
            ContractPortion(
                req_id=req_clean,
                portion=portion.strip(),
                group=group,
                owner_module=owner_mod.strip() if isinstance(owner_mod, str) and owner_mod.strip() else None,
                owner_repositories=repos,
                release=str(item.get("release", "R1")).strip(),
                tier=str(item.get("tier", "Free")).strip(),
                category=str(item.get("category", "")).strip(),
            )
        )
    return tuple(portions), errors


def load_delivery_contract(
    root: Path,
    defined_reqs: frozenset[str],
    *,
    head: str = "HEAD",
    use_worktree: bool = True,
) -> tuple[DeliveryContract | None, list[str]]:
    """Parse docs/architecture/specs/r1-delivery-contract.yaml portion mappings."""
    text, err = _read_text_strict(
        root,
        CONTRACT_REL,
        head=head,
        use_worktree=use_worktree,
        gate_id="TRACE-01",
        label="delivery contract",
    )
    if err is not None or text is None:
        return None, [err or f"TRACE-01: missing delivery contract '{CONTRACT_REL}'"]
    try:
        doc: Any = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return None, [f"TRACE-01: malformed delivery contract '{CONTRACT_REL}' ({exc})"]
    if not isinstance(doc, dict):
        return None, [f"TRACE-01: malformed delivery contract '{CONTRACT_REL}': root must be a YAML mapping"]

    r1_core, core_errs = _parse_portion_section(
        doc.get("r1_core_obligations"),
        section_name="r1_core_obligations",
        group=PortionGroup.R1_CORE,
        defined_reqs=defined_reqs,
    )
    r1_group_i, gi_errs = _parse_portion_section(
        doc.get("r1_group_i_obligations"),
        section_name="r1_group_i_obligations",
        group=PortionGroup.R1_GROUP_I,
        defined_reqs=defined_reqs,
    )
    excluded, exc_errs = _parse_portion_section(
        doc.get("excluded_r2_and_premium_obligations"),
        section_name="excluded_r2_and_premium_obligations",
        group=PortionGroup.EXCLUDED,
        defined_reqs=defined_reqs,
    )
    all_errors = [*core_errs, *gi_errs, *exc_errs]
    if all_errors:
        return None, all_errors
    return DeliveryContract(r1_core=r1_core, r1_group_i=r1_group_i, excluded=excluded), []


def collect_test_inventory_worktree(root: Path) -> tuple[list[BehavioralTest], list[str]]:
    """Collect real native test inventory from the working tree, failing explicitly on unreadable files."""
    tests: list[BehavioralTest] = []
    errors: list[str] = []

    def _on_walk_error(exc: OSError) -> None:
        bad_path = exc.filename or ""
        try:
            rel = Path(bad_path).relative_to(root).as_posix() if bad_path else str(root)
        except ValueError:
            rel = bad_path
        errors.append(f"TRACE-01: unreadable test path '{rel}' ({exc})")

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False, onerror=_on_walk_error):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS)
        base_dir = Path(dirpath)
        for name in sorted(filenames):
            full_path = base_dir / name
            rel_path = full_path.relative_to(root).as_posix()
            lang = classify_test_file_language(rel_path)
            if lang is None:
                continue
            if full_path.is_symlink() and not full_path.exists():
                errors.append(f"TRACE-01: unreadable test file '{rel_path}' (broken symlink)")
                continue
            if not full_path.is_file():
                continue
            try:
                source = full_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                errors.append(f"TRACE-01: unreadable test file '{rel_path}' ({exc})")
                continue
            parsed, parse_errs = parse_test_source(rel_path, lang, source)
            tests.extend(parsed)
            errors.extend(f"TRACE-01: unreadable test file '{rel_path}': {err}" for err in parse_errs)
    return tests, errors


def collect_test_inventory_at_ref(
    root: Path,
    ref: str,
    *,
    paths: list[str] | None = None,
    allow_missing: bool = False,
    gate_id: str = "TRACE-01",
) -> tuple[list[BehavioralTest], list[str]]:
    """Collect real native test inventory from git blobs at ref."""
    if paths is None:
        ls_proc = run_git(root, ["ls-tree", "-r", "--name-only", ref], check=False)
        if ls_proc.returncode != 0:
            detail = ls_proc.stderr.decode("utf-8", errors="replace").strip()
            return [], [f"{gate_id}: failed to list files at '{ref}': {detail}"]
        candidates = sorted(ls_proc.stdout.decode("utf-8", errors="replace").splitlines())
    else:
        candidates = sorted(set(paths))

    tests: list[BehavioralTest] = []
    errors: list[str] = []
    for rel_path in candidates:
        lang = classify_test_file_language(rel_path)
        if lang is None:
            continue
        blob = run_git(root, ["show", f"{ref}:{rel_path}"], check=False)
        if blob.returncode != 0:
            if allow_missing:
                continue
            errors.append(f"{gate_id}: unreadable test file '{rel_path}' at '{ref}'")
            continue
        try:
            source = blob.stdout.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"{gate_id}: unreadable test file '{rel_path}' at '{ref}' ({exc})")
            continue
        parsed, parse_errs = parse_test_source(rel_path, lang, source)
        tests.extend(parsed)
        errors.extend(f"{gate_id}: unreadable test file '{rel_path}': {err}" for err in parse_errs)
    return tests, errors


def _list_worktree_dirty_paths(root: Path) -> set[str]:
    dirty: set[str] = set(list_staged_paths(root, include_deleted=True))
    unstaged = run_git(root, ["diff", "--no-renames", "--name-only", "--diff-filter=ACMRTD", "-z"], check=False)
    if unstaged.returncode == 0:
        dirty.update(item.decode("utf-8") for item in unstaged.stdout.split(b"\x00") if item)
    untracked = run_git(root, ["ls-files", "--others", "--exclude-standard", "-z"], check=False)
    if untracked.returncode == 0:
        dirty.update(item.decode("utf-8") for item in untracked.stdout.split(b"\x00") if item)
    return dirty


def _changed_test_paths(
    root: Path,
    *,
    merge_base: str,
    head: str,
    use_worktree: bool,
) -> list[str]:
    changed: set[str] = set(list_diff_paths(root, base=merge_base, head=head, include_deleted=True))
    if use_worktree and head == "HEAD":
        changed.update(_list_worktree_dirty_paths(root))
    return sorted(rel for rel in changed if classify_test_file_language(rel) is not None)


def _collect_head_subset(
    root: Path,
    changed_tests: list[str],
    *,
    head: str,
    use_worktree: bool,
    head_inventory: list[BehavioralTest] | None,
) -> tuple[list[BehavioralTest], list[str]]:
    if head_inventory is not None:
        subset = set(changed_tests)
        return [t for t in head_inventory if t.file_path in subset], []
    if not use_worktree:
        return collect_test_inventory_at_ref(
            root,
            head,
            paths=changed_tests,
            allow_missing=True,
            gate_id="TINV-01",
        )
    tests: list[BehavioralTest] = []
    errors: list[str] = []
    for rel_path in changed_tests:
        lang = classify_test_file_language(rel_path)
        if lang is None:
            continue
        full_path = root / rel_path
        if not full_path.exists():
            if full_path.is_symlink():
                errors.append(f"TINV-01: unreadable test file '{rel_path}' (broken symlink)")
            continue
        try:
            source = full_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"TINV-01: unreadable test file '{rel_path}' ({exc})")
            continue
        parsed, parse_errs = parse_test_source(rel_path, lang, source)
        tests.extend(parsed)
        errors.extend(f"TINV-01: unreadable test file '{rel_path}': {err}" for err in parse_errs)
    return tests, errors


def diff_test_inventory(
    root: Path,
    *,
    base: str | None = None,
    head: str = "HEAD",
    use_worktree: bool = False,
    head_inventory: list[BehavioralTest] | None = None,
) -> tuple[tuple[RemovedTest, ...], list[str]]:
    """Compare native test inventory against merge base and return every removed test (TINV-01)."""
    merge_base, mb_err = resolve_merge_base(root, base=base, head=head, gate_id="TINV-01")
    if mb_err is not None or merge_base is None:
        return (), [mb_err or "TINV-01: failed to resolve merge base"]

    changed_tests = _changed_test_paths(root, merge_base=merge_base, head=head, use_worktree=use_worktree)
    if not changed_tests:
        return (), []

    base_tests, base_errs = collect_test_inventory_at_ref(
        root,
        merge_base,
        paths=changed_tests,
        allow_missing=True,
        gate_id="TINV-01",
    )
    head_tests, head_errs = _collect_head_subset(
        root,
        changed_tests,
        head=head,
        use_worktree=use_worktree,
        head_inventory=head_inventory,
    )
    if base_errs or head_errs:
        return (), [*base_errs, *head_errs]

    head_ids = {t.test_id for t in head_tests}
    base_by_id: dict[str, BehavioralTest] = {}
    for test in base_tests:
        base_by_id.setdefault(test.test_id, test)

    removed = tuple(
        RemovedTest(
            test_id=test.test_id,
            file_path=test.file_path,
            line=test.line,
            runner=test.runner,
            task_ids=test.task_ids,
            req_ids=test.req_ids,
        )
        for test_id in sorted(base_by_id.keys() - head_ids)
        for test in (base_by_id[test_id],)
    )
    return removed, []


def _is_malformed_req_tag(tag: str) -> bool:
    return tag.startswith(("@REQ", ".req", "@pytest.mark.req"))


def _validate_test_req_tags(
    tests: list[BehavioralTest],
    defined_reqs: frozenset[str],
    *,
    source_prefix: str = "",
) -> tuple[set[str], list[str]]:
    covered: set[str] = set()
    errors: list[str] = []
    for test in tests:
        loc = f"{source_prefix}{test.file_path}:{test.line}"
        for bad in test.malformed_tags:
            if _is_malformed_req_tag(bad):
                errors.append(f"TRACE-01: {loc}: test '{test.test_id}' carries malformed requirement tag '{bad}'")
        for req_id in test.req_ids:
            if req_id not in defined_reqs:
                errors.append(
                    f"TRACE-01: {loc}: test '{test.test_id}' carries undefined requirement tag '{req_id}' "
                    f"(not defined in {DOCS_02_REL})"
                )
            elif not test.statically_skipped:
                covered.add(req_id)
    return covered, errors


def _collect_sites_manifest_req_tags(
    root: Path,
    defined_reqs: frozenset[str],
    *,
    use_worktree: bool,
) -> tuple[set[str], list[str]]:
    sites_manifest = root / SITES_RELEASE_MANIFEST_REL
    if not use_worktree or not sites_manifest.is_file():
        return set(), []
    try:
        doc = json.loads(sites_manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return set(), [f"TRACE-01: unreadable sites manifest '{SITES_RELEASE_MANIFEST_REL}' ({exc})"]
    raw_tags = doc.get("req_tags", []) if isinstance(doc, dict) else []
    if not isinstance(raw_tags, list):
        return set(), [f"TRACE-01: malformed 'req_tags' in '{SITES_RELEASE_MANIFEST_REL}'"]
    covered: set[str] = set()
    errors: list[str] = []
    for raw in raw_tags:
        tag = str(raw).strip()
        if tag not in defined_reqs:
            errors.append(
                f"TRACE-01: {SITES_RELEASE_MANIFEST_REL}: undefined requirement tag '{tag}' "
                f"(not defined in {DOCS_02_REL})"
            )
        else:
            covered.add(tag)
    return covered, errors


def _collect_pinned_repo_coverage(
    root: Path,
    defined_reqs: frozenset[str],
    *,
    head: str,
    use_worktree: bool,
    pinned_overrides: dict[str, Path],
) -> tuple[set[str], set[str], list[str]]:
    """Collect REQ tags from pinned external repos (Swift package pins + sites release.json)."""
    pins, pin_errs = _read_package_resolved_pins(root, head=head, use_git_blob=not use_worktree)
    errors: list[str] = [err.replace("BDD-01:", "TRACE-01:", 1) for err in pin_errs]
    pinned_identities: set[str] = set()
    covered: set[str] = set()

    for identity, location, revision in pins:
        pinned_identities.add(identity)
        repo_dir = _resolve_pinned_repo_dir(root, identity, location, pinned_overrides, revision=revision)
        if repo_dir is None or not repo_dir.is_dir():
            errors.append(f"TRACE-01: pinned repository '{identity}' at revision '{revision}' is not available locally")
            continue
        tests, errs = collect_test_inventory_at_ref(repo_dir, revision, gate_id="TRACE-01")
        errors.extend(f"TRACE-01: pinned repository '{identity}': {e}" for e in errs)
        pin_cov, tag_errs = _validate_test_req_tags(tests, defined_reqs, source_prefix=f"{identity}:")
        covered.update(pin_cov)
        errors.extend(tag_errs)

    sites_cov, sites_errs = _collect_sites_manifest_req_tags(root, defined_reqs, use_worktree=use_worktree)
    covered.update(sites_cov)
    errors.extend(sites_errs)
    return covered, pinned_identities, errors


def _module_has_implemented_source(
    root: Path,
    mod: ModuleEntry,
    *,
    head: str,
    use_worktree: bool,
) -> bool:
    if not use_worktree:
        proc = run_git(root, ["ls-tree", "-r", "--name-only", head, mod.path], check=False)
        if proc.returncode != 0:
            return False
        rels = proc.stdout.decode("utf-8", errors="replace").splitlines()
    else:
        mod_dir = root / mod.path
        if not mod_dir.is_dir():
            return False
        rels = [p.relative_to(root).as_posix() for p in mod_dir.rglob("*") if p.is_file()]
    for rel in rels:
        posix = PurePosixPath(rel)
        if any(part in IGNORED_DIRS for part in posix.parts):
            continue
        if posix.suffix.lower() not in SKELETON_ONLY_SUFFIXES and posix.name not in SKELETON_ONLY_NAMES:
            return True
    return False


def _group_i_undelivered_reason(
    root: Path,
    mod: ModuleEntry,
    portion: ContractPortion,
    *,
    pinned_identities: set[str],
    head: str,
    use_worktree: bool,
) -> str | None:
    if not mod.languages:
        return f"module '{mod.id}' has no implemented languages yet"
    if UNPOLAR_INFERENCE_REPO in portion.owner_repositories and "unpolar-inference" not in pinned_identities:
        return "unpolar-inference (DecisionKit) is not pinned in Swift package pins yet"
    if not _module_has_implemented_source(root, mod, head=head, use_worktree=use_worktree):
        return f"module '{mod.id}' has no implemented source files under '{mod.path}'"
    return None


def _validate_single_declared_portion(
    root: Path,
    mod: ModuleEntry,
    req_id: str,
    *,
    target_release: str,
    defined_reqs: frozenset[str],
    r1_core: dict[str, ContractPortion],
    r1_group_i: dict[str, ContractPortion],
    excluded: dict[str, tuple[ContractPortion, ...]],
    covered_reqs: set[str],
    pinned_identities: set[str],
    head: str,
    use_worktree: bool,
) -> str | None:
    if req_id not in defined_reqs:
        return (
            f"TRACE-01: {REGISTRY_FILENAME}:modules.{mod.id}: declared requirement '{req_id}' "
            f"is not defined in {DOCS_02_REL}"
        )
    if RELEASE_ORDER[mod.release] > RELEASE_ORDER[target_release]:
        portion_list = excluded.get(req_id, ())
        desc = portion_list[0].label if portion_list else f"{req_id} ({mod.release} portion)"
        return (
            f"TRACE-01: {REGISTRY_FILENAME}:modules.{mod.id}: unreleased {mod.release} portion "
            f"'{desc}' cannot be declared delivered under target_release '{target_release}'"
        )
    if req_id not in r1_core and req_id not in r1_group_i:
        portion_list = excluded.get(req_id, ())
        if target_release == "R1":
            desc = portion_list[0].label if portion_list else req_id
            rel_label = portion_list[0].release if portion_list else "future"
            return f"TRACE-01: {REGISTRY_FILENAME}:modules.{mod.id}: future {rel_label} portion '{desc}' cannot be declared delivered in R1"
        if portion_list and all(RELEASE_ORDER.get(p.release, 99) > RELEASE_ORDER[target_release] for p in portion_list):
            return (
                f"TRACE-01: {REGISTRY_FILENAME}:modules.{mod.id}: future {portion_list[0].release} portion "
                f"'{portion_list[0].label}' cannot be declared delivered in {target_release}"
            )
    if target_release == "R1" and req_id in r1_group_i:
        gi_portion = r1_group_i[req_id]
        reason = _group_i_undelivered_reason(
            root, mod, gi_portion, pinned_identities=pinned_identities, head=head, use_worktree=use_worktree
        )
        if reason is not None:
            return (
                f"TRACE-01: {REGISTRY_FILENAME}:modules.{mod.id}: Group I portion "
                f"'{gi_portion.label}' cannot be declared delivered before Group I ships ({reason})"
            )
    portion_obj = r1_core.get(req_id) or r1_group_i.get(req_id)
    portion_label = portion_obj.label if portion_obj is not None else req_id
    if req_id not in covered_reqs:
        return (
            f"TRACE-01: implemented portion '{portion_label}' in module '{mod.id}' "
            f"has no covering native test tagged with '{req_id}'"
        )
    return None


def _check_declared_module_portions(
    root: Path,
    registry: ModuleRegistry,
    defined_reqs: frozenset[str],
    contract: DeliveryContract,
    covered_reqs: set[str],
    pinned_identities: set[str],
    *,
    head: str,
    use_worktree: bool,
) -> tuple[list[str], int]:
    r1_core = contract.r1_core_by_req
    r1_group_i = contract.r1_group_i_by_req
    excluded = contract.excluded_by_req
    errors: list[str] = []
    declared_count = 0

    for mod in registry.modules:
        for req_id in mod.requirements:
            declared_count += 1
            err = _validate_single_declared_portion(
                root,
                mod,
                req_id,
                target_release=registry.target_release,
                defined_reqs=defined_reqs,
                r1_core=r1_core,
                r1_group_i=r1_group_i,
                excluded=excluded,
                covered_reqs=covered_reqs,
                pinned_identities=pinned_identities,
                head=head,
                use_worktree=use_worktree,
            )
            if err is not None:
                errors.append(err)
    return errors, declared_count


def _append_traceability_summary(removed_tests: tuple[RemovedTest, ...]) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path or not removed_tests:
        return
    lines = [
        "## Test Inventory Protection (TINV-01)",
        "",
        f"- Removed tests requiring POL-01 maintainer approval: `{len(removed_tests)}`",
        *(
            f"- Removed: `{item.test_id}` (`{item.file_path}:{item.line}`, runner=`{item.runner.value}`)"
            for item in removed_tests
        ),
        "",
    ]
    with Path(summary_path).open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def _load_registry_for_ref(
    root: Path,
    *,
    head: str,
    use_worktree: bool,
    registry_path: Path | None,
) -> tuple[ModuleRegistry | None, list[str]]:
    if use_worktree or registry_path is not None:
        return load_module_registry(root, registry_path=registry_path)
    proc = run_git(root, ["show", f"{head}:{REGISTRY_FILENAME}"], check=False)
    if proc.returncode != 0:
        return None, [f"TRACE-01: missing {REGISTRY_FILENAME} at '{head}'"]
    return parse_module_registry(proc.stdout)


def check_traceability(
    root: Path,
    *,
    base: str | None = None,
    head: str = "HEAD",
    registry_path: Path | None = None,
    pinned_overrides: dict[str, Path] | None = None,
) -> TraceabilityResult:
    """Run TRACE-01 requirement traceability and TINV-01 test-inventory removal checks."""
    use_worktree = head == "HEAD"
    registry, reg_errs = _load_registry_for_ref(
        root,
        head=head,
        use_worktree=use_worktree,
        registry_path=registry_path,
    )
    if reg_errs or registry is None:
        return TraceabilityResult(tuple(reg_errs), (), frozenset(), frozenset(), 0, {})

    defined_reqs, req_errs = load_authoritative_reqs(root, head=head, use_worktree=use_worktree)
    if req_errs:
        return TraceabilityResult(tuple(req_errs), (), frozenset(), frozenset(), 0, {})

    contract, contract_errs = load_delivery_contract(root, defined_reqs, head=head, use_worktree=use_worktree)
    if contract_errs or contract is None:
        return TraceabilityResult(tuple(contract_errs), (), defined_reqs, frozenset(), 0, {})

    inventory, inv_errs = (
        collect_test_inventory_worktree(root)
        if use_worktree
        else collect_test_inventory_at_ref(root, head, gate_id="TRACE-01")
    )
    local_covered, tag_errs = _validate_test_req_tags(inventory, defined_reqs)
    pinned_covered, pinned_identities, pin_errs = _collect_pinned_repo_coverage(
        root,
        defined_reqs,
        head=head,
        use_worktree=use_worktree,
        pinned_overrides=pinned_overrides or {},
    )
    all_covered = local_covered | pinned_covered
    portion_errs, declared_count = _check_declared_module_portions(
        root,
        registry,
        defined_reqs,
        contract,
        all_covered,
        pinned_identities,
        head=head,
        use_worktree=use_worktree,
    )
    removed_tests, tinv_errs = diff_test_inventory(
        root,
        base=base,
        head=head,
        use_worktree=use_worktree,
        head_inventory=inventory,
    )
    _append_traceability_summary(removed_tests)
    all_errors = (*inv_errs, *tag_errs, *pin_errs, *portion_errs, *tinv_errs)
    stats = {
        "defined_reqs": len(defined_reqs),
        "declared_portions": declared_count,
        "inventory_tests": len(inventory),
        "covered_reqs": len(all_covered),
        "removed_tests": len(removed_tests),
    }
    return TraceabilityResult(
        errors=all_errors,
        removed_tests=removed_tests,
        defined_reqs=defined_reqs,
        covered_reqs=frozenset(all_covered),
        inventory_count=len(inventory),
        stats=stats,
    )


def configure_traceability_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-traceability`."""
    parser.add_argument("--base", default=None, help="Base ref for merge-base TINV-01 comparison")
    parser.add_argument("--head", default="HEAD", help="Head ref to evaluate (default: HEAD)")
    parser.add_argument("--registry", type=Path, default=None, help="Optional override module registry path")
    parser.add_argument(
        "--pinned-repo",
        action="append",
        default=[],
        help="Override pinned external repo checkout as <name>=<path>",
    )


def _parse_pinned_repo_args(raw_items: list[str]) -> tuple[dict[str, Path], list[str]]:
    overrides: dict[str, Path] = {}
    errors: list[str] = []
    for item in raw_items:
        if "=" not in item:
            errors.append(f"TRACE-01: invalid --pinned-repo '{item}' (expected '<name>=<path>')")
            continue
        name, raw_path = item.split("=", 1)
        if not name.strip() or not raw_path.strip():
            errors.append(f"TRACE-01: invalid --pinned-repo '{item}' (expected '<name>=<path>')")
            continue
        overrides[name.strip()] = Path(raw_path.strip()).resolve()
    return overrides, errors


def run_traceability_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-traceability` from CLI arguments."""
    overrides, parse_errs = _parse_pinned_repo_args(args.pinned_repo)
    if parse_errs:
        for err in parse_errs:
            print(err, file=sys.stderr)
        return 1
    reg_path = args.registry if args.registry is None or args.registry.is_absolute() else (root / args.registry)
    result = check_traceability(
        root,
        base=args.base,
        head=args.head,
        registry_path=reg_path,
        pinned_overrides=overrides,
    )
    for item in result.removed_tests:
        print(
            f"TINV-01: removed_test={item.test_id} file={item.file_path} runner={item.runner.value} "
            "(protected change; requires POL-01 maintainer approval)"
        )
    if result.errors:
        for err in result.errors:
            print(err, file=sys.stderr)
        return 1
    print(
        f"TRACE-01/TINV-01: OK (defined_reqs={result.stats['defined_reqs']}, "
        f"declared_portions={result.stats['declared_portions']}, "
        f"inventory_tests={result.stats['inventory_tests']}, "
        f"covered_reqs={result.stats['covered_reqs']}, "
        f"removed_tests={result.stats['removed_tests']})"
    )
    return 0
