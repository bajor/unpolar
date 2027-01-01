"""Native behavioral-test discovery and tag parsing (BDD-01, P08)."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path, PurePosixPath

IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "node_modules",
        ".build",
        ".swiftpm",
        ".e2e",
        "build",
        "docs",
        ".agents",
        ".claude",
        "__pycache__",
    }
)

AT_TAG_RE = re.compile(r"(?<![A-Za-z0-9_./-])@([A-Za-z0-9._-]+)(?![A-Za-z0-9_./-])")
BRACKET_ENTRY_RE = re.compile(r"\[([a-z][a-z0-9-]*-\d{8}-\d{2,})\]")
TASK_ID_RE = re.compile(r"^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$")
ENTRY_ID_RE = re.compile(r"^([a-z][a-z0-9-]*)-(\d{8})-(\d{2,})$")
REQ_ID_RE = re.compile(r"^REQ-[A-Z0-9]+(?:-[A-Z0-9]+)*$")

SWIFT_SUITE_RE = re.compile(r"^\s*@Suite\b")
SWIFT_TEST_RE = re.compile(r"^\s*@Test\b")
SWIFT_FUNC_RE = re.compile(
    r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:private|fileprivate|internal|public|open|nonisolated|static|class|override)\s+)*func\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("
)
SWIFT_CLASS_RE = re.compile(
    r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:private|fileprivate|internal|public|open|final|nonisolated)\s+)*(?:class|struct|actor)\s+([A-Za-z_][A-Za-z0-9_]*)\b(.*)$"
)
SWIFT_STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
SWIFT_TAGS_BLOCK_RE = re.compile(r"\.tags\(([^)]*)\)")
SWIFT_TRAIT_RE = re.compile(r"\.([A-Za-z_][A-Za-z0-9_]*)")
SWIFT_TASK_TRAIT_RE = re.compile(r"^task([A-Z]\d+[a-z]?|\d{3}[a-z]?)(?:[A-Z][A-Za-z0-9]*)?$")
SWIFT_REQ_TRAIT_RE = re.compile(r"^req([A-Z][A-Za-z0-9]*)$")
SWIFT_DISABLED_RE = re.compile(r"(?<![A-Za-z0-9_])\.disabled(?:\s*\(|\s*[,)])")
SWIFT_INLINE_FUNC_RE = re.compile(r"\bfunc\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")

TS_CALL_RE = re.compile(r"""^\s*(describe|it|test)(?:\.(skip|only|todo))?\s*\(\s*(['"`])((?:\\.|(?!\3).)*)\3""")

ALLOWED_PYTEST_NON_BEHAVIORAL_MARKS: frozenset[str] = frozenset(
    {"parametrize", "usefixtures", "filterwarnings", "asyncio"}
)
PYTEST_SKIP_MARKS: frozenset[str] = frozenset({"skip", "skipif"})
UNITTEST_SKIP_DECORATORS: frozenset[str] = frozenset({"skip", "skipIf", "skipUnless"})


class TestLanguage(Enum):
    """Supported native behavioral-test source languages."""

    PYTHON = "python"
    SWIFT = "swift"
    TYPESCRIPT = "typescript"


class TestRunner(Enum):
    """Native test runners supported by BDD-01 without third-party Gherkin."""

    UNITTEST = "unittest"
    PYTEST = "pytest"
    SWIFT_TEST = "swift-test"
    XCUITEST = "xcuitest"
    VITEST = "vitest"


class ScopeTag(Enum):
    """Execution-scope tags excluded from ordinary host PR runs."""

    DEVICE = "@device"
    AGENT = "@agent"
    RELEASE = "@release"


SCOPE_TAG_BY_NAME: dict[str, ScopeTag] = {
    "device": ScopeTag.DEVICE,
    "agent": ScopeTag.AGENT,
    "release": ScopeTag.RELEASE,
}


@dataclass(frozen=True)
class TagExtraction:
    """Validated and malformed behavioral tags extracted from one test or container."""

    task_ids: tuple[str, ...] = ()
    entry_ids: tuple[str, ...] = ()
    req_ids: tuple[str, ...] = ()
    scope_tags: frozenset[ScopeTag] = frozenset()
    malformed_tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class BehavioralTest:
    """One discovered native test with parsed behavioral and scope tags."""

    test_id: str
    file_path: str
    line: int
    language: TestLanguage
    runner: TestRunner
    name: str
    task_ids: tuple[str, ...]
    entry_ids: tuple[str, ...]
    req_ids: tuple[str, ...]
    scope_tags: frozenset[ScopeTag]
    malformed_tags: tuple[str, ...]
    statically_skipped: bool = False
    display_name: str = ""

    @property
    def is_behavioral(self) -> bool:
        """Return True when the test carries any behavioral, scope, or malformed tag."""
        return bool(self.task_ids or self.entry_ids or self.req_ids or self.scope_tags or self.malformed_tags)

    @property
    def is_plain_host_test(self) -> bool:
        """Return True when the test is not restricted to @device, @agent, or @release."""
        return not self.scope_tags


def is_valid_entry_id_format(entry_id: str) -> bool:
    """Return True when entry_id matches <module>-<YYYYMMDD>-<seq> with a valid date and seq >= 1."""
    match = ENTRY_ID_RE.match(entry_id)
    if match is None:
        return False
    date_part, seq_part = match.group(2), match.group(3)
    try:
        datetime.strptime(date_part, "%Y%m%d")
    except ValueError:
        return False
    return int(seq_part) >= 1


def merge_tags(*items: TagExtraction) -> TagExtraction:
    """Merge multiple TagExtraction values while preserving deterministic order."""
    tasks = tuple(dict.fromkeys(val for item in items for val in item.task_ids))
    entries = tuple(dict.fromkeys(val for item in items for val in item.entry_ids))
    reqs = tuple(dict.fromkeys(val for item in items for val in item.req_ids))
    scopes = frozenset(tag for item in items for tag in item.scope_tags)
    malformed = tuple(dict.fromkeys(val for item in items for val in item.malformed_tags))
    return TagExtraction(tasks, entries, reqs, scopes, malformed)


def _classify_at_token(
    raw: str,
    tasks: list[str],
    entries: list[str],
    reqs: list[str],
    scopes: set[ScopeTag],
    malformed: list[str],
) -> None:
    if raw in SCOPE_TAG_BY_NAME:
        scopes.add(SCOPE_TAG_BY_NAME[raw])
        return
    if raw.startswith("task-"):
        task_id = raw[5:]
        (tasks if TASK_ID_RE.match(task_id) else malformed).append(task_id if TASK_ID_RE.match(task_id) else f"@{raw}")
        return
    if raw.startswith("entry-"):
        entry_id = raw[6:]
        (entries if is_valid_entry_id_format(entry_id) else malformed).append(
            entry_id if is_valid_entry_id_format(entry_id) else f"@{raw}"
        )
        return
    if raw.startswith("REQ-"):
        (reqs if REQ_ID_RE.match(raw) else malformed).append(raw if REQ_ID_RE.match(raw) else f"@{raw}")
        return
    malformed.append(f"@{raw}")


def extract_tags_from_text(text: str) -> TagExtraction:
    """Extract behavioral tags from a docstring, Swift @Test title, or Vitest title."""
    tasks: list[str] = []
    entries: list[str] = []
    reqs: list[str] = []
    scopes: set[ScopeTag] = set()
    malformed: list[str] = []

    for match in AT_TAG_RE.finditer(text):
        _classify_at_token(match.group(1), tasks, entries, reqs, scopes, malformed)
    for match in BRACKET_ENTRY_RE.finditer(text):
        candidate = match.group(1)
        if is_valid_entry_id_format(candidate):
            entries.append(candidate)
        else:
            malformed.append(f"[{candidate}]")
    return TagExtraction(
        task_ids=tuple(dict.fromkeys(tasks)),
        entry_ids=tuple(dict.fromkeys(entries)),
        req_ids=tuple(dict.fromkeys(reqs)),
        scope_tags=frozenset(scopes),
        malformed_tags=tuple(dict.fromkeys(malformed)),
    )


def _dotted_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else None
    return None


def _string_arg_values(call: ast.Call) -> list[str]:
    values: list[str] = []
    for arg in call.args:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            values.append(arg.value)
    for kw in call.keywords:
        if (
            kw.arg in ("id", "value", "entry_id", "task_id", "req_id")
            and isinstance(kw.value, ast.Constant)
            and isinstance(kw.value.value, str)
        ):
            values.append(kw.value.value)
    return values


def _parse_pytest_mark_decorator(
    mark_name: str,
    call: ast.Call | None,
) -> tuple[TagExtraction, bool]:
    if mark_name in PYTEST_SKIP_MARKS:
        return TagExtraction(), True
    if mark_name in ALLOWED_PYTEST_NON_BEHAVIORAL_MARKS:
        return TagExtraction(), False
    if mark_name in SCOPE_TAG_BY_NAME:
        return TagExtraction(scope_tags=frozenset({SCOPE_TAG_BY_NAME[mark_name]})), False
    if mark_name in ("task", "entry", "req"):
        values = _string_arg_values(call) if call is not None else []
        if not values:
            return TagExtraction(malformed_tags=(f"@pytest.mark.{mark_name}()",)), False
        prefix = "REQ-" if mark_name == "req" else f"{mark_name}-"
        tokens = [f"@{val}" if (mark_name == "req" and val.startswith("REQ-")) else f"@{prefix}{val}" for val in values]
        return extract_tags_from_text(" ".join(tokens)), False
    return TagExtraction(malformed_tags=(f"@{mark_name}",)), False


def _parse_python_decorators(
    decorators: list[ast.expr],
) -> tuple[TagExtraction, bool, bool]:
    extracted: list[TagExtraction] = []
    skipped = False
    uses_pytest_mark = False
    for dec in decorators:
        call = dec if isinstance(dec, ast.Call) else None
        target = call.func if call is not None else dec
        name = _dotted_name(target)
        if not name:
            continue
        if name.startswith("pytest.mark."):
            uses_pytest_mark = True
            tags, is_skip = _parse_pytest_mark_decorator(name[len("pytest.mark.") :], call)
            extracted.append(tags)
            skipped = skipped or is_skip
        elif name.split(".")[-1] in UNITTEST_SKIP_DECORATORS and (
            name.startswith("unittest.") or name in UNITTEST_SKIP_DECORATORS
        ):
            skipped = True
    return merge_tags(*extracted), skipped, uses_pytest_mark


def _file_imports_pytest(tree: ast.Module) -> bool:
    for node in tree.body:
        if isinstance(node, ast.Import) and any(alias.name == "pytest" for alias in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module == "pytest":
            return True
    return False


def _build_python_test(
    rel_path: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    class_name: str | None,
    inherited_tags: TagExtraction,
    inherited_skip: bool,
    imports_pytest: bool,
) -> BehavioralTest:
    dec_tags, dec_skip, uses_pytest = _parse_python_decorators(node.decorator_list)
    doc_tags = extract_tags_from_text(ast.get_docstring(node) or "")
    combined = merge_tags(inherited_tags, dec_tags, doc_tags)
    runner = TestRunner.PYTEST if (imports_pytest or uses_pytest or class_name is None) else TestRunner.UNITTEST
    test_id = f"{rel_path}::{class_name}::{node.name}" if class_name else f"{rel_path}::{node.name}"
    return BehavioralTest(
        test_id=test_id,
        file_path=rel_path,
        line=node.lineno,
        language=TestLanguage.PYTHON,
        runner=runner,
        name=node.name,
        task_ids=combined.task_ids,
        entry_ids=combined.entry_ids,
        req_ids=combined.req_ids,
        scope_tags=combined.scope_tags,
        malformed_tags=combined.malformed_tags,
        statically_skipped=inherited_skip or dec_skip,
    )


def parse_python_tests(rel_path: str, source: str) -> tuple[list[BehavioralTest], list[str]]:
    """Parse Python unittest/pytest test declarations and behavioral tags via AST."""
    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError as exc:
        return [], [f"BDD-01: {rel_path}: Python syntax error ({exc})"]

    imports_pytest = _file_imports_pytest(tree)
    tests: list[BehavioralTest] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            tests.append(
                _build_python_test(
                    rel_path,
                    node,
                    class_name=None,
                    inherited_tags=TagExtraction(),
                    inherited_skip=False,
                    imports_pytest=imports_pytest,
                )
            )
        elif isinstance(node, ast.ClassDef):
            cls_dec_tags, cls_skip, cls_pytest = _parse_python_decorators(node.decorator_list)
            cls_tags = merge_tags(cls_dec_tags, extract_tags_from_text(ast.get_docstring(node) or ""))
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                    tests.append(
                        _build_python_test(
                            rel_path,
                            item,
                            class_name=node.name,
                            inherited_tags=cls_tags,
                            inherited_skip=cls_skip,
                            imports_pytest=imports_pytest or cls_pytest,
                        )
                    )
    return tests, []


def _camel_req_trait_to_id(suffix: str) -> str:
    parts = re.findall(r"[A-Z]+(?=[A-Z][a-z]|\d|\b)|[A-Z]?[a-z]+|\d+", suffix)
    return "REQ-" + "-".join(part.upper() for part in parts)


def _parse_swift_attribute_block(attr_text: str) -> tuple[TagExtraction, bool, str]:
    extracted: list[TagExtraction] = []
    display_name = ""
    for match in SWIFT_STRING_RE.finditer(attr_text):
        if not display_name:
            display_name = match.group(1)
        extracted.append(extract_tags_from_text(match.group(1)))
    for block in SWIFT_TAGS_BLOCK_RE.finditer(attr_text):
        for trait_match in SWIFT_TRAIT_RE.finditer(block.group(1)):
            trait = trait_match.group(1)
            if trait in SCOPE_TAG_BY_NAME:
                extracted.append(TagExtraction(scope_tags=frozenset({SCOPE_TAG_BY_NAME[trait]})))
            elif (task_match := SWIFT_TASK_TRAIT_RE.match(trait)) is not None:
                extracted.append(TagExtraction(task_ids=(task_match.group(1),)))
            elif (req_match := SWIFT_REQ_TRAIT_RE.match(trait)) is not None:
                extracted.append(TagExtraction(req_ids=(_camel_req_trait_to_id(req_match.group(1)),)))
            else:
                extracted.append(TagExtraction(malformed_tags=(f".{trait}",)))
    return merge_tags(*extracted), bool(SWIFT_DISABLED_RE.search(attr_text)), display_name


def _collect_multiline_attr(lines: list[str], start_idx: int) -> tuple[str, int]:
    buf = lines[start_idx]
    depth = buf.count("(") - buf.count(")")
    idx = start_idx
    while depth > 0 and idx + 1 < len(lines):
        idx += 1
        buf += "\n" + lines[idx]
        depth += lines[idx].count("(") - lines[idx].count(")")
    return buf, idx


def _build_swift_behavioral_test(
    rel_path: str,
    fn_name: str,
    line: int,
    pending_docs: list[str],
    pending_test: tuple[TagExtraction, bool, int, str] | None,
    container: tuple[str, int, TagExtraction, bool, bool] | None,
) -> BehavioralTest:
    test_tags, test_skip, test_line, display_name = pending_test or (TagExtraction(), False, line, "")
    doc_tags = extract_tags_from_text("\n".join(pending_docs))
    base_tags = container[2] if container else TagExtraction()
    base_skip = container[3] if container else False
    merged = merge_tags(base_tags, doc_tags, test_tags)
    owner = container[0] if container else "Global"
    runner = TestRunner.SWIFT_TEST if pending_test is not None else TestRunner.XCUITEST
    return BehavioralTest(
        test_id=f"{rel_path}::{owner}::{fn_name}",
        file_path=rel_path,
        line=test_line,
        language=TestLanguage.SWIFT,
        runner=runner,
        name=fn_name,
        task_ids=merged.task_ids,
        entry_ids=merged.entry_ids,
        req_ids=merged.req_ids,
        scope_tags=merged.scope_tags,
        malformed_tags=merged.malformed_tags,
        statically_skipped=base_skip or test_skip,
        display_name=display_name,
    )


def _parse_swift_decl_step(
    rel_path: str,
    lines: list[str],
    idx: int,
    pending_docs: list[str],
    pending_suite: tuple[TagExtraction, bool] | None,
    pending_test: tuple[TagExtraction, bool, int, str] | None,
    scopes: list[tuple[str, int, TagExtraction, bool, bool]],
    brace_depth: int,
) -> tuple[int, BehavioralTest | None, tuple[TagExtraction, bool] | None, tuple[TagExtraction, bool, int, str] | None]:
    line = lines[idx]
    if SWIFT_SUITE_RE.match(line):
        block, end_idx = _collect_multiline_attr(lines, idx)
        tags, skipped, _ = _parse_swift_attribute_block(block)
        return end_idx, None, (tags, skipped), pending_test
    if SWIFT_TEST_RE.match(line):
        block, end_idx = _collect_multiline_attr(lines, idx)
        tags, skipped, display_name = _parse_swift_attribute_block(block)
        test_meta = (tags, skipped, idx + 1, display_name)
        inline_fn = SWIFT_INLINE_FUNC_RE.search(block)
        if inline_fn is not None:
            container = scopes[-1] if scopes else None
            built = _build_swift_behavioral_test(
                rel_path, inline_fn.group(1), idx + 1, pending_docs, test_meta, container
            )
            return end_idx, built, pending_suite, None
        return end_idx, None, pending_suite, test_meta
    if (cls_match := SWIFT_CLASS_RE.match(line)) is not None:
        cls_name, rest = cls_match.group(1), cls_match.group(2)
        doc_tags = extract_tags_from_text("\n".join(pending_docs))
        suite_tags, suite_skip = pending_suite or (TagExtraction(), False)
        scopes.append((cls_name, brace_depth, merge_tags(doc_tags, suite_tags), suite_skip, "XCTestCase" in rest))
        return idx, None, None, None
    if (fn_match := SWIFT_FUNC_RE.match(line)) is not None:
        fn_name = fn_match.group(1)
        container = scopes[-1] if scopes else None
        if pending_test is not None or (container is not None and container[4] and fn_name.startswith("test")):
            built = _build_swift_behavioral_test(rel_path, fn_name, idx + 1, pending_docs, pending_test, container)
            return idx, built, pending_suite, None
    return idx, None, pending_suite, pending_test


def parse_swift_tests(rel_path: str, source: str) -> tuple[list[BehavioralTest], list[str]]:
    """Parse Swift Testing (@Test/@Suite) and XCUITest/XCTest declarations and tags."""
    lines = source.splitlines()
    tests: list[BehavioralTest] = []
    scopes: list[tuple[str, int, TagExtraction, bool, bool]] = []
    pending_docs: list[str] = []
    pending_suite: tuple[TagExtraction, bool] | None = None
    pending_test: tuple[TagExtraction, bool, int, str] | None = None
    brace_depth = 0
    idx = 0

    while idx < len(lines):
        stripped = lines[idx].strip()
        if stripped.startswith("///"):
            pending_docs.append(stripped[3:].strip())
            idx += 1
            continue
        new_idx, built, pending_suite, pending_test = _parse_swift_decl_step(
            rel_path, lines, idx, pending_docs, pending_suite, pending_test, scopes, brace_depth
        )
        if built is not None:
            tests.append(built)
        if stripped and not SWIFT_SUITE_RE.match(lines[idx]) and not SWIFT_TEST_RE.match(lines[idx]):
            pending_docs.clear()
        for step_idx in range(idx, new_idx + 1):
            brace_depth += lines[step_idx].count("{") - lines[step_idx].count("}")
        while scopes and brace_depth <= scopes[-1][1]:
            scopes.pop()
        idx = new_idx + 1
    return tests, []


def parse_typescript_tests(rel_path: str, source: str) -> tuple[list[BehavioralTest], list[str]]:
    """Parse Vitest describe/it/test declarations and behavioral tags."""
    tests: list[BehavioralTest] = []
    describe_stack: list[tuple[str, int, TagExtraction, bool]] = []
    brace_depth = 0

    for lineno, line in enumerate(source.splitlines(), start=1):
        stripped = line.strip()
        if not stripped.startswith("//"):
            match = TS_CALL_RE.match(line)
            if match is not None:
                kind, modifier, title = match.group(1), match.group(2) or "", match.group(4)
                tags = extract_tags_from_text(title)
                is_skip = modifier in ("skip", "todo")
                if kind == "describe":
                    describe_stack.append((title, brace_depth, tags, is_skip))
                else:
                    inherited = [item[2] for item in describe_stack]
                    inherited_skip = any(item[3] for item in describe_stack)
                    merged = merge_tags(*inherited, tags)
                    suite_prefix = " > ".join(item[0] for item in describe_stack)
                    full_title = f"{suite_prefix} > {title}" if suite_prefix else title
                    vitest_full_name = " ".join([*(item[0] for item in describe_stack), title])
                    tests.append(
                        BehavioralTest(
                            test_id=f"{rel_path}::{full_title}",
                            file_path=rel_path,
                            line=lineno,
                            language=TestLanguage.TYPESCRIPT,
                            runner=TestRunner.VITEST,
                            name=title,
                            task_ids=merged.task_ids,
                            entry_ids=merged.entry_ids,
                            req_ids=merged.req_ids,
                            scope_tags=merged.scope_tags,
                            malformed_tags=merged.malformed_tags,
                            statically_skipped=inherited_skip or is_skip,
                            display_name=vitest_full_name,
                        )
                    )
        brace_depth += line.count("{") - line.count("}")
        while describe_stack and brace_depth <= describe_stack[-1][1]:
            describe_stack.pop()
    return tests, []


def classify_test_file_language(rel_path: str) -> TestLanguage | None:
    """Return the test language if rel_path is a native behavioral test file, else None."""
    posix = PurePosixPath(rel_path)
    if any(part in IGNORED_DIRS for part in posix.parts):
        return None
    name = posix.name
    if name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py")):
        return TestLanguage.PYTHON
    if name.endswith((".test.ts", ".spec.ts", ".test.tsx", ".spec.tsx")):
        return TestLanguage.TYPESCRIPT
    if name.endswith(".swift") and (
        "Tests" in posix.parts
        or "UITests" in posix.parts
        or name.endswith(("Tests.swift", "Test.swift"))
        or (len(posix.parts) >= 2 and posix.parts[0] == "perf" and posix.parts[1] == "benchmarks")
    ):
        return TestLanguage.SWIFT
    return None


def parse_test_source(
    rel_path: str,
    language: TestLanguage,
    source: str,
) -> tuple[list[BehavioralTest], list[str]]:
    """Dispatch native test source parsing by language."""
    if language is TestLanguage.PYTHON:
        return parse_python_tests(rel_path, source)
    if language is TestLanguage.SWIFT:
        return parse_swift_tests(rel_path, source)
    return parse_typescript_tests(rel_path, source)


def discover_tests_in_tree(root: Path) -> tuple[list[BehavioralTest], list[str]]:
    """Discover and parse all native test files in a repository working tree."""
    tests: list[BehavioralTest] = []
    errors: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel_path = path.relative_to(root).as_posix()
        lang = classify_test_file_language(rel_path)
        if lang is None:
            continue
        parsed, parse_errs = parse_test_source(rel_path, lang, path.read_text(encoding="utf-8", errors="replace"))
        tests.extend(parsed)
        errors.extend(parse_errs)
    return tests, errors
