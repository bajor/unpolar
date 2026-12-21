"""Tree-sitter Swift AST scanner for STYLE-01 `make visual-check` (Task P11)."""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass
from pathlib import Path

import tree_sitter
import tree_sitter_swift

from .tokens_gen import TOKENS_SOURCE_REL
from .visual_check_types import SizeUsage, VisualViolation

FONT_MODULE_PREFIXES: tuple[str, ...] = ("SwiftUI.", "UIKit.", "AppKit.")
FONT_TYPE_NAMES: frozenset[str] = frozenset({"Font", "UIFont", "NSFont"})
UIKIT_APPKIT_TEXT_VIEW_TYPES: frozenset[str] = frozenset(
    {"UILabel", "UITextView", "UITextField", "NSTextField", "NSTextView"}
)
FONT_CONSTRUCTOR_MEMBERS: frozenset[str] = frozenset(
    {
        "system",
        "custom",
        "systemFont",
        "boldSystemFont",
        "italicSystemFont",
        "monospacedSystemFont",
        "monospacedDigitSystemFont",
        "preferredFont",
        "init",
    }
)
FIXED_SIZE_ARG_LABELS: frozenset[str] = frozenset({"size", "fixedSize", "ofSize"})
FONT_SIZE_OR_STYLE_ARG_LABELS: frozenset[str] = frozenset({"size", "fixedSize", "ofSize", "forTextStyle"})
FORBIDDEN_ENV_SCALING_KEYPATHS: tuple[str, ...] = (r"\.dynamicTypeSize", r"\.sizeCategory", r"\.controlSize")
NOOP_DYNAMIC_TYPE_RANGE_RE = re.compile(
    r"^(?:(?:DynamicTypeSize)?\.xSmall\.\.\.(?:(?:DynamicTypeSize)?\.accessibility5)?"
    r"|\.\.\.(?:DynamicTypeSize)?\.accessibility5)$"
)

FORBIDDEN_ASSIGNMENTS: dict[str, tuple[str, str | None]] = {
    "fontSize": ("sets a fixed font size bypassing shared typography tokens", "fixed:fontSize={val}"),
    "maximumContentSizeCategory": ("pins or lowers Dynamic Type scaling", None),
    "minimumContentSizeCategory": ("pins or lowers Dynamic Type scaling", None),
    "preferredContentSizeCategory": ("pins or lowers Dynamic Type scaling", None),
    "controlSize": ("changes control text size outside shared typography tokens", "controlSize:{val}"),
}
FORBIDDEN_SCALING_MODIFIERS: dict[str, tuple[str, bool]] = {
    "minimumScaleFactor": ("lowers accessibility text scaling to fit a layout", False),
    "textScale": ("derives a non-token text size", True),
    "controlSize": ("changes control text size outside shared typography tokens", True),
    "fontDesign": ("changes font design outside shared typography tokens", True),
    "monospaced": ("changes font family to monospace outside shared typography tokens", True),
    "fontWidth": ("changes font width outside shared typography tokens", True),
}


@dataclass
class _SwiftFileCtx:
    app: str
    rel_path: str
    source: bytes
    valid_sizes: frozenset[str]
    usages: list[SizeUsage]
    violations: list[VisualViolation]


@functools.lru_cache(maxsize=1)
def _swift_language() -> tree_sitter.Language:
    return tree_sitter.Language(tree_sitter_swift.language())


