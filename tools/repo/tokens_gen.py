"""Deterministic shared typography token generator and GEN-01 checker (Task P11)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .git_ops import read_staged_blobs_batch
from .ownership import REGISTRY_FILENAME, load_module_registry

TOKENS_SOURCE_REL = "shared/tokens/tokens.json"
SWIFT_TOKENS_REL = "shared/tokens/swift/Sources/UnpolarTokens.swift"
CSS_TOKENS_REL = "shared/tokens/css/tokens.css"

MAX_TYPOGRAPHY_SIZES = 3

IDENT_RE = re.compile(r"^[a-z][a-z0-9]*$")
REM_VALUE_RE = re.compile(r"^(?:0|[1-9]\d*)(?:\.\d+)?rem$")
FORBIDDEN_FONT_STACK_RE = re.compile(r"[;{}\r\n]|/\*|\*/")
SWIFT_RESERVED_KEYWORDS: frozenset[str] = frozenset(
    {
        "any",
        "as",
        "associatedtype",
        "break",
        "case",
        "catch",
        "class",
        "continue",
        "default",
        "defer",
        "deinit",
        "do",
        "else",
        "enum",
        "extension",
        "fallthrough",
        "false",
        "fileprivate",
        "for",
        "func",
        "guard",
        "if",
        "import",
        "in",
        "init",
        "inout",
        "internal",
        "is",
        "let",
        "nil",
        "open",
        "operator",
        "precedencegroup",
        "private",
        "protocol",
        "public",
        "repeat",
        "rethrows",
        "return",
        "self",
        "static",
        "struct",
        "subscript",
        "super",
        "switch",
        "throw",
        "throws",
        "true",
        "try",
        "typealias",
        "var",
        "where",
        "while",
    }
)

ALLOWED_SWIFT_TEXT_STYLES: frozenset[str] = frozenset(
    {
        "largeTitle",
        "title",
        "title2",
        "title3",
        "headline",
        "subheadline",
        "body",
        "callout",
        "footnote",
        "caption",
        "caption2",
    }
)


@dataclass(frozen=True)
class TypographySizeToken:
    """One validated base typography size bound to a platform text style and CSS rem unit."""

    token_id: str
    css_var: str
    css_rem: str
    swift_text_style: str


@dataclass(frozen=True)
class TokenSpec:
    """Validated single typography source of truth parsed from shared/tokens/tokens.json."""

    font_css_var: str
    font_stack: str
    sizes: tuple[TypographySizeToken, ...]


def _read_text(root: Path, rel_path: str, *, staged: bool) -> str | None:
    if staged:
        raw = read_staged_blobs_batch(root, [rel_path]).get(rel_path)
        return raw.decode("utf-8", errors="replace") if raw is not None else None
    path = root / rel_path
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None


def _parse_sizes(raw_typo: Any, label: str) -> tuple[tuple[TypographySizeToken, ...], list[str]]:
    if not isinstance(raw_typo, dict):
        return (), [f"GEN-01: {label}: missing 'typography' object"]
    raw_sizes = raw_typo.get("sizes")
    if not isinstance(raw_sizes, list) or not raw_sizes:
        return (), [f"GEN-01: {label}: typography.sizes must be a non-empty array"]
    errors: list[str] = []
    sizes: list[TypographySizeToken] = []
    seen_ids: set[str] = set()
    seen_rems: set[float] = set()
    seen_styles: set[str] = set()
    for idx, item in enumerate(raw_sizes):
        if not isinstance(item, dict):
            errors.append(f"GEN-01: {label}: typography.sizes[{idx}] must be an object")
            continue
        tid = str(item.get("id", "")).strip()
        css_rem = str(item.get("css_rem", "")).strip()
        style = str(item.get("swift_text_style", "")).strip()
        if not IDENT_RE.match(tid):
            errors.append(f"GEN-01: {label}: typography.sizes[{idx}].id '{tid}' must match [a-z][a-z0-9]*")
        elif tid in SWIFT_RESERVED_KEYWORDS:
            errors.append(f"GEN-01: {label}: typography.sizes[{idx}].id '{tid}' is a reserved Swift keyword")
        elif tid in seen_ids:
            errors.append(f"GEN-01: {label}: duplicate typography size id '{tid}'")
        seen_ids.add(tid)
        if not REM_VALUE_RE.match(css_rem) or float(css_rem[:-3]) <= 0:
            errors.append(f"GEN-01: {label}: size '{tid}' css_rem '{css_rem}' must be a positive rem value")
        else:
            rem_val = float(css_rem[:-3])
            if rem_val in seen_rems:
                errors.append(f"GEN-01: {label}: size '{tid}' duplicates css_rem '{css_rem}'")
            seen_rems.add(rem_val)
        if style not in ALLOWED_SWIFT_TEXT_STYLES:
            errors.append(f"GEN-01: {label}: size '{tid}' swift_text_style '{style}' is not a valid Font.TextStyle")
        else:
            if style in seen_styles:
                errors.append(f"GEN-01: {label}: size '{tid}' duplicates swift_text_style '{style}'")
            seen_styles.add(style)
        if not errors:
            sizes.append(TypographySizeToken(tid, f"--size-{tid}", css_rem, style))
    return tuple(sizes), errors


def load_token_spec(root: Path, *, staged: bool = False) -> tuple[TokenSpec | None, list[str]]:
    """Load and validate shared/tokens/tokens.json."""
    text = _read_text(root, TOKENS_SOURCE_REL, staged=staged)
    if text is None:
        return None, [f"GEN-01: missing token source '{TOKENS_SOURCE_REL}'"]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [f"GEN-01: {TOKENS_SOURCE_REL}: invalid JSON ({exc})"]
    if not isinstance(data, dict) or data.get("schema") != 1:
        return None, [f"GEN-01: {TOKENS_SOURCE_REL}: must be a JSON object with schema=1"]

    errors: list[str] = []
    font_obj = data.get("font")
    font_stack = str(font_obj.get("stack", "")).strip() if isinstance(font_obj, dict) else ""
    if not font_stack or FORBIDDEN_FONT_STACK_RE.search(font_stack):
        errors.append(f"GEN-01: {TOKENS_SOURCE_REL}: font.stack must be non-empty and free of CSS delimiters")

    sizes, size_errs = _parse_sizes(data.get("typography"), TOKENS_SOURCE_REL)
    errors.extend(size_errs)
    if errors:
        return None, errors
    return TokenSpec("--font", font_stack, sizes), []


def render_swift_tokens(spec: TokenSpec) -> str:
    """Render deterministic Swift 6 strict-concurrency typography tokens for SwiftUI."""
    lines: list[str] = [
        "// Generated from shared/tokens/tokens.json by `tools/repo gen-tokens` (GEN-01). Do not edit by hand.",
        "",
        "import SwiftUI",
        "",
        "/// Shared base typography sizes bound to platform Dynamic Type and system text styles (STYLE-01, P11).",
        "public enum UnpolarTextSize: CaseIterable, Sendable {",
    ]
    for item in spec.sizes:
        lines.append(f"    case {item.token_id}")
    lines.extend(["", "    public var textStyle: Font.TextStyle {", "        switch self {"])
    for item in spec.sizes:
        lines.append(f"        case .{item.token_id}: return .{item.swift_text_style}")
    lines.extend(
        [
            "        }",
            "    }",
            "",
            "    public var font: Font {",
            "        Font.system(textStyle)",
            "    }",
            "}",
            "",
            "extension View {",
            "    /// Apply a shared unpolar typography token bound to the native platform text style.",
            "    public func unpolarFont(_ size: UnpolarTextSize) -> some View {",
            "        font(size.font)",
            "    }",
            "}",
            "",
        ]
    )
    return "\n".join(lines)


def render_css_tokens(spec: TokenSpec) -> str:
    """Render deterministic CSS custom properties matching Prettier formatting and STYLE-01."""
    lines: list[str] = [
        "/* Generated from shared/tokens/tokens.json by `tools/repo gen-tokens` (GEN-01). Do not edit by hand. */",
        ":root {",
        f"  {spec.font_css_var}: {spec.font_stack};",
    ]
    for item in spec.sizes:
        lines.append(f"  {item.css_var}: {item.css_rem};")
    lines.extend(["}", ""])
    return "\n".join(lines)


def render_all_token_outputs(spec: TokenSpec) -> dict[str, str]:
    """Return mapping of repo-relative generated file paths to their deterministic contents."""
    return {
        SWIFT_TOKENS_REL: render_swift_tokens(spec),
        CSS_TOKENS_REL: render_css_tokens(spec),
    }


def write_generated_tokens(root: Path) -> tuple[list[str], list[str]]:
    """Generate and write Swift and CSS token files from shared/tokens/tokens.json."""
    spec, errors = load_token_spec(root, staged=False)
    if errors or spec is None:
        return [], errors
    outputs = render_all_token_outputs(spec)
    symlink_errors = [
        f"GEN-01: {rel_path}: target must be a regular file, not a symlink"
        for rel_path in outputs
        if (root / rel_path).is_symlink()
    ]
    if symlink_errors:
        return [], symlink_errors
    written: list[str] = []
    for rel_path, content in outputs.items():
        dst = root / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(content, encoding="utf-8")
        written.append(rel_path)
    return written, []


def _tokens_module_declared(root: Path, *, staged: bool) -> bool:
    if not staged and not (root / REGISTRY_FILENAME).is_file():
        return False
    registry, errs = load_module_registry(root, staged=staged, check_deps=False)
    if errs or registry is None:
        return True
    return any(mod.id == "tokens" for mod in registry.modules)


def check_generated_tokens(root: Path, *, staged: bool = False) -> tuple[list[str], dict[str, int]]:
    """Verify generated Swift and CSS token files match shared/tokens/tokens.json (GEN-01)."""
    if _read_text(root, TOKENS_SOURCE_REL, staged=staged) is None and not _tokens_module_declared(root, staged=staged):
        return [], {"sizes": 0, "files": 0}
    spec, errors = load_token_spec(root, staged=staged)
    if errors or spec is None:
        return errors, {}
    expected = render_all_token_outputs(spec)
    drift_errors: list[str] = []
    for rel_path, expected_text in expected.items():
        actual = _read_text(root, rel_path, staged=staged)
        if actual is None:
            drift_errors.append(f"GEN-01: {rel_path}: missing generated token file; run 'make gen-tokens'")
        elif actual != expected_text:
            drift_errors.append(
                f"GEN-01: {rel_path}: hand-edited or stale generated token file differs from '{TOKENS_SOURCE_REL}'; "
                "run 'make gen-tokens'"
            )
    return drift_errors, {"sizes": len(spec.sizes), "files": len(expected)}


def configure_gen_tokens_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo gen-tokens`."""
    parser.add_argument("--check", action="store_true", help="Verify generated token files without writing")
    parser.add_argument("--staged", action="store_true", help="Read token source and outputs from git index")


def run_gen_tokens_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo gen-tokens` from CLI arguments."""
    if args.check:
        errors, stats = check_generated_tokens(root, staged=args.staged)
        if errors:
            for err in errors:
                print(err, file=sys.stderr)
            return 1
        print(f"GEN-01: tokens OK (sizes={stats['sizes']}, files={stats['files']})")
        return 0
    written, errors = write_generated_tokens(root)
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    print(f"GEN-01: tokens generated ({', '.join(written)})")
    return 0
