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
from concurrent.futures import ThreadPoolExecutor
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
SWIFT_PASS_RE = re.compile(
    r"(?:Test\s+(?:Case|case|function)\s+['\"]?([^'\"]+)['\"]?\s+passed|✔\s+Test\s+\"?(.+?)\"?\s+passed)"
)
SWIFT_FAIL_RE = re.compile(
    r"(?:Test\s+(?:Case|case|function)\s+['\"]?([^'\"]+)['\"]?\s+failed|✘\s+Test\s+\"?(.+?)\"?\s+failed)"
)
SWIFT_SKIP_RE = re.compile(
    r"(?:Test\s+(?:Case|case|function)\s+['\"]?([^'\"]+)['\"]?\s+skipped|[⊘◇➜]\s+Test\s+\"?(.+?)\"?\s+skipped)"
)

SUBPROCESS_SCRUB_KEYS: tuple[str, ...] = (
    "BASE_SHA",
    "BEFORE_SHA",
    "COMMIT",
    "REUSE_RESULTS",
    "HEAD_REF",
    "DEVICE_CLASS",
    "EVENT_NAME",
    "REF_NAME",
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "STAGED",
    "UNPOLAR_RELEASE",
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
    """Import rel_path via dotted package name for the active repo, or by file location for fixtures."""
    parts = Path(rel_path).with_suffix("").parts
    this_repo = Path(__file__).resolve().parents[2]
    if root.resolve() == this_repo and parts and all(part.isidentifier() for part in parts):
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        return __import__(".".join(parts), fromlist=["*"])
    full_path = root / rel_path
    digest = hashlib.sha256(str(full_path.resolve()).encode("utf-8")).hexdigest()[:12]
    mod_name = f"_unpolar_test_{digest}"
    spec = importlib.util.spec_from_file_location(mod_name, full_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load Python test module from '{rel_path}'")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


class _StructuredUnitTestResult(unittest.TestResult):
    """Unittest result collector capturing exact passed/failed/skipped states including subTest()."""

    def __init__(
        self,
        id_lookup: dict[str, BehavioralTest],
        case_keys: dict[int, str],
    ) -> None:
        super().__init__()
        self._id_lookup = id_lookup
        self._case_keys = case_keys
        self._records_by_id: dict[str, TestExecutionRecord] = {}

    @property
    def records(self) -> list[TestExecutionRecord]:
        """Return deduplicated execution records preserving worst-case severity per test_id."""
        return list(self._records_by_id.values())

    def _record(self, test: unittest.case.TestCase, status: TestOutcomeStatus, message: str = "") -> None:
        owner_test = getattr(test, "test_case", test)
        key = (
            self._case_keys.get(id(owner_test), owner_test.id())
            if isinstance(owner_test, unittest.case.TestCase)
            else owner_test.id()
        )
        meta = self._id_lookup.get(key)
        candidate = TestExecutionRecord(
            test_id=key,
            file_path=meta.file_path if meta else "",
            name=meta.name if meta else test.id(),
            runner=TestRunner.UNITTEST.value,
            status=status,
            task_ids=meta.task_ids if meta else (),
            entry_ids=meta.entry_ids if meta else (),
            message=message.strip(),
        )
        prev = self._records_by_id.get(key)
        if prev is None or OUTCOME_SEVERITY[status] > OUTCOME_SEVERITY[prev.status]:
            self._records_by_id[key] = candidate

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

    def addSubTest(self, test: unittest.case.TestCase, subtest: unittest.case.TestCase, err: Any) -> None:
        super().addSubTest(test, subtest, err)
        if err is None:
            return
        exc_type, exc_val, _ = err
        if isinstance(exc_type, type) and issubclass(exc_type, unittest.case.SkipTest):
            self._record(test, TestOutcomeStatus.SKIPPED, f"{subtest}: {exc_val}")
            return
        self._record(
            test,
            TestOutcomeStatus.FAILED,
            f"{subtest}:\n{''.join(traceback.format_exception(*err))}",
        )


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
    live_cases: list[unittest.case.TestCase] = []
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
        live_cases.append(case)
        case_keys[id(case)] = test.test_id
        suite.addTest(case)

    result = _StructuredUnitTestResult(id_lookup, case_keys)
    suite.run(result)
    del live_cases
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
    # Keep per-file subprocess temp trees out of macOS _CS_DARWIN_USER_TEMP_DIR (so parallel tests
    # cannot race with Swift FileManager.default.temporaryDirectory snapshots) and out of /tmp
    # (whose subtrees inherit macOS StdExclusions Time Machine exclusion).
    base_tmp: str | None = None
    if sys.platform == "darwin":
        cache_tmp = Path.home() / ".cache" / "unpolar-unittest"
        try:
            cache_tmp.mkdir(parents=True, exist_ok=True)
            base_tmp = str(cache_tmp)
        except OSError:
            base_tmp = None
    with tempfile.TemporaryDirectory(prefix="unpolar-unittest-", dir=base_tmp) as tmp:
        spec_path = Path(tmp) / "selection.json"
        out_path = Path(tmp) / "records.json"
        sub_tmp = Path(tmp) / "tmp"
        sub_tmp.mkdir()
        spec_path.write_text(json.dumps(_serialize_unittest_spec(tests)), encoding="utf-8")
        sub_env = _clean_runner_env(root)
        sub_env["TMPDIR"] = str(sub_tmp)
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.repo",
                "--root",
                str(root),
                "_exec-unittest",
                "--spec",
                str(spec_path),
                "--output",
                str(out_path),
            ],
            cwd=root,
            env=sub_env,
            capture_output=True,
            text=True,
            check=False,
        )
        if not out_path.is_file():
            detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
            return _failed_records_for_runner_crash(tests, detail)
        raw_records = json.loads(out_path.read_text(encoding="utf-8"))
        return [rec for item in raw_records if (rec := _parse_record_dict(item, "unittest-subprocess")[0]) is not None]