def _node_text(node: tree_sitter.Node, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _iter_tree(root_node: tree_sitter.Node) -> list[tree_sitter.Node]:
    nodes: list[tree_sitter.Node] = []
    stack = [root_node]
    while stack:
        cur = stack.pop()
        nodes.append(cur)
        stack.extend(reversed(cur.children))
    return nodes


def _call_callee_parts(call_node: tree_sitter.Node, source: bytes) -> tuple[str | None, str, int, bool]:
    callee = call_node.children[0]
    full_text = _node_text(callee, source).strip()
    if callee.type == "navigation_expression":
        suffixes = [c for c in callee.children if c.type == "navigation_suffix"]
        if suffixes:
            ident = next((c for c in suffixes[-1].children if c.type == "simple_identifier"), None)
            if ident is not None:
                return _node_text(ident, source).strip(), full_text, ident.start_point.row + 1, False
    if callee.type == "prefix_expression" and full_text.startswith("."):
        target = callee.child_by_field_name("target") or next(
            (c for c in callee.children if c.type == "simple_identifier"), None
        )
        if target is not None and target.type == "simple_identifier":
            return _node_text(target, source).strip(), full_text, target.start_point.row + 1, True
    if callee.type == "simple_identifier":
        return full_text, full_text, callee.start_point.row + 1, False
    return None, full_text, call_node.start_point.row + 1, False


def _call_value_arguments(call_node: tree_sitter.Node) -> list[tree_sitter.Node]:
    suffix = next((c for c in call_node.children if c.type == "call_suffix"), None)
    val_args = next((c for c in suffix.children if c.type == "value_arguments"), None) if suffix else None
    return [c for c in val_args.children if c.type == "value_argument"] if val_args else []


def _value_arg_expr(arg_node: tree_sitter.Node) -> tree_sitter.Node | None:
    expr = arg_node.child_by_field_name("value")
    if expr is not None:
        return expr
    expr_children = [c for c in arg_node.children if c.type not in ("value_argument_label", ":")]
    return expr_children[0] if len(expr_children) == 1 else None


def _is_keypath_arg(arg_node: tree_sitter.Node, source: bytes, keypath_suffix: str) -> bool:
    expr = _value_arg_expr(arg_node)
    if expr is None:
        return False
    compact = re.sub(r"\s+", "", _node_text(expr, source))
    return compact.startswith("\\") and (
        compact == keypath_suffix or compact.endswith(f".{keypath_suffix.lstrip(chr(92) + '.')}")
    )


def _extract_unpolar_size_tokens(expr: tree_sitter.Node | None, source: bytes) -> list[str] | None:
    if expr is None:
        return None
    if expr.type == "ternary_expression":
        left = _extract_unpolar_size_tokens(expr.child_by_field_name("if_true"), source)
        right = _extract_unpolar_size_tokens(expr.child_by_field_name("if_false"), source)
        return [*left, *right] if left is not None and right is not None else None
    raw = re.sub(r"\s+", "", _node_text(expr, source))
    m_size = re.fullmatch(r"(?:(?:Tokens\.)?UnpolarTextSize)?\.([a-z][a-z0-9]*)", raw)
    return [m_size.group(1)] if m_size is not None else None


def _extract_unpolar_font_tokens(expr: tree_sitter.Node | None, source: bytes) -> list[str] | None:
    if expr is None:
        return None
    if expr.type == "ternary_expression":
        left = _extract_unpolar_font_tokens(expr.child_by_field_name("if_true"), source)
        right = _extract_unpolar_font_tokens(expr.child_by_field_name("if_false"), source)
        return [*left, *right] if left is not None and right is not None else None
    raw = re.sub(r"\s+", "", _node_text(expr, source))
    m_size = re.fullmatch(r"(?:Tokens\.)?UnpolarTextSize\.([a-z][a-z0-9]*)\.font", raw)
    return [m_size.group(1)] if m_size is not None else None


def _has_arg_labels(node: tree_sitter.Node, source: bytes, labels: frozenset[str]) -> bool:
    return any(
        sub.type == "value_argument_label" and _node_text(sub, source).strip() in labels for sub in _iter_tree(node)
    )


def _is_font_dict_key(key_node: tree_sitter.Node, source: bytes) -> bool:
    compact = re.sub(r"\s+", "", _node_text(key_node, source))
    return compact == ".font" or compact.endswith(".font")


def _assignment_target_member(assign_node: tree_sitter.Node, source: bytes) -> tuple[str | None, int]:
    target = assign_node.child_by_field_name("target")
    if target is None:
        return None, assign_node.start_point.row + 1
    inner = target.children[0] if target.type == "directly_assignable_expression" and target.children else target
    if inner.type == "navigation_expression":
        suffixes = [c for c in inner.children if c.type == "navigation_suffix"]
        ident = next((c for c in suffixes[-1].children if c.type == "simple_identifier"), None) if suffixes else None
        if ident is not None:
            return _node_text(ident, source).strip(), ident.start_point.row + 1
    if inner.type == "simple_identifier":
        return _node_text(inner, source).strip(), inner.start_point.row + 1
    if inner.type == "call_expression":
        for arg in _call_value_arguments(inner):
            expr = _value_arg_expr(arg)
            if expr is not None and (_is_font_dict_key(expr, source) or _is_keypath_arg(arg, source, r"\.font")):
                return "font", expr.start_point.row + 1
    return None, assign_node.start_point.row + 1


def _font_sink_value_arg(
    member: str | None, args: list[tree_sitter.Node], source: bytes
) -> tuple[tree_sitter.Node | None, str] | None:
    if len(args) < 2:
        return None
    if member == "addAttribute":
        key_expr = _value_arg_expr(args[0])
        if key_expr is not None and _is_font_dict_key(key_expr, source):
            return _value_arg_expr(args[1]), ".addAttribute(.font, ...)"
    elif member == "updateValue":
        key_expr = _value_arg_expr(args[1])
        if key_expr is not None and _is_font_dict_key(key_expr, source):
            return _value_arg_expr(args[0]), ".updateValue(..., forKey: .font)"
    return None


def _is_font_call_ancestor(cur: tree_sitter.Node, source: bytes) -> bool:
    member, _, _, _ = _call_callee_parts(cur, source)
    if member in ("font", "unpolarFont"):
        return True
    call_args = _call_value_arguments(cur)
    if member in ("environment", "transformEnvironment") and call_args:
        return _is_keypath_arg(call_args[0], source, r"\.font")
    return _font_sink_value_arg(member, call_args, source) is not None


def _has_ancestor_font_context(node: tree_sitter.Node, source: bytes) -> bool:
    child, cur = node, node.parent
    while cur is not None:
        if cur.type == "call_expression" and child.type == "call_suffix" and _is_font_call_ancestor(cur, source):
            return True
        if cur.type == "assignment" and child == cur.child_by_field_name("result"):
            if _assignment_target_member(cur, source)[0] == "font":
                return True
        elif cur.type == "dictionary_literal":
            for key_node, val_node in zip(
                cur.children_by_field_name("key"), cur.children_by_field_name("value"), strict=False
            ):
                if val_node == child and _is_font_dict_key(key_node, source):
                    return True
        child, cur = cur, cur.parent
    return False


def _strip_font_module_prefix(compact_callee: str) -> str:
    for prefix in FONT_MODULE_PREFIXES:
        if compact_callee.startswith(prefix):
            return compact_callee[len(prefix) :]
    return compact_callee


def _is_direct_font_constructor(
    node: tree_sitter.Node,
    member: str | None,
    full_callee: str,
    is_implicit_dot: bool,
    source: bytes,
) -> bool:
    labels = _direct_arg_labels(node, source)
    if member == "convert" and "toSize" in labels:
        return True
    if is_implicit_dot:
        is_font_member = member in FONT_CONSTRUCTOR_MEMBERS or (member is not None and member.endswith("Font"))
        return is_font_member and bool(labels & FONT_SIZE_OR_STYLE_ARG_LABELS)
    normalized = _strip_font_module_prefix(re.sub(r"\s+", "", full_callee))
    if normalized == "Font" or normalized.startswith("CTFontCreate"):
        return True
    if normalized in ("UIFont", "NSFont"):
        return bool(labels & FIXED_SIZE_ARG_LABELS)
    if "." in normalized:
        owner, _, method = normalized.partition(".")
        if owner in FONT_TYPE_NAMES:
            if bool(labels & {"size", "ofSize"}) and method != "custom":
                return True
            if method in FONT_CONSTRUCTOR_MEMBERS:
                return bool(labels & FONT_SIZE_OR_STYLE_ARG_LABELS) if method == "init" else True
    return False


def _record_swift_token(ctx: _SwiftFileCtx, line: int, token_id: str) -> None:
    ctx.usages.append(SizeUsage(ctx.rel_path, line, token_id))
    if token_id not in ctx.valid_sizes:
        ctx.violations.append(
            VisualViolation(
                ctx.app,
                ctx.rel_path,
                line,
                f"unknown typography size token '{token_id}' (not defined in {TOKENS_SOURCE_REL})",
                sizes_found=(token_id,),
            )
        )


def _direct_arg_labels(call_node: tree_sitter.Node, source: bytes) -> set[str]:
    labels: set[str] = set()
    for arg in _call_value_arguments(call_node):
        lbl = next((c for c in arg.children if c.type == "value_argument_label"), None)
        if lbl is not None:
            labels.add(_node_text(lbl, source).strip())
    return labels


def _is_fixed_font_call(call_node: tree_sitter.Node, source: bytes) -> bool:
    member, full_callee, _, is_implicit_dot = _call_callee_parts(call_node, source)
    normalized = _strip_font_module_prefix(re.sub(r"\s+", "", full_callee))
    labels = _direct_arg_labels(call_node, source)
    if normalized.startswith("CTFontCreate"):
        return True
    if member == "custom":
        return "fixedSize" in labels
    if member == "convert":
        return "toSize" in labels
    if not (labels & {"size", "ofSize"}):
        return False
    if is_implicit_dot:
        return member in FONT_CONSTRUCTOR_MEMBERS or (member is not None and member.endswith("Font"))
    owner = normalized.partition(".")[0]
    return owner in FONT_TYPE_NAMES


def _is_fixed_font_node(node: tree_sitter.Node | None, source: bytes) -> bool:
    return node is not None and any(
        sub.type == "call_expression" and _is_fixed_font_call(sub, source) for sub in _iter_tree(node)
    )


def _inspect_font_expr(ctx: _SwiftFileCtx, line: int, expr: tree_sitter.Node | None, call_label: str) -> None:
    token_ids = _extract_unpolar_font_tokens(expr, ctx.source)
    if token_ids is not None:
        for token_id in token_ids:
            _record_swift_token(ctx, line, token_id)
        return
    raw_arg = _node_text(expr, ctx.source).strip() if expr is not None else ""
    is_fixed = _is_fixed_font_node(expr, ctx.source)
    msg = (
        f"fixed font size '{call_label}({raw_arg})' ignores user accessibility text size; use .unpolarFont(...)"
        if is_fixed
        else f"non-token font '{call_label}({raw_arg})' bypasses shared typography tokens; use .unpolarFont(...)"
    )
    prefix = "fixed" if is_fixed else "non-token"
    ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg, sizes_found=(f"{prefix}:{raw_arg}",)))


