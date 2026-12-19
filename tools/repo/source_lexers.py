"""Shared fail-closed source lexers (Python, Swift, TS/JS) and .gitattributes classifier (Task 010)."""

from __future__ import annotations

import ast
import io
import tokenize
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .git_ops import match_glob, normalize_rel_path, read_staged_blobs_batch

GITATTRIBUTES_FILENAME = ".gitattributes"


@dataclass(frozen=True)
class GitAttributeRule:
    """Single parsed .gitattributes pattern and its linguist vendored/generated flags."""

    pattern: str
    vendored: bool | None
    generated: bool | None


@dataclass(frozen=True)
class LexedSource:
    """Result of lexing a source file into stripped code, comments, and any syntax error."""

    code: str
    code_with_strings: str
    comments: tuple[tuple[int, str], ...]
    syntax_error: str | None


@dataclass(frozen=True)
class ParsedPythonSource:
    """Result of parsing and tokenizing one Python file fail-closed."""

    tree: ast.Module | None
    comments: tuple[tuple[int, str], ...]
    syntax_error: str | None


def _parse_attr_token(token: str) -> tuple[str, bool] | None:
    if token.startswith("-"):
        return token[1:], False
    if token.startswith("!"):
        return token[1:], False
    if "=" in token:
        key, raw_val = token.split("=", 1)
        val_lower = raw_val.strip().lower()
        if val_lower in ("true", "1", "yes"):
            return key.strip(), True
        if val_lower in ("false", "0", "no"):
            return key.strip(), False
        return None
    return token, True


def parse_gitattributes(text: str) -> tuple[GitAttributeRule, ...]:
    """Parse linguist-vendored and linguist-generated entries from .gitattributes."""
    rules: list[GitAttributeRule] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        if len(parts) < 2:
            continue
        pattern = parts[0]
        vendored: bool | None = None
        generated: bool | None = None
        for token in parts[1:]:
            parsed = _parse_attr_token(token)
            if parsed is None:
                continue
            attr_name, attr_val = parsed
            if attr_name == "linguist-vendored":
                vendored = attr_val
            elif attr_name == "linguist-generated":
                generated = attr_val
        if vendored is not None or generated is not None:
            rules.append(GitAttributeRule(pattern=pattern, vendored=vendored, generated=generated))
    return tuple(rules)


def load_gitattributes(root: Path, *, staged: bool = False) -> tuple[GitAttributeRule, ...]:
    """Load linguist classification rules from root .gitattributes (worktree or staged index)."""
    if staged:
        raw = read_staged_blobs_batch(root, [GITATTRIBUTES_FILENAME]).get(GITATTRIBUTES_FILENAME)
        if raw is None:
            return ()
        return parse_gitattributes(raw.decode("utf-8", errors="replace"))
    attr_path = root / GITATTRIBUTES_FILENAME
    if not attr_path.is_file():
        return ()
    return parse_gitattributes(attr_path.read_text(encoding="utf-8", errors="replace"))


def _matches_gitattr_pattern(rel_path: str, pattern: str) -> bool:
    norm = normalize_rel_path(rel_path)
    anchored = pattern.startswith("/")
    cleaned = pattern.lstrip("/")
    if not cleaned:
        return False
    if "/" not in cleaned and not anchored:
        name = PurePosixPath(norm).name
        return match_glob(name, cleaned) or match_glob(norm, f"**/{cleaned}")
    if cleaned.endswith("/"):
        return match_glob(norm, f"{cleaned}**")
    return match_glob(norm, cleaned)


def classify_gitattributes(rel_path: str, rules: tuple[GitAttributeRule, ...]) -> tuple[bool, bool]:
    """Return (is_vendored, is_generated) using gitattributes last-match-wins semantics."""
    vendored = False
    generated = False
    for rule in rules:
        if not _matches_gitattr_pattern(rel_path, rule.pattern):
            continue
        if rule.vendored is not None:
            vendored = rule.vendored
        if rule.generated is not None:
            generated = rule.generated
    return vendored, generated


def is_vendored_or_generated(rel_path: str, rules: tuple[GitAttributeRule, ...]) -> bool:
    """Return True when rel_path is classified linguist-vendored or linguist-generated."""
    vendored, generated = classify_gitattributes(rel_path, rules)
    return vendored or generated


