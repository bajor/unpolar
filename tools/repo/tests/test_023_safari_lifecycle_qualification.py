"""Native behavioral and architecture tests for task 023 (A1-A3 and seeded deviations, @task-023)."""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

from tools.repo.tests.test_p01_foundation import REPO_ROOT

QUAL_JSON = REPO_ROOT / "docs" / "safari-lifecycle-qualification.json"
QUAL_MD = REPO_ROOT / "docs" / "safari-lifecycle-qualification.md"
SYNCED_CONTRACT = REPO_ROOT / "docs" / "architecture" / "specs" / "state-freshness-contract.yaml"
PROD_MANIFEST = REPO_ROOT / "platform" / "web-extension" / "manifest.json"
FIXTURE_MANIFEST = REPO_ROOT / "platform" / "web-extension" / "test" / "fixtures" / "manifest.fixture.json"

REQUIRED_29_5_ROW_IDS = frozenset(
    {
        "floor-ipad",
        "floor-iphone",
        "floor-mac",
        "admitted-iphone-15-pro-16",
        "admitted-ipad-m1-m2",
        "admitted-ipad-mini-a17-pro",
        "admitted-mac-m1-m3",
    }
)
REQUIRED_FLOOR_IDS = frozenset({"floor-ipad", "floor-mac"})
VALID_ROW_STATUSES = frozenset({"observed", "missing"})
RAW_SECRET_PATTERNS = (
    re.compile(r"\b00008\d{3}-[0-9A-Fa-f]{16}\b"),
    re.compile(r"/Users/[^/\s]+"),
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
)
PERSISTENT_CAPTURE_PATTERNS = (
    re.compile(r"\blocalStorage\b"),
    re.compile(r"\bstorage\.local\b"),
    re.compile(r"\bindexedDB\b"),
)


def validate_qualification_matrix(payload: dict[str, Any]) -> None:
    """Validate section 29.5 device coverage rows are explicitly observed or missing (A1)."""
    rows = payload.get("device_coverage_matrix_29_5")
    if not isinstance(rows, list):
        raise ValueError("device_coverage_matrix_29_5 must be a list")
    by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        row_id = row.get("row_id")
        if not isinstance(row_id, str) or row_id in by_id:
            raise ValueError(f"Invalid or duplicate matrix row_id: {row_id!r}")
        by_id[row_id] = row
        _validate_single_matrix_row(row_id, row)
    missing_rows = REQUIRED_29_5_ROW_IDS - set(by_id)
    if missing_rows:
        raise ValueError(f"Missing section 29.5 rows: {sorted(missing_rows)}")
    for req_id in REQUIRED_FLOOR_IDS:
        if by_id[req_id].get("status") != "observed":
            raise ValueError(f"Required floor row {req_id!r} must be observed")


def _validate_single_matrix_row(row_id: str, row: dict[str, Any]) -> None:
    status = row.get("status")
    if status not in VALID_ROW_STATUSES:
        raise ValueError(f"Row {row_id!r} has invalid status {status!r}; must be 'observed' or 'missing'")
    scenarios = row.get("scenarios_passed")
    if not isinstance(scenarios, list):
        raise ValueError(f"Row {row_id!r} scenarios_passed must be a list")
    if status == "observed":
        for field in ("os_version", "safari_version", "hardware_id", "evidence_summary"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"Observed row {row_id!r} missing required evidence field {field!r}")
        if not scenarios:
            raise ValueError(f"Observed row {row_id!r} must list passed scenarios")
    elif scenarios:
        raise ValueError(f"Missing row {row_id!r} must not claim passed scenarios")


def validate_freshness_contract(
    contract: dict[str, Any],
    qualification: dict[str, Any],
    prod_manifest: dict[str, Any],
    fixture_manifest: dict[str, Any],
) -> None:
    """Validate authoritative contract against task 023 observations and R1 boundaries (A2)."""
    _validate_contract_assumptions(contract, qualification)
    _validate_no_polling_or_push(contract)
    _validate_no_optional_host_grants(prod_manifest, fixture_manifest)


def _validate_contract_assumptions(contract: dict[str, Any], qualification: dict[str, Any]) -> None:
    qual_by_id = {item["id"]: item for item in qualification.get("assumptions_verified", [])}
    assumptions = contract.get("safari_assumptions_for_023")
    if not isinstance(assumptions, list) or not assumptions:
        raise ValueError("safari_assumptions_for_023 must be non-empty")
    for item in assumptions:
        aid = item.get("id")
        status = item.get("status")
        if status not in {"verified", "refuted", "partial"}:
            raise ValueError(f"Assumption {aid!r} is unresolved or invalid: {status!r}")
        obs = item.get("observation_ref")
        if not isinstance(obs, str) or "023" not in obs:
            raise ValueError(f"Assumption {aid!r} missing task 023 observation_ref")
        if status == "partial":
            missing = item.get("missing")
            if not isinstance(missing, list) or not missing:
                raise ValueError(f"Partial assumption {aid!r} must list explicit missing cases")
        if status == "refuted":
            fb = item.get("fallback_if_refuted")
            if not isinstance(fb, str) or not fb.strip():
                raise ValueError(f"Refuted assumption {aid!r} must specify an active fallback")
        if aid not in qual_by_id:
            raise ValueError(f"Assumption {aid!r} missing from qualification record")
        if qual_by_id[aid].get("contract_status") != status:
            raise ValueError(f"Assumption {aid!r} status mismatch between contract and qualification")