def _check_swift_assignment(ctx: _SwiftFileCtx, node: tree_sitter.Node) -> None:
    member, line = _assignment_target_member(node, ctx.source)
    result_node = node.child_by_field_name("result")
    if member is None or result_node is None:
        return
    raw_val = _node_text(result_node, ctx.source).strip()
    if member == "font":
        _inspect_font_expr(ctx, line, result_node, ".font =")
        return
    if member in FORBIDDEN_ASSIGNMENTS:
        reason, size_tpl = FORBIDDEN_ASSIGNMENTS[member]
        sizes = (size_tpl.format(val=raw_val),) if size_tpl else ()
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, f"'.{member} = {raw_val}' {reason}", sizes))
        return
    if member == "adjustsFontSizeToFitWidth" and raw_val != "false":
        msg = f"'adjustsFontSizeToFitWidth = {raw_val}' may lower accessibility text scaling to fit a layout"
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg))
    elif member == "adjustsFontForContentSizeCategory" and raw_val != "true":
        msg = f"'adjustsFontForContentSizeCategory = {raw_val}' may disable Dynamic Type scaling"
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg))


def _check_swift_font_dictionary(ctx: _SwiftFileCtx, node: tree_sitter.Node) -> None:
    for key_node, val_node in zip(
        node.children_by_field_name("key"), node.children_by_field_name("value"), strict=False
    ):
        if _is_font_dict_key(key_node, ctx.source):
            _inspect_font_expr(ctx, key_node.start_point.row + 1, val_node, "[.font: ...]")


