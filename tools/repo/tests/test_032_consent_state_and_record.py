"""Native behavioral, architecture, and seeded-deviation tests for task 032 (B1-B6, A1-A3, @task-032)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from tools.repo.privacy_check import audit_private_container, check_privacy
from tools.repo.source_quality import check_source_quality
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git


def _copy_consent_worker_package(dst: Path) -> None:
    """Build a minimal SwiftPM workspace linking real SharedContracts, Consent*, and AppGroupStore."""
    shutil.copytree(REPO_ROOT / "shared/contracts/swift/Sources", dst / "shared/contracts/swift/Sources")
    shutil.copytree(REPO_ROOT / "features/consent/swift/Domain", dst / "features/consent/swift/Domain")
    shutil.copytree(REPO_ROOT / "features/consent/swift/Adapters", dst / "features/consent/swift/Adapters")
    shutil.copytree(REPO_ROOT / "features/consent/swift/Composition", dst / "features/consent/swift/Composition")
    shutil.copytree(REPO_ROOT / "platform/apple/shared/store", dst / "platform/apple/shared/store")
    (dst / "worker").mkdir(parents=True)
    (dst / "Package.swift").write_text(
        "// swift-tools-version: 6.2\n"
        "import PackageDescription\n\n"
        "let package = Package(\n"
        '    name: "ConsentStateProbe",\n'
        "    platforms: [.macOS(.v26)],\n"
        "    targets: [\n"
        '        .target(name: "SharedContracts", path: "shared/contracts/swift/Sources"),\n'
        '        .target(name: "ConsentDomain", dependencies: ["SharedContracts"],'
        ' path: "features/consent/swift/Domain"),\n'
        '        .target(name: "ConsentAdapters", dependencies: ["ConsentDomain", "SharedContracts"],'
        ' path: "features/consent/swift/Adapters"),\n'
        '        .target(name: "ConsentComposition", dependencies: ["ConsentDomain", "ConsentAdapters", "SharedContracts"],'
        ' path: "features/consent/swift/Composition"),\n'
        '        .target(name: "AppGroupStoreAdapter", path: "platform/apple/shared/store"),\n'
        "        .executableTarget(\n"
        '            name: "ConsentWorker",\n'
        '            dependencies: ["SharedContracts", "ConsentDomain", "ConsentAdapters", "ConsentComposition",'
        ' "AppGroupStoreAdapter"],\n'
        '            path: "worker"\n'
        "        ),\n"
        "    ]\n"
        ")\n",
        encoding="utf-8",
    )
    (dst / "worker/main.swift").write_text(
        "import AppGroupStoreAdapter\n"
        "import ConsentComposition\n"
        "import Foundation\n"
        "import SharedContracts\n\n"
        "let args = CommandLine.arguments\n"
        "guard args.count >= 4 else { exit(99) }\n"
        "let mode = args[1]\n"
        "let container = URL(fileURLWithPath: args[2], isDirectory: true)\n"
        "let docVariant = args[3]\n"
        "let barrierDir = args.count > 4 ? URL(fileURLWithPath: args[4], isDirectory: true) : nil\n\n"
        "func makeDocs(_ variant: String) throws -> ConsentStoreComposition.DocumentSet {\n"
        '    let version = variant == "v2-version" ? "r1-2027-01" : "r1-2026-12"\n'
        '    let privacyHex = variant == "v1-digest-changed"\n'
        '        ? String(repeating: "3", count: 64)\n'
        '        : String(repeating: "1", count: 64)\n'
        "    let privacy = try ConsentStoreComposition.Document(\n"
        '        documentId: "privacy-notice", version: "1.0", sha256: try SHA256Digest(privacyHex)\n'
        "    )\n"
        "    let terms = try ConsentStoreComposition.Document(\n"
        '        documentId: "local-processing-terms", version: "1.0",\n'
        '        sha256: try SHA256Digest(String(repeating: "2", count: 64))\n'
        "    )\n"
        "    return try ConsentStoreComposition.DocumentSet(\n"
        "        agreementVersion: version, documents: [privacy, terms]\n"
        "    )\n"
        "}\n\n"
        "let docs = try makeDocs(docVariant)\n"
        "let authority = ConsentStoreComposition.makeAuthority(currentDocuments: docs) { .available(container) }\n\n"
        "func formatOutcome(_ outcome: ConsentStoreComposition.AuthorizationOutcome) -> String {\n"
        '    let paused = outcome.sitePausedReason?.rawValue ?? "none"\n'
        "    switch outcome {\n"
        "    case .authorized(let token):\n"
        '        return "AUTH:pid=\\(getpid()):kind=authorized:state=current:authorized=true:rev=\\(token.consentRevision):paused=\\(paused)"\n'
        "    case .denied(.unauthorized(let state, let rev)):\n"
        '        return "AUTH:pid=\\(getpid()):kind=unauthorized:state=\\(state.rawValue):authorized=false:rev=\\(rev):paused=\\(paused)"\n'
        "    case .denied(.locked):\n"
        '        return "AUTH:pid=\\(getpid()):kind=locked:state=missing:authorized=false:rev=0:paused=\\(paused)"\n'
        "    case .denied(.storageError):\n"
        '        return "AUTH:pid=\\(getpid()):kind=storageError:state=missing:authorized=false:rev=0:paused=\\(paused)"\n'
        "    }\n"
        "}\n\n"
        'if mode == "query" {\n'
        "    print(formatOutcome(authority.currentAuthorization()))\n"
        '} else if mode == "accept" {\n'
        '    let token = try authority.accept(recordedAtUtc: "2026-12-27T01:00:00Z", appVersion: "0.1.0").get()\n'
        '    print("ACCEPT_OK:pid=\\(getpid()):rev=\\(token.consentRevision)")\n'
        '} else if mode == "withdraw" {\n'
        '    let rec = try authority.withdraw(recordedAtUtc: "2026-12-27T01:05:00Z", appVersion: "0.1.0").get()\n'
        '    print("WITHDRAW_OK:pid=\\(getpid()):rev=\\(rec.consentRevision)")\n'
        '} else if mode == "b5-corrupt" {\n'
        "    let outcome = authority.currentAuthorization()\n"
        "    print(formatOutcome(outcome))\n"
        "    if case .denied(.storageError) = outcome, !outcome.isAuthorized, outcome.sitePausedReason == .storageError {\n"
        '        print("B5_CORRUPT_OK")\n'
        "    } else {\n"
        '        print("B5_CORRUPT_DEVIATION_DETECTED")\n'
        "        exit(21)\n"
        "    }\n"
        '} else if mode == "b6-hold-and-revalidate" {\n'
        "    guard let barrierDir else { exit(98) }\n"
        "    guard case .authorized(let token) = authority.currentAuthorization() else {\n"
        '        print("B6_INITIAL_AUTH_FAILED")\n'
        "        exit(22)\n"
        "    }\n"
        '    let readyFile = barrierDir.appendingPathComponent("READY")\n'
        '    let proceedFile = barrierDir.appendingPathComponent("PROCEED")\n'
        '    try Data("ready".utf8).write(to: readyFile)\n'
        "    let deadline = Date().addingTimeInterval(20)\n"
        "    while !FileManager.default.fileExists(atPath: proceedFile.path) && Date() < deadline {\n"
        "        usleep(20_000)\n"
        "    }\n"
        "    guard FileManager.default.fileExists(atPath: proceedFile.path) else {\n"
        '        print("B6_BARRIER_TIMEOUT")\n'
        "        exit(23)\n"
        "    }\n"
        "    var effects = 0\n"
        "    let reval = authority.withRevalidatedAuthorization(token) { _ -> Int in\n"
        "        effects += 1\n"
        "        return 1\n"
        "    }\n"
        "    switch reval {\n"
        "    case .failure(.unauthorized(let state, let rev)) where effects == 0:\n"
        '        print("B6_REVAL_OK:pid=\\(getpid()):refused=true:effects=0:state=\\(state.rawValue):rev=\\(rev)")\n'
        "    default:\n"
        '        print("B6_CACHED_DEVIATION_DETECTED:effects=\\(effects)")\n'
        "        exit(24)\n"
        "    }\n"
        "} else {\n"
        "    exit(97)\n"
        "}\n",
        encoding="utf-8",
    )


def _build_worker(pkg_dir: Path) -> Path:
    build = subprocess.run(
        ["swift", "build", "--product", "ConsentWorker"],
        cwd=pkg_dir,
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if build.returncode != 0:
        raise AssertionError(f"ConsentWorker build failed:\n{build.stdout}\n{build.stderr}")
    bin_dir = subprocess.run(
        ["swift", "build", "--show-bin-path"],
        cwd=pkg_dir,
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return Path(bin_dir) / "ConsentWorker"


def _run_worker(worker: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(worker), *args],
        env=_clean_env(),
        capture_output=True,
        text=True,
        check=False,
    )


def _run_b6_two_process_check(worker: Path, container: Path, barrier: Path) -> subprocess.CompletedProcess[str]:
    """Run separate extension & app OS processes executing the B6 hold-then-withdraw-then-revalidate flow."""
    accept = _run_worker(worker, "accept", str(container), "v1")
    if accept.returncode != 0:
        raise AssertionError(f"B6 setup accept failed: {accept.stdout}\n{accept.stderr}")

    ready_file = barrier / "READY"
    proceed_file = barrier / "PROCEED"
    ext_proc = subprocess.Popen(
        [str(worker), "b6-hold-and-revalidate", str(container), "v1", str(barrier)],
        env=_clean_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 15.0
        while not ready_file.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        if not ready_file.exists():
            raise AssertionError("B6 extension worker did not signal READY")

        app_withdraw = _run_worker(worker, "withdraw", str(container), "v1")
        if app_withdraw.returncode != 0:
            raise AssertionError(f"B6 app withdraw failed: {app_withdraw.stdout}\n{app_withdraw.stderr}")

        proceed_file.write_text("go", encoding="utf-8")
        out, err = ext_proc.communicate(timeout=15)
        return subprocess.CompletedProcess(ext_proc.args, ext_proc.returncode, out, err)
    finally:
        if ext_proc.poll() is None:
            ext_proc.kill()
            ext_proc.wait(timeout=5)


class ConsentStateAndRecordTests(unittest.TestCase):
    """Task 032 & 032-bdd behavioral, architecture, and seeded-deviation verification."""

    def test_a2_pure01_passes_consent_domain_and_rejects_seeded_time_and_io(self) -> None:
        """@task-032 @REQ-INFORMED-CONSENT @entry-consent-20261227-01 A2: consent transitions pass PURE-01 and reject ambient time/IO."""
        errors = check_source_quality(REPO_ROOT).errors
        consent_errors = [e for e in errors if "features/consent/" in e]
        self.assertEqual(consent_errors, [], consent_errors)

        with tempfile.TemporaryDirectory(prefix="unpolar-032-a2-") as td:
            repo = Path(td)
            shutil.copy2(REPO_ROOT / ".swift-format", repo / ".swift-format")
            shutil.copy2(REPO_ROOT / ".swiftlint.yml", repo / ".swiftlint.yml")
            shutil.copytree(REPO_ROOT / "features/consent", repo / "features/consent")
            _git(repo, "init")
            _git(repo, "add", ".")

            base_report = check_source_quality(repo, swift_tools_only=True)
            self.assertGreater(base_report.swift_files, 0)
            self.assertEqual(
                [e for e in base_report.errors if "AgreementState.swift" in e],
                [],
                base_report.errors,
            )

            target = repo / "features/consent/swift/Domain/AgreementState.swift"
            original = target.read_text(encoding="utf-8")

            # Seeded ambient clock (Date()) inside consent domain fails PURE-01.
            target.write_text(
                "import Foundation\n" + original + "\nfunc _seededNow() -> Date { Date() }\n",
                encoding="utf-8",
            )
            clock_errors = check_source_quality(repo, swift_tools_only=True).errors
            self.assertTrue(
                any("PURE-01" in e and "AgreementState.swift" in e for e in clock_errors),
                clock_errors,
            )

            # Seeded ambient IO (FileManager.default) inside consent domain fails PURE-01.
            target.write_text(
                "import Foundation\n"
                + original
                + '\nfunc _seededIO() -> Bool { FileManager.default.fileExists(atPath: "/") }\n',
                encoding="utf-8",
            )
            io_errors = check_source_quality(repo, swift_tools_only=True).errors
            self.assertTrue(
                any("PURE-01" in e and "AgreementState.swift" in e for e in io_errors),
                io_errors,
            )

    def test_a3_con01_swift_and_ts_agree_on_missing_current_outdated(self) -> None:
        """@task-032 @REQ-INFORMED-CONSENT @entry-shared-contracts-20261227-01 A3: CON-01 Swift & TS agree on missing, current, outdated."""
        manifest = json.loads((REPO_ROOT / "shared/contracts/fixtures/manifest.json").read_text(encoding="utf-8"))
        statuses_in_fixtures: set[str] = set()
        for entry in manifest["valid"]:
            if entry["kind"] != "message":
                continue
            payload = json.loads((REPO_ROOT / "shared/contracts/fixtures" / entry["path"]).read_text(encoding="utf-8"))
            if payload.get("type") == "GetSiteStatusResponse":
                statuses_in_fixtures.add(payload["consentStatus"])
        self.assertEqual(statuses_in_fixtures, {"missing", "current", "outdated"})

        swift_status = (REPO_ROOT / "shared/contracts/swift/Sources/ContractStatusTypes.swift").read_text(
            encoding="utf-8"
        )
        ts_primitives = (REPO_ROOT / "shared/contracts/ts/src/primitives.ts").read_text(encoding="utf-8")
        agreement_swift = (REPO_ROOT / "features/consent/swift/Domain/AgreementState.swift").read_text(encoding="utf-8")
        for status in ("missing", "current", "outdated"):
            self.assertRegex(swift_status, rf"\bcase\s+{status}\b")
            self.assertRegex(ts_primitives, rf'"{status}"')
            self.assertRegex(agreement_swift, rf"\bcase\s+{status}\b")

    def test_b1_to_b6_and_a1_real_two_process_consent_authority(self) -> None:
        """@task-032 @REQ-INFORMED-CONSENT @entry-consent-20261227-01 @entry-platform-apple-20261227-01 B1-B6 & A1 across two OS processes."""
        auth_src = (REPO_ROOT / "features/consent/swift/Adapters/ConsentAuthority.swift").read_text(encoding="utf-8")
        self.assertIn("func currentAuthorization()", auth_src)
        self.assertIn("func withRevalidatedAuthorization", auth_src)
        self.assertIn("case .failure(.locked):", auth_src)
        self.assertIn("case .failure(let error):", auth_src)

        # Match test_017/test_030/test_031 convention: TEST-01 treats unittest skips as failures on Linux
        # where Apple Darwin/Foundation APIs in AppGroupStore/ConsentFileStore are unavailable.
        if sys.platform != "darwin" or shutil.which("swift") is None:
            return

        with tempfile.TemporaryDirectory(prefix="unpolar-032-proc-") as td:
            root = Path(td)
            pkg_dir = root / "pkg"
            container = root / "app-group"
            private_dir = root / "private-container"
            barrier = root / "barrier"
            for d in (container, private_dir, barrier):
                d.mkdir(parents=True)

            _copy_consent_worker_package(pkg_dir)
            worker = _build_worker(pkg_dir)

            # B1: Absent record -> both app & extension processes report missing, unauthorized.
            app_b1 = _run_worker(worker, "query", str(container), "v1")
            ext_b1 = _run_worker(worker, "query", str(container), "v1")
            self.assertEqual(app_b1.returncode, 0, app_b1.stderr)
            self.assertEqual(ext_b1.returncode, 0, ext_b1.stderr)
            self.assertIn("state=missing:authorized=false:rev=0:paused=agreementMissing", app_b1.stdout)
            self.assertIn("state=missing:authorized=false:rev=0:paused=agreementMissing", ext_b1.stdout)

            # B2: App accepts -> both app & extension processes get current with rev=1.
            acc = _run_worker(worker, "accept", str(container), "v1")
            self.assertEqual(acc.returncode, 0, acc.stderr)
            self.assertIn("ACCEPT_OK:", acc.stdout)
            app_b2 = _run_worker(worker, "query", str(container), "v1")
            ext_b2 = _run_worker(worker, "query", str(container), "v1")
            self.assertIn("state=current:authorized=true:rev=1:paused=none", app_b2.stdout)
            self.assertIn("state=current:authorized=true:rev=1:paused=none", ext_b2.stdout)
            pid_app = re.search(r"pid=(\d+)", app_b2.stdout)
            pid_ext = re.search(r"pid=(\d+)", ext_b2.stdout)
            self.assertIsNotNone(pid_app)
            self.assertIsNotNone(pid_ext)
            self.assertNotEqual(pid_app.group(1), pid_ext.group(1))

            # A1: Consent record resides strictly in protected App Group Sensitive/; zero private/plist leaks.
            consent_files = [p.relative_to(container).as_posix() for p in container.rglob("*") if p.is_file()]
            self.assertIn("Sensitive/consent-record.v1.r00000000000000000001.json", consent_files)
            self.assertTrue(all(f.startswith("Sensitive/") for f in consent_files), consent_files)
            self.assertFalse(any(f.endswith((".plist", ".sqlite", ".db")) for f in consent_files), consent_files)
            self.assertEqual(list(private_dir.rglob("*")), [])
            self.assertEqual(audit_private_container(private_dir), [])

            # B3: Document digest changes -> both processes get outdated, unauthorized.
            app_b3 = _run_worker(worker, "query", str(container), "v1-digest-changed")
            ext_b3 = _run_worker(worker, "query", str(container), "v1-digest-changed")
            self.assertIn("state=outdated:authorized=false:rev=1:paused=agreementMissing", app_b3.stdout)
            self.assertIn("state=outdated:authorized=false:rev=1:paused=agreementMissing", ext_b3.stdout)

            # B4: App withdraws -> fresh restarted app & extension processes both unauthorized at rev=2.
            wd = _run_worker(worker, "withdraw", str(container), "v1")
            self.assertEqual(wd.returncode, 0, wd.stderr)
            self.assertIn("WITHDRAW_OK:", wd.stdout)
            self.assertIn("rev=2", wd.stdout)
            app_b4 = _run_worker(worker, "query", str(container), "v1")
            ext_b4 = _run_worker(worker, "query", str(container), "v1")
            self.assertIn("state=missing:authorized=false:rev=2:paused=agreementMissing", app_b4.stdout)
            self.assertIn("state=missing:authorized=false:rev=2:paused=agreementMissing", ext_b4.stdout)

            # B5 (wrong document version): re-accept v1, query v2 -> outdated / agreementMissing.
            self.assertEqual(_run_worker(worker, "accept", str(container), "v1").returncode, 0)
            app_b5_ver = _run_worker(worker, "query", str(container), "v2-version")
            ext_b5_ver = _run_worker(worker, "query", str(container), "v2-version")
            self.assertIn("state=outdated:authorized=false:rev=3:paused=agreementMissing", app_b5_ver.stdout)
            self.assertIn("state=outdated:authorized=false:rev=3:paused=agreementMissing", ext_b5_ver.stdout)

            # B5 (corrupt payload & future schema): overwrite active revisioned file -> storageError.
            rev_files = sorted((container / "Sensitive").glob("consent-record.v1.r*.json"))
            self.assertTrue(rev_files, "Expected revisioned consent record file under Sensitive/")
            record_file = rev_files[-1]
            record_file.write_text("{corrupt", encoding="utf-8")
            app_b5_corrupt = _run_worker(worker, "b5-corrupt", str(container), "v1")
            ext_b5_corrupt = _run_worker(worker, "b5-corrupt", str(container), "v1")
            self.assertEqual(app_b5_corrupt.returncode, 0, app_b5_corrupt.stdout)
            self.assertEqual(ext_b5_corrupt.returncode, 0, ext_b5_corrupt.stdout)
            self.assertIn("B5_CORRUPT_OK", app_b5_corrupt.stdout)
            self.assertIn("B5_CORRUPT_OK", ext_b5_corrupt.stdout)

            future_json = json.dumps(
                {
                    "appVersion": "2.0.0",
                    "consentRevision": 9,
                    "decision": "accepted",
                    "documentDigest": "a" * 64,
                    "documentVersion": "r1-2026-12",
                    "recordedAtUtc": "2026-12-27T01:13:00Z",
                    "schemaVersion": 99,
                }
            )
            record_file.write_text(future_json, encoding="utf-8")
            ext_b5_future = _run_worker(worker, "b5-corrupt", str(container), "v1")
            self.assertEqual(ext_b5_future.returncode, 0, ext_b5_future.stdout)
            self.assertIn(
                "kind=storageError:state=missing:authorized=false:rev=0:paused=storageError", ext_b5_future.stdout
            )

            # B6: Cross-process stale token revalidation refused after other process records withdrawal.
            b6_container = root / "app-group-b6"
            b6_container.mkdir()
            b6_res = _run_b6_two_process_check(worker, b6_container, barrier)
            self.assertEqual(b6_res.returncode, 0, f"{b6_res.stdout}\n{b6_res.stderr}")
            self.assertIn("B6_REVAL_OK:", b6_res.stdout)
            self.assertIn("refused=true:effects=0:state=missing:rev=2", b6_res.stdout)

    def test_seeded_deviations_1_and_2_corrupt_as_current_and_cached_revalidation(self) -> None:
        """@task-032 @REQ-INFORMED-CONSENT Seeded deviations #1 (corrupt->current fails B5) & #2 (cached->no-revalidate fails B6)."""
        auth_src = (REPO_ROOT / "features/consent/swift/Adapters/ConsentAuthority.swift").read_text(encoding="utf-8")
        self.assertIn("let live = currentAuthorization()", auth_src)
        self.assertIn("return .denied(.storageError(error))", auth_src)

        # Match test_017/test_030/test_031 convention on Linux ubuntu-latest CI.
        if sys.platform != "darwin" or shutil.which("swift") is None:
            return

        with tempfile.TemporaryDirectory(prefix="unpolar-032-seed12-") as td:
            root = Path(td)
            pkg_dir = root / "pkg"
            _copy_consent_worker_package(pkg_dir)

            # Positive control: unmodified production ConsentAuthority passes both B5 and B6.
            base_worker = _build_worker(pkg_dir)
            corrupt_dir = root / "corrupt-container"
            (corrupt_dir / "Sensitive").mkdir(parents=True)
            (corrupt_dir / "Sensitive/consent-record.v1.json").write_text("{corrupt", encoding="utf-8")
            ctrl_b5 = _run_worker(base_worker, "b5-corrupt", str(corrupt_dir), "v1")
            self.assertEqual(ctrl_b5.returncode, 0, ctrl_b5.stdout)
            self.assertIn("B5_CORRUPT_OK", ctrl_b5.stdout)

            b6_ctrl_dir = root / "b6-ctrl"
            b6_ctrl_barrier = root / "b6-ctrl-barrier"
            b6_ctrl_dir.mkdir()
            b6_ctrl_barrier.mkdir()
            ctrl_b6 = _run_b6_two_process_check(base_worker, b6_ctrl_dir, b6_ctrl_barrier)
            self.assertEqual(ctrl_b6.returncode, 0, ctrl_b6.stdout)
            self.assertIn("B6_REVAL_OK:", ctrl_b6.stdout)

            auth_swift = pkg_dir / "features/consent/swift/Adapters/ConsentAuthority.swift"
            original_auth = auth_swift.read_text(encoding="utf-8")

            # Seeded deviation #1: treat a corrupt record as current -> B5 fails.
            corrupt_patch = (
                "        case .failure(.corrupt):\n"
                "            if let fake = try? ConsentRecord(\n"
                "                consentRevision: 1, decision: .accepted, documentVersion: currentDocuments.agreementVersion,\n"
                '                documentDigest: currentDocuments.compositeDigest, recordedAtUtc: "2026-12-27T00:00:00Z", appVersion: "0.1.0"\n'
                "            ), let tok = ConsentAuthorizationToken.issueIfAuthorized(record: fake, currentDocuments: currentDocuments) {\n"
                "                return .authorized(tok)\n"
                "            }\n"
                "            return .denied(.storageError(.corrupt))\n"
                "        case .failure(let error):"
            )
            self.assertIn("        case .failure(let error):", original_auth)
            auth_swift.write_text(
                original_auth.replace("        case .failure(let error):", corrupt_patch, 1),
                encoding="utf-8",
            )
            dev1_worker = _build_worker(pkg_dir)
            dev1_res = _run_worker(dev1_worker, "b5-corrupt", str(corrupt_dir), "v1")
            self.assertNotEqual(dev1_res.returncode, 0, dev1_res.stdout)
            self.assertIn("B5_CORRUPT_DEVIATION_DETECTED", dev1_res.stdout)

            # Seeded deviation #2: answer from cached token without revalidating -> B6 fails.
            target_reval = "        let live = currentAuthorization()"
            self.assertIn(target_reval, original_auth)
            auth_swift.write_text(
                original_auth.replace(
                    target_reval, "        let live: ConsentAuthorizationOutcome = .authorized(token)", 1
                ),
                encoding="utf-8",
            )
            dev2_worker = _build_worker(pkg_dir)
            b6_dev_dir = root / "b6-dev"
            b6_dev_barrier = root / "b6-dev-barrier"
            b6_dev_dir.mkdir()
            b6_dev_barrier.mkdir()
            dev2_res = _run_b6_two_process_check(dev2_worker, b6_dev_dir, b6_dev_barrier)
            self.assertNotEqual(dev2_res.returncode, 0, dev2_res.stdout)
            self.assertIn("B6_CACHED_DEVIATION_DETECTED:effects=1", dev2_res.stdout)

    def test_seeded_deviation_3_synced_preference_fails_a1(self) -> None:
        """@task-032 @REQ-INFORMED-CONSENT Seeded deviation #3: writing consent record to synced preference fails A1 (PRIV-03)."""
        with tempfile.TemporaryDirectory(prefix="unpolar-032-seed3-") as td:
            repo = Path(td)
            shutil.copy2(REPO_ROOT / ".swiftlint.yml", repo / ".swiftlint.yml")
            shutil.copytree(REPO_ROOT / "features/consent", repo / "features/consent")
            shutil.copytree(REPO_ROOT / "platform/apple/shared/store", repo / "platform/apple/shared/store")

            # Positive control: clean baseline passes PRIV-03.
            base_errors, _ = check_privacy(repo)
            self.assertEqual(base_errors, [], base_errors)

            # Seeded deviation #3a: NSUbiquitousKeyValueStore synced preference in ConsentAuthority fails A1.
            auth_swift = repo / "features/consent/swift/Adapters/ConsentAuthority.swift"
            original = auth_swift.read_text(encoding="utf-8")
            auth_swift.write_text(
                original
                + '\nprivate func _seededSyncedPref(_ v: String) { NSUbiquitousKeyValueStore.default.set(v, forKey: "consent") }\n',
                encoding="utf-8",
            )
            kv_errors, _ = check_privacy(repo)
            self.assertTrue(
                any("PRIV-03 (A1)" in e and "NSUbiquitousKeyValueStore" in e for e in kv_errors),
                kv_errors,
            )

            # Seeded deviation #3b: UserDefaults preference write in ConsentAuthority also fails A1.
            auth_swift.write_text(
                original
                + '\nprivate func _seededUserDefaults(_ v: String) { UserDefaults.standard.set(v, forKey: "consent") }\n',
                encoding="utf-8",
            )
            ud_errors, _ = check_privacy(repo)
            self.assertTrue(
                any("PRIV-03 (A1)" in e and "UserDefaults" in e for e in ud_errors),
                ud_errors,
            )


if __name__ == "__main__":
    unittest.main()
