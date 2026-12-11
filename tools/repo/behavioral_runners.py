"""Native test execution and exact-commit result bundles (BDD-01, P08)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import traceback
import unittest
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from .behavioral_tags import BehavioralTest, TestRunner
from .git_ops import run_git

RESULT_SCHEMA_VERSION = 1
DEFAULT_RESULTS_DIR = Path("build/results")
BEHAVIORAL_RESULTS_FILENAME = "behavioral-coverage.json"
PYTHON_RESULTS_FILENAME = "python-unittest.json"
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
SWIFT_PASS_RE = re.compile(r"(?:Test\s+(?:Case|case|function)\s+['\"]?([^'\"]+)['\"]?\s+passed|✔\s+Test\s+\"?(.+?)\"?\s+passed)")
SWIFT_FAIL_RE = re.compile(r"(?:Test\s+(?:Case|case|function)\s+['\"]?([^'\"]+)['\"]?\s+failed|✘\s+Test\s+\"?(.+?)\"?\s+failed)")
SWIFT_SKIP_RE = re.compile(r"(?:Test\s+(?:Case|case|function)\s+['\"]?([^'\"]+)['\"]?\s+skipped|[⊘◇]\s+Test\s+\"?(.+?)\"?\s+skipped)")

SUBPROCESS_SCRUB_KEYS: tuple[str, ...] = (
    "BASE_SHA",
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "STAGED",
    "GITHUB_EVENT_NAME",
    "GITHUB_REF",
    "GITHUB_STEP_SUMMARY",
    "GITHUB_OUTPUT",
)


class TestOutcomeStatus(Enum):
    """Exact outcome recorded for one native behavioral test execution."""

    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


OUTCOME_SEVERITY: dict[TestOutcomeStatus, int] = {
    TestOutcomeStatus.PASSED: 0,
    TestOutcomeStatus.SKIPPED: 1,
    TestOutcomeStatus.FAILED: 2,
}


@dataclass(frozen=True)
class TestExecutionRecord:
    """Recorded pass/fail/skip outcome for one native test."""

    test_id: str
    file_path: str
    name: str
    runner: str
    status: TestOutcomeStatus
    task_ids: tuple[str, ...] = ()
    entry_ids: tuple[str, ...] = ()
    message: str = ""


@dataclass(frozen=True)
class ResultBundle:
    """Exact-commit JSON result bundle written and verified by BDD-01."""

    schema_version: int
    commit: str
    dirty: bool
    worktree_fingerprint: str
    runner: str
    mode: str
    results: tuple[TestExecutionRecord, ...]


def resolve_commit_sha(root: Path, ref: str = "HEAD") -> tuple[str | None, str | None]:
    """Resolve ref to a full 40-character commit SHA."""
    proc = run_git(root, ["rev-parse", "--verify", f"{ref}^{{commit}}"], check=False)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        return None, f"BDD-01: cannot resolve commit '{ref}': {err}"
    sha = proc.stdout.decode("utf-8").strip()
    if not SHA40_RE.match(sha):
        return None, f"BDD-01: resolved ref '{ref}' is not a 40-char SHA: '{sha}'"
    return sha, None


def compute_worktree_state(root: Path) -> tuple[bool, str]:
    """Return (is_dirty, fingerprint) reflecting whether tracked/untracked edits exist."""
    status = run_git(root, ["status", "--porcelain=v1", "-uall"], check=False)
    if status.returncode != 0:
        return True, "unknown"
    status_bytes = status.stdout
    if not status_bytes.strip():
        return False, "clean"
    diff = run_git(root, ["diff", "HEAD"], check=False)
    digest = hashlib.sha256(status_bytes + b"\x00" + diff.stdout).hexdigest()
    return True, digest


def serialize_result_bundle(bundle: ResultBundle) -> dict[str, Any]:
    """Convert ResultBundle to a deterministic JSON-serializable dictionary."""
    return {
        "schema_version": bundle.schema_version,
        "commit": bundle.commit,
        "dirty": bundle.dirty,
        "worktree_fingerprint": bundle.worktree_fingerprint,
        "runner": bundle.runner,
        "mode": bundle.mode,
        "results": [
            {
                "test_id": rec.test_id,
                "file": rec.file_path,
                "name": rec.name,
                "runner": rec.runner,
                "status": rec.status.value,
                "task_ids": list(rec.task_ids),
                "entry_ids": list(rec.entry_ids),
                "message": rec.message,
            }
            for rec in bundle.results
        ],
    }


def write_result_bundle(path: Path, bundle: ResultBundle) -> None:
    """Write a ResultBundle atomically into path (creating parent directories)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(serialize_result_bundle(bundle), indent=2, sort_keys=False) + "\n"
    path.write_text(payload, encoding="utf-8")


