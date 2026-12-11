"""Shared Markdown link/code stripping and POSIX relative path resolution."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FORBIDDEN_LINK_RE = re.compile(r"^(file://|/Users/|/home/)")
EXTERNAL_LINK_RE = re.compile(r"^(https?://|mailto:|conversation://|<https?://)")
FENCE_START_RE = re.compile(r"^(```+|~~~+)")


def strip_markdown_code(text: str, *, strip_inline: bool) -> list[str]:
    """Blank out fenced code blocks (and optionally inline code spans), preserving line numbers."""
    out: list[str] = []
    in_fence = False
    fence_char = ""
    for line in text.splitlines():
        stripped = line.lstrip()
        fence = FENCE_START_RE.match(stripped)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence, fence_char = True, marker[0]
            elif stripped.startswith(fence_char * 3):
                in_fence, fence_char = False, ""
            out.append("")
            continue
        if in_fence:
            out.append("")
            continue
        out.append(re.sub(r"`[^`]*`", "", line) if strip_inline else line)
    return out


def resolve_relative_posix(base_dir: PurePosixPath, target: str) -> PurePosixPath | None:
    """Resolve target relative to base_dir without escaping above the root."""
    parts: list[str] = []
    for part in (*base_dir.parts, *PurePosixPath(target).parts):
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(part)
    return PurePosixPath(*parts) if parts else PurePosixPath(".")