def _validate_no_polling_or_push(contract: dict[str, Any]) -> None:
    counts = contract.get("message_counts") or {}
    if counts.get("polling_timer_messages") != 0:
        raise ValueError("polling_timer_messages must remain 0")
    if counts.get("app_to_page_push_messages") != 0:
        raise ValueError("app_to_page_push_messages must remain 0")
    for case in contract.get("lifecycle_cases") or []:
        cid = case.get("id")
        if case.get("uses_constant_polling") is not False:
            raise ValueError(f"Lifecycle case {cid!r} must forbid constant polling")
        if case.get("uses_app_to_page_push") is not False:
            raise ValueError(f"Lifecycle case {cid!r} must forbid app-to-page push")
        if case.get("requires_always_running_app") is not False:
            raise ValueError(f"Lifecycle case {cid!r} must not require an always-running app")


def _validate_no_optional_host_grants(
    prod_manifest: dict[str, Any],
    fixture_manifest: dict[str, Any],
) -> None:
    if prod_manifest.get("optional_host_permissions") != ["https://*/*"]:
        raise ValueError("production manifest must declare exact optional_host_permissions ['https://*/*'] (ADR-0098)")
    if "optional_host_permissions" in fixture_manifest:
        raise ValueError("fixture manifest must not declare optional_host_permissions")
    for label, manifest in (("production", prod_manifest), ("fixture", fixture_manifest)):
        hosts = manifest.get("host_permissions") or []
        if "<all_urls>" in hosts or "https://*/*" in hosts or "*://*/*" in hosts:
            raise ValueError(f"{label} manifest must not declare broad wildcard host grants")


