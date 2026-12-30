"""Task 040a repo-level verification tests: budgets alignment, PRIV-03 sync, EN/PL parity, and DEP-01."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import yaml

from tools.repo import privacy_check

REPO_ROOT = Path(__file__).resolve().parents[3]


class Task040aAdvancedSettingsAndStatsTests(unittest.TestCase):
    def test_a1_a2_budgets_privacy_registry_and_en_pl_parity(self) -> None:
        """@task-040a @REQ-EFFICIENCY @REQ-AGENCY @REQ-SENSITIVE-BY-DEFAULT @entry-perf-20261230-02
        Verify perf/budgets.yaml decision_wait & stats_flush bounds, PRIV-03 1:1 registry sync for
        InferenceRuntimeStats / inference-stats-g, EN/PL Localizable.xcstrings parity, and DEP-01
        composition-only imports in platform-apple.
        """
        budgets = yaml.safe_load((REPO_ROOT / "perf/budgets.yaml").read_text(encoding="utf-8"))
        dw = budgets["decision_wait"]
        self.assertEqual(dw["timeout_ms"], {"default": 5000, "min": 1000, "max": 60000, "step": 1000})
        self.assertEqual(
            dw["late_decision_action"],
            {"default": "keep_visible_cache_only", "allowed": ["keep_visible_cache_only", "dim_when_ready"]},
        )
        self.assertEqual(dw["window_items"], {"default": 10, "min": 0, "max": 20, "step": 1})
        self.assertEqual(dw["lookahead_items"], {"default": 3, "min": 0, "max": 10, "step": 1})
        self.assertEqual(dw["max_visible_items"], {"default": 16, "min": 1, "max": 16, "step": 1})
        self.assertEqual(
            dw["classification_cap_per_minute"],
            {"default": 60, "min": 10, "max": 120, "step": 5},
        )
        self.assertEqual(
            dw["cache_entries"],
            {"default": 2000, "min": 0, "max": 10000, "ui_step": 100},
        )
        self.assertEqual(dw["stats_flush"], {"min_interval_seconds": 30, "min_events": 50})

        # PRIV-03 registry sync and live check
        self.assertIn("InferenceRuntimeStats", privacy_check.SENSITIVE_STORAGE_TYPES)
        self.assertIn("FilterSettingsStoreComposition.RuntimeStats", privacy_check.SENSITIVE_STORAGE_TYPES)
        self.assertIn(("inference-stats-g", "InferenceRuntimeStats"), privacy_check.SENSITIVE_STORE_STEMS)
        errors, _ = privacy_check.check_privacy(REPO_ROOT)
        self.assertEqual(errors, [])

        # EN/PL parity in Localizable.xcstrings for all 040a keys
        xcstrings = json.loads(
            (REPO_ROOT / "platform/apple/shared/Resources/Localizable.xcstrings").read_text(encoding="utf-8")
        )
        strings = xcstrings["strings"]
        for key in (
            "settings.advanced.row_title",
            "settings.advanced.badge.default",
            "settings.advanced.badge.custom",
            "settings.decision_wait.reset.button",
            "settings.decision_wait.reset.confirm_title",
            "settings.decision_wait.reset.confirm_action",
            "settings.decision_wait.reset.cancel",
            "settings.decision_wait.late_action.info_body",
            "settings.decision_wait.lookahead.info_body",
            "settings.decision_wait.max_visible.info_body",
            "settings.decision_wait.cap.info_body",
            "settings.tuning_stats.section_title",
            "settings.tuning_stats.empty",
            "settings.tuning_stats.hint.raise_timeout_or_dim_late",
            "settings.tuning_stats.hint.lower_off_screen_window",
            "settings.tuning_stats.refresh",
            "settings.tuning_stats.reset",
        ):
            self.assertIn(key, strings, f"Missing localization key: {key}")
            locs = strings[key]["localizations"]
            self.assertTrue(locs["en"]["stringUnit"]["value"].strip(), f"Empty EN value for {key}")
            self.assertTrue(locs["pl"]["stringUnit"]["value"].strip(), f"Empty PL value for {key}")

        # DEP-01: platform-apple UI never imports FilterSettingsDomain directly
        for ui_file in (REPO_ROOT / "platform/apple/shared/UI").glob("*.swift"):
            src = ui_file.read_text(encoding="utf-8")
            self.assertNotIn("import FilterSettingsDomain", src, str(ui_file))
            self.assertNotIn("import FilterSettingsAdapters", src, str(ui_file))


if __name__ == "__main__":
    unittest.main()
