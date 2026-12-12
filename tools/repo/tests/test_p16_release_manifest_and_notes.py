"""Native behavioral and architecture tests for P16 (B1-B6, A1-A2, @task-P16)."""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any

from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git

SAMPLE_SHA_A = "a" * 40
SAMPLE_SHA_B = "b" * 40
SAMPLE_SHA_C = "c" * 40
SAMPLE_DIGEST_ARCHIVE = "1" * 64
SAMPLE_DIGEST_DK = "2" * 64
SAMPLE_DIGEST_SITES = "3" * 64
SAMPLE_DIGEST_PICOT = "4" * 64
SAMPLE_DIGEST_PICO = "5" * 64


def _run_repo_cli(
    repo: Path,
    *args: str,
    env_override: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = env_override if env_override is not None else _clean_env()
    return subprocess.run(
        [sys.executable, "-m", "tools.repo", "--root", str(repo), *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _write_three_component_fixture(root: Path, *, init_git: bool = True) -> dict[str, str]:
    """Create a 3-component fixture repository (2 changed, 1 unchanged)."""
    (root / "modules.yaml").write_text(
        "schema: 1\n"
        "target_tier: Free\n"
        "target_release: R1\n"
        "root_set:\n"
        "  - modules.yaml\n"
        "modules:\n"
        "  - id: consent\n"
        "    path: features/consent\n"
        "    kind: feature\n"
        "    languages: []\n"
        "    depends_on: []\n"
        "    requirements: []\n"
        "    release: R1\n"
        "    device_perf: false\n"
        "  - id: filter-settings\n"
        "    path: features/filter-settings\n"
        "    kind: feature\n"
        "    languages: []\n"
        "    depends_on: []\n"
        "    requirements: []\n"
        "    release: R1\n"
        "    device_perf: false\n"
        "  - id: content-filtering\n"
        "    path: features/content-filtering\n"
        "    kind: feature\n"
        "    languages: []\n"
        "    depends_on: []\n"
        "    requirements: []\n"
        "    release: R1\n"
        "    device_perf: true\n"
        "  - id: docs\n"
        "    path: docs\n"
        "    kind: docs\n"
        "    languages: []\n"
        "    depends_on: []\n"
        "    requirements: []\n"
        "    release: R1\n"
        "    device_perf: false\n",
        encoding="utf-8",
    )
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "docs/README.md").write_text("# Docs\n", encoding="utf-8")

    changelogs = {
        "features/consent/CHANGELOG.md": (
            "# Changelog: consent\n\n"
            "## Unreleased\n\n"
            "### Added\n\n"
            "- [consent-20261211-01] (cap-consent-gate) Require explicit agreement before filtering.\n"
        ),
        "features/filter-settings/CHANGELOG.md": (
            "# Changelog: filter-settings\n\n"
            "## Unreleased\n\n"
            "### Fixed\n\n"
            "- [filter-settings-20261211-01] (cap-threshold-clamp) Reject thresholds outside (0, 1).\n"
        ),
        "features/content-filtering/CHANGELOG.md": "# Changelog: content-filtering\n\n## Unreleased\n",
    }
    for rel_path, content in changelogs.items():
        target = root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    commits: dict[str, str] = {}
    if init_git:
        _git(root, "init", "-b", "main")
        _git(root, "config", "user.name", "Fixture User")
        _git(root, "config", "user.email", "fixture@unpolar.invalid")
        _git(root, "add", ".")
        commit = _git(root, "commit", "-m", "chore: initial 3-component fixture")
        assert commit.returncode == 0, commit.stderr
        head_sha = _git(root, "rev-parse", "HEAD").stdout.strip()
        commits["head"] = head_sha
    return commits


def _base_release_input(
    *,
    target: str = "ios",
    app_version: str = "1.0.0",
    app_build: str = "101",
    include_stock_pico: bool = False,
) -> dict[str, Any]:
    artifacts: list[dict[str, Any]] = [
        {
            "name": f"unpolar-{target}.xcarchive",
            "kind": "app_archive",
            "path": f"build/release/unpolar-{target}.xcarchive.tar",
            "sha256": SAMPLE_DIGEST_ARCHIVE,
            "size_bytes": 1024,
        },
        {
            "name": "DecisionKit",
            "kind": "decision_kit",
            "path": "build/release/DecisionKit.xcframework.zip",
            "sha256": SAMPLE_DIGEST_DK,
            "pinned_tag": "v1.2.0",
            "contract_version": "1",
        },
        {
            "name": "unpolar-sites-v1.0.0.tgz",
            "kind": "sites_bundle",
            "path": "build/release/unpolar-sites-v1.0.0.tgz",
            "sha256": SAMPLE_DIGEST_SITES,
            "pinned_tag": "v1.0.0",
            "source_commit": SAMPLE_SHA_B,
            "contract_version": "1",
        },
        {
            "name": "pico-t-Q8_0.gguf",
            "kind": "bundled_model",
            "path": "build/release/models/pico-t-Q8_0.gguf",
            "sha256": SAMPLE_DIGEST_PICOT,
            "model_source": {
                "kind": "inference_derived",
                "repository": "github.com/bajor/unpolar-inference",
                "producing_tag": "picot-f13a8cd5-a1b2c3d4-r1",
            },
        },
    ]
    if include_stock_pico:
        artifacts.append(
            {
                "name": "basal-omni-pico-Q8_0.gguf",
                "kind": "bundled_model",
                "path": "build/release/models/basal-omni-pico-Q8_0.gguf",
                "sha256": SAMPLE_DIGEST_PICO,
                "model_source": {
                    "kind": "upstream_published",
                    "upstream_repository": "Remek/basal-omni-pico-GGUF",
                    "upstream_revision": "f13a8cd5",
                    "upstream_sha256": SAMPLE_DIGEST_PICO,
                },
            }
        )
    return {
        "schema_version": 1,
        "target": target,
        "app": {
            "name": f"unpolar-{target}",
            "version": app_version,
            "build": app_build,
        },
        "pins": {
            "decision_kit": {
                "repository": "github.com/bajor/unpolar-inference",
                "tag": "v1.2.0",
                "revision": SAMPLE_SHA_A,
                "contract_version": "1",
            },
            "sites": {
                "package": "@unpolar/sites",
                "repository": "github.com/bajor/unpolar-sites",
                "tag": "v1.0.0",
                "source_commit": SAMPLE_SHA_B,
                "site_plugin_version": "1",
                "tarball_sha256": SAMPLE_DIGEST_SITES,
            },
        },
        "artifacts": artifacts,
    }


def _write_input(root: Path, payload: dict[str, Any], rel: str = "build/release/release-inputs.json") -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


class P16ReleaseManifestAndNotesTests(unittest.TestCase):
    """Verify P16 behavioral scenarios B1-B6 and architecture checks A1-A2."""

    def test_b1_three_components_two_changed_manifest_and_notes(self) -> None:
        """@task-P16 B1: 3 fixture components (2 changed) -> manifest lists all 3, marks 2 changed; notes match."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "repo"
            fixture.mkdir()
            commits = _write_three_component_fixture(fixture)
            _write_input(fixture, _base_release_input())

            manifest_out = fixture / "build/release/release-manifest.json"
            notes_out = fixture / "build/release/release-notes.md"
            m_proc = _run_repo_cli(fixture, "release-manifest", "--target", "ios", "--out", str(manifest_out))
            self.assertEqual(m_proc.returncode, 0, m_proc.stderr)
            n_proc = _run_repo_cli(fixture, "release-notes", "--target", "ios", "--out", str(notes_out))
            self.assertEqual(n_proc.returncode, 0, n_proc.stderr)

            manifest = json.loads(manifest_out.read_text(encoding="utf-8"))
            self.assertEqual(manifest["target_release"], "R1")
            self.assertEqual(manifest["target_tier"], "Free")
            self.assertEqual(manifest["app"], {"name": "unpolar-ios", "version": "1.0.0", "build": "101"})
            self.assertEqual(manifest["pins"]["decision_kit"]["tag"], "v1.2.0")
            self.assertEqual(manifest["pins"]["decision_kit"]["contract_version"], "1")
            self.assertEqual(manifest["pins"]["sites"]["tag"], "v1.0.0")
            self.assertEqual(manifest["pins"]["sites"]["source_commit"], SAMPLE_SHA_B)
            self.assertEqual(manifest["pins"]["sites"]["site_plugin_version"], "1")
            self.assertEqual(manifest["pins"]["sites"]["tarball_sha256"], SAMPLE_DIGEST_SITES)

            comps = {comp["id"]: comp for comp in manifest["components"]}
            self.assertEqual(set(comps), {"consent", "content-filtering", "filter-settings"})
            self.assertEqual(comps["consent"]["version"], "0.1.0")
            self.assertTrue(comps["consent"]["changed"])
            self.assertEqual(comps["consent"]["source_commit"], commits["head"])
            self.assertEqual(comps["filter-settings"]["version"], "0.0.1")
            self.assertTrue(comps["filter-settings"]["changed"])
            self.assertEqual(comps["filter-settings"]["source_commit"], commits["head"])
            self.assertEqual(comps["content-filtering"]["version"], "0.0.0")
            self.assertFalse(comps["content-filtering"]["changed"])
            self.assertEqual(comps["content-filtering"]["source_commit"], commits["head"])

            notes = notes_out.read_text(encoding="utf-8")
            self.assertIn("## consent (0.1.0)", notes)
            self.assertIn("[consent-20261211-01] (cap-consent-gate)", notes)
            self.assertIn("## filter-settings (0.0.1)", notes)
            self.assertIn("[filter-settings-20261211-01] (cap-threshold-clamp)", notes)
            self.assertNotIn("content-filtering", notes)

            from_manifest_out = fixture / "build/release/release-notes-from-manifest.md"
            nm_proc = _run_repo_cli(
                fixture, "release-notes", "--manifest", str(manifest_out), "--out", str(from_manifest_out)
            )
            self.assertEqual(nm_proc.returncode, 0, nm_proc.stderr)
            self.assertEqual(notes_out.read_bytes(), from_manifest_out.read_bytes())

    def test_b2_second_release_unchanged_component_keeps_version_and_adds_no_notes(self) -> None:
        """@task-P16 B2: second release keeps unchanged component's version and omits it from release notes."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "repo"
            fixture.mkdir()
            _write_three_component_fixture(fixture)

            cut1 = _run_repo_cli(fixture, "release-cut", "--date", "2026-12-11")
            self.assertEqual(cut1.returncode, 0, cut1.stderr)
            _git(fixture, "add", ".")
            self.assertEqual(_git(fixture, "commit", "-m", "chore: cut release 1").returncode, 0)

            _write_input(fixture, _base_release_input(app_version="1.0.0", app_build="101"))
            manifest1_path = fixture / "build/release/release-1-manifest.json"
            m1 = _run_repo_cli(fixture, "release-manifest", "--target", "ios", "--out", str(manifest1_path))
            self.assertEqual(m1.returncode, 0, m1.stderr)

            # Second release changes only consent; filter-settings stays at 0.0.1 without changes.
            consent_chg = fixture / "features/consent/CHANGELOG.md"
            old_text = consent_chg.read_text(encoding="utf-8")
            updated_text = old_text.replace(
                "## Unreleased\n",
                "## Unreleased\n\n### Fixed\n\n"
                "- [consent-20261212-01] (cap-consent-reload) Preserve agreement across Safari relaunch.\n",
                1,
            )
            consent_chg.write_text(updated_text, encoding="utf-8")
            cut2 = _run_repo_cli(fixture, "release-cut", "--date", "2026-12-12")
            self.assertEqual(cut2.returncode, 0, cut2.stderr)
            _git(fixture, "add", ".")
            self.assertEqual(_git(fixture, "commit", "-m", "chore: cut release 2").returncode, 0)

            _write_input(fixture, _base_release_input(app_version="1.0.1", app_build="102"))
            manifest2_path = fixture / "build/release/release-2-manifest.json"
            notes2_path = fixture / "build/release/release-2-notes.md"
            m2 = _run_repo_cli(
                fixture,
                "release-manifest",
                "--target",
                "ios",
                "--previous-manifest",
                str(manifest1_path),
                "--out",
                str(manifest2_path),
            )
            self.assertEqual(m2.returncode, 0, m2.stderr)
            n2 = _run_repo_cli(
                fixture,
                "release-notes",
                "--target",
                "ios",
                "--previous-manifest",
                str(manifest1_path),
                "--out",
                str(notes2_path),
            )
            self.assertEqual(n2.returncode, 0, n2.stderr)

            manifest2 = json.loads(manifest2_path.read_text(encoding="utf-8"))
            comps2 = {comp["id"]: comp for comp in manifest2["components"]}
            self.assertEqual(comps2["consent"]["version"], "0.1.1")
            self.assertEqual(comps2["consent"]["previous_version"], "0.1.0")
            self.assertTrue(comps2["consent"]["changed"])
            self.assertEqual(comps2["filter-settings"]["version"], "0.0.1")
            self.assertEqual(comps2["filter-settings"]["previous_version"], "0.0.1")
            self.assertFalse(comps2["filter-settings"]["changed"])
            self.assertEqual(comps2["filter-settings"]["new_entries"], [])
            self.assertEqual(comps2["content-filtering"]["version"], "0.0.0")
            self.assertFalse(comps2["content-filtering"]["changed"])

            notes2 = notes2_path.read_text(encoding="utf-8")
            self.assertIn("## consent (0.1.1)", notes2)
            self.assertIn("[consent-20261212-01] (cap-consent-reload)", notes2)
            self.assertNotIn("consent-20261211-01", notes2)
            self.assertNotIn("filter-settings", notes2)
            self.assertNotIn("content-filtering", notes2)

    def test_b3_missing_digest_pin_contract_version_or_model_source_fails(self) -> None:
        """@task-P16 B3: missing artifact digest, pin tag, contract VERSION, or model source fails naming both."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "repo"
            fixture.mkdir()
            _write_three_component_fixture(fixture)
            base_doc = _base_release_input(include_stock_pico=True)

            cases: list[tuple[str, dict[str, Any], str, str]] = []

            no_sha = copy.deepcopy(base_doc)
            del no_sha["artifacts"][0]["sha256"]
            cases.append(("missing-sha256", no_sha, "unpolar-ios.xcarchive", "sha256"))

            no_dk_tag = copy.deepcopy(base_doc)
            del no_dk_tag["artifacts"][1]["pinned_tag"]
            cases.append(("missing-dk-tag", no_dk_tag, "DecisionKit", "pinned_tag"))

            no_dk_ver = copy.deepcopy(base_doc)
            del no_dk_ver["artifacts"][1]["contract_version"]
            cases.append(("missing-dk-contract", no_dk_ver, "DecisionKit", "contract_version"))

            no_sites_ver = copy.deepcopy(base_doc)
            del no_sites_ver["artifacts"][2]["contract_version"]
            cases.append(("missing-sites-contract", no_sites_ver, "unpolar-sites-v1.0.0.tgz", "contract_version"))

            no_model_src = copy.deepcopy(base_doc)
            del no_model_src["artifacts"][3]["model_source"]
            cases.append(("missing-model-source", no_model_src, "pico-t-Q8_0.gguf", "model_source"))

            no_prod_tag = copy.deepcopy(base_doc)
            del no_prod_tag["artifacts"][3]["model_source"]["producing_tag"]
            cases.append(("missing-producing-tag", no_prod_tag, "pico-t-Q8_0.gguf", "producing_tag"))

            no_upstream_sha = copy.deepcopy(base_doc)
            del no_upstream_sha["artifacts"][4]["model_source"]["upstream_sha256"]
            cases.append(("missing-upstream-sha", no_upstream_sha, "basal-omni-pico-Q8_0.gguf", "upstream_sha256"))

            no_pin_dk_ver = copy.deepcopy(base_doc)
            del no_pin_dk_ver["pins"]["decision_kit"]["contract_version"]
            cases.append(("missing-pin-dk-contract", no_pin_dk_ver, "pins.decision_kit", "contract_version"))

            no_pin_sites_sha = copy.deepcopy(base_doc)
            del no_pin_sites_sha["pins"]["sites"]["tarball_sha256"]
            cases.append(("missing-pin-sites-sha", no_pin_sites_sha, "@unpolar/sites", "tarball_sha256"))

            for case_name, mutated, expected_artifact, expected_field in cases:
                with self.subTest(case=case_name):
                    in_path = _write_input(fixture, mutated, rel=f"build/release/{case_name}.json")
                    proc = _run_repo_cli(
                        fixture, "release-manifest", "--target", "ios", "--input", str(in_path)
                    )
                    self.assertNotEqual(proc.returncode, 0, f"{case_name} unexpectedly succeeded")
                    self.assertIn(expected_artifact, proc.stderr, proc.stderr)
                    self.assertIn(expected_field, proc.stderr, proc.stderr)

    def test_b4_same_inputs_give_byte_identical_manifest_and_notes(self) -> None:
        """@task-P16 B4: running release-manifest and release-notes twice across a clock tick gives byte-identical files."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "repo"
            fixture.mkdir()
            _write_three_component_fixture(fixture)
            _write_input(fixture, _base_release_input(include_stock_pico=True))

            m1 = fixture / "build/release/m1.json"
            m2 = fixture / "build/release/m2.json"
            n1 = fixture / "build/release/n1.md"
            n2 = fixture / "build/release/n2.md"

            self.assertEqual(
                _run_repo_cli(fixture, "release-manifest", "--target", "ios", "--out", str(m1)).returncode, 0
            )
            self.assertEqual(
                _run_repo_cli(fixture, "release-notes", "--target", "ios", "--out", str(n1)).returncode, 0
            )
            # Cross a 1-second wall-clock boundary so RFC 3339 / 1-second timestamps cannot hide.
            time.sleep(1.05)
            self.assertEqual(
                _run_repo_cli(fixture, "release-manifest", "--target", "ios", "--out", str(m2)).returncode, 0
            )
            self.assertEqual(
                _run_repo_cli(fixture, "release-notes", "--target", "ios", "--out", str(n2)).returncode, 0
            )

            self.assertEqual(m1.read_bytes(), m2.read_bytes())
            self.assertEqual(n1.read_bytes(), n2.read_bytes())
            parsed = json.loads(m1.read_text(encoding="utf-8"))
            self.assertEqual(
                set(parsed),
                {
                    "schema_version",
                    "target_release",
                    "target_tier",
                    "target",
                    "app",
                    "source_commit",
                    "previous_manifest_sha256",
                    "pins",
                    "components",
                    "artifacts",
                },
            )

    def test_b5_derived_picot_and_stock_pico_model_sources(self) -> None:
        """@task-P16 B5: pico-t records unpolar-inference producing tag; stock pico records upstream repo/rev/digest."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "repo"
            fixture.mkdir()
            _write_three_component_fixture(fixture)
            _write_input(fixture, _base_release_input(include_stock_pico=True))

            manifest_out = fixture / "build/release/release-manifest.json"
            proc = _run_repo_cli(fixture, "release-manifest", "--target", "ios", "--out", str(manifest_out))
            self.assertEqual(proc.returncode, 0, proc.stderr)

            manifest = json.loads(manifest_out.read_text(encoding="utf-8"))
            artifacts = {item["name"]: item for item in manifest["artifacts"]}
            self.assertEqual(
                artifacts["pico-t-Q8_0.gguf"]["model_source"],
                {
                    "kind": "inference_derived",
                    "repository": "github.com/bajor/unpolar-inference",
                    "producing_tag": "picot-f13a8cd5-a1b2c3d4-r1",
                },
            )
            self.assertEqual(
                artifacts["basal-omni-pico-Q8_0.gguf"]["model_source"],
                {
                    "kind": "upstream_published",
                    "upstream_repository": "Remek/basal-omni-pico-GGUF",
                    "upstream_revision": "f13a8cd5",
                    "upstream_sha256": SAMPLE_DIGEST_PICO,
                },
            )

            # R1 stop guardrail: derived models cannot cite deferred unpolar-training in R1.
            bad_doc = _base_release_input(include_stock_pico=False)
            bad_doc["artifacts"][3]["model_source"]["repository"] = "github.com/bajor/unpolar-training"
            bad_in = _write_input(fixture, bad_doc, rel="build/release/bad-r1-model.json")
            bad_proc = _run_repo_cli(fixture, "release-manifest", "--target", "ios", "--input", str(bad_in))
            self.assertNotEqual(bad_proc.returncode, 0)
            self.assertIn("github.com/bajor/unpolar-inference", bad_proc.stderr)

    def test_b6_release_cut_moves_unreleased_keeps_released_and_rejects_invented_version(self) -> None:
        """@task-P16 B6: release-cut moves Unreleased under SemVer, empties Unreleased, preserves released, rejects rule violations."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "repo"
            fixture.mkdir()
            _write_three_component_fixture(fixture)

            released_tail = (
                "## 0.1.0 - 2026-12-10\n\n"
                "### Added\n\n"
                "- [consent-20261210-01] (cap-consent-init) Initial consent record.\n"
            )
            consent_path = fixture / "features/consent/CHANGELOG.md"
            consent_path.write_text(
                "# Changelog: consent\n\n"
                "## Unreleased\n\n"
                "### Added\n\n"
                "- [consent-20261212-01] (cap-consent-v2) Add versioned consent banner.\n\n"
                + released_tail,
                encoding="utf-8",
            )
            filter_path = fixture / "features/filter-settings/CHANGELOG.md"
            filter_path.write_text(
                "# Changelog: filter-settings\n\n"
                "## Unreleased\n\n"
                "### Changed\n\n"
                "- [filter-settings-20261212-01] (cap-filter-schema) BREAKING: require explicit threshold bounds.\n",
                encoding="utf-8",
            )

            # Stop condition: invented version outside section 11 rule must fail.
            bad_cut = _run_repo_cli(
                fixture, "release-cut", "--date", "2026-12-12", "--module", "consent", "--version", "9.9.9"
            )
            self.assertNotEqual(bad_cut.returncode, 0)
            self.assertIn("section 11", bad_cut.stderr)

            # Explicit matching version succeeds and moves entries cleanly.
            ok_cut = _run_repo_cli(
                fixture, "release-cut", "--date", "2026-12-12", "--module", "consent", "--version", "0.2.0"
            )
            self.assertEqual(ok_cut.returncode, 0, ok_cut.stderr)
            cut_text = consent_path.read_text(encoding="utf-8")
            self.assertIn("## Unreleased\n\n## 0.2.0 - 2026-12-12\n", cut_text)
            self.assertIn("- [consent-20261212-01] (cap-consent-v2) Add versioned consent banner.", cut_text)
            self.assertTrue(cut_text.endswith(released_tail), cut_text)

            # Breaking prefix bumps MAJOR (0.0.0 -> 1.0.0) and skips unchanged content-filtering.
            rest_cut = _run_repo_cli(fixture, "release-cut", "--date", "2026-12-12")
            self.assertEqual(rest_cut.returncode, 0, rest_cut.stderr)
            summary = json.loads(rest_cut.stdout)
            self.assertEqual([c["module_id"] for c in summary["cuts"]], ["filter-settings"])
            self.assertEqual(summary["cuts"][0]["new_version"], "1.0.0")
            self.assertIn("content-filtering", summary["skipped_modules"])

    def test_a1_component_version_rule_stated_once_in_section_11(self) -> None:
        """@task-P16 A1: imported architecture states the component version rule once, next to section 11 changelog format."""
        arch_dir = REPO_ROOT / "docs/architecture"
        rule_pattern = re.compile(
            r"breaking contract changes bump\s+`?MAJOR`?.*`?Added`?.*bump\s+`?MINOR`?.*bump\s+`?PATCH`?",
            re.IGNORECASE | re.DOTALL,
        )
        matches: list[str] = []
        for md_file in sorted(arch_dir.rglob("*.md")):
            rel = md_file.relative_to(arch_dir).as_posix()
            if rel.startswith(("r1-delivery/", "r2-delivery/")):
                continue
            text = md_file.read_text(encoding="utf-8")
            if rule_pattern.search(text):
                matches.append(rel)

        self.assertEqual(matches, ["11-versioning-architecture.md"])
        sec11_text = (arch_dir / "11-versioning-architecture.md").read_text(encoding="utf-8")
        section_start = sec11_text.index("## Component changelogs and versions")
        changelog_pos = sec11_text.index("CHANGELOG.md", section_start)
        version_rule_pos = sec11_text.index("Component release versions (`P16`)", section_start)
        self.assertGreater(version_rule_pos, changelog_pos)

    def test_a2_release_commands_succeed_without_build_toolchain(self) -> None:
        """@task-P16 A2: release-cut, release-manifest, and release-notes succeed with empty PATH (build nothing)."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "no-toolchain-repo"
            fixture.mkdir()
            _write_three_component_fixture(fixture, init_git=False)

            payload = _base_release_input()
            payload["source_commit"] = SAMPLE_SHA_C
            payload["component_commits"] = {
                "consent": SAMPLE_SHA_A,
                "filter-settings": SAMPLE_SHA_B,
                "content-filtering": SAMPLE_SHA_C,
            }
            _write_input(fixture, payload)

            # Empty PATH removes xcodebuild, swift, pnpm, node, make, clang, and even git.
            stripped_env = {k: v for k, v in _clean_env().items() if k != "PATH"}
            stripped_env["PATH"] = ""

            cut_proc = _run_repo_cli(
                fixture, "release-cut", "--date", "2026-12-12", env_override=stripped_env
            )
            self.assertEqual(cut_proc.returncode, 0, cut_proc.stderr)

            manifest_out = fixture / "build/release/release-manifest.json"
            notes_out = fixture / "build/release/release-notes.md"
            man_proc = _run_repo_cli(
                fixture,
                "release-manifest",
                "--target",
                "ios",
                "--out",
                str(manifest_out),
                env_override=stripped_env,
            )
            self.assertEqual(man_proc.returncode, 0, man_proc.stderr)
            notes_proc = _run_repo_cli(
                fixture,
                "release-notes",
                "--target",
                "ios",
                "--out",
                str(notes_out),
                env_override=stripped_env,
            )
            self.assertEqual(notes_proc.returncode, 0, notes_proc.stderr)
            self.assertTrue(manifest_out.is_file())
            self.assertTrue(notes_out.is_file())
            self.assertEqual(os.path.getsize(manifest_out) > 0, True)
            self.assertEqual(os.path.getsize(notes_out) > 0, True)

    def test_fail_closed_edge_guards_for_previous_manifest_scope_order_and_flags(self) -> None:
        """@task-P16 fail-closed guards: corrupt prev manifest, R2 exclusion, out-of-order/duplicate changelogs, initial-app parity, and CLI flags."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "repo"
            fixture.mkdir()
            _write_three_component_fixture(fixture)
            _write_input(fixture, _base_release_input())

            # 1. Corrupt --previous-manifest fails closed instead of silently dropping component.
            m1_path = fixture / "build/release/m1.json"
            self.assertEqual(
                _run_repo_cli(fixture, "release-manifest", "--target", "ios", "--out", str(m1_path)).returncode,
                0,
            )
            corrupt = json.loads(m1_path.read_text(encoding="utf-8"))
            corrupt["components"][0]["version"] = "not-a-semver"
            corrupt_path = fixture / "build/release/corrupt-prev.json"
            corrupt_path.write_text(json.dumps(corrupt), encoding="utf-8")
            corrupt_proc = _run_repo_cli(
                fixture, "release-manifest", "--target", "ios", "--previous-manifest", str(corrupt_path)
            )
            self.assertNotEqual(corrupt_proc.returncode, 0)
            self.assertIn("invalid previous manifest", corrupt_proc.stderr)

            # 1b. load_release_manifest rejects non-bool pin changed, bool schema_version, invalid tier, and trailing newline sha.
            for label, mutate in (
                ("pin-changed-str", lambda d: d["pins"]["decision_kit"].update({"changed": "false"})),
                ("bool-schema", lambda d: d.update({"schema_version": True})),
                ("invalid-tier", lambda d: d.update({"target_tier": "Premium"})),
                ("trailing-nl-sha", lambda d: d.update({"previous_manifest_sha256": SAMPLE_DIGEST_DK + "\n"})),
            ):
                bad_m = json.loads(m1_path.read_text(encoding="utf-8"))
                mutate(bad_m)
                bad_p = fixture / f"build/release/bad-{label}.json"
                bad_p.write_text(json.dumps(bad_m), encoding="utf-8")
                res = _run_repo_cli(fixture, "release-notes", "--manifest", str(bad_p))
                self.assertNotEqual(res.returncode, 0, f"{label} unexpectedly succeeded")

            # 2. release-notes --manifest rejects conflicting --target or assembly flags.
            bad_target = _run_repo_cli(
                fixture, "release-notes", "--manifest", str(m1_path), "--target", "macos"
            )
            self.assertNotEqual(bad_target.returncode, 0)
            self.assertIn("does not match --target", bad_target.stderr)
            bad_combo = _run_repo_cli(
                fixture, "release-notes", "--manifest", str(m1_path), "--input", str(m1_path)
            )
            self.assertNotEqual(bad_combo.returncode, 0)
            self.assertIn("cannot be combined", bad_combo.stderr)

            # 3. Initial app release with both released and Unreleased sections keeps all entries before & after cut.
            consent_chg = fixture / "features/consent/CHANGELOG.md"
            consent_chg.write_text(
                "# Changelog: consent\n\n"
                "## Unreleased\n\n### Fixed\n\n"
                "- [consent-20261212-01] (cap-b) Fix reload.\n\n"
                "## 0.1.0 - 2026-12-10\n\n### Added\n\n"
                "- [consent-20261210-01] (cap-a) Initial gate.\n",
                encoding="utf-8",
            )
            pre_cut = _run_repo_cli(fixture, "release-manifest", "--target", "ios")
            self.assertEqual(pre_cut.returncode, 0, pre_cut.stderr)
            pre_ids = [
                e["entry_id"]
                for c in json.loads(pre_cut.stdout)["components"]
                if c["id"] == "consent"
                for e in c["new_entries"]
            ]
            self.assertEqual(pre_ids, ["consent-20261212-01", "consent-20261210-01"])

            # 4. REL-01: R2 module excluded from R1 manifest, and target_release mismatch fails.
            mod_text = (fixture / "modules.yaml").read_text(encoding="utf-8")
            (fixture / "modules.yaml").write_text(
                mod_text
                + "  - id: training-export\n    path: features/training-export\n    kind: feature\n"
                + "    languages: []\n    depends_on: []\n    requirements: []\n"
                + "    release: R2\n    device_perf: false\n",
                encoding="utf-8",
            )
            (fixture / "features/training-export").mkdir(parents=True)
            (fixture / "features/training-export/CHANGELOG.md").write_text(
                "# Changelog: training-export\n\n## Unreleased\n\n### Added\n\n"
                "- [training-export-20261212-01] (cap-r2) Deferred R2 export.\n",
                encoding="utf-8",
            )
            r1_proc = _run_repo_cli(fixture, "release-manifest", "--target", "ios")
            self.assertEqual(r1_proc.returncode, 0, r1_proc.stderr)
            self.assertNotIn(
                "training-export", [c["id"] for c in json.loads(r1_proc.stdout)["components"]]
            )
            r2_in_payload = _base_release_input()
            r2_in_payload["target_release"] = "R2"
            r2_in = _write_input(fixture, r2_in_payload, rel="build/release/r2-mismatch.json")
            self.assertNotEqual(
                _run_repo_cli(fixture, "release-manifest", "--target", "ios", "--input", str(r2_in)).returncode,
                0,
            )

            # 5. Out-of-order released sections fail both release-cut and release-manifest.
            consent_chg.write_text(
                "# Changelog: consent\n\n"
                "## Unreleased\n\n### Fixed\n\n- [consent-20261212-02] (cap-c) Next fix.\n\n"
                "## 0.1.0 - 2026-12-10\n\n### Added\n\n- [consent-20261210-01] (cap-a) First.\n\n"
                "## 0.2.0 - 2026-12-11\n\n### Added\n\n- [consent-20261211-01] (cap-b) Second.\n",
                encoding="utf-8",
            )
            self.assertNotEqual(
                _run_repo_cli(fixture, "release-cut", "--date", "2026-12-12", "--dry-run").returncode, 0
            )
            self.assertNotEqual(_run_repo_cli(fixture, "release-manifest", "--target", "ios").returncode, 0)

            # 6. Duplicate entry_id fails both release-cut and release-manifest.
            consent_chg.write_text(
                "# Changelog: consent\n\n"
                "## Unreleased\n\n### Fixed\n\n"
                "- [consent-20261212-01] (cap-a) First.\n"
                "- [consent-20261212-01] (cap-b) Duplicate.\n",
                encoding="utf-8",
            )
            self.assertNotEqual(
                _run_repo_cli(fixture, "release-cut", "--date", "2026-12-12", "--dry-run").returncode, 0
            )
            self.assertNotEqual(_run_repo_cli(fixture, "release-manifest", "--target", "ios").returncode, 0)


if __name__ == "__main__":
    unittest.main()