class Task023SafariLifecycleQualificationTests(unittest.TestCase):
    """@task-023 @REQ-SITE-CHOICE @entry-platform-web-extension-20261225-01 architecture checks (A1-A3) and seeded deviation proofs."""

    def test_a1_device_coverage_matrix_labels_observed_or_missing(self) -> None:
        """@task-023 A1: Given every 29.5 row, qualification labels it observed or missing."""
        payload = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        validate_qualification_matrix(payload)
        md_text = QUAL_MD.read_text(encoding="utf-8")
        for row_id in REQUIRED_29_5_ROW_IDS:
            self.assertIn(f"`{row_id}`", md_text)

    def test_a2_authoritative_contract_updated_without_polling_or_broad_grants(self) -> None:
        """@task-023 A2: Synced contract reflects 023 observations with zero polling or broad grants."""
        contract = yaml.safe_load(SYNCED_CONTRACT.read_text(encoding="utf-8"))
        qualification = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        prod_manifest = json.loads(PROD_MANIFEST.read_text(encoding="utf-8"))
        fixture_manifest = json.loads(FIXTURE_MANIFEST.read_text(encoding="utf-8"))
        validate_freshness_contract(contract, qualification, prod_manifest, fixture_manifest)
        self.assertTrue(qualification["invariants"]["section_30_2_serialization_fallback_active"])
        self.assertFalse(qualification["invariants"]["optional_host_permissions_present"])

    def test_a3_qualification_artifacts_privacy_safe_and_no_persistent_capture(self) -> None:
        """@task-023 A3: Canary sources and records hold zero persistent capture or sensitive leaks."""
        payload = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        route = payload["fixture_route"]
        self.assertTrue(route["synthetic_only"])
        self.assertTrue(route["loopback_only"])
        self.assertFalse(route["persistent_capture"])
        self.assertFalse(route["real_user_text"])
        self.assertEqual(route["cleanup_leftover_entries"], 0)

        for path in (QUAL_JSON, QUAL_MD):
            text = path.read_text(encoding="utf-8")
            for pattern in RAW_SECRET_PATTERNS:
                self.assertIsNone(pattern.search(text), f"Sensitive token leaked in {path.name}")

        canary_ts_files = (
            REPO_ROOT / "platform" / "web-extension" / "src" / "background" / "lifecycleFreshness.ts",
            REPO_ROOT / "platform" / "web-extension" / "src" / "background" / "fixtureLifecycleBackground.ts",
            REPO_ROOT / "platform" / "web-extension" / "src" / "popup" / "fixtureLifecyclePopup.ts",
        )
        for path in canary_ts_files:
            src = path.read_text(encoding="utf-8")
            for pattern in PERSISTENT_CAPTURE_PATTERNS:
                self.assertIsNone(pattern.search(src), f"Persistent storage used in {path.name}")

    def test_seeded_deviation_a1_unobserved_matrix_row_marked_supported_fails(self) -> None:
        """@task-023 seeded deviation (A1): Marking an unobserved matrix row as supported fails A1."""
        payload = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        mutated_supported = copy.deepcopy(payload)
        for row in mutated_supported["device_coverage_matrix_29_5"]:
            if row["row_id"] == "admitted-ipad-m1-m2":
                row["status"] = "supported"
        with self.assertRaises(ValueError):
            validate_qualification_matrix(mutated_supported)

        mutated_unproven = copy.deepcopy(payload)
        for row in mutated_unproven["device_coverage_matrix_29_5"]:
            if row["row_id"] == "floor-iphone":
                row["status"] = "observed"
        with self.assertRaises(ValueError):
            validate_qualification_matrix(mutated_unproven)

    def test_seeded_deviation_a2_constant_polling_fallback_fails(self) -> None:
        """@task-023 seeded deviation (A2): Adding constant polling fallback to contract fails A2."""
        contract = yaml.safe_load(SYNCED_CONTRACT.read_text(encoding="utf-8"))
        qualification = json.loads(QUAL_JSON.read_text(encoding="utf-8"))
        prod_manifest = json.loads(PROD_MANIFEST.read_text(encoding="utf-8"))
        fixture_manifest = json.loads(FIXTURE_MANIFEST.read_text(encoding="utf-8"))

        mutated = copy.deepcopy(contract)
        mutated["lifecycle_cases"][0]["uses_constant_polling"] = True
        with self.assertRaises(ValueError):
            validate_freshness_contract(mutated, qualification, prod_manifest, fixture_manifest)

        mutated_timer = copy.deepcopy(contract)
        mutated_timer["message_counts"]["polling_timer_messages"] = 1
        with self.assertRaises(ValueError):
            validate_freshness_contract(mutated_timer, qualification, prod_manifest, fixture_manifest)

    def test_seeded_deviation_b4_cached_background_new_tab_fails_vitest(self) -> None:
        """@task-023 seeded deviation (B4): Returning cached state to a new tab fails B4 Vitest."""
        with tempfile.TemporaryDirectory(prefix="unpolar-023-dev-b4-") as tmp:
            tmp_root = Path(tmp)
            tmp_ext = tmp_root / "platform" / "web-extension"
            shutil.copytree(
                REPO_ROOT / "platform" / "web-extension",
                tmp_ext,
                ignore=shutil.ignore_patterns("node_modules", "dist"),
            )
            os.symlink(REPO_ROOT / "node_modules", tmp_root / "node_modules")
            ext_nm = REPO_ROOT / "platform" / "web-extension" / "node_modules"
            if ext_nm.exists():
                os.symlink(ext_nm, tmp_ext / "node_modules")
            os.symlink(REPO_ROOT / "shared", tmp_root / "shared")
            os.symlink(REPO_ROOT / "package.json", tmp_root / "package.json")

            target = tmp_ext / "src" / "background" / "lifecycleFreshness.ts"
            original = target.read_text(encoding="utf-8")
            needle = (
                "    rememberTab(params.tabId, params.siteId);\n    const { outcome } = await queryNativeSiteStatus("
            )
            self.assertIn(needle, original)
            mutated_fn = (
                "    rememberTab(params.tabId, params.siteId);\n"
                "    if (lastRevision !== null && lastStatus !== null) {\n"
                "      return {\n"
                "        pageState: {\n"
                "          schemaVersion: SCHEMA_VERSION, requiredCapabilities: [],\n"
                "          requestId: params.requestId, type: 'PageStateResponse',\n"
                "          siteId: params.siteId, pageSessionId: params.pageSessionId,\n"
                "          status: lastStatus, activeQuestions: 1,\n"
                "          effectiveRevision: lastRevision,\n"
                "          waitSettings: { timeoutMs: 5000, prefetchWindow: 3 },\n"
                "          activationToken: null,\n"
                "        },\n"
                "        backgroundInstanceId: options.instanceId,\n"
                "        nativeStatusCallCount,\n"
                "        broadcastedStopAndReveal: false,\n"
                "      };\n"
                "    }\n"
                "    const { outcome } = await queryNativeSiteStatus("
            )
            target.write_text(original.replace(needle, mutated_fn, 1), encoding="utf-8")

            vitest_bin = REPO_ROOT / "node_modules" / ".bin" / "vitest"
            report_path = tmp_root / "vitest-b4.json"
            proc = subprocess.run(
                [
                    str(vitest_bin),
                    "run",
                    "test/safariLifecycleQualification.test.ts",
                    "--reporter=json",
                    f"--outputFile={report_path}",
                ],
                cwd=tmp_ext,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0, "Seeded B4 cached-state deviation unexpectedly passed")
            self.assertTrue(report_path.is_file(), f"Vitest JSON report missing: {proc.stderr}")
            report = json.loads(report_path.read_text(encoding="utf-8"))
            failed_titles = [
                a["fullName"]
                for suite in report.get("testResults", [])
                for a in suite.get("assertionResults", [])
                if a.get("status") == "failed"
            ]
            self.assertTrue(
                any("B4" in title for title in failed_titles),
                f"Expected B4 test specifically to fail, got failed_titles={failed_titles}",
            )


if __name__ == "__main__":
    unittest.main()