def _parse_record_dict(raw: Any, label: str) -> tuple[TestExecutionRecord | None, str | None]:
    if not isinstance(raw, dict):
        return None, f"BDD-01: {label}: result entry must be a JSON object"
    test_id = raw.get("test_id")
    raw_status = raw.get("status")
    if not isinstance(test_id, str) or not test_id.strip():
        return None, f"BDD-01: {label}: result entry missing non-empty 'test_id'"
    try:
        status = TestOutcomeStatus(raw_status)
    except ValueError:
        return None, f"BDD-01: {label}: invalid status '{raw_status}' for test '{test_id}'"
    task_ids = tuple(str(v) for v in raw.get("task_ids", []) if isinstance(v, str))
    entry_ids = tuple(str(v) for v in raw.get("entry_ids", []) if isinstance(v, str))
    return (
        TestExecutionRecord(
            test_id=test_id,
            file_path=str(raw.get("file", "")),
            name=str(raw.get("name", "")),
            runner=str(raw.get("runner", "")),
            status=status,
            task_ids=task_ids,
            entry_ids=entry_ids,
            message=str(raw.get("message", "")),
        ),
        None,
    )


def load_result_bundle(path: Path) -> tuple[ResultBundle | None, list[str]]:
    """Parse and validate one exact-commit JSON result bundle from disk."""
    label = path.name
    try:
        loaded: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"BDD-01: {label}: failed to parse result JSON ({exc})"]
    if not isinstance(loaded, dict):
        return None, [f"BDD-01: {label}: top-level result payload must be a JSON object"]
    commit = loaded.get("commit")
    if not isinstance(commit, str) or not SHA40_RE.match(commit):
        return None, [f"BDD-01: {label}: missing or invalid 40-char 'commit' SHA '{commit}'"]
    raw_results = loaded.get("results")
    if not isinstance(raw_results, list):
        return None, [f"BDD-01: {label}: 'results' must be a JSON list"]

    records: list[TestExecutionRecord] = []
    errors: list[str] = []
    for item in raw_results:
        rec, err = _parse_record_dict(item, label)
        if err is not None:
            errors.append(err)
        elif rec is not None:
            records.append(rec)
    if errors:
        return None, errors
    return (
        ResultBundle(
            schema_version=int(loaded.get("schema_version", RESULT_SCHEMA_VERSION)),
            commit=commit,
            dirty=bool(loaded.get("dirty", False)),
            worktree_fingerprint=str(loaded.get("worktree_fingerprint", "")),
            runner=str(loaded.get("runner", "unknown")),
            mode=str(loaded.get("mode", "host")),
            results=tuple(records),
        ),
        [],
    )


def _clean_runner_env(root: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in SUBPROCESS_SCRUB_KEYS}
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{root}{os.pathsep}{existing_pp}" if existing_pp else str(root)
    return env