def _check_swift_environment_call(ctx: _SwiftFileCtx, member: str, args: list[tree_sitter.Node], line: int) -> bool:
    if member == "environment" and len(args) >= 2:
        if _is_keypath_arg(args[0], ctx.source, r"\.font"):
            _inspect_font_expr(ctx, line, _value_arg_expr(args[1]), ".environment(\\.font, ...)")
            return True
        if any(_is_keypath_arg(args[0], ctx.source, kp) for kp in FORBIDDEN_ENV_SCALING_KEYPATHS):
            raw_kp = _node_text(args[0], ctx.source).strip()
            raw_val = _node_text(args[1], ctx.source).strip()
            msg = f"'.environment({raw_kp}, {raw_val})' overrides user text size"
            ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg))
            return True
    if (
        member == "transformEnvironment"
        and args
        and (
            _is_keypath_arg(args[0], ctx.source, r"\.font")
            or any(_is_keypath_arg(args[0], ctx.source, kp) for kp in FORBIDDEN_ENV_SCALING_KEYPATHS)
        )
    ):
        raw_kp = _node_text(args[0], ctx.source).strip()
        msg = f"'.transformEnvironment({raw_kp})' overrides user accessibility text size or typography tokens"
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg))
        return True
    return False


def _check_swift_scaling_call(
    ctx: _SwiftFileCtx,
    node: tree_sitter.Node,
    member: str | None,
    full_callee: str,
    args: list[tree_sitter.Node],
    line: int,
) -> bool:
    if member == "dynamicTypeSize" and args:
        compact = re.sub(r"\s+", "", _node_text(args[0], ctx.source))
        if not NOOP_DYNAMIC_TYPE_RANGE_RE.fullmatch(compact):
            raw_arg = _node_text(args[0], ctx.source).strip()
            msg = f"'.dynamicTypeSize({raw_arg})' pins or lowers accessibility scaling"
            ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg))
        return True
    if member in FORBIDDEN_SCALING_MODIFIERS:
        raw_arg = _node_text(args[0], ctx.source).strip() if args else ""
        reason, record_size = FORBIDDEN_SCALING_MODIFIERS[member]
        sizes = (f"{member}:{raw_arg}",) if record_size else ()
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, f"'.{member}({raw_arg})' {reason}", sizes))
        return True
    if member == "setOverrideTraitCollection":
        msg = "'setOverrideTraitCollection(...)' may override Dynamic Type scaling"
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg))
        return True
    normalized = _strip_font_module_prefix(re.sub(r"\s+", "", full_callee))
    if normalized == "UITraitCollection" and _has_arg_labels(
        node, ctx.source, frozenset({"preferredContentSizeCategory"})
    ):
        raw_call = _node_text(node, ctx.source).splitlines()[0].strip()
        msg = f"'{raw_call}' overrides Dynamic Type content size category"
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg))
        return True
    return False


