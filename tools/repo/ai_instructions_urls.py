"""URL-01 verifier for in-app AI authoring instruction URLs (ADR-0086, ADR-0098, Task 081)."""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .architecture_sync import LOCK_FILENAME as ARCH_LOCK_FILENAME
from .pins import SITES_INSTALLED_REL, check_pins, read_repo_text

AI_URLS_MANIFEST_REL = "platform/apple/shared/ai-instructions/urls.json"
ALLOWED_REF_KINDS = frozenset({"repo_root", "immutable_pin"})
ALLOWED_FEATURES = frozenset({"sites", "models", "training", "data-collection"})
ALLOWED_REPOS = frozenset({"unpolar-sites", "unpolar-architecture", "unpolar-inference", "unpolar-post-training"})
MUTABLE_BRANCH_RE = re.compile(r"/(?:blob|tree|raw)/(?:main|master|HEAD)(?:/|$)", re.IGNORECASE)
GITHUB_BLOB_RE = re.compile(
    r"^https://github\.com/bajor/(?P<repo>[a-z0-9-]+)/(?:blob|tree)/(?P<ref>[^/#]+)/(?P<path>[^#]+?)(?:#(?P<anchor>[A-Za-z0-9_-]+))?$"
)
GITHUB_ROOT_RE = re.compile(r"^https://github\.com/bajor/(?P<repo>[a-z0-9-]+)$")
HTTPS_URL_RE = re.compile(r"https://github\.com/bajor/[A-Za-z0-9._/#-]+")
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class HttpFetchResponse:
    """Minimal HTTP response abstraction enabling deterministic fake-HTTP URL-01 testing."""

    status: int
    body: str


HttpFetcher = Callable[[str], HttpFetchResponse]


@dataclass(frozen=True)
class UrlCheckResult:
    """Structured result for `tools/repo check-ai-instruction-urls` (URL-01)."""

    errors: tuple[str, ...]
    checked_urls: tuple[str, ...]
    summary: str

    @property
    def ok(self) -> bool:
        """Return True when zero URL-01 errors were recorded."""
        return not self.errors


def _github_anchor_slug(heading: str) -> str:
    cleaned = re.sub(r"`([^`]*)`", r"\1", heading)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = cleaned.strip().lower()
    cleaned = re.sub(r"[^\w\s-]", "", cleaned)
    return re.sub(r"\s+", "-", cleaned).strip("-")