def parse_python_source(rel_path: str, text: str) -> ParsedPythonSource:
    """Parse Python AST and tokenize comments fail-closed (never skips malformed files)."""
    try:
        tree = ast.parse(text, filename=rel_path)
    except SyntaxError as exc:
        line_info = f":{exc.lineno}" if exc.lineno else ""
        return ParsedPythonSource(
            tree=None,
            comments=(),
            syntax_error=f"syntax error at {rel_path}{line_info}: {exc.msg}",
        )

    comments: list[tuple[int, str]] = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                comments.append((tok.start[0], tok.string))
    except (tokenize.TokenError, IndentationError) as exc:
        return ParsedPythonSource(
            tree=None,
            comments=tuple(comments),
            syntax_error=f"token error in {rel_path}: {exc}",
        )
    return ParsedPythonSource(tree=tree, comments=tuple(comments), syntax_error=None)


def _check_balanced_delimiters(code: str) -> str | None:
    pairs = {"(": ")", "[": "]", "{": "}"}
    closers = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int]] = []
    lineno = 1
    for ch in code:
        if ch == "\n":
            lineno += 1
            continue
        if ch in pairs:
            stack.append((ch, lineno))
        elif ch in closers:
            if not stack or stack[-1][0] != closers[ch]:
                return f"unmatched closing '{ch}' at line {lineno}"
            stack.pop()
    if stack:
        open_ch, open_line = stack[-1]
        return f"unclosed '{open_ch}' opened at line {open_line}"
    return None


def _match_swift_string_open(text: str, pos: int) -> tuple[int, str, int] | None:
    n = len(text)
    hashes = 0
    while pos + hashes < n and text[pos + hashes] == "#":
        hashes += 1
    qpos = pos + hashes
    if text.startswith('"""', qpos):
        return hashes + 3, '"""', hashes
    if qpos < n and text[qpos] == '"':
        return hashes + 1, '"', hashes
    return None


def _match_swift_extended_regex(text: str, pos: int) -> int | None:
    n = len(text)
    hashes = 0
    while pos + hashes < n and text[pos + hashes] == "#":
        hashes += 1
    if hashes > 0 and pos + hashes < n and text[pos + hashes] == "/":
        return hashes
    return None


@dataclass
class _SwiftStrState:
    delim: str
    hashes: int
    interp_depth: int = 0


def _consume_swift_string_step(
    text: str,
    idx: int,
    stack: list[_SwiftStrState],
    out: list[str],
    lineno: int,
) -> tuple[int, int, str | None]:
    frame = stack[-1]
    interp_open = "\\" + ("#" * frame.hashes) + "("
    escape_prefix = "\\" + ("#" * frame.hashes)
    close_tok = frame.delim + ("#" * frame.hashes)
    if text[idx] == "\n" and frame.delim == '"':
        return idx, lineno, f"unclosed string literal at line {lineno}"
    if text.startswith(interp_open, idx):
        out.append(" " * len(interp_open))
        frame.interp_depth = 1
        return idx + len(interp_open), lineno, None
    if text.startswith(escape_prefix, idx) and idx + len(escape_prefix) < len(text):
        step = len(escape_prefix) + 1
        chunk = text[idx : idx + step]
        out.extend("\n" if c == "\n" else " " for c in chunk)
        return idx + step, lineno + chunk.count("\n"), None
    if text.startswith(close_tok, idx):
        out.append(" " * len(close_tok))
        stack.pop()
        return idx + len(close_tok), lineno, None
    ch = text[idx]
    out.append("\n" if ch == "\n" else " ")
    return idx + 1, lineno + (1 if ch == "\n" else 0), None


def _consume_swift_block_comment(
    text: str,
    start: int,
    lineno: int,
    out: list[str],
) -> tuple[int, int, str, str | None]:
    idx = start + 2
    depth = 1
    n = len(text)
    out.append("  ")
    cur_line = lineno
    while idx < n and depth > 0:
        ch = text[idx]
        nxt = text[idx + 1] if idx + 1 < n else ""
        if ch == "/" and nxt == "*":
            depth += 1
            out.append("  ")
            idx += 2
        elif ch == "*" and nxt == "/":
            depth -= 1
            out.append("  ")
            idx += 2
        else:
            out.append("\n" if ch == "\n" else " ")
            if ch == "\n":
                cur_line += 1
            idx += 1
    comment_text = text[start:idx]
    if depth > 0:
        return idx, cur_line, comment_text, f"unclosed block comment at line {lineno}"
    return idx, cur_line, comment_text, None