def _check_swift_token_or_sink_call(
    ctx: _SwiftFileCtx, node: tree_sitter.Node, member: str | None, args: list[tree_sitter.Node], line: int
) -> bool:
    if member == "unpolarFont":
        token_ids = _extract_unpolar_size_tokens(_value_arg_expr(args[0]), ctx.source) if len(args) == 1 else None
        if token_ids is None:
            raw_call = _node_text(node, ctx.source).splitlines()[0].strip()
            msg = f"unpolarFont requires a literal token case, got '{raw_call}'"
            ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg))
        else:
            for token_id in token_ids:
                _record_swift_token(ctx, line, token_id)
        return True
    if member == "font":
        _inspect_font_expr(ctx, line, _value_arg_expr(args[0]) if len(args) == 1 else None, ".font")
        return True
    if member == "withSize" and not _has_ancestor_font_context(node, ctx.source):
        raw_arg = _node_text(args[0], ctx.source).strip() if args else ""
        msg = f"'.withSize({raw_arg})' derives a fixed font size bypassing shared typography tokens"
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg, (f"fixed:withSize({raw_arg})",)))
        return True
    sink = _font_sink_value_arg(member, args, ctx.source)
    if sink is not None:
        _inspect_font_expr(ctx, line, sink[0], sink[1])
        return True
    return False