def _default_http_fetcher(url: str) -> HttpFetchResponse:
    raw_url = url.split("#", 1)[0]
    match = GITHUB_BLOB_RE.match(url)
    fetch_target = (
        f"https://raw.githubusercontent.com/bajor/{match.group('repo')}/{match.group('ref')}/{match.group('path')}"
        if match is not None
        else raw_url
    )
    req = urllib.request.Request(fetch_target, headers={"User-Agent": "unpolar-url-01-check"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return HttpFetchResponse(status=int(getattr(resp, "status", 200)), body=body)
    except urllib.error.HTTPError as exc:
        return HttpFetchResponse(status=int(exc.code), body="")
    except (urllib.error.URLError, OSError):
        return HttpFetchResponse(status=0, body="")


def _load_expected_pins(root: Path, *, staged: bool) -> tuple[dict[str, str], list[str]]:
    pins: dict[str, str] = {}
    errors: list[str] = []

    arch_raw = read_repo_text(root, ARCH_LOCK_FILENAME, staged=staged)
    if arch_raw is None:
        errors.append(f"URL-01: missing '{ARCH_LOCK_FILENAME}' needed to verify unpolar-architecture pins")
    else:
        try:
            arch_doc = json.loads(arch_raw)
        except json.JSONDecodeError as exc:
            errors.append(f"URL-01: invalid JSON in '{ARCH_LOCK_FILENAME}' ({exc})")
        else:
            commit = str(arch_doc.get("commit", "")).strip() if isinstance(arch_doc, dict) else ""
            if re.fullmatch(r"[0-9a-f]{40}", commit):
                pins["unpolar-architecture"] = commit
            else:
                errors.append(f"URL-01: '{ARCH_LOCK_FILENAME}' has invalid commit SHA '{commit}'")

    sites_res = check_pins(root, staged=staged)
    if not sites_res.ok or sites_res.sites_pin is None:
        errors.extend(f"URL-01: {err}" for err in sites_res.errors)
    else:
        pins["unpolar-sites"] = sites_res.sites_pin.tag
    return pins, errors


def _validate_local_target(
    root: Path,
    *,
    repo: str,
    rel_path: str,
    anchor: str | None,
    entry_id: str,
    staged: bool,
) -> list[str]:
    if repo == "unpolar-architecture" and rel_path.startswith("docs/"):
        local_rel = "docs/architecture/" + rel_path[len("docs/") :]
        text = read_repo_text(root, local_rel, staged=staged)
        if text is None:
            return [f"URL-01: entry '{entry_id}' targets missing synced architecture file '{local_rel}'"]
        if anchor is not None:
            slugs = {_github_anchor_slug(m.group(1)) for m in HEADING_RE.finditer(text)}
            if anchor not in slugs:
                return [f"URL-01: entry '{entry_id}' anchor '#{anchor}' not found in '{local_rel}'"]
        return []

    if repo == "unpolar-sites" and not staged:
        installed = root / SITES_INSTALLED_REL / rel_path
        if not installed.is_file():
            return [f"URL-01: entry '{entry_id}' targets '{rel_path}' which is missing from installed @unpolar/sites"]
        if anchor is not None:
            text = installed.read_text(encoding="utf-8", errors="replace")
            slugs = {_github_anchor_slug(m.group(1)) for m in HEADING_RE.finditer(text)}
            if anchor not in slugs:
                return [f"URL-01: entry '{entry_id}' anchor '#{anchor}' not found in installed '{rel_path}'"]
    return []


def _validate_entry(
    root: Path,
    entry: Any,
    idx: int,
    expected_pins: dict[str, str],
    *,
    staged: bool,
    live: bool,
    fetcher: HttpFetcher,
) -> tuple[str | None, list[str]]:
    if not isinstance(entry, dict):
        return None, [f"URL-01: entries[{idx}] must be a JSON object"]
    entry_id = str(entry.get("id", f"entries[{idx}]")).strip()
    feature = str(entry.get("feature", "")).strip()
    repo = str(entry.get("repo", "")).strip()
    ref_kind = str(entry.get("ref_kind", "")).strip()
    url = str(entry.get("url", "")).strip()

    errors: list[str] = []
    if not entry_id:
        errors.append(f"URL-01: entries[{idx}] missing non-empty 'id'")
    if feature not in ALLOWED_FEATURES:
        errors.append(f"URL-01: entry '{entry_id}' has unsupported feature '{feature}'")
    if repo not in ALLOWED_REPOS:
        errors.append(f"URL-01: entry '{entry_id}' has unsupported repo '{repo}'")
    if ref_kind not in ALLOWED_REF_KINDS:
        errors.append(f"URL-01: entry '{entry_id}' ref_kind must be 'repo_root' or 'immutable_pin'")
    if not url.startswith("https://github.com/bajor/"):
        errors.append(f"URL-01: entry '{entry_id}' url must point to https://github.com/bajor/...")
        return None, errors
    if MUTABLE_BRANCH_RE.search(url):
        errors.append(f"URL-01: entry '{entry_id}' uses forbidden mutable branch URL '{url}' (pin exact tag or SHA)")
        return url, errors

    if ref_kind == "repo_root":
        root_match = GITHUB_ROOT_RE.match(url)
        if root_match is None or root_match.group("repo") != repo:
            errors.append(
                f"URL-01: entry '{entry_id}' repo_root url '{url}' must equal https://github.com/bajor/{repo}"
            )
    elif ref_kind == "immutable_pin":
        blob_match = GITHUB_BLOB_RE.match(url)
        if blob_match is None:
            errors.append(f"URL-01: entry '{entry_id}' immutable_pin url '{url}' must be a pinned GitHub blob/tree URL")
        else:
            url_repo = blob_match.group("repo")
            url_ref = blob_match.group("ref")
            url_path = blob_match.group("path")
            url_anchor = blob_match.group("anchor")
            if url_repo != repo:
                errors.append(f"URL-01: entry '{entry_id}' url repo '{url_repo}' != declared repo '{repo}'")
            expected_ref = expected_pins.get(repo)
            if expected_ref is not None and url_ref != expected_ref:
                errors.append(
                    f"URL-01: entry '{entry_id}' ref '{url_ref}' does not match locked pin '{expected_ref}' for '{repo}'"
                )
            declared_path = entry.get("path")
            if isinstance(declared_path, str) and declared_path != url_path:
                errors.append(f"URL-01: entry '{entry_id}' path '{declared_path}' differs from URL path '{url_path}'")
            declared_anchor = entry.get("anchor")
            if isinstance(declared_anchor, str) and declared_anchor != url_anchor:
                errors.append(
                    f"URL-01: entry '{entry_id}' anchor '{declared_anchor}' differs from URL anchor '{url_anchor}'"
                )
            errors.extend(
                _validate_local_target(
                    root,
                    repo=repo,
                    rel_path=url_path,
                    anchor=url_anchor,
                    entry_id=entry_id,
                    staged=staged,
                )
            )

    if live and not errors:
        resp = fetcher(url)
        if resp.status != 200:
            errors.append(f"URL-01: live check failed for '{entry_id}' ({url}): HTTP {resp.status}")
        else:
            anchor_part = url.split("#", 1)[1] if "#" in url else None
            if anchor_part:
                slugs = {_github_anchor_slug(m.group(1)) for m in HEADING_RE.finditer(resp.body)}
                if anchor_part not in slugs and f'id="{anchor_part}"' not in resp.body:
                    errors.append(
                        f"URL-01: live check failed for '{entry_id}' ({url}): anchor '#{anchor_part}' missing"
                    )
    return url, errors


def _scan_prompt_sources_for_uncataloged_urls(
    root: Path,
    cataloged_urls: set[str],
    *,
    staged: bool,
) -> list[str]:
    """Ensure every GitHub URL embedded in AI-instruction UI/resources is registered in urls.json."""
    errors: list[str] = []
    scan_paths = [
        "platform/apple/shared/Resources/Localizable.xcstrings",
    ]
    ui_dir = root / "platform/apple/shared/UI"
    if ui_dir.is_dir():
        for swift_file in sorted(ui_dir.glob("*.swift")):
            scan_paths.append(swift_file.relative_to(root).as_posix())
    for rel in scan_paths:
        text = read_repo_text(root, rel, staged=staged)
        if text is None:
            continue
        for match in HTTPS_URL_RE.finditer(text):
            found = match.group(0).rstrip(".,);:\"'")
            if found not in cataloged_urls:
                errors.append(
                    f"URL-01: uncataloged AI-instruction URL '{found}' in '{rel}' (must come from '{AI_URLS_MANIFEST_REL}')"
                )
    return errors


def check_ai_instruction_urls(
    root: Path,
    *,
    staged: bool = False,
    live: bool = False,
    manifest_rel: str = AI_URLS_MANIFEST_REL,
    fetcher: HttpFetcher | None = None,
) -> UrlCheckResult:
    """Validate `platform/apple/shared/ai-instructions/urls.json` against locks and optionally live HTTP (`URL-01`)."""
    raw = read_repo_text(root, manifest_rel, staged=staged)
    if raw is None:
        if manifest_rel == AI_URLS_MANIFEST_REL and not (root / "platform/apple/shared/UI").is_dir():
            return UrlCheckResult((), (), "URL-01: not-applicable (no platform/apple/shared/UI module)")
        return UrlCheckResult((f"URL-01: missing AI-instruction URL manifest '{manifest_rel}'",), (), "")
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        return UrlCheckResult((f"URL-01: invalid JSON in '{manifest_rel}' ({exc})",), (), "")
    if not isinstance(doc, dict) or doc.get("schema_version") != 1 or not isinstance(doc.get("entries"), list):
        return UrlCheckResult(
            (f"URL-01: '{manifest_rel}' must be a JSON object with schema_version=1 and 'entries' list",),
            (),
            "",
        )

    expected_pins, errors = _load_expected_pins(root, staged=staged)
    http_fetch = fetcher if fetcher is not None else _default_http_fetcher
    checked_urls: list[str] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(doc["entries"]):
        if isinstance(entry, dict) and isinstance(entry.get("id"), str):
            eid = entry["id"]
            if eid in seen_ids:
                errors.append(f"URL-01: duplicate entry id '{eid}' in '{manifest_rel}'")
            seen_ids.add(eid)
        url, entry_errs = _validate_entry(
            root,
            entry,
            idx,
            expected_pins,
            staged=staged,
            live=live,
            fetcher=http_fetch,
        )
        errors.extend(entry_errs)
        if url is not None:
            checked_urls.append(url)

    errors.extend(_scan_prompt_sources_for_uncataloged_urls(root, set(checked_urls), staged=staged))
    if errors:
        return UrlCheckResult(tuple(errors), tuple(checked_urls), "")
    mode = "live" if live else "offline"
    return UrlCheckResult(
        (),
        tuple(checked_urls),
        f"URL-01: OK ({len(checked_urls)} cataloged AI-instruction URLs verified, mode={mode})",
    )


def configure_check_ai_instruction_urls_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-ai-instruction-urls`."""
    parser.add_argument("--staged", action="store_true", help="Inspect staged manifest and lockfiles")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Verify HTTP 200 reachability and #anchor headings over HTTPS (Nightly/Release)",
    )


def run_check_ai_instruction_urls_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-ai-instruction-urls` from CLI arguments."""
    res = check_ai_instruction_urls(root, staged=args.staged, live=args.live)
    if not res.ok:
        for err in res.errors:
            print(err, file=sys.stderr)
        return 1
    print(res.summary)
    return 0
