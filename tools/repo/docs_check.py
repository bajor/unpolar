"""Documentation checks: links, anchors, REQ IDs, and docs/architecture/specs JSON/YAML."""

from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .architecture_sync import TARGET_DIR, load_architecture_lock
from .git_ops import list_diff_paths, list_staged_paths, read_staged_blob, run_git
from .markdown_utils import (
    EXTERNAL_LINK_RE,
    FORBIDDEN_LINK_RE,
    MD_LINK_RE,
    resolve_relative_posix,
    strip_markdown_code,
)

IGNORED_DIRS = frozenset({".git", ".venv", "node_modules", ".build", ".swiftpm"})
REQ_TABLE_RE = re.compile(r"^\|\s*`?(REQ-[A-Z0-9-]+)`?\s*\|")
REQ_REF_RE = re.compile(r"\b(REQ-[A-Z0-9-]+)\b")
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*#*$")
HTML_ANCHOR_RE = re.compile(r"""<a\s+[^>]*(?:id|name)=["']([^"']+)["']""")
SPECS_PREFIX = f"{TARGET_DIR}/specs/"
DOCS_02_REL = f"{TARGET_DIR}/02-product-business-architecture.md"


def github_slug(heading: str) -> str:
    """Compute a GitHub-compatible Markdown heading anchor slug."""
    text = heading.strip().lower()
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("`", "").replace("*", "")
    cleaned = re.sub(r"[^a-z0-9_\- ]", "", text)
    return cleaned.replace(" ", "-")


def collect_headings_from_text(text: str) -> set[str]:
    """Extract GitHub heading slugs and explicit HTML anchors from Markdown text."""
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    for line in strip_markdown_code(text, strip_inline=False):
        heading = HEADING_RE.match(line)
        if heading:
            slug = github_slug(heading.group(1))
            if slug:
                count = counts.get(slug, 0)
                counts[slug] = count + 1
                anchors.add(slug if count == 0 else f"{slug}-{count}")
        for match in HTML_ANCHOR_RE.finditer(line):
            anchors.add(match.group(1))
    return anchors


def extract_defined_reqs(text: str) -> set[str]:
    """Read authoritative REQ-* IDs from docs/architecture/02 table rows."""
    defined: set[str] = set()
    for line in text.splitlines():
        match = REQ_TABLE_RE.match(line)
        if match:
            defined.add(match.group(1))
    return defined


def _read_text(root: Path, rel_path: str, *, staged: bool) -> str | None:
    if staged:
        blob = read_staged_blob(root, rel_path)
        return blob.decode("utf-8", errors="replace") if blob is not None else None
    path = root / rel_path
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None


def _staged_path_exists(root: Path, rel_path: str) -> bool:
    if read_staged_blob(root, rel_path) is not None:
        return True
    prefix = rel_path.rstrip("/")
    if not prefix or prefix == ".":
        return True
    proc = run_git(root, ["ls-files", "--", f"{prefix}/"], check=False)
    return proc.returncode == 0 and bool(proc.stdout.strip())


def _path_exists(root: Path, rel_path: str, *, staged: bool) -> bool:
    if staged:
        return _staged_path_exists(root, rel_path)
    return (root / rel_path).exists()


def _is_verified_upstream_target(
    src_rel: str,
    rel_target: str,
    upstream_targets: set[str],
) -> bool:
    """Allow docs/architecture/ links that resolve to verified upstream repo-root paths."""
    arch_prefix = f"{TARGET_DIR}/"
    if not src_rel.startswith(arch_prefix):
        return False
    under_docs = PurePosixPath("docs") / PurePosixPath(src_rel[len(arch_prefix):]).parent
    resolved = resolve_relative_posix(under_docs, rel_target.rstrip("/"))
    return resolved is not None and resolved.as_posix() in upstream_targets


