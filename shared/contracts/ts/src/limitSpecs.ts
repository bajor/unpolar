/**
 * R1 contract limit qualification metadata and build-configuration resolution (Task 020, B5).
 * Separated from `FIXTURE_CONTRACT_LIMITS` so extension bundles tree-shake qualification metadata (`PERF-04`).
 */

import {
  type ContractBuildConfiguration,
  type ContractLimitSpec,
  type ContractResult,
  type LimitQualification,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./errorsAndLimits.js";

const MEASURED_M1209: LimitQualification = Object.freeze({
  kind: "measured",
  source: "M-2026-12-09",
});
const BUDGETS: LimitQualification = Object.freeze({
  kind: "designChoice",
  source: "perf/budgets.yaml",
});
const ADR0066: LimitQualification = Object.freeze({ kind: "designChoice", source: "ADR-0066" });

function limitSpec(
  name: string,
  value: number,
  qualification: LimitQualification,
): ContractLimitSpec {
  return Object.freeze({ name, value, qualification });
}

export const DEFAULT_CONTRACT_LIMIT_SPECS: readonly ContractLimitSpec[] = Object.freeze([
  limitSpec("storage_char_limit", 1200, MEASURED_M1209),
  limitSpec("item_text_byte_cap", 2400, MEASURED_M1209),
  limitSpec("native_batch_max_items", 8, BUDGETS),
  limitSpec("native_batch_max_bytes", 32768, BUDGETS),
  limitSpec("window_max_visible_items", 16, BUDGETS),
  limitSpec("window_max_below_items", 20, BUDGETS),
  limitSpec("window_items_default", 10, BUDGETS),
  limitSpec("lookahead_items_max", 10, BUDGETS),
  limitSpec("lookahead_items_default", 3, BUDGETS),
  limitSpec("timeout_ms_min", 1000, BUDGETS),
  limitSpec("timeout_ms_max", 60000, BUDGETS),
  limitSpec("timeout_ms_default", 5000, BUDGETS),
  limitSpec("timeout_ms_step", 1000, BUDGETS),
  limitSpec("load_warmup_timeout_ms_macos", 15000, BUDGETS),
  limitSpec("classification_cap_per_minute_min", 10, BUDGETS),
  limitSpec("classification_cap_per_minute_max", 120, BUDGETS),
  limitSpec("classification_cap_per_minute_default", 60, BUDGETS),
  limitSpec("classification_cap_per_minute_step", 5, BUDGETS),
  limitSpec("cache_entries_min", 0, BUDGETS),
  limitSpec("cache_entries_max", 10000, BUDGETS),
  limitSpec("cache_entries_default", 2000, BUDGETS),
  limitSpec("cache_entries_step", 100, BUDGETS),
  limitSpec("questions_max_ios", 3, ADR0066),
  limitSpec("questions_max_macos", 9, ADR0066),
  limitSpec("question_chars_max", 300, BUDGETS),
  limitSpec("answers_min", 2, BUDGETS),
  limitSpec("answers_max", 5, BUDGETS),
  limitSpec("answer_chars_max", 60, BUDGETS),
  limitSpec(
    "ios_sync_warmup_cap_ms",
    3000,
    Object.freeze({
      kind: "fixtureOnly",
      reason: "unmeasured until task 023 and 078 iPad qualification",
    }),
  ),
  limitSpec(
    "max_native_control_payload_bytes",
    16384,
    Object.freeze({
      kind: "fixtureOnly",
      reason: "unmeasured until task 023 and 079 qualification",
    }),
  ),
  limitSpec(
    "reveal_lru_max_entries",
    512,
    Object.freeze({
      kind: "fixtureOnly",
      reason: "unmeasured until task 023 and 075 qualification",
    }),
  ),
]);

/** Resolve contract limits; fails in release configuration naming any fixture-only limit (B5). */
export function resolveContractLimits(
  configuration: ContractBuildConfiguration,
  overrides: Readonly<Record<string, ContractLimitSpec>> = {},
): ContractResult<ResolvedContractLimits> {
  const defaultEntries: readonly (readonly [string, ContractLimitSpec])[] =
    DEFAULT_CONTRACT_LIMIT_SPECS.map((spec) => [spec.name, overrides[spec.name] ?? spec] as const);
  const extraEntries: readonly (readonly [string, ContractLimitSpec])[] = Object.entries(
    overrides,
  ).filter(([name]) => !DEFAULT_CONTRACT_LIMIT_SPECS.some((spec) => spec.name === name));
  const merged = Object.fromEntries([...defaultEntries, ...extraEntries]);

  if (configuration === "release") {
    const fixtureOnly = Object.values(merged)
      .filter((spec) => spec.qualification.kind === "fixtureOnly")
      .sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    const first = fixtureOnly[0];
    if (first !== undefined) {
      return contractErr(
        "fixture_only_limit_in_release",
        first.name,
        `Fixture-only limit '${first.name}' cannot qualify a release build.`,
      );
    }
  }

  const nonNegativeAllowed = new Set([
    "cache_entries_min",
    "cache_entries_default",
    "window_items_default",
    "lookahead_items_max",
    "lookahead_items_default",
  ]);
  const invalid = Object.values(merged).find(
    (spec) =>
      !Number.isSafeInteger(spec.value) ||
      (nonNegativeAllowed.has(spec.name) ? spec.value < 0 : spec.value <= 0),
  );
  if (invalid !== undefined) {
    return contractErr(
      "invalid_number",
      invalid.name,
      `Contract limit '${invalid.name}' must be a valid integer.`,
    );
  }

  const get = (name: string): number => merged[name]?.value ?? 0;

  return contractOk(
    Object.freeze({
      storageCharLimit: get("storage_char_limit"),
      itemTextByteCap: get("item_text_byte_cap"),
      nativeBatchMaxItems: get("native_batch_max_items"),
      nativeBatchMaxBytes: get("native_batch_max_bytes"),
      windowMaxVisibleItems: get("window_max_visible_items"),
      windowMaxBelowItems: get("window_max_below_items"),
      windowItemsDefault: get("window_items_default"),
      lookaheadItemsMax: get("lookahead_items_max"),
      lookaheadItemsDefault: get("lookahead_items_default"),
      timeoutMsMin: get("timeout_ms_min"),
      timeoutMsMax: get("timeout_ms_max"),
      timeoutMsDefault: get("timeout_ms_default"),
      timeoutMsStep: get("timeout_ms_step"),
      loadWarmupTimeoutMsMacOS: get("load_warmup_timeout_ms_macos"),
      classificationCapPerMinuteMin: get("classification_cap_per_minute_min"),
      classificationCapPerMinuteMax: get("classification_cap_per_minute_max"),
      classificationCapPerMinuteDefault: get("classification_cap_per_minute_default"),
      classificationCapPerMinuteStep: get("classification_cap_per_minute_step"),
      cacheEntriesMin: get("cache_entries_min"),
      cacheEntriesMax: get("cache_entries_max"),
      cacheEntriesDefault: get("cache_entries_default"),
      cacheEntriesStep: get("cache_entries_step"),
      questionsMaxIOS: get("questions_max_ios"),
      questionsMaxMacOS: get("questions_max_macos"),
      questionCharsMax: get("question_chars_max"),
      answersMin: get("answers_min"),
      answersMax: get("answers_max"),
      answerCharsMax: get("answer_chars_max"),
      iosSyncWarmupCapMs: get("ios_sync_warmup_cap_ms"),
      maxNativeControlPayloadBytes: get("max_native_control_payload_bytes"),
      revealLruMaxEntries: get("reveal_lru_max_entries"),
    }),
  );
}