def _load_python_module_for_file(root: Path, rel_path: str) -> Any:
    """Import rel_path via dotted package name if valid Python identifiers, else by file location."""
    parts = Path(rel_path).with_suffix("").parts
    if parts and all(part.isidentifier() for part in parts):
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        return __import__(".".join(parts), fromlist=["*"])
    full_path = root / rel_path
    mod_name = f"_unpolar_test_{hashlib.sha256(rel_path.encode('utf-8')).hexdigest()[:12]}"
    spec = importlib.util.spec_from_file_location(mod_name, full_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load Python test module from '{rel_path}'")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


class _StructuredUnitTestResult(unittest.TestResult):
    """Unittest result collector capturing exact passed/failed/skipped states per test_id."""

    def __init__(
        self,
        id_lookup: dict[str, BehavioralTest],
        case_keys: dict[int, str],
    ) -> None:
        super().__init__()
        self._id_lookup = id_lookup
        self._case_keys = case_keys
        self.records: list[TestExecutionRecord] = []

    def _record(self, test: unittest.case.TestCase, status: TestOutcomeStatus, message: str = "") -> None:
        key = self._case_keys.get(id(test), test.id())
        meta = self._id_lookup.get(key)
        self.records.append(
            TestExecutionRecord(
                test_id=key,
                file_path=meta.file_path if meta else "",
                name=meta.name if meta else test.id(),
                runner=TestRunner.UNITTEST.value,
                status=status,
                task_ids=meta.task_ids if meta else (),
                entry_ids=meta.entry_ids if meta else (),
                message=message.strip(),
            )
        )

    def addSuccess(self, test: unittest.case.TestCase) -> None:
        super().addSuccess(test)
        self._record(test, TestOutcomeStatus.PASSED)

    def addFailure(self, test: unittest.case.TestCase, err: Any) -> None:
        super().addFailure(test, err)
        self._record(test, TestOutcomeStatus.FAILED, "".join(traceback.format_exception(*err)))

    def addError(self, test: unittest.case.TestCase, err: Any) -> None:
        super().addError(test, err)
        self._record(test, TestOutcomeStatus.FAILED, "".join(traceback.format_exception(*err)))

    def addSkip(self, test: unittest.case.TestCase, reason: str) -> None:
        super().addSkip(test, reason)
        self._record(test, TestOutcomeStatus.SKIPPED, reason)

    def addExpectedFailure(self, test: unittest.case.TestCase, err: Any) -> None:
        super().addExpectedFailure(test, err)
        self._record(test, TestOutcomeStatus.SKIPPED, "expectedFailure is not a passing behavioral test")

    def addUnexpectedSuccess(self, test: unittest.case.TestCase) -> None:
        super().addUnexpectedSuccess(test)
        self._record(test, TestOutcomeStatus.FAILED, "unexpectedSuccess")


def _build_unittest_case(
    root: Path,
    test: BehavioralTest,
    module_cache: dict[str, Any],
) -> tuple[unittest.case.TestCase | None, str | None]:
    parts = test.test_id.split("::")
    if len(parts) != 3:
        return None, f"unittest requires a TestCase class method, got '{test.test_id}'"
    rel_path, class_name, method_name = parts
    try:
        if rel_path not in module_cache:
            module_cache[rel_path] = _load_python_module_for_file(root, rel_path)
        cls = getattr(module_cache[rel_path], class_name)
        case = cls(method_name)
    except (ImportError, AttributeError, TypeError, ValueError, SyntaxError, OSError) as exc:
        return None, f"failed to load '{test.test_id}': {exc}"
    return case, None


def execute_unittest_in_process(
    root: Path,
    tests: list[BehavioralTest],
) -> list[TestExecutionRecord]:
    """Load and execute selected unittest TestCase methods in the current Python process."""
    suite = unittest.TestSuite()
    id_lookup = {test.test_id: test for test in tests}
    case_keys: dict[int, str] = {}
    module_cache: dict[str, Any] = {}
    early_records: list[TestExecutionRecord] = []

    for test in tests:
        case, load_err = _build_unittest_case(root, test, module_cache)
        if load_err is not None or case is None:
            early_records.append(
                TestExecutionRecord(
                    test_id=test.test_id,
                    file_path=test.file_path,
                    name=test.name,
                    runner=TestRunner.UNITTEST.value,
                    status=TestOutcomeStatus.FAILED,
                    task_ids=test.task_ids,
                    entry_ids=test.entry_ids,
                    message=load_err or "failed to load unittest case",
                )
            )
            continue
        case_keys[id(case)] = test.test_id
        suite.addTest(case)

    result = _StructuredUnitTestResult(id_lookup, case_keys)
    suite.run(result)
    return [*early_records, *result.records]


def _serialize_unittest_spec(tests: list[BehavioralTest]) -> list[dict[str, Any]]:
    return [
        {
            "test_id": t.test_id,
            "file_path": t.file_path,
            "line": t.line,
            "name": t.name,
            "task_ids": list(t.task_ids),
            "entry_ids": list(t.entry_ids),
        }
        for t in tests
    ]


def _failed_records_for_runner_crash(tests: list[BehavioralTest], detail: str) -> list[TestExecutionRecord]:
    return [
        TestExecutionRecord(
            test_id=t.test_id,
            file_path=t.file_path,
            name=t.name,
            runner=TestRunner.UNITTEST.value,
            status=TestOutcomeStatus.FAILED,
            task_ids=t.task_ids,
            entry_ids=t.entry_ids,
            message=f"unittest runner failed before writing results: {detail}",
        )
        for t in tests
    ]


def run_python_unittest_subprocess(
    root: Path,
    tests: list[BehavioralTest],
) -> list[TestExecutionRecord]:
    """Run selected unittest tests in an isolated subprocess and parse structured records."""
    if not tests:
        return []
    with tempfile.TemporaryDirectory(prefix="unpolar-unittest-") as tmp:
        spec_path = Path(tmp) / "selection.json"
        out_path = Path(tmp) / "records.json"
        spec_path.write_text(json.dumps(_serialize_unittest_spec(tests)), encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable, "-m", "tools.repo", "--root", str(root),
                "_exec-unittest", "--spec", str(spec_path), "--output", str(out_path),
            ],
            cwd=root, env=_clean_runner_env(root), capture_output=True, text=True, check=False,
        )
        if not out_path.is_file():
            detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
            return _failed_records_for_runner_crash(tests, detail)
        raw_records = json.loads(out_path.read_text(encoding="utf-8"))
        return [
            rec
            for item in raw_records
            if (rec := _parse_record_dict(item, "unittest-subprocess")[0]) is not None
        ]