def _verify_anchor(
    root: Path,
    rel_path: str,
    lineno: int,
    target: str,
    dest_rel: str,
    anchor: str,
    *,
    staged: bool,
    heading_cache: dict[str, set[str]],
) -> str | None:
    if not anchor or not dest_rel.lower().endswith(".md"):
        return None
    if dest_rel not in heading_cache:
        dest_text = _read_text(root, dest_rel, staged=staged)
        heading_cache[dest_rel] = (
            collect_headings_from_text(dest_text) if dest_text is not None else set()
        )
    if anchor in heading_cache[dest_rel]:
        return None
    return (
        f"DOCS-ANCHOR: {rel_path}:{lineno}: broken anchor '#{anchor}' "
        f"in '{dest_rel}' (from '{target}')"
    )


def _check_single_link(
    root: Path,
    rel_path: str,
    lineno: int,
    target: str,
    *,
    staged: bool,
    upstream_targets: set[str],
    heading_cache: dict[str, set[str]],
) -> str | None:
    if FORBIDDEN_LINK_RE.match(target):
        return f"DOCS-LINK: {rel_path}:{lineno}: forbidden local link '{target}'"
    if EXTERNAL_LINK_RE.match(target):
        return None
    if target.startswith("#"):
        dest_rel, anchor = rel_path, target[1:]
    else:
        rel_part, anchor = target.split("#", 1) if "#" in target else (target, "")
        if _is_verified_upstream_target(rel_path, rel_part, upstream_targets):
            return None
        resolved = resolve_relative_posix(PurePosixPath(rel_path).parent, rel_part)
        if resolved is None or not _path_exists(root, resolved.as_posix(), staged=staged):
            return f"DOCS-LINK: {rel_path}:{lineno}: broken relative link '{target}'"
        dest_rel = resolved.as_posix()
    return _verify_anchor(
        root,
        rel_path,
        lineno,
        target,
        dest_rel,
        anchor,
        staged=staged,
        heading_cache=heading_cache,
    )


def _check_markdown_links(
    root: Path,
    rel_path: str,
    text: str,
    *,
    staged: bool,
    upstream_targets: set[str],
    heading_cache: dict[str, set[str]],
) -> list[str]:
    errors: list[str] = []
    for lineno, line in enumerate(strip_markdown_code(text, strip_inline=True), start=1):
        for match in MD_LINK_RE.finditer(line):
            err = _check_single_link(
                root,
                rel_path,
                lineno,
                match.group(1),
                staged=staged,
                upstream_targets=upstream_targets,
                heading_cache=heading_cache,
            )
            if err:
                errors.append(err)
    return errors


def _check_markdown_reqs(rel_path: str, text: str, defined_reqs: set[str]) -> list[str]:
    errors: list[str] = []
    for lineno, line in enumerate(strip_markdown_code(text, strip_inline=False), start=1):
        for req in REQ_REF_RE.findall(line):
            if req not in defined_reqs:
                errors.append(
                    f"DOCS-REQ: {rel_path}:{lineno}: undefined requirement ID '{req}' "
                    f"(not defined in {DOCS_02_REL})"
                )
    return errors


def _check_spec_file(root: Path, rel_path: str, *, staged: bool) -> list[str]:
    text = _read_text(root, rel_path, staged=staged)
    if text is None:
        return []
    suffix = Path(rel_path).suffix.lower()
    if suffix == ".json":
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            return [f"DOCS-SPEC-JSON: {rel_path}: invalid JSON ({exc})"]
    elif suffix in (".yml", ".yaml"):
        try:
            yaml.safe_load(text)
        except yaml.YAMLError as exc:
            return [f"DOCS-SPEC-YAML: {rel_path}: invalid YAML ({exc})"]
    return []


def _list_all_repo_files(root: Path) -> list[str]:
    return [
        p.relative_to(root).as_posix()
        for p in sorted(root.rglob("*"))
        if p.is_file() and not any(part in IGNORED_DIRS for part in p.relative_to(root).parts)
    ]


