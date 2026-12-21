"""Native behavioral and architecture tests for P03b (B1-B4, A1-A3, seeded deviations, @task-P03b)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import yaml

from tools.repo.arch_diagram import (
    DEFAULT_DIAGRAM_REL_PATH,
    check_architecture_diagram,
    extract_architecture_graph,
    render_architecture_svg,
    render_repo_architecture_svg,
    write_architecture_diagram,
)
from tools.repo.policy import load_verification_skill_patterns, match_protected_paths, run_policy_gate
from tools.repo.skills_sync import check_skill_links, check_skills, is_executable_file, load_skills_lock
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.tests.test_p03a_verification_skills import _init_p03a_fixture_repo

SKILL_REL_DIR = ".agents/skills/architecture-diagram"
SKILL_MD_REL = f"{SKILL_REL_DIR}/SKILL.md"
SCRIPT_PATH = REPO_ROOT / SKILL_REL_DIR / "scripts/verify_architecture_diagram.py"

MINIMAL_MODULES_YAML = """\
schema: 1
target_tier: Free
target_release: R1
root_set:
  - Package.swift
  - modules.yaml
  - package.json
  - pnpm-workspace.yaml
modules:
  - id: shared-contracts
    path: shared/contracts
    kind: shared
    languages: [swift, typescript]
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: filter-settings
    path: features/filter-settings
    kind: feature
    languages: [swift]
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: platform-web-extension
    path: platform/web-extension
    kind: platform
    languages: [typescript]
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
  - id: docs
    path: docs
    kind: docs
    languages: []
    depends_on: []
    requirements: []
    release: R1
    device_perf: false
"""

MINIMAL_PACKAGE_SWIFT = """\
// swift-tools-version: 6.2
import PackageDescription

let package = Package(
    name: "Fixture",
    targets: [
        .target(name: "SharedContracts", path: "shared/contracts/swift/Sources"),
        .target(name: "FilterSettingsDomain", path: "features/filter-settings/swift/Domain"),
    ]
)
"""

MINIMAL_PNPM_WORKSPACE = """\
packages:
  - "shared/contracts/ts"
  - "platform/web-extension"