def _strip_comment_spans(text: str, spans: list[tuple[int, int]]) -> str:
    if not spans:
        return text
    parts: list[str] = []
    pos = 0
    for start, end in spans:
        parts.append(text[pos:start])
        chunk = text[start:end]
        parts.append("".join("\n" if ch == "\n" else " " for ch in chunk))
        pos = end
    parts.append(text[pos:])
    return "".join(parts)


def lex_swift(text: str) -> LexedSource:
    """Lex Swift source into stripped code and extracted comments, failing closed on syntax errors."""
    out: list[str] = []
    comments: list[tuple[int, str]] = []
    comment_spans: list[tuple[int, int]] = []
    stack: list[_SwiftStrState] = []
    idx = 0
    lineno = 1
    n = len(text)

    while idx < n:
        if stack and stack[-1].interp_depth == 0:
            idx, lineno, err = _consume_swift_string_step(text, idx, stack, out, lineno)
            if err is not None:
                return LexedSource("".join(out), _strip_comment_spans(text, comment_spans), tuple(comments), err)
            continue

        ch = text[idx]
        nxt = text[idx + 1] if idx + 1 < n else ""
        if ch == "/" and nxt == "/":
            start = idx
            while idx < n and text[idx] != "\n":
                out.append(" ")
                idx += 1
            comments.append((lineno, text[start:idx]))
            comment_spans.append((start, idx))
            continue
        if ch == "/" and nxt == "*":
            start = idx
            start_line = lineno
            idx, lineno, comment_text, err = _consume_swift_block_comment(text, idx, lineno, out)
            comments.append((start_line, comment_text))
            comment_spans.append((start, idx))
            if err is not None:
                return LexedSource("".join(out), _strip_comment_spans(text, comment_spans), tuple(comments), err)
            continue
        regex_hashes = _match_swift_extended_regex(text, idx)
        if regex_hashes is not None:
            close_tok = "/" + ("#" * regex_hashes)
            end = text.find(close_tok, idx + regex_hashes + 1)
            if end == -1:
                return LexedSource(
                    "".join(out),
                    _strip_comment_spans(text, comment_spans),
                    tuple(comments),
                    f"unclosed extended regex literal at line {lineno}",
                )
            chunk = text[idx : end + len(close_tok)]
            out.extend("\n" if c == "\n" else " " for c in chunk)
            lineno += chunk.count("\n")
            idx = end + len(close_tok)
            continue
        opened = _match_swift_string_open(text, idx)
        if opened is not None:
            consumed, delim, hashes = opened
            out.append(" " * consumed)
            stack.append(_SwiftStrState(delim=delim, hashes=hashes))
            idx += consumed
            continue
        if stack and ch == "(":
            stack[-1].interp_depth += 1
        elif stack and ch == ")":
            stack[-1].interp_depth -= 1
            if stack[-1].interp_depth == 0:
                out.append(" ")
                idx += 1
                continue
        out.append(ch)
        if ch == "\n":
            lineno += 1
        idx += 1

    code_with_strings = _strip_comment_spans(text, comment_spans)
    if stack:
        return LexedSource(
            "".join(out), code_with_strings, tuple(comments), f"unclosed string literal at line {lineno}"
        )
    code = "".join(out)
    return LexedSource(code, code_with_strings, tuple(comments), _check_balanced_delimiters(code))


_JS_REGEX_PREFIX_KEYWORDS = frozenset(
    {
        "return",
        "case",
        "throw",
        "in",
        "of",
        "typeof",
        "void",
        "delete",
        "new",
        "yield",
        "await",
        "else",
        "do",
        "instanceof",
        "extends",
    }
)
_JS_REGEX_PREFIX_CHARS = frozenset("([{,;:=!&|^~+-*%<>?")