def _is_default_fixed_text_control(full_callee: str, is_implicit_dot: bool) -> bool:
    if is_implicit_dot:
        return False
    stripped = _strip_font_module_prefix(full_callee)
    head = stripped.split(".", 1)[0]
    return head in UIKIT_APPKIT_TEXT_VIEW_TYPES


def _check_swift_call(ctx: _SwiftFileCtx, node: tree_sitter.Node) -> None:
    member, full_callee, line, is_implicit_dot = _call_callee_parts(node, ctx.source)
    args = _call_value_arguments(node)
    if not is_implicit_dot and (
        _check_swift_token_or_sink_call(ctx, node, member, args, line)
        or (member is not None and _check_swift_environment_call(ctx, member, args, line))
        or _check_swift_scaling_call(ctx, node, member, full_callee, args, line)
    ):
        return
    if _is_default_fixed_text_control(full_callee, is_implicit_dot):
        raw_call = _node_text(node, ctx.source).splitlines()[0].strip()
        msg = (
            f"UIKit/AppKit text control '{raw_call}' defaults to a fixed non-scaling font; "
            "use SwiftUI with .unpolarFont(...)"
        )
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg, (f"fixed:{raw_call}",)))
        return
    if _is_direct_font_constructor(node, member, full_callee, is_implicit_dot, ctx.source) and not (
        _has_ancestor_font_context(node, ctx.source)
    ):
        raw_call = _node_text(node, ctx.source).splitlines()[0].strip()
        is_fixed = _is_fixed_font_call(node, ctx.source)
        prefix = "fixed" if is_fixed else "non-token"
        msg = (
            f"fixed font construction '{raw_call}' ignores user accessibility text size; use .unpolarFont(...)"
            if is_fixed
            else f"non-token font construction '{raw_call}' bypasses shared typography tokens"
        )
        ctx.violations.append(VisualViolation(ctx.app, ctx.rel_path, line, msg, (f"{prefix}:{raw_call}",)))


def inspect_swift_file(
    app: str,
    rel_path: str,
    file_path: Path,
    valid_sizes: frozenset[str],
) -> tuple[list[SizeUsage], list[VisualViolation]]:
    """Parse one Swift source file with tree-sitter-swift and return typography usages and violations."""
    # ponytail: SwiftUI implicit chrome styles (.navigationTitle, Section headers, GroupBox labels)
    # scale natively with Dynamic Type and are not counted unless styled; cross-declaration
    # typealias resolution (e.g. `typealias F = Font; F.system(size: 15)`), `@ScaledMetric`
    # variable tracking (`.system(size: x)` fails closed as fixed), and non-text visual
    # transforms (.scaleEffect) are outside single-file tree-sitter AST scope. Also, pinned
    # tree-sitter-swift 0.7.4 reports a grammar error on empty-tuple call arguments like `f(())`
    # or `.success(())`; upgrade the grammar pin when fixed upstream (or use `Void()` in UI code).
    source = file_path.read_bytes()
    root = tree_sitter.Parser(_swift_language()).parse(source).root_node
    if root.has_error:
        line = next((n.start_point.row + 1 for n in _iter_tree(root) if n.type == "ERROR" or n.is_missing), 1)
        lines = source.decode("utf-8", errors="replace").splitlines()
        snippet = lines[line - 1].strip() if 1 <= line <= len(lines) else ""
        hint = (
            " (note: tree-sitter-swift 0.7.4 rejects empty-tuple '()' call arguments; use Void())"
            if "()" in snippet
            else ""
        )
        return [], [
            VisualViolation(app, rel_path, line, f"unparseable Swift source file (tree-sitter-swift AST error){hint}")
        ]

    ctx = _SwiftFileCtx(app, rel_path, source, valid_sizes, [], [])
    for node in _iter_tree(root):
        if node.type == "assignment":
            _check_swift_assignment(ctx, node)
        elif node.type == "dictionary_literal":
            _check_swift_font_dictionary(ctx, node)
        elif node.type == "call_expression":
            _check_swift_call(ctx, node)
    return ctx.usages, ctx.violations
