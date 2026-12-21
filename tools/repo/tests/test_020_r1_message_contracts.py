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


class Task020R1MessageContractsTests(unittest.TestCase):
    """@task-020 @entry-shared-contracts-20261221-01 cross-language CON-01 and seeded-deviation checks."""

    def _assert_seed_breaks(
        self,
        name: str,
        rel_path: str,
        target: str,
        replacement: str,
        expected_snippet: str,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            work = _stage_ts_contracts_workspace(Path(tmp), name)
            file_path = work / rel_path
            original = file_path.read_text(encoding="utf-8")
            self.assertIn(target, original)
            file_path.write_text(original.replace(target, replacement, 1), encoding="utf-8")
            proc = subprocess.run(
                [
                    str(REPO_ROOT / "node_modules/.bin/vitest"),
                    "run",
                    "--config",
                    "vitest.config.ts",
                    "shared/contracts/ts/test/r1MessageContracts.test.ts",
                ],
                cwd=work,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0, f"Seeded deviation '{name}' must fail Vitest")
            self.assertIn(expected_snippet, proc.stdout + proc.stderr)

    def test_a3_shared_golden_fixtures_exist_once_and_cover_r1_messages(self) -> None:
        """@task-020 @entry-shared-contracts-20261221-01 A3: shared/contracts/fixtures is the single golden fixture source."""
        fixtures_dir = REPO_ROOT / "shared/contracts/fixtures"
        manifest_path = fixtures_dir / "manifest.json"
        self.assertTrue(manifest_path.is_file(), "shared/contracts/fixtures/manifest.json must exist")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["schemaVersion"], "1.0.0")
        for group in ("valid", "invalid"):
            self.assertTrue(manifest[group], f"Empty '{group}' fixture list")
            for entry in manifest[group]:
                self.assertTrue((fixtures_dir / entry["path"]).is_file(), f"Missing fixture {entry['path']}")

    def test_seeded_deviation_1_numeric_string_coercion_fails_b3(self) -> None:
        """@task-020 @entry-shared-contracts-20261221-01 B3 seeded deviation: coercing a numeric string fails B3."""
        target = '  if (raw.kind !== "int" || !Number.isSafeInteger(raw.value)) {'
        self._assert_seed_breaks(
            "seed-numeric-coercion",
            "shared/contracts/ts/src/codecHelpers.ts",
            target,
            '  if (raw.kind === "string" && /^\\d+$/.test(raw.value)) { return contractOk(Number(raw.value)); }\n'
            + target,
            "malformed_number_numeric_string",
        )

    def test_seeded_deviation_2_accept_unknown_capability_fails_b4(self) -> None:
        """@task-020 @entry-shared-contracts-20261221-01 B4 seeded deviation: accepting unknown required capability fails B4."""
        self._assert_seed_breaks(
            "seed-unknown-cap",
            "shared/contracts/ts/src/codecHelpers.ts",
            "    if (!isContractCapability(elem.value)) {",
            '    if (!isContractCapability(elem.value)) { return contractOk("r1.inference.core"); }\n    if (false) {',
            "unknown_required_capability",
        )

    def test_seeded_deviation_3_r2_field_in_r1_schema_fails_a1(self) -> None:
        """@task-020 @entry-shared-contracts-20261221-01 A1 seeded deviation: adding export-provider/capture/sync field fails A1."""
        self._assert_seed_breaks(
            "seed-r2-field",
            "shared/contracts/ts/src/errorsAndLimits.ts",
            '    SetFiltering: msgFields("enabled", "expectedRevision"),',
            '    SetFiltering: msgFields("exportProvider", "enabled", "expectedRevision"),',
            "SetFiltering.exportProvider",
        )


if __name__ == "__main__":
    unittest.main()