def _consume_quoted_js_string(
    text: str,
    start: int,
    quote: str,
    lineno: int,
    out: list[str],
) -> tuple[int, int, str | None]:
    idx = start + 1
    cur_line = lineno
    out.append(quote)
    n = len(text)
    while idx < n:
        ch = text[idx]
        if ch == "\\" and idx + 1 < n:
            if text[idx + 1] == "\n":
                out.append(" \n")
                cur_line += 1
            else:
                out.append("  ")
            idx += 2
            continue
        if ch == "\n":
            return idx, cur_line, f"unclosed string literal at line {cur_line}"
        if ch == quote:
            out.append(quote)
            return idx + 1, cur_line, None
        out.append(" ")
        idx += 1
    return idx, cur_line, f"unclosed string literal at line {cur_line}"


def _consume_js_regex(
    text: str,
    start: int,
    lineno: int,
    out: list[str],
) -> tuple[int, str | None]:
    idx = start + 1
    out.append("/")
    in_class = False
    n = len(text)
    while idx < n:
        ch = text[idx]
        if ch == "\\" and idx + 1 < n:
            if text[idx + 1] == "\n":
                return idx, f"unclosed regex literal at line {lineno}"
            out.append("  ")
            idx += 2
            continue
        if ch == "\n":
            return idx, f"unclosed regex literal at line {lineno}"
        if ch == "[":
            in_class = True
            out.append(" ")
            idx += 1
            continue
        if ch == "]" and in_class:
            in_class = False
            out.append(" ")
            idx += 1
            continue
        if ch == "/" and not in_class:
            out.append("/")
            idx += 1
            while idx < n and text[idx].isalpha():
                out.append(text[idx])
                idx += 1
            return idx, None
        out.append(" ")
        idx += 1
    return idx, f"unclosed regex literal at line {lineno}"


def _consume_js_template_chunk(
    text: str,
    start: int,
    lineno: int,
    out: list[str],
) -> tuple[int, int, bool, str | None]:
    idx = start
    cur_line = lineno
    n = len(text)
    while idx < n:
        ch = text[idx]
        nxt = text[idx + 1] if idx + 1 < n else ""
        if ch == "\\" and idx + 1 < n:
            out.append(" \n" if nxt == "\n" else "  ")
            if nxt == "\n":
                cur_line += 1
            idx += 2
            continue
        if ch == "$" and nxt == "{":
            out.append("  ")
            return idx + 2, cur_line, True, None
        if ch == "`":
            out.append("`")
            return idx + 1, cur_line, False, None
        out.append("\n" if ch == "\n" else " ")
        if ch == "\n":
            cur_line += 1
        idx += 1
    return idx, cur_line, False, f"unclosed template literal at line {lineno}"


_JS_CTRL_PAREN_KEYWORDS = frozenset({"if", "while", "for", "with"})
_JS_EXPR_BRACE_PREFIX_CHARS = frozenset("([,:=!&|^~+-*%<>?")