"""


def _init_diagram_fixture(tmp_dir: Path) -> Path:
    repo = tmp_dir / "diagram-fixture"
    for rel_dir in (
        "shared/contracts/swift/Sources",
        "shared/contracts/ts",
        "features/filter-settings/swift/Domain",
        "platform/web-extension",
        "docs",
    ):
        (repo / rel_dir).mkdir(parents=True, exist_ok=True)
    (repo / "modules.yaml").write_text(MINIMAL_MODULES_YAML, encoding="utf-8")
    (repo / "Package.swift").write_text(MINIMAL_PACKAGE_SWIFT, encoding="utf-8")
    (repo / "pnpm-workspace.yaml").write_text(MINIMAL_PNPM_WORKSPACE, encoding="utf-8")
    (repo / "package.json").write_text('{"name": "fixture-ws", "private": true}\n', encoding="utf-8")
    (repo / "shared/contracts/ts/package.json").write_text(
        '{"name": "@unpolar/shared-contracts", "private": true}\n',
        encoding="utf-8",
    )
    (repo / "platform/web-extension/package.json").write_text(
        '{"name": "@unpolar/platform-web-extension", "private": true}\n',
        encoding="utf-8",
    )
    write_architecture_diagram(repo)
    return repo


def _parse_svg_edges(svg_text: str) -> set[tuple[str, str]]:
    root_el = ET.fromstring(svg_text.encode("utf-8"))
    return {
        (el.attrib["data-from"], el.attrib["data-to"])
        for el in root_el.iter()
        if "data-from" in el.attrib and "data-to" in el.attrib
    }


def _run_repo_cli(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools/repo"), "--root", str(root), *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )


class P03bArchitectureDiagramSkillTests(unittest.TestCase):
    """@task-P03b behavioral (B1-B4), architecture (A1-A3), and seeded-deviation checks."""

    def test_b1_repeat_renders_are_byte_identical_to_committed_svg(self) -> None:
        """@task-P03b B1: running tools/repo gen-arch-diagram twice yields identical bytes matching docs/diagrams/architecture.svg."""
        committed = (REPO_ROOT / DEFAULT_DIAGRAM_REL_PATH).read_bytes()
        first = _run_repo_cli(REPO_ROOT, "gen-arch-diagram", "--stdout")
        second = _run_repo_cli(REPO_ROOT, "gen-arch-diagram", "--stdout")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(first.stdout.encode("utf-8"), second.stdout.encode("utf-8"))
        self.assertEqual(first.stdout.encode("utf-8"), committed)

        check_proc = _run_repo_cli(REPO_ROOT, "gen-arch-diagram", "--check")
        self.assertEqual(check_proc.returncode, 0, check_proc.stderr)
        self.assertIn(DEFAULT_DIAGRAM_REL_PATH, check_proc.stdout)

    def test_b2_new_module_and_edge_fail_diag_01_until_regenerated_without_blocking_check_fast(self) -> None:
        """@task-P03b B2: adding a module or edge in modules.yaml fails DIAG-01 until regenerated while check-fast/pre-commit stay unblocked."""
        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        pre_commit_text = (REPO_ROOT / ".githooks/pre-commit").read_text(encoding="utf-8")
        self.assertIn("gen-arch-diagram:", makefile_text)
        self.assertIn("check-arch-diagram:", makefile_text)
        self.assertNotIn("check-arch-diagram", pre_commit_text)
        fast_portable_block = makefile_text.split("check-fast-portable:", 1)[1].split("check-fast-staged:", 1)[0]
        self.assertNotIn("gen-arch-diagram", fast_portable_block)
        self.assertNotIn("check-arch-diagram", fast_portable_block)

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_diagram_fixture(Path(tmp))

            # (a) Seeded new module alone fails DIAG-01 until regenerated.
            (fixture / "shared/tokens").mkdir(parents=True)
            doc = yaml.safe_load((fixture / "modules.yaml").read_text(encoding="utf-8"))
            doc["modules"].append(
                {
                    "id": "tokens",
                    "path": "shared/tokens",
                    "kind": "shared",
                    "languages": ["swift"],
                    "depends_on": [],
                    "requirements": [],
                    "release": "R1",
                    "device_perf": False,
                }
            )
            (fixture / "modules.yaml").write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")

            stale_mod = _run_repo_cli(fixture, "gen-arch-diagram", "--check")
            self.assertNotEqual(stale_mod.returncode, 0)
            self.assertIn(DEFAULT_DIAGRAM_REL_PATH, stale_mod.stderr)
            self.assertIn("tokens", stale_mod.stderr)
            self.assertEqual(_run_repo_cli(fixture, "gen-arch-diagram").returncode, 0)
            self.assertEqual(_run_repo_cli(fixture, "gen-arch-diagram", "--check").returncode, 0)

            # (b) Seeded new declared edge alone fails DIAG-01 until regenerated.
            doc["modules"][1]["depends_on"] = ["shared-contracts"]
            (fixture / "modules.yaml").write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")

            stale_edge = _run_repo_cli(fixture, "gen-arch-diagram", "--check")
            self.assertNotEqual(stale_edge.returncode, 0)
            self.assertIn(DEFAULT_DIAGRAM_REL_PATH, stale_edge.stderr)
            self.assertIn("filter-settings->shared-contracts", stale_edge.stderr)
            self.assertEqual(_run_repo_cli(fixture, "gen-arch-diagram").returncode, 0)
            self.assertEqual(_run_repo_cli(fixture, "gen-arch-diagram", "--check").returncode, 0)

    def test_b3_swiftpm_and_typescript_manifest_changes_trigger_advisory_drift(self) -> None:
        """@task-P03b B3: SwiftPM or TypeScript manifest edits fail advisory/nightly check-arch-diagram without blocking check-fast."""
        nightly_text = (REPO_ROOT / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        self.assertIn("check-arch-diagram", nightly_text)
        self.assertIn("DIAG-01", nightly_text)

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_diagram_fixture(Path(tmp))

            # SwiftPM manifest change (new target dependency)
            swift_updated = MINIMAL_PACKAGE_SWIFT.replace(
                '.target(name: "FilterSettingsDomain", path: "features/filter-settings/swift/Domain"),',
                (
                    '.target(name: "FilterSettingsDomain", dependencies: ["SharedContracts"], '
                    'path: "features/filter-settings/swift/Domain"),'
                ),
            )
            (fixture / "Package.swift").write_text(swift_updated, encoding="utf-8")
            swift_drift = check_architecture_diagram(fixture)
            self.assertTrue(swift_drift)
            self.assertIn("filter-settings->shared-contracts", swift_drift[0])
            write_architecture_diagram(fixture)
            self.assertEqual(check_architecture_diagram(fixture), [])

            # TypeScript manifest change (new workspace dependency)
            (fixture / "platform/web-extension/package.json").write_text(
                json.dumps(
                    {
                        "name": "@unpolar/platform-web-extension",
                        "private": True,
                        "dependencies": {"@unpolar/shared-contracts": "workspace:*"},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            ts_drift = check_architecture_diagram(fixture)
            self.assertTrue(ts_drift)
            self.assertIn("platform-web-extension->shared-contracts", ts_drift[0])
            write_architecture_diagram(fixture)
            self.assertEqual(check_architecture_diagram(fixture), [])

            # Python module import change
            doc = yaml.safe_load((fixture / "modules.yaml").read_text(encoding="utf-8"))
            doc["modules"].append(
                {
                    "id": "py-tool",
                    "path": "tools/py-tool",
                    "kind": "tool",
                    "languages": ["python"],
                    "depends_on": [],
                    "requirements": [],
                    "release": "R1",
                    "device_perf": False,
                }
            )
            (fixture / "tools/py-tool").mkdir(parents=True)
            (fixture / "modules.yaml").write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
            write_architecture_diagram(fixture)
            (fixture / "tools/py-tool/main.py").write_text(
                "import shared.contracts.model\n",
                encoding="utf-8",
            )
            py_drift = check_architecture_diagram(fixture)
            self.assertTrue(py_drift)
            self.assertIn("py-tool->shared-contracts", py_drift[0])
            write_architecture_diagram(fixture)
            self.assertEqual(check_architecture_diagram(fixture), [])

            # Gitignored Python files do not leak into the diagram (matching DEP-01):
            # positive control without .gitignore detects py-tool->docs; adding .gitignore filters it out.
            _git(fixture, "init", "-b", "main")
            _git(fixture, "config", "user.name", "Fixture User")
            _git(fixture, "config", "user.email", "fixture@unpolar.invalid")
            _git(fixture, "add", ".")
            self.assertEqual(_git(fixture, "commit", "-m", "chore: seed git fixture").returncode, 0)
            (fixture / "tools/py-tool/ignored.py").write_text("import docs.notes\n", encoding="utf-8")
            unignored_drift = check_architecture_diagram(fixture)
            self.assertTrue(unignored_drift)
            self.assertIn("py-tool->docs", unignored_drift[0])
            (fixture / ".gitignore").write_text("tools/py-tool/ignored.py\n", encoding="utf-8")
            self.assertEqual(check_architecture_diagram(fixture), [])

    def test_b4_skill_script_verifies_fresh_repo_and_regenerated_module_change(self) -> None:
        """@task-P03b B4 (@agent): architecture-diagram skill verifies clean repo and guides regeneration on module addition."""
        self.assertTrue(is_executable_file(SCRIPT_PATH))
        with tempfile.TemporaryDirectory() as tmp:
            evidence_dir = Path(tmp) / "proof"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "all",
                    "--repo-root",
                    str(REPO_ROOT),
                    "--evidence-dir",
                    str(evidence_dir),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"{proc.stdout}\n{proc.stderr}")
            self.assertIn("Overall: PASS (total_errors=0)", proc.stdout)
            report = json.loads((evidence_dir / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["overall"], "PASS")

            # Verify module addition fails the skill check until regenerated via generator CLI,
            # and hand-editing the committed SVG also fails the skill's check step.
            fixture = _init_diagram_fixture(Path(tmp))
            (fixture / "shared/tokens").mkdir(parents=True)
            doc = yaml.safe_load((fixture / "modules.yaml").read_text(encoding="utf-8"))
            doc["modules"].append(
                {
                    "id": "tokens",
                    "path": "shared/tokens",
                    "kind": "shared",
                    "languages": ["swift"],
                    "depends_on": [],
                    "requirements": [],
                    "release": "R1",
                    "device_perf": False,
                }
            )
            (fixture / "modules.yaml").write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
            stale_skill = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "check", "--repo-root", str(fixture)],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertNotEqual(stale_skill.returncode, 0)
            self.assertEqual(_run_repo_cli(fixture, "gen-arch-diagram").returncode, 0)
            ok_skill = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "check", "--repo-root", str(fixture)],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertEqual(ok_skill.returncode, 0, f"{ok_skill.stdout}\n{ok_skill.stderr}")

            svg_path = fixture / DEFAULT_DIAGRAM_REL_PATH
            svg_path.write_text(svg_path.read_text(encoding="utf-8") + "<!-- hand edit -->\n", encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "check", "--repo-root", str(fixture)],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn(DEFAULT_DIAGRAM_REL_PATH, bad.stderr)

    def test_a1_swiftpm_only_edge_appears_without_hand_kept_list(self) -> None:
        """@task-P03b A1: an edge declared solely in Package.swift appears in the rendered SVG, while testTarget external products stay excluded."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_diagram_fixture(Path(tmp))
            swift_only = MINIMAL_PACKAGE_SWIFT.replace(
                '.target(name: "FilterSettingsDomain", path: "features/filter-settings/swift/Domain"),',
                (
                    '.target(name: "FilterSettingsDomain", '
                    'dependencies: [.target(name: "SharedContracts")], '
                    'path: "features/filter-settings/swift/Domain"),\n'
                    '        .testTarget(name: "SharedContractsTests", '
                    'dependencies: ["SharedContracts", .product(name: "PropertyBased", package: "swift-property-based")], '
                    'path: "shared/contracts/swift/Tests"),'
                ),
            )
            (fixture / "Package.swift").write_text(swift_only, encoding="utf-8")
            svg = render_repo_architecture_svg(fixture)
            edges = _parse_svg_edges(svg)
            self.assertIn(("filter-settings", "shared-contracts"), edges)
            self.assertNotIn(("shared-contracts", "PropertyBased"), edges)
        self.assertNotIn(
            ("shared-contracts", "PropertyBased"),
            _parse_svg_edges((REPO_ROOT / DEFAULT_DIAGRAM_REL_PATH).read_text(encoding="utf-8")),
        )

    def test_a2_editing_skill_with_product_file_blocks_policy_gate_not_pre_commit(self) -> None:
        """@task-P03b A2: editing .agents/skills/architecture-diagram/ with a product file passes pre-commit and blocks POL-01/SKL-02."""
        patterns, errors = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(match_protected_paths([SKILL_MD_REL], patterns), [SKILL_MD_REL])

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p03a_fixture_repo(Path(tmp), with_hooks=True)
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            skill_file = fixture / SKILL_MD_REL
            skill_file.write_text(skill_file.read_text(encoding="utf-8") + "\nReview update.\n", encoding="utf-8")
            product_file = fixture / "features/consent/note.txt"
            product_file.write_text("product edit with skill\n", encoding="utf-8")
            _git(fixture, "add", SKILL_MD_REL, "features/consent/note.txt")

            commit = _git(fixture, "commit", "-m", "test: edit architecture-diagram skill with product file")
            self.assertEqual(commit.returncode, 0, f"{commit.stdout}\n{commit.stderr}")

            code, gate_errors, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
            self.assertEqual((code, gate_errors), (0, []))
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn(f"protected={SKILL_MD_REL}", rendered)
            self.assertIn(f"verification_skill={SKILL_MD_REL}", rendered)

    def test_a3_fresh_session_discovers_skill_with_command_and_path(self) -> None:
        """@task-P03b A3 (@agent): root discovery exposes architecture-diagram naming generator command and committed SVG path."""
        self.assertEqual(check_skills(REPO_ROOT, staged=False)[0], [])
        self.assertEqual(check_skill_links(REPO_ROOT, staged=False)[0], [])
        lock_data, lock_errors = load_skills_lock(REPO_ROOT)
        self.assertEqual(lock_errors, [])
        assert lock_data is not None
        self.assertIn(SKILL_REL_DIR, lock_data.get("local_skills", []))

        canonical = REPO_ROOT / SKILL_MD_REL
        claude_copy = REPO_ROOT / ".claude/skills/architecture-diagram/SKILL.md"
        self.assertTrue(claude_copy.is_file())
        text = canonical.read_text(encoding="utf-8")
        self.assertIn("name: architecture-diagram", text)
        self.assertIn("tools/repo gen-arch-diagram", text)
        self.assertIn("make gen-arch-diagram", text)
        self.assertIn(DEFAULT_DIAGRAM_REL_PATH, text)
        self.assertIn("Never hand-edit", text)

        agents_md = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(".agents/skills/architecture-diagram/SKILL.md", agents_md)

    def test_seeded_deviations_fail_b1_b3_and_a1(self) -> None:
        """@task-P03b seeded deviations: timestamping the renderer breaks B1, edge-only manifest change fails DIAG-01 (B3), and omitting Package.swift drops SwiftPM edges (A1)."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_diagram_fixture(Path(tmp))

            # Deviation 1 (B1): mutating the renderer to embed a render timestamp causes DIAG-01 check to fail.
            ticks = iter(("2026-12-21T00:00:01Z", "2026-12-21T00:00:02Z"))
            with mock.patch(
                "tools.repo.arch_diagram.render_architecture_svg",
                side_effect=lambda g: render_architecture_svg(g).replace("</svg>", f"<!-- {next(ticks)} -->\n</svg>"),
            ):
                self.assertTrue(check_architecture_diagram(fixture))

            # Deviation 2 (B3): edge-only SwiftPM change keeps module list identical, yet DIAG-01 catches edge drift.
            before_mods = [n.id for n in extract_architecture_graph(fixture).nodes]
            swift_with_edge = MINIMAL_PACKAGE_SWIFT.replace(
                '.target(name: "FilterSettingsDomain", path: "features/filter-settings/swift/Domain"),',
                (
                    '.target(name: "FilterSettingsDomain", dependencies: ["SharedContracts"], '
                    'path: "features/filter-settings/swift/Domain"),'
                ),
            )
            (fixture / "Package.swift").write_text(swift_with_edge, encoding="utf-8")
            self.assertEqual(before_mods, [n.id for n in extract_architecture_graph(fixture).nodes])
            self.assertTrue(check_architecture_diagram(fixture))
            self.assertIn(
                ("filter-settings", "shared-contracts"), _parse_svg_edges(render_repo_architecture_svg(fixture))
            )

            # Deviation 3 (A1): without Package.swift, modules.yaml alone does not supply the SwiftPM edge.
            (fixture / "Package.swift").unlink()
            self.assertNotIn(
                ("filter-settings", "shared-contracts"),
                _parse_svg_edges(render_repo_architecture_svg(fixture)),
            )


if __name__ == "__main__":
    unittest.main()