def _parse_junit_records(
    junit_path: Path,
    tests: list[BehavioralTest],
    runner_name: str,
) -> list[TestExecutionRecord]:
    if not junit_path.is_file():
        return []
    tree = ET.parse(junit_path)
    by_name = {t.name: t for t in tests}
    records: list[TestExecutionRecord] = []
    for case in tree.iter("testcase"):
        name = case.attrib.get("name", "").removesuffix("()")
        meta = by_name.get(name)
        if meta is None:
            continue
        failure = case.find("failure")
        error = case.find("error")
        skipped = case.find("skipped")
        if failure is not None or error is not None:
            node = failure if failure is not None else error
            msg = (node.attrib.get("message", "") if node is not None else "") or ""
            status = TestOutcomeStatus.FAILED
        elif skipped is not None:
            msg = skipped.attrib.get("message", "") or "skipped"
            status = TestOutcomeStatus.SKIPPED
        else:
            msg = ""
            status = TestOutcomeStatus.PASSED
        records.append(
            TestExecutionRecord(
                meta.test_id, meta.file_path, meta.name, runner_name, status,
                meta.task_ids, meta.entry_ids, msg,
            )
        )
    return records


def run_python_pytest(root: Path, tests: list[BehavioralTest]) -> tuple[list[TestExecutionRecord], list[str]]:
    """Run selected pytest behavioral tests via python -m pytest and parse JUnit XML."""
    if not tests:
        return [], []
    probe = subprocess.run(
        [sys.executable, "-m", "pytest", "--version"],
        cwd=root, capture_output=True, text=True, check=False,
    )
    if probe.returncode != 0:
        return [], ["BDD-01: selected pytest behavioral tests cannot run because pytest is not installed"]
    with tempfile.TemporaryDirectory(prefix="unpolar-pytest-") as tmp:
        junit_path = Path(tmp) / "junit.xml"
        nodeids = [t.test_id for t in tests]
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", f"--junitxml={junit_path}", *nodeids],
            cwd=root, env=_clean_runner_env(root), capture_output=True, text=True, check=False,
        )
        return _parse_junit_records(junit_path, tests, TestRunner.PYTEST.value), []