def default_unittest_workers(group_count: int) -> int:
    """Choose bounded worker parallelism for isolated per-file unittest subprocesses."""
    if group_count <= 1:
        return 1
    cap = 4 if os.environ.get("UNPOLAR_IN_B5_CLEAN_CLONE") == "1" else 6
    return min(group_count, max(1, min(os.cpu_count() or 2, cap)))


def _schedule_unittest_groups(tests: list[BehavioralTest]) -> list[list[BehavioralTest]]:
    """Group unittest cases by file path and schedule heaviest files first (LPT)."""
    by_file: dict[str, list[BehavioralTest]] = {}
    for test in tests:
        by_file.setdefault(test.file_path, []).append(test)
    # Schedule clean-clone P01 suite first so all sibling files finish while it runs.
    return [
        by_file[file_path]
        for file_path in sorted(
            by_file,
            key=lambda fp: (0 if fp.endswith("test_p01_foundation.py") else 1, -len(by_file[fp]), fp),
        )
    ]


def run_python_unittest_parallel(
    root: Path,
    tests: list[BehavioralTest],
    *,
    max_workers: int | None = None,
    isolate_single: bool = False,
) -> list[TestExecutionRecord]:
    """Run Python unittest files in parallel isolated subprocesses with deterministic output order."""
    if not tests:
        return []
    groups = _schedule_unittest_groups(tests)
    workers = default_unittest_workers(len(groups)) if max_workers is None else max(1, min(len(groups), max_workers))
    if len(groups) == 1 or workers <= 1:
        return (
            run_python_unittest_subprocess(root, tests) if isolate_single else execute_unittest_in_process(root, tests)
        )

    collected: list[TestExecutionRecord] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_python_unittest_subprocess, root, group) for group in groups]
        for fut in futures:
            collected.extend(fut.result())

    order_index = {test.test_id: idx for idx, test in enumerate(tests)}
    return sorted(collected, key=lambda rec: (order_index.get(rec.test_id, len(order_index)), rec.test_id))


def _match_junit_testcase(
    classname: str,
    raw_name: str,
    tests: list[BehavioralTest],
) -> BehavioralTest | None:
    clean_name = raw_name.split("(", 1)[0].split("[", 1)[0]
    candidates = [t for t in tests if t.name == clean_name]
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    norm_cls = classname.replace("/", ".").replace("::", ".")
    for test in candidates:
        parts = test.test_id.split("::")
        owner = parts[1] if len(parts) == 3 else ""
        stem = Path(test.file_path).with_suffix("").as_posix().replace("/", ".")
        if (owner and norm_cls.endswith(f".{owner}")) or norm_cls == owner or norm_cls.endswith(stem):
            return test
    return None


