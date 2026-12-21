"""AST-based per-app typography checker orchestration (`make visual-check`, STYLE-01, Task P11)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from .tokens_gen import CSS_TOKENS_REL, MAX_TYPOGRAPHY_SIZES, TOKENS_SOURCE_REL, TokenSpec, load_token_spec
from .visual_check_css import (
    CSS_PARSER_SCRIPT_REL,
    EXTENSION_STATIC_DIR_REL,
    inspect_css_ast,
    inspect_extension_html,
    invoke_postcss_parser,
)
from .visual_check_swift import inspect_swift_file
from .visual_check_types import AppVisualSummary, SizeUsage, VisualCheckReport, VisualViolation

APP_SWIFT_SCAN_ROOTS: dict[str, tuple[str, ...]] = {
    "ios": ("platform/apple/shared", "platform/apple/ios"),
    "macos": ("platform/apple/shared", "platform/apple/macos"),
}
FEATURE_SWIFT_GLOB = "features/*/swift"
EXCLUDED_SWIFT_DIR_NAMES: frozenset[str] = frozenset({"Tests", "UITests", ".build"})


def _collect_app_swift_files(root: Path, app: str) -> list[str]:
    files: list[str] = []
    seen: set[str] = set()
    scan_dirs: list[Path] = [root / rel_dir for rel_dir in APP_SWIFT_SCAN_ROOTS[app]]
    scan_dirs.extend(sorted(root.glob(FEATURE_SWIFT_GLOB)))
    for scan_dir in scan_dirs:
        if not scan_dir.is_dir():
            continue
        for path in sorted(scan_dir.rglob("*.swift")):
            if path.is_symlink():
                continue
            rel_parts = path.relative_to(root).parts
            if any(part in EXCLUDED_SWIFT_DIR_NAMES for part in rel_parts):
                continue
            rel = path.relative_to(root).as_posix()
            if rel not in seen:
                seen.add(rel)
                files.append(rel)
    return files


def _collect_extension_css_files(root: Path) -> list[str]:
    css_files: list[str] = []
    if (root / CSS_TOKENS_REL).is_file():
        css_files.append(CSS_TOKENS_REL)
    static_dir = root / EXTENSION_STATIC_DIR_REL
    if static_dir.is_dir():
        for css_path in sorted(static_dir.rglob("*.css")):
            if not css_path.is_symlink():
                css_files.append(css_path.relative_to(root).as_posix())
    return css_files


def _find_overflow_size_usage(usages: list[SizeUsage], valid_sizes: frozenset[str]) -> SizeUsage | None:
    seen: set[str] = set()
    first_overflow: SizeUsage | None = None
    first_unknown: SizeUsage | None = None
    for usage in usages:
        if usage.size_id not in valid_sizes and first_unknown is None:
            first_unknown = usage
        seen.add(usage.size_id)
        if len(seen) > MAX_TYPOGRAPHY_SIZES and first_overflow is None:
            first_overflow = usage
    return None if len(seen) <= MAX_TYPOGRAPHY_SIZES else (first_unknown or first_overflow)


def _evaluate_app(
    root: Path,
    app: str,
    spec: TokenSpec,
    valid_sizes: frozenset[str],
    css_files: list[str],
    parsed_css_files: list[dict[str, Any]],
) -> tuple[AppVisualSummary, list[str]]:
    swift_files = _collect_app_swift_files(root, app)
    usages: list[SizeUsage] = []
    violations: list[VisualViolation] = []
    for rel_swift in swift_files:
        file_usages, file_viols = inspect_swift_file(app, rel_swift, root / rel_swift, valid_sizes)
        usages.extend(file_usages)
        violations.extend(file_viols)

    css_usages, css_viols, css_size_overflow = inspect_css_ast(app, parsed_css_files, spec)
    usages.extend(css_usages)
    violations.extend(css_viols)
    violations.extend(inspect_extension_html(app, root, css_files, parsed_css_files))

    if len(spec.sizes) > MAX_TYPOGRAPHY_SIZES and not css_size_overflow:
        sizes = tuple(sorted(s.token_id for s in spec.sizes))
        msg = f"token source defines {len(spec.sizes)} base sizes (max {MAX_TYPOGRAPHY_SIZES})"
        violations.append(VisualViolation(app, TOKENS_SOURCE_REL, 1, msg, sizes))

    distinct_sizes = tuple(sorted({u.size_id for u in usages}))
    overflow = _find_overflow_size_usage(usages, valid_sizes)
    if overflow is not None:
        msg = f"app uses {len(distinct_sizes)} base typography sizes (max {MAX_TYPOGRAPHY_SIZES})"
        violations.append(VisualViolation(app, overflow.file, overflow.line, msg, distinct_sizes))

    formatted = [v.format(app_sizes=distinct_sizes) for v in violations]
    return AppVisualSummary(app, len(swift_files), len(css_files), distinct_sizes), formatted


def run_visual_check(
    root: Path,
    *,
    apps: tuple[str, ...] = ("ios", "macos"),
) -> VisualCheckReport:
    """Run STYLE-01 AST verification per app over Swift UI sources and extension CSS/HTML."""
    spec, spec_errs = load_token_spec(root, staged=False)
    if spec_errs or spec is None:
        return VisualCheckReport(apps=(), errors=tuple(spec_errs))

    valid_sizes = frozenset(item.token_id for item in spec.sizes)
    css_files = _collect_extension_css_files(root)
    parsed_css_files: list[dict[str, Any]] = []
    if css_files:
        script_path = Path(__file__).resolve().parents[2] / CSS_PARSER_SCRIPT_REL
        parsed_payload, css_err = invoke_postcss_parser(root, css_files, script_path)
        if css_err is not None or parsed_payload is None:
            return VisualCheckReport(apps=(), errors=(css_err or "STYLE-01: CSS AST parse failed",))
        parsed_css_files = list(parsed_payload.get("files", []))

    summaries: list[AppVisualSummary] = []
    all_errors: list[str] = []
    for app in apps:
        summary, formatted = _evaluate_app(root, app, spec, valid_sizes, css_files, parsed_css_files)
        summaries.append(summary)
        all_errors.extend(formatted)
    return VisualCheckReport(apps=tuple(summaries), errors=tuple(all_errors))


def run_visual_check_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo visual-check` from CLI arguments."""
    apps = tuple(args.app) if args.app else ("ios", "macos")
    report = run_visual_check(root, apps=apps)
    if not report.ok:
        for err in report.errors:
            print(err, file=sys.stderr)
        return 1
    parts = [
        f"{item.app}: {len(item.sizes_used)}/{MAX_TYPOGRAPHY_SIZES} sizes "
        f"({', '.join(item.sizes_used) or 'none'}; swift={item.swift_files}, css={item.css_files})"
        for item in report.apps
    ]
    print(f"STYLE-01: visual-check OK ({'; '.join(parts)})")
    return 0
