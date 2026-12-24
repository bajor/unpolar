"""Seeded-deviation and route-record verification for task 021 (@task-021, B2/B4/B5)."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env


def _stage_web_extension_workspace(tmp_dir: Path, name: str) -> Path:
    """Create an isolated TypeScript web-extension + shared-contracts copy reusing locked node_modules."""
    work = tmp_dir / name
    work.mkdir()
    for rel in ("package.json", "tsconfig.base.json", "tsconfig.json", "vitest.config.ts"):
        shutil.copy2(REPO_ROOT / rel, work / rel)
    shutil.copytree(REPO_ROOT / "shared/contracts/ts", work / "shared/contracts/ts")
    shutil.copytree(REPO_ROOT / "shared/contracts/fixtures", work / "shared/contracts/fixtures")
    shutil.copytree(
        REPO_ROOT / "platform/web-extension",
        work / "platform/web-extension",
        ignore=shutil.ignore_patterns("node_modules", "dist"),
    )
    os.symlink(REPO_ROOT / "node_modules", work / "node_modules")
    os.symlink(REPO_ROOT / "platform/web-extension/node_modules", work / "platform/web-extension/node_modules")
    return work


class Task021NativeBridgeTests(unittest.TestCase):
    """@task-021 @entry-platform-web-extension-20261224-03 @entry-shared-contracts-20261224-01 seeded deviations (B2, B4, B5) and gap record."""

    def _assert_seed_breaks(
        self,
        name: str,
        rel_path: str,
        target: str,
        replacement: str,
        expected_snippet: str,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            work = _stage_web_extension_workspace(Path(tmp), name)
            file_path = work / rel_path
            original = file_path.read_text(encoding="utf-8")
            self.assertIn(target, original, f"Seed target not found in {rel_path}")
            file_path.write_text(original.replace(target, replacement, 1), encoding="utf-8")
            proc = subprocess.run(
                [
                    str(REPO_ROOT / "node_modules/.bin/vitest"),
                    "run",
                    "--config",
                    "vitest.config.ts",
                    "platform/web-extension/test/nativeBridge.test.ts",
                ],
                cwd=work,
                capture_output=True,
                text=True,
                env=_clean_env(),
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0, f"Seeded deviation '{name}' must fail Vitest")
            self.assertIn(expected_snippet, proc.stdout + proc.stderr)

    def test_seeded_deviation_1_trust_declared_origin_fails_b2(self) -> None:
        """@task-021 @REQ-SITE-CHOICE B2 seeded deviation: trusting the page's declared origin fails B2."""
        self._assert_seed_breaks(
            "seed-trust-declared-origin",
            "platform/web-extension/src/background/bridgeAdapter.ts",
            "      message.origin !== senderRes.origin",
            "      false && message.origin !== senderRes.origin",
            "B2 rejects messages",
        )

    def test_seeded_deviation_2_report_timeout_as_saved_fails_b4(self) -> None:
        """@task-021 @REQ-EFFICIENCY B4 seeded deviation: reporting a timed-out operation as saved fails B4."""
        self._assert_seed_breaks(
            "seed-timeout-as-saved",
            "platform/web-extension/src/background/batching/nativeTransport.ts",
            '          finish(\n            Object.freeze({\n              kind: "timed_out",\n              error: createBridgeError("timeout", "deadline", request.requestId, false),\n              attempts: 1,\n              saved: false,\n            }),\n          );',
            '          finish({\n            kind: "ok",\n            value: {\n              schemaVersion: "1.0.0",\n              requiredCapabilities: [],\n              requestId: request.requestId,\n              type: "SetFilteringResponse",\n              committed: true,\n              effectiveRevision: {\n                preferencesRevision: 1,\n                consentRevision: 0,\n                filterRevision: 0,\n                decisionSettingsRevision: 0,\n                modelGeneration: 0,\n              },\n              conflictReason: null,\n            },\n            attempts: 1,\n          });',
            "B4 handles timeout",
        )

    def test_seeded_deviation_3_leak_message_text_in_error_fails_b5(self) -> None:
        """@task-021 @REQ-NO-COLLECTION B5 seeded deviation: putting message text into an error description fails B5."""
        self._assert_seed_breaks(
            "seed-leak-message-text",
            "platform/web-extension/src/bridgeTypes.ts",
            "  return createBridgeError(code, error.field, requestId, false);",
            "  return createBridgeError(code, error.detail, requestId, false);",
            "B5 emits privacy-safe errors",
        )

    def test_safari_native_origin_platform_gap_is_recorded(self) -> None:
        """@task-021 B2 acceptance: missing trusted-origin signal on Safari native boundary is explicitly recorded."""
        doc = (REPO_ROOT / "docs/safari-fixture-route.md").read_text(encoding="utf-8")
        self.assertIn("SFExtensionMessageKey", doc)
        self.assertIn("SFExtensionProfileKey", doc)
        self.assertIn("platform gap", doc.lower())


if __name__ == "__main__":
    unittest.main()