def _parse_junit_records(
    junit_path: Path,
    tests: list[BehavioralTest],
    runner_name: str,
) -> list[TestExecutionRecord]:
    if not junit_path.is_file():
        return []
    tree = ET.parse(junit_path)
    records: list[TestExecutionRecord] = []
    for case in tree.iter("testcase"):
        meta = _match_junit_testcase(case.attrib.get("classname", ""), case.attrib.get("name", ""), tests)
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
                meta.test_id,
                meta.file_path,
                meta.name,
                runner_name,
                status,
                meta.task_ids,
                meta.entry_ids,
                msg,
            )
        )
    return records


def run_python_pytest(root: Path, tests: list[BehavioralTest]) -> tuple[list[TestExecutionRecord], list[str]]:
    """Run selected pytest behavioral tests via python -m pytest and parse JUnit XML."""
    if not tests:
        return [], []
    probe = subprocess.run(
        [sys.executable, "-m", "pytest", "--version"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if probe.returncode != 0:
        return [], ["BDD-01: selected pytest behavioral tests cannot run because pytest is not installed"]
    with tempfile.TemporaryDirectory(prefix="unpolar-pytest-") as tmp:
        junit_path = Path(tmp) / "junit.xml"
        nodeids = [t.test_id for t in tests]
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", f"--junitxml={junit_path}", *nodeids],
            cwd=root,
            env=_clean_runner_env(root),
            capture_output=True,
            text=True,
            check=False,
        )
        return _parse_junit_records(junit_path, tests, TestRunner.PYTEST.value), []


def build_swift_filter_args(tests: list[BehavioralTest]) -> list[str]:
    """Build anchored `swift test --filter` arguments so sibling @device/@agent/@release tests never run."""
    args: list[str] = []
    for test in tests:
        parts = test.test_id.split("::")
        owner = parts[1] if len(parts) == 3 else ""
        prefix = f"(?:^|\\.){re.escape(owner)}/" if owner and owner != "Global" else r"(?:^|\.)"
        suffix = r"\(" if test.runner is TestRunner.SWIFT_TEST else "$"
        args.extend(["--filter", f"{prefix}{re.escape(test.name)}{suffix}"])
    return args


def run_swift_tests(root: Path, tests: list[BehavioralTest]) -> tuple[list[TestExecutionRecord], list[str]]:
    """Run selected Swift Testing / XCTest cases via `swift test` and parse JUnit XML + text output."""
    if not tests:
        return [], []
    with tempfile.TemporaryDirectory(prefix="unpolar-swift-test-") as tmp:
        tmp_dir = Path(tmp)
        xunit_path = tmp_dir / "swift-xunit.xml"
        filter_args = build_swift_filter_args(tests)
        proc = subprocess.run(
            ["swift", "test", *filter_args, "--xunit-output", str(xunit_path)],
            cwd=root,
            env=_clean_runner_env(root),
            capture_output=True,
            text=True,
            check=False,
        )
        records: list[TestExecutionRecord] = []
        for xml_file in sorted(tmp_dir.glob("swift-xunit*.xml")):
            runner_label = (
                TestRunner.SWIFT_TEST.value if "swift-testing" in xml_file.name else TestRunner.XCUITEST.value
            )
            records.extend(_parse_junit_records(xml_file, tests, runner_label))
        seen_ids = {rec.test_id for rec in records}
        missing = [t for t in tests if t.test_id not in seen_ids]
        if missing:
            combined = f"{proc.stdout}\n{proc.stderr}"
            records.extend(_parse_swift_text_output(combined, missing))
        if not records and proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
            return [], [f"BDD-01: swift test failed before reporting test results: {detail}"]
        return records, []


def _swift_output_matches_test(raw_name: str, test: BehavioralTest) -> bool:
    if test.display_name and raw_name == test.display_name:
        return True
    cleaned = raw_name.split("(", 1)[0]
    if cleaned == test.name:
        return True
    parts = test.test_id.split("::")
    owner = parts[1] if len(parts) == 3 else ""
    if not owner or owner == "Global":
        return cleaned.endswith(f".{test.name}")
    return (
        cleaned.endswith(f".{owner}.{test.name}")
        or cleaned == f"{owner}.{test.name}"
        or cleaned == f"-[{owner} {test.name}]"
        or (cleaned.startswith("-[") and cleaned.endswith(f".{owner} {test.name}]"))
    )


def _parse_swift_text_output(output: str, tests: list[BehavioralTest]) -> list[TestExecutionRecord]:
    status_by_id: dict[str, TestOutcomeStatus] = {}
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
                if _swift_output_matches_test(raw_name, test):
                    prev = status_by_id.get(test.test_id)
                    if prev is None or OUTCOME_SEVERITY[status] > OUTCOME_SEVERITY[prev]:
                        status_by_id[test.test_id] = status
    return [
        TestExecutionRecord(
            t.test_id,
            t.file_path,
            t.name,
            t.runner.value,
            status_by_id[t.test_id],
            t.task_ids,
            t.entry_ids,
        )
        for t in tests
        if t.test_id in status_by_id
    ]


def _vitest_name_candidates(test: BehavioralTest) -> tuple[str, ...]:
    candidates: list[str] = []
    if "::" in test.test_id:
        candidates.append(test.test_id.split("::", 1)[1])
    if test.display_name:
        candidates.append(test.display_name)
    if not candidates:
        candidates.append(test.name)
    return tuple(dict.fromkeys(candidates))


def build_vitest_command(tests: list[BehavioralTest], out_path: Path) -> list[str]:
    """Build a scoped Vitest command anchored to exact selected full test names (Vitest v4 & v5)."""
    files = sorted({t.file_path for t in tests})
    patterns = [re.escape(candidate) for t in tests for candidate in _vitest_name_candidates(t)]
    name_regex = f"^({'|'.join(patterns)})$"
    return [
        "pnpm",
        "exec",
        "vitest",
        "run",
        "-t",
        name_regex,
        "--reporter=json",
        f"--outputFile={out_path}",
        *files,
    ]


def run_vitest_tests(root: Path, tests: list[BehavioralTest]) -> tuple[list[TestExecutionRecord], list[str]]:
    """Run selected Vitest tests with anchored -t filter and JSON reporter."""
    if not tests:
        return [], []
    with tempfile.TemporaryDirectory(prefix="unpolar-vitest-") as tmp:
        out_path = Path(tmp) / "vitest.json"
        cmd = build_vitest_command(tests, out_path)
        local_vitest = root / "node_modules" / ".bin" / "vitest"
        if cmd[:3] == ["pnpm", "exec", "vitest"] and local_vitest.is_file():
            cmd = [str(local_vitest), *cmd[3:]]
        try:
            proc = subprocess.run(
                cmd,
                cwd=root,
                env=_clean_runner_env(root),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return [], ["BDD-01: vitest timed out after 120s"]
        if not out_path.is_file():
            detail = (proc.stderr or proc.stdout).strip()
            return [], [f"BDD-01: vitest failed to produce JSON results: {detail}"]
        return _parse_vitest_json(root, out_path, tests), []


def _parse_vitest_json(root: Path, out_path: Path, tests: list[BehavioralTest]) -> list[TestExecutionRecord]:
    data = json.loads(out_path.read_text(encoding="utf-8"))
    resolved_root = root.resolve()
    by_key = {
        ((resolved_root / t.file_path).resolve(), candidate): t
        for t in tests
        for candidate in _vitest_name_candidates(t)
    }
    records: list[TestExecutionRecord] = []
    for suite in data.get("testResults", []):
        raw_suite = str(suite.get("name", ""))
        suite_path = Path(raw_suite)
        resolved_suite = suite_path.resolve() if suite_path.is_absolute() else (resolved_root / suite_path).resolve()
        for assertion in suite.get("assertionResults", []):
            title = str(assertion.get("title", ""))
            ancestors = assertion.get("ancestorTitles", [])
            full_name = (
                str(assertion.get("fullName", "")).strip()
                or " ".join([*(str(a) for a in ancestors if isinstance(a, str)), title]).strip()
            )
            matched = by_key.get((resolved_suite, full_name))
            if matched is None:
                continue
            raw_status = str(assertion.get("status", "failed"))
            status = (
                TestOutcomeStatus.PASSED
                if raw_status == "passed"
                else (
                    TestOutcomeStatus.SKIPPED
                    if raw_status in ("skipped", "pending", "todo")
                    else TestOutcomeStatus.FAILED
                )
            )
            messages = assertion.get("failureMessages", [])
            msg = "\n".join(str(m) for m in messages) if isinstance(messages, list) else ""
            records.append(
                TestExecutionRecord(
                    matched.test_id,
                    matched.file_path,
                    matched.name,
                    TestRunner.VITEST.value,
                    status,
                    matched.task_ids,
                    matched.entry_ids,
                    msg,
                )
            )
    return records