def run_swift_tests(root: Path, tests: list[BehavioralTest]) -> tuple[list[TestExecutionRecord], list[str]]:
    """Run selected Swift Testing / XCTest cases via `swift test` and parse outcomes."""
    if not tests:
        return [], []
    with tempfile.TemporaryDirectory(prefix="unpolar-swift-test-") as tmp:
        xunit_path = Path(tmp) / "swift-xunit.xml"
        filter_expr = "|".join(re.escape(t.name) for t in tests)
        proc = subprocess.run(
            ["swift", "test", "--filter", filter_expr, "--xunit-output", str(xunit_path)],
            cwd=root, env=_clean_runner_env(root), capture_output=True, text=True, check=False,
        )
        records = _parse_junit_records(xunit_path, tests, TestRunner.SWIFT_TEST.value)
        if records:
            return records, []
        combined = f"{proc.stdout}\n{proc.stderr}"
        parsed = _parse_swift_text_output(combined, tests)
        if not parsed and proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
            return [], [f"BDD-01: swift test failed before reporting test results: {detail}"]
        return parsed, []


def _parse_swift_text_output(output: str, tests: list[BehavioralTest]) -> list[TestExecutionRecord]:
    status_by_name: dict[str, TestOutcomeStatus] = {}
    for line in output.splitlines():
        for regex, status in (
            (SWIFT_FAIL_RE, TestOutcomeStatus.FAILED),
            (SWIFT_SKIP_RE, TestOutcomeStatus.SKIPPED),
            (SWIFT_PASS_RE, TestOutcomeStatus.PASSED),
        ):
            match = regex.search(line)
            if match is None:
                continue
            raw_name = (match.group(1) or match.group(2) or "").strip().strip('"').strip("'")
            for test in tests:
                matched = (
                    (bool(test.display_name) and raw_name == test.display_name)
                    or test.name in raw_name
                )
                if matched:
                    prev = status_by_name.get(test.test_id)
                    if prev is None or OUTCOME_SEVERITY[status] > OUTCOME_SEVERITY[prev]:
                        status_by_name[test.test_id] = status
    return [
        TestExecutionRecord(
            t.test_id, t.file_path, t.name, t.runner.value, status_by_name[t.test_id],
            t.task_ids, t.entry_ids,
        )
        for t in tests
        if t.test_id in status_by_name
    ]


def run_vitest_tests(root: Path, tests: list[BehavioralTest]) -> tuple[list[TestExecutionRecord], list[str]]:
    """Run selected Vitest tests with JSON reporter and map outcomes to BehavioralTest IDs."""
    if not tests:
        return [], []
    files = sorted({t.file_path for t in tests})
    with tempfile.TemporaryDirectory(prefix="unpolar-vitest-") as tmp:
        out_path = Path(tmp) / "vitest.json"
        proc = subprocess.run(
            ["pnpm", "exec", "vitest", "run", "--reporter=json", f"--outputFile={out_path}", *files],
            cwd=root, env=_clean_runner_env(root), capture_output=True, text=True, check=False,
        )
        if not out_path.is_file():
            detail = (proc.stderr or proc.stdout).strip()
            return [], [f"BDD-01: vitest failed to produce JSON results: {detail}"]
        return _parse_vitest_json(out_path, tests), []


def _parse_vitest_json(out_path: Path, tests: list[BehavioralTest]) -> list[TestExecutionRecord]:
    data = json.loads(out_path.read_text(encoding="utf-8"))
    by_file_and_name = {(t.file_path, t.name): t for t in tests}
    records: list[TestExecutionRecord] = []
    for suite in data.get("testResults", []):
        suite_name = str(suite.get("name", ""))
        for assertion in suite.get("assertionResults", []):
            title = str(assertion.get("title", ""))
            matched = next(
                (t for (fpath, tname), t in by_file_and_name.items() if suite_name.endswith(fpath) and tname == title),
                None,
            )
            if matched is None:
                continue
            raw_status = str(assertion.get("status", "failed"))
            status = (
                TestOutcomeStatus.PASSED
                if raw_status == "passed"
                else (TestOutcomeStatus.SKIPPED if raw_status in ("skipped", "pending", "todo") else TestOutcomeStatus.FAILED)
            )
            messages = assertion.get("failureMessages", [])
            msg = "\n".join(str(m) for m in messages) if isinstance(messages, list) else ""
            records.append(
                TestExecutionRecord(
                    matched.test_id, matched.file_path, matched.name, TestRunner.VITEST.value,
                    status, matched.task_ids, matched.entry_ids, msg,
                )
            )
    return records