def _list_all_staged_md(root: Path) -> list[str]:
    proc = run_git(root, ["ls-files", "-z"], check=False)
    if proc.returncode != 0:
        return []
    return sorted(
        item.decode("utf-8")
        for item in proc.stdout.split(b"\x00")
        if item and item.decode("utf-8").lower().endswith(".md")
    )


def _select_doc_targets(
    root: Path,
    *,
    staged: bool,
    base: str | None,
) -> tuple[list[str], list[str], list[str]]:
    """Return (link_md_files, req_md_files, spec_files) without missing cross-file breakages."""
    if staged:
        present = list_staged_paths(root, include_deleted=False)
        all_touched = list_staged_paths(root, include_deleted=True)
        has_deleted = len(all_touched) > len(present)
        changed_md = [p for p in present if p.lower().endswith(".md")]
        all_md = _list_all_staged_md(root) if (has_deleted or changed_md) else []
        link_md = all_md if (has_deleted or changed_md) else []
        req_md = all_md if DOCS_02_REL in all_touched else changed_md
        specs = _filter_spec_files(present)
        return link_md, req_md, specs

    if base:
        present = list_diff_paths(root, base=base, include_deleted=False)
        all_touched = list_diff_paths(root, base=base, include_deleted=True)
        has_deleted = len(all_touched) > len(present)
        changed_md = [p for p in present if p.lower().endswith(".md")]
        all_md = [p for p in _list_all_repo_files(root) if p.lower().endswith(".md")]
        link_md = all_md if (has_deleted or changed_md) else []
        req_md = all_md if DOCS_02_REL in all_touched else changed_md
        specs = _filter_spec_files(present)
        return link_md, req_md, specs

    all_files = _list_all_repo_files(root)
    all_md = [p for p in all_files if p.lower().endswith(".md")]
    return all_md, all_md, _filter_spec_files(all_files)


def _filter_spec_files(candidates: list[str]) -> list[str]:
    return [
        p
        for p in candidates
        if p.startswith(SPECS_PREFIX) and Path(p).suffix.lower() in (".json", ".yml", ".yaml")
    ]


def check_docs(
    root: Path,
    *,
    staged: bool = False,
    base: str | None = None,
) -> tuple[list[str], dict[str, Any]]:
    """Run Markdown link/anchor, REQ ID, and docs/architecture/specs JSON/YAML checks."""
    docs02_text = _read_text(root, DOCS_02_REL, staged=staged)
    if docs02_text is None:
        return [f"DOCS-REQ: missing authoritative REQ table '{DOCS_02_REL}'"], {}

    defined_reqs = extract_defined_reqs(docs02_text)
    if not defined_reqs:
        return [f"DOCS-REQ: no REQ-* rows parsed from '{DOCS_02_REL}'"], {}

    lock_data, _ = load_architecture_lock(root)
    upstream_targets = set(
        lock_data.get("upstream_external_targets", []) if isinstance(lock_data, dict) else []
    )
    link_md, req_md, spec_files = _select_doc_targets(root, staged=staged, base=base)
    link_md_set = set(link_md)
    req_md_set = set(req_md)
    checked_md = sorted(link_md_set | req_md_set)

    errors: list[str] = []
    heading_cache: dict[str, set[str]] = {}
    for rel_path in checked_md:
        text = _read_text(root, rel_path, staged=staged)
        if text is None:
            continue
        if rel_path in link_md_set:
            errors.extend(
                _check_markdown_links(
                    root,
                    rel_path,
                    text,
                    staged=staged,
                    upstream_targets=upstream_targets,
                    heading_cache=heading_cache,
                )
            )
        if rel_path in req_md_set:
            errors.extend(_check_markdown_reqs(rel_path, text, defined_reqs))
    for rel_path in spec_files:
        errors.extend(_check_spec_file(root, rel_path, staged=staged))
    return errors, {
        "md_files_checked": len(checked_md),
        "spec_files_checked": len(spec_files),
        "defined_reqs": len(defined_reqs),
    }
