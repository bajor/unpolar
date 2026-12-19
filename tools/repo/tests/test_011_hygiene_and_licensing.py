"""Native behavioral and architecture tests for task 011 (B1-B5, A1-A3, @task-011)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.governance import (
    GITHUB_WORKFLOWS_SHA,
    GITHUB_WORKFLOWS_TAG,
    check_hygiene_pin_parity,
    resolve_github_workflows_dir,
)
from tools.repo.hooks_audit import check_hooks_and_ci
from tools.repo.licenses import (
    DEFAULT_ACKNOWLEDGEMENTS_REL,
    LICENSES_FILENAME,
    LicenseCheckMode,
    check_licenses,
    generate_acknowledgements,
    load_licenses_register,
)
from tools.repo.policy import run_policy_gate
from tools.repo.security_check import SecurityMode, check_security
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.tests.test_p02_component_layout import _init_p02_fixture_repo
from tools.repo.toolchain import load_toolchain_config


def _synthetic_fake_secret() -> str:
    """Build a synthetic credential-shaped token dynamically without committing a literal secret."""
    return "ghp_" + "9876543210fedcba" * 2 + "4321"


def _run_make(
    repo: Path,
    *args: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", "--no-print-directory", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _run_repo(
    repo: Path,
    *args: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    py_bin = str(repo / ".venv/bin/python")
    return subprocess.run(
        [py_bin, "tools/repo", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _init_011_fixture(tmp_dir: Path) -> Path:
    """Create a fast disposable git fixture mirroring the R1 repo and tooling."""
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return _init_p02_fixture_repo(tmp_dir)


class Task011HygieneAndLicensingTests(unittest.TestCase):
    """@task-011 behavioral (B1-B5), architecture (A1-A3), SEC-01, and seeded deviation verification."""

    def test_b1_staged_fake_secret_fails_make_check_fast_naming_file(self) -> None:
        """@task-011 B1: staged credential-shaped fake secret fails make check-fast (and STAGED=1) naming the file."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_011_fixture(Path(tmp))
            baseline = _run_make(fixture, "check-fast")
            self.assertEqual(baseline.returncode, 0, f"{baseline.stdout}\n{baseline.stderr}")

            leak_rel = "docs/synthetic-secret-probe.txt"
            (fixture / leak_rel).write_text(f"synthetic_token={_synthetic_fake_secret()}\n", encoding="utf-8")
            add_proc = _git(fixture, "add", leak_rel)
            self.assertEqual(add_proc.returncode, 0, add_proc.stderr)

            proc = _run_make(fixture, "check-fast")
            combined = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotEqual(proc.returncode, 0, "make check-fast allowed a staged fake secret")
            self.assertIn(leak_rel, combined)

            staged_proc = _run_make(fixture, "check-fast", "STAGED=1")
            staged_combined = f"{staged_proc.stdout}\n{staged_proc.stderr}"
            self.assertNotEqual(staged_proc.returncode, 0, "make check-fast STAGED=1 allowed a staged fake secret")
            self.assertIn(leak_rel, staged_combined)

    def test_b2_committed_model_weight_and_dataset_fail_make_check_fast_naming_each_file(self) -> None:
        """@task-011 B2: committed model-weight and dataset files fail make check-fast naming each file; seeded extension exemption breaks B2."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_011_fixture(Path(tmp))
            weight_rel = "docs/fake-model.gguf"
            dataset_rel = "docs/fake-corpus.parquet"
            (fixture / weight_rel).write_bytes(b"GGUF-synthetic-placeholder")
            (fixture / dataset_rel).write_bytes(b"PAR1-synthetic-placeholder")
            _git(fixture, "add", weight_rel, dataset_rel)
            commit = _git(fixture, "commit", "-m", "test: seed model weight and dataset artifacts")
            self.assertEqual(commit.returncode, 0, commit.stderr)

            proc = _run_make(fixture, "check-fast")
            combined = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotEqual(proc.returncode, 0, "make check-fast allowed committed model weight and dataset")
            self.assertIn(weight_rel, combined)
            self.assertIn(dataset_rel, combined)

            # Seeded deviation #1: exempting the .gguf model-weight extension causes B2's weight assertion to fail.
            workflows_copy = Path(tmp) / "mutated-workflows"
            shutil.copytree(resolve_github_workflows_dir(REPO_ROOT), workflows_copy)
            hyg_script = workflows_copy / "checks/repo-hygiene.sh"
            hyg_script.write_text(
                hyg_script.read_text(encoding="utf-8").replace("|gguf", ""),
                encoding="utf-8",
            )
            mutated_env = _clean_env({"UNPOLAR_GITHUB_WORKFLOWS_DIR": str(workflows_copy)})
            mutated_proc = _run_make(fixture, "check-fast", env=mutated_env)
            mutated_out = f"{mutated_proc.stdout}\n{mutated_proc.stderr}"
            self.assertNotIn(weight_rel, mutated_out)
            self.assertIn(dataset_rel, mutated_out)

    def test_b3_missing_unknown_and_excluded_adopted_tools_fail_lic_01_naming_each_input(self) -> None:
        """@task-011 @REQ-COMMERCIAL-USE B3: missing, unknown-status, and excluded adopted tools each fail LIC-01 naming the input; seeded unknown-status acceptance fails B3."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_011_fixture(Path(tmp))

            # Add three adopted tools to toolchain.json: missing entry, unknown status, and excluded status.
            tc_path = fixture / "tools/repo/toolchain.json"
            tc_data = json.loads(tc_path.read_text(encoding="utf-8"))
            tc_data["pinned_check_tools"]["adopted_missing_tool"] = {
                "exact": "1.0.0",
                "license": "MIT",
                "used_by": "make check-workflows",
            }
            tc_data["pinned_check_tools"]["adopted_unknown_tool"] = {
                "exact": "1.0.0",
                "license": "MIT",
                "used_by": "make check-workflows",
            }
            tc_data["pinned_check_tools"]["adopted_excluded_tool"] = {
                "exact": "1.0.0",
                "license": "Apache-2.0",
                "used_by": "make check-workflows",
            }
            tc_path.write_text(json.dumps(tc_data, indent=2) + "\n", encoding="utf-8")

            lic_path = fixture / LICENSES_FILENAME
            lic_data = yaml.safe_load(lic_path.read_text(encoding="utf-8"))
            lic_data["inputs"].extend(
                [
                    {
                        "id": "adopted-unknown-tool",
                        "tool_key": "adopted_unknown_tool",
                        "kind": "tool",
                        "scope": "tooling",
                        "source": "https://example.invalid/unknown-tool",
                        "version": "1.0.0",
                        "license": "MIT",
                        "status": "unknown",
                    },
                    {
                        "id": "adopted-excluded-tool",
                        "tool_key": "adopted_excluded_tool",
                        "kind": "tool",
                        "scope": "tooling",
                        "source": "https://example.invalid/excluded-tool",
                        "version": "1.0.0",
                        "license": "Apache-2.0",
                        "status": "excluded",
                        "reason": "Synthetic excluded tool for B3.",
                    },
                ]
            )
            lic_path.write_text(yaml.safe_dump(lic_data, sort_keys=False), encoding="utf-8")

            proc = _run_make(fixture, "check-licenses")
            combined = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotEqual(proc.returncode, 0, "LIC-01 accepted unapproved adopted tools")
            self.assertIn("adopted_missing_tool", combined)
            self.assertIn("adopted-unknown-tool", combined)
            self.assertIn("adopted_excluded_tool", combined)

            # Seeded deviation #2: accepting an unknown license status lets the unknown tool pass LIC-01 (B3 fails).
            unknown_only = _init_011_fixture(Path(tmp) / "dev2")
            u_tc = unknown_only / "tools/repo/toolchain.json"
            u_tc_data = json.loads(u_tc.read_text(encoding="utf-8"))
            u_tc_data["pinned_check_tools"]["adopted_unknown_tool"] = {
                "exact": "1.0.0",
                "license": "MIT",
                "used_by": "make check-workflows",
            }
            u_tc.write_text(json.dumps(u_tc_data, indent=2) + "\n", encoding="utf-8")
            u_lic = unknown_only / LICENSES_FILENAME
            u_lic_data = yaml.safe_load(u_lic.read_text(encoding="utf-8"))
            u_lic_data["inputs"].append(
                {
                    "id": "adopted-unknown-tool",
                    "tool_key": "adopted_unknown_tool",
                    "kind": "tool",
                    "scope": "tooling",
                    "source": "https://example.invalid/unknown-tool",
                    "version": "1.0.0",
                    "license": "MIT",
                    "status": "unknown",
                    "commercial_use_review": {
                        "verified_date": "2026-12-19",
                        "basis": "published_permissive_license_checked",
                        "source_document": "https://example.invalid/unknown-tool/LICENSE",
                        "notes": "Seeded deviation entry.",
                    },
                    "notices": ["MIT License"],
                    "notice_text": "MIT License",
                }
            )
            u_lic.write_text(yaml.safe_dump(u_lic_data, sort_keys=False), encoding="utf-8")
            self.assertNotEqual(_run_repo(unknown_only, "check-licenses").returncode, 0)

            lic_module = unknown_only / "tools/repo/licenses.py"
            mutated_code = (
                lic_module.read_text(encoding="utf-8")
                .replace(
                    'EXCLUDED = "excluded"',
                    'EXCLUDED = "excluded"\n    UNKNOWN = "unknown"',
                )
                .replace(
                    "if entry.status is not LicenseStatus.APPROVED:",
                    "if entry.status not in (LicenseStatus.APPROVED, LicenseStatus.UNKNOWN):",
                )
            )
            lic_module.write_text(mutated_code, encoding="utf-8")
            deviated_proc = _run_repo(unknown_only, "check-licenses")
            self.assertEqual(
                deviated_proc.returncode,
                0,
                f"Seeded unknown-status deviation did not invert B3 as expected: {deviated_proc.stderr}",
            )

    def test_b4_license_and_public_url_alone_are_not_approved_for_commercial_use(self) -> None:
        """@task-011 @REQ-COMMERCIAL-USE B4: an entry holding only a license field and public URL (or null review fields) is never counted as approved for commercial use."""
        cases = (
            {
                "id": "url-only-tool",
                "kind": "tool",
                "scope": "tooling",
                "source": "https://example.invalid/url-only-tool",
                "license": "MIT",
            },
            {
                "id": "url-only-claimed-approved",
                "kind": "tool",
                "scope": "tooling",
                "source": "https://example.invalid/url-only-tool",
                "license": "MIT",
                "status": "approved",
            },
            {
                "id": "null-review-fields-tool",
                "kind": "tool",
                "scope": "tooling",
                "source": "https://example.invalid/null-review",
                "version": "1.0.0",
                "license": "MIT",
                "status": "approved",
                "commercial_use_review": {
                    "verified_date": "2026-12-19",
                    "basis": "published_permissive_license_checked",
                    "source_document": None,
                    "notes": None,
                },
                "notices": ["MIT License"],
                "notice_text": "MIT License",
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            for idx, bad_entry in enumerate(cases):
                fixture = _init_011_fixture(Path(tmp) / f"case-{idx}")
                lic_path = fixture / LICENSES_FILENAME
                lic_data = yaml.safe_load(lic_path.read_text(encoding="utf-8"))
                lic_data["inputs"].append(bad_entry)
                lic_path.write_text(yaml.safe_dump(lic_data, sort_keys=False), encoding="utf-8")

                proc = _run_repo(fixture, "check-licenses")
                self.assertNotEqual(proc.returncode, 0, f"LIC-01 accepted {bad_entry['id']}")
                self.assertIn(bad_entry["id"], proc.stderr)
                entries, _ = load_licenses_register(fixture)
                self.assertNotIn(bad_entry["id"], [e.entry_id for e in entries])

    def test_b5_clean_repo_passes_hygiene_licenses_and_security_without_model_or_training_deps(self) -> None:
        """@task-011 B5: clean repository passes hygiene, license, acknowledgements, and SEC-01 checks with no model/training dependencies."""
        # Confirm zero model/training packages exist in uv.lock or environment assumptions.
        config, cfg_errs = load_toolchain_config(REPO_ROOT)
        self.assertEqual(cfg_errs, [])
        assert config is not None
        excluded = set(config["excluded_r1_packages"])
        uv_text = (REPO_ROOT / "uv.lock").read_text(encoding="utf-8").lower()
        for forbidden in ("torch", "transformers", "datasets", "gguf", "safetensors"):
            self.assertIn(forbidden, excluded)
            self.assertNotIn(f'name = "{forbidden}"', uv_text)

        for target in ("check-hygiene", "check-licenses", "check-security"):
            proc = _run_make(REPO_ROOT, target)
            self.assertEqual(proc.returncode, 0, f"make {target} failed:\n{proc.stdout}\n{proc.stderr}")

    def test_a1_local_and_ci_hygiene_run_same_approved_shared_plugin_tag_and_revision(self) -> None:
        """@task-011 A1: local hygiene check and GitHub Actions CI pin the exact same github-workflows tag and revision; seeded tag drift fails A1."""
        self.assertEqual(check_hygiene_pin_parity(REPO_ROOT), [])
        self.assertEqual(check_hooks_and_ci(REPO_ROOT)[0], [])

        config, cfg_errs = load_toolchain_config(REPO_ROOT)
        self.assertEqual(cfg_errs, [])
        assert config is not None
        gw = config["pinned_check_tools"]["github_workflows"]
        self.assertEqual(gw["tag"], GITHUB_WORKFLOWS_TAG)
        self.assertEqual(gw["commit"], GITHUB_WORKFLOWS_SHA)
        ci_text = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn(
            f"bajor/github-workflows/.github/workflows/hygiene.yml@{GITHUB_WORKFLOWS_SHA} # {GITHUB_WORKFLOWS_TAG}",
            ci_text,
        )

        # Seeded deviation #3: point the local hygiene check at another plugin tag than CI -> A1 fails.
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_011_fixture(Path(tmp))
            tc_path = fixture / "tools/repo/toolchain.json"
            tc_data = json.loads(tc_path.read_text(encoding="utf-8"))
            tc_data["pinned_check_tools"]["github_workflows"]["tag"] = "v0.9.0"
            tc_path.write_text(json.dumps(tc_data, indent=2) + "\n", encoding="utf-8")

            parity_errors = check_hygiene_pin_parity(fixture)
            self.assertTrue(parity_errors, "A1 failed to catch local hygiene plugin tag drift")
            self.assertTrue(any("v0.9.0" in err for err in parity_errors), parity_errors)
            hooks_errors, _ = check_hooks_and_ci(fixture)
            self.assertTrue(any("v0.9.0" in err for err in hooks_errors), hooks_errors)
            hyg_proc = _run_make(fixture, "check-hygiene")
            self.assertNotEqual(hyg_proc.returncode, 0, "make check-hygiene allowed mismatched local plugin tag")

    def test_a2_editing_licenses_yaml_triggers_protected_path_policy_gate(self) -> None:
        """@task-011 A2: a diff editing licenses.yaml is reported as protected by policy-gate (section 20.4, POL-01)."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_011_fixture(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()
            lic_path = fixture / LICENSES_FILENAME
            lic_path.write_text(lic_path.read_text(encoding="utf-8") + "# policy-gate probe\n", encoding="utf-8")
            _git(fixture, "add", LICENSES_FILENAME)
            commit = _git(fixture, "commit", "-m", "test: edit licenses.yaml")
            self.assertEqual(commit.returncode, 0, commit.stderr)

            code, errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual(code, 0, errors)
            self.assertEqual(errors, [])
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={LICENSES_FILENAME}", rendered)

    def test_a3_gen_acknowledgements_matches_approved_notices_and_fails_on_missing_or_unattributed(self) -> None:
        """@task-011 @entry-platform-apple-20261219-01 A3: gen-acknowledgements matches every approved notice and fails on drift, missing, or unattributed entries (GEN-01)."""
        check_errors, stats = generate_acknowledgements(REPO_ROOT, check=True)
        self.assertEqual(check_errors, [], check_errors)
        self.assertGreaterEqual(stats["approved_entries"], 10)

        ack_text = (REPO_ROOT / DEFAULT_ACKNOWLEDGEMENTS_REL).read_text(encoding="utf-8")
        entries, load_errs = load_licenses_register(REPO_ROOT)
        self.assertEqual(load_errs, [])
        for entry in entries:
            if entry.status.value == "approved":
                self.assertIn(f"### {entry.entry_id}", ack_text)
                self.assertIn(entry.license_id, ack_text)
        # Verify vendored third-party MIT license notices are preserved verbatim.
        self.assertIn("Copyright (c) 2026 Lauren Tan", ack_text)
        self.assertIn("Copyright (c) 2026 Thomas Ricouard", ack_text)

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_011_fixture(Path(tmp))
            # Drift in generated Acknowledgements fails GEN-01 --check.
            ack_path = fixture / DEFAULT_ACKNOWLEDGEMENTS_REL
            ack_path.write_text(ack_path.read_text(encoding="utf-8") + "\n<!-- stale -->\n", encoding="utf-8")
            drift_errs, _ = generate_acknowledgements(fixture, check=True)
            self.assertTrue(any("GEN-01" in err and "out of date" in err for err in drift_errs), drift_errs)

            # Removing a notice file fails gen-acknowledgements naming the unattributed entry.
            os.unlink(fixture / ".agents/LICENSES/pstack-MIT.txt")
            missing_notice_errs, _ = generate_acknowledgements(fixture)
            self.assertTrue(
                any("pstack-skills" in err or "pstack-MIT.txt" in err for err in missing_notice_errs),
                missing_notice_errs,
            )

            # Removing notices field on an approved entry also fails gen-acknowledgements.
            fixture2 = _init_011_fixture(Path(tmp) / "unattributed")
            lic_path = fixture2 / LICENSES_FILENAME
            lic_data = yaml.safe_load(lic_path.read_text(encoding="utf-8"))
            for item in lic_data["inputs"]:
                if item.get("id") == "pyyaml":
                    item["notices"] = []
            lic_path.write_text(yaml.safe_dump(lic_data, sort_keys=False), encoding="utf-8")
            unattr_errs, _ = generate_acknowledgements(fixture2)
            self.assertTrue(any("pyyaml" in err for err in unattr_errs), unattr_errs)

            lic_rel_errs, _ = check_licenses(fixture2, mode=LicenseCheckMode.RELEASE, payload=None)
            self.assertTrue(any("PAYLOAD" in err for err in lic_rel_errs), lic_rel_errs)

    def test_sec_01_non_network_baseline_rejects_icloud_ats_and_network_apis(self) -> None:
        """@task-011 SEC-01: check-security passes clean baseline (including ordinary prefs identifiers) and rejects seeded iCloud entitlements, ATS exceptions, URLSession, private URL schemes, and missing release payloads."""
        errors, stats = check_security(REPO_ROOT)
        self.assertEqual(errors, [], errors)
        self.assertGreaterEqual(stats["entitlements"], 5)
        self.assertGreaterEqual(stats["info_plists"], 6)

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_011_fixture(Path(tmp))
            # Legitimate Swift/TS parameter or property named `prefs:` must NOT false-positive.
            benign_swift = fixture / "features/consent/BenignPrefs.swift"
            benign_swift.write_text(
                "struct SettingsView { let prefs: String; func apply(prefs: String) -> String { prefs } }\n",
                encoding="utf-8",
            )
            _git(fixture, "add", str(benign_swift.relative_to(fixture)))
            self.assertEqual(check_security(fixture, staged=True)[0], [])

            ent_path = fixture / "platform/apple/ios/App/UnpolarIOS.entitlements"
            ent_path.parent.mkdir(parents=True, exist_ok=True)
            ent_path.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                '<plist version="1.0"><dict>'
                "<key>com.apple.developer.icloud-services</key><array><string>CloudKit</string></array>"
                "</dict></plist>\n",
                encoding="utf-8",
            )
            plist_path = fixture / "platform/apple/ios/App/Info.plist"
            plist_path.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                '<plist version="1.0"><dict>'
                "<key>NSAppTransportSecurity</key><dict><key>NSAllowsArbitraryLoads</key><true/></dict>"
                "</dict></plist>\n",
                encoding="utf-8",
            )
            swift_path = fixture / "features/consent/NetworkLeak.swift"
            swift_path.write_text(
                'import Foundation\nlet s = URLSession.shared\nlet u = "prefs:root=Safari"\n',
                encoding="utf-8",
            )
            _git(
                fixture,
                "add",
                str(ent_path.relative_to(fixture)),
                str(plist_path.relative_to(fixture)),
                str(swift_path.relative_to(fixture)),
            )

            sec_errs, _ = check_security(fixture, staged=True)
            self.assertTrue(any("icloud-services" in e for e in sec_errs), sec_errs)
            self.assertTrue(any("NSAllowsArbitraryLoads" in e for e in sec_errs), sec_errs)
            self.assertTrue(any("URLSession" in e for e in sec_errs), sec_errs)
            self.assertTrue(any("App-Prefs" in e for e in sec_errs), sec_errs)

            rel_errs, _ = check_security(fixture, mode=SecurityMode.R1_RELEASE, payload=None)
            self.assertTrue(any("PAYLOAD" in e for e in rel_errs), rel_errs)


if __name__ == "__main__":
    unittest.main()
