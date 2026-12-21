"""Cross-language CON-01 and seeded-deviation tests for task 020 (@task-020)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env


def _run(cmd: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _stage_ts_contracts_workspace(tmp_dir: Path, name: str) -> Path:
    """Create an isolated TypeScript contracts fixture copy reusing locked node_modules."""
    work = tmp_dir / name
    work.mkdir()
    for rel in ("package.json", "tsconfig.base.json", "tsconfig.json", "vitest.config.ts"):
        shutil.copy2(REPO_ROOT / rel, work / rel)
    shutil.copytree(REPO_ROOT / "shared/contracts/ts", work / "shared/contracts/ts")
    shutil.copytree(REPO_ROOT / "shared/contracts/fixtures", work / "shared/contracts/fixtures")
    os.symlink(REPO_ROOT / "node_modules", work / "node_modules")
    return work


def _run_vitest_contracts(work: Path) -> subprocess.CompletedProcess[str]:
    vitest_bin = str(REPO_ROOT / "node_modules/.bin/vitest")
    return _run(
        [vitest_bin, "run", "--config", "vitest.config.ts", "shared/contracts/ts/test/r1MessageContracts.test.ts"],
        cwd=work,
    )


class Task020R1MessageContractsTests(unittest.TestCase):
    """@task-020 @entry-shared-contracts-20261221-01 cross-language CON-01 and seeded-deviation checks."""

    def test_a3_shared_golden_fixtures_exist_once_and_cover_r1_messages(self) -> None:
        """@task-020 @entry-shared-contracts-20261221-01 A3: shared/contracts/fixtures is the single golden fixture source."""
        fixtures_dir = REPO_ROOT / "shared/contracts/fixtures"
        manifest_path = fixtures_dir / "manifest.json"
        self.assertTrue(manifest_path.is_file(), "shared/contracts/fixtures/manifest.json must exist")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["schemaVersion"], "1.0.0")
        self.assertGreaterEqual(len(manifest["valid"]), 30)
        self.assertGreaterEqual(len(manifest["invalid"]), 12)
        for group in ("valid", "invalid"):
            for entry in manifest[group]:
                target = fixtures_dir / entry["path"]
                self.assertTrue(target.is_file(), f"Missing fixture file {entry['path']}")

    def test_seeded_deviation_1_numeric_string_coercion_fails_b3(self) -> None:
        """@task-020 @entry-shared-contracts-20261221-01 B3 seeded deviation: coercing a numeric string fails B3."""
        with tempfile.TemporaryDirectory() as tmp:
            work = _stage_ts_contracts_workspace(Path(tmp), "seed-numeric-coercion")
            helpers_path = work / "shared/contracts/ts/src/codecHelpers.ts"
            original = helpers_path.read_text(encoding="utf-8")
            target = '  if (raw.kind !== "int" || !Number.isSafeInteger(raw.value)) {'
            self.assertIn(target, original)
            mutated = original.replace(
                target,
                '  if (raw.kind === "string" && /^\\d+$/.test(raw.value)) { return contractOk(Number(raw.value)); }\n'
                + target,
                1,
            )
            helpers_path.write_text(mutated, encoding="utf-8")
            proc = _run_vitest_contracts(work)
            self.assertNotEqual(proc.returncode, 0, "Coercing numeric strings must cause B3 to fail")
            self.assertIn("malformed_number_numeric_string", proc.stdout + proc.stderr)

    def test_seeded_deviation_2_accept_unknown_capability_fails_b4(self) -> None:
        """@task-020 @entry-shared-contracts-20261221-01 B4 seeded deviation: accepting unknown required capability fails B4."""
        with tempfile.TemporaryDirectory() as tmp:
            work = _stage_ts_contracts_workspace(Path(tmp), "seed-unknown-cap")
            helpers_path = work / "shared/contracts/ts/src/codecHelpers.ts"
            original = helpers_path.read_text(encoding="utf-8")
            target = "    if (!isContractCapability(elem.value)) {"
            self.assertIn(target, original)
            mutated = original.replace(
                target,
                '    if (!isContractCapability(elem.value)) { return contractOk("r1.inference.core"); }\n'
                "    if (false) {",
                1,
            )
            helpers_path.write_text(mutated, encoding="utf-8")
            proc = _run_vitest_contracts(work)
            self.assertNotEqual(proc.returncode, 0, "Accepting unknown required capability must cause B4 to fail")
            self.assertIn("unknown_required_capability", proc.stdout + proc.stderr)

    def test_seeded_deviation_3_r2_field_in_r1_schema_fails_a1(self) -> None:
        """@task-020 @entry-shared-contracts-20261221-01 A1 seeded deviation: adding export-provider/capture/sync field fails A1."""
        with tempfile.TemporaryDirectory() as tmp:
            work = _stage_ts_contracts_workspace(Path(tmp), "seed-r2-field")
            limits_path = work / "shared/contracts/ts/src/errorsAndLimits.ts"
            original = limits_path.read_text(encoding="utf-8")
            target = '    SetFiltering: Object.freeze([\n      "enabled",'
            self.assertIn(target, original)
            mutated = original.replace(
                target,
                '    SetFiltering: Object.freeze([\n      "exportProvider",\n      "enabled",',
                1,
            )
            limits_path.write_text(mutated, encoding="utf-8")
            proc = _run_vitest_contracts(work)
            self.assertNotEqual(proc.returncode, 0, "Adding R2 exportProvider field must cause A1 to fail")
            self.assertIn("SetFiltering.exportProvider", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