def lex_ts_js(text: str) -> LexedSource:
    """Lex TypeScript/JavaScript into stripped code and comments, failing closed on syntax errors."""
    out: list[str] = []
    comments: list[tuple[int, str]] = []
    comment_spans: list[tuple[int, int]] = []
    template_braces: list[int] = []
    paren_is_ctrl: list[bool] = []
    brace_is_expr: list[bool] = []
    can_start_regex = True
    prev_tok = "other"
    idx = 0
    lineno = 1
    n = len(text)

    def _fail(err: str) -> LexedSource:
        return LexedSource("".join(out), _strip_comment_spans(text, comment_spans), tuple(comments), err)

    while idx < n:
        ch = text[idx]
        nxt = text[idx + 1] if idx + 1 < n else ""
        if ch == "/" and nxt == "/":
            start = idx
            while idx < n and text[idx] != "\n":
                out.append(" ")
                idx += 1
            comments.append((lineno, text[start:idx]))
            comment_spans.append((start, idx))
            continue
        if ch == "/" and nxt == "*":
            start = idx
            end = text.find("*/", idx + 2)
            if end == -1:
                comments.append((lineno, text[idx:]))
                comment_spans.append((start, n))
                return _fail(f"unclosed block comment at line {lineno}")
            chunk = text[idx : end + 2]
            comments.append((lineno, chunk))
            comment_spans.append((start, end + 2))
            out.extend("\n" if c == "\n" else " " for c in chunk)
            lineno += chunk.count("\n")
            idx = end + 2
            continue
        if ch == "<" and nxt == "/":
            out.append("</")
            can_start_regex = False
            prev_tok = "other"
            idx += 2
            continue
        if ch in ("+", "-") and nxt == ch:
            out.append(ch + nxt)
            if prev_tok == "value":
                can_start_regex = False
                prev_tok = "value"
            else:
                can_start_regex = True
                prev_tok = "expr_start"
            idx += 2
            continue
        if ch == "=" and nxt == ">":
            out.append("=>")
            can_start_regex = True
            prev_tok = "other"
            idx += 2
            continue
        if ch == "/" and can_start_regex and nxt != ">":
            idx, err = _consume_js_regex(text, idx, lineno, out)
            if err is not None:
                return _fail(err)
            can_start_regex = False
            prev_tok = "value"
            continue
        if ch in ('"', "'"):
            idx, lineno, err = _consume_quoted_js_string(text, idx, ch, lineno, out)
            if err is not None:
                return _fail(err)
            can_start_regex = False
            prev_tok = "value"
            continue
        if ch == "`":
            out.append("`")
            idx, lineno, entered_expr, err = _consume_js_template_chunk(text, idx + 1, lineno, out)
            if err is not None:
                return _fail(err)
            if entered_expr:
                template_braces.append(0)
                can_start_regex = True
                prev_tok = "expr_start"
            else:
                can_start_regex = False
                prev_tok = "value"
            continue
        if ch == "{":
            if template_braces:
                template_braces[-1] += 1
            brace_is_expr.append(prev_tok == "expr_start")
            out.append(ch)
            can_start_regex = True
            prev_tok = "other"
            idx += 1
            continue
        if ch == "}":
            if template_braces and template_braces[-1] == 0:
                template_braces.pop()
                out.append(" ")
                idx, lineno, entered_expr, err = _consume_js_template_chunk(text, idx + 1, lineno, out)
                if err is not None:
                    return _fail(err)
                if entered_expr:
                    template_braces.append(0)
                    can_start_regex = True
                    prev_tok = "expr_start"
                else:
                    can_start_regex = False
                    prev_tok = "value"
                continue
            if template_braces:
                template_braces[-1] -= 1
            is_expr = brace_is_expr.pop() if brace_is_expr else False
            out.append(ch)
            can_start_regex = not is_expr
            prev_tok = "value" if is_expr else "other"
            idx += 1
            continue
        if ch == "(":
            paren_is_ctrl.append(prev_tok == "ctrl_kw")
            out.append(ch)
            can_start_regex = True
            prev_tok = "expr_start"
            idx += 1
            continue
        if ch == ")":
            is_ctrl = paren_is_ctrl.pop() if paren_is_ctrl else False
            out.append(ch)
            can_start_regex = is_ctrl
            prev_tok = "other" if is_ctrl else "value"
            idx += 1
            continue
        if ch.isalpha() or ch in ("_", "$"):
            start = idx
            while idx < n and (text[idx].isalnum() or text[idx] in ("_", "$")):
                idx += 1
            word = text[start:idx]
            out.append(word)
            if prev_tok == "dot":
                can_start_regex = False
                prev_tok = "value"
            elif word in _JS_CTRL_PAREN_KEYWORDS:
                can_start_regex = False
                prev_tok = "ctrl_kw"
            elif word in _JS_REGEX_PREFIX_KEYWORDS:
                can_start_regex = True
                prev_tok = "expr_start"
            else:
                can_start_regex = False
                prev_tok = "value"
            continue
        out.append(ch)
        if ch == "\n":
            lineno += 1
        elif not ch.isspace():
            if ch == ".":
                can_start_regex = False
                prev_tok = "dot"
            elif ch == "]" or ch.isdigit():
                can_start_regex = False
                prev_tok = "value"
            elif ch in _JS_REGEX_PREFIX_CHARS:
                can_start_regex = True
                prev_tok = "expr_start" if ch in _JS_EXPR_BRACE_PREFIX_CHARS else "other"
            else:
                can_start_regex = False
                prev_tok = "other"
        idx += 1

    if template_braces:
        return _fail(f"unclosed template literal at line {lineno}")
    code = "".join(out)
    code_with_strings = _strip_comment_spans(text, comment_spans)
    return LexedSource(code, code_with_strings, tuple(comments), _check_balanced_delimiters(code))
