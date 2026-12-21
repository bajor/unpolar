/**
 * Shared R1 contract error codes, capabilities, limits, and boundary policy (Task 020, CON-01).
 */

export type ContractDecodeErrorCode =
  | "invalid_utf8"
  | "malformed_json"
  | "invalid_type"
  | "missing_field"
  | "unknown_field"
  | "forbidden_r2_field"
  | "generic_envelope_forbidden"
  | "invalid_enum"
  | "invalid_number"
  | "utf8_byte_bound_exceeded"
  | "char_bound_exceeded"
  | "collection_bound_exceeded"
  | "unsupported_version"
  | "unknown_required_capability"
  | "invalid_identifier"
  | "invariant_violation"
  | "fixture_only_limit_in_release";

export interface ContractDecodeError {
  readonly code: ContractDecodeErrorCode;
  readonly field: string | null;
  readonly detail: string;
}

export type ContractResult<T> =
  | { readonly ok: true; readonly value: T }
  | { readonly ok: false; readonly error: ContractDecodeError };

export function contractOk<T>(value: T): ContractResult<T> {
  return Object.freeze({ ok: true, value });
}

export function contractErr(
  code: ContractDecodeErrorCode,
  field: string | null,
  detail: string,
): ContractResult<never> {
  return Object.freeze({
    ok: false,
    error: Object.freeze({ code, field, detail }),
  });
}

export const R1_CONTRACT_CAPABILITIES = Object.freeze([
  "r1.control.bypass",
  "r1.inference.core",
  "r1.reveal.session-lru",
  "r1.window.piggyback",
] as const);

export type ContractCapability = (typeof R1_CONTRACT_CAPABILITIES)[number];

export function isContractCapability(value: string): value is ContractCapability {
  return (R1_CONTRACT_CAPABILITIES as readonly string[]).includes(value);
}

export type ContractBuildConfiguration = "debug" | "test" | "release";

export type LimitQualification =
  | { readonly kind: "measured"; readonly source: string }
  | { readonly kind: "designChoice"; readonly source: string }
  | { readonly kind: "fixtureOnly"; readonly reason: string };

export interface ContractLimitSpec {
  readonly name: string;
  readonly value: number;
  readonly qualification: LimitQualification;
}

export interface ResolvedContractLimits {
  readonly storageCharLimit: number;
  readonly itemTextByteCap: number;
  readonly nativeBatchMaxItems: number;
  readonly nativeBatchMaxBytes: number;
  readonly windowMaxVisibleItems: number;
  readonly windowMaxBelowItems: number;
  readonly timeoutMsMin: number;
  readonly timeoutMsMax: number;
  readonly timeoutMsDefault: number;
  readonly timeoutMsStep: number;
  readonly loadWarmupTimeoutMsMacOS: number;
  readonly cacheEntriesMin: number;
  readonly cacheEntriesMax: number;
  readonly cacheEntriesDefault: number;
  readonly questionsMaxIOS: number;
  readonly questionsMaxMacOS: number;
  readonly questionCharsMax: number;
  readonly answersMin: number;
  readonly answersMax: number;
  readonly answerCharsMax: number;
  readonly iosSyncWarmupCapMs: number;
  readonly maxNativeControlPayloadBytes: number;
  readonly revealLruMaxEntries: number;
}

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
  limitSpec("window_max_below_items", 10, BUDGETS),
  limitSpec("timeout_ms_min", 3000, BUDGETS),
  limitSpec("timeout_ms_max", 30000, BUDGETS),
  limitSpec("timeout_ms_default", 5000, BUDGETS),
  limitSpec("timeout_ms_step", 1000, BUDGETS),
  limitSpec("load_warmup_timeout_ms_macos", 15000, BUDGETS),
  limitSpec("cache_entries_min", 100, BUDGETS),
  limitSpec("cache_entries_max", 10000, BUDGETS),
  limitSpec("cache_entries_default", 2000, BUDGETS),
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

  const invalid = Object.values(merged).find(
    (spec) => !Number.isSafeInteger(spec.value) || spec.value <= 0,
  );
  if (invalid !== undefined) {
    return contractErr(
      "invalid_number",
      invalid.name,
      `Contract limit '${invalid.name}' must be a positive integer.`,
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
      timeoutMsMin: get("timeout_ms_min"),
      timeoutMsMax: get("timeout_ms_max"),
      timeoutMsDefault: get("timeout_ms_default"),
      timeoutMsStep: get("timeout_ms_step"),
      loadWarmupTimeoutMsMacOS: get("load_warmup_timeout_ms_macos"),
      cacheEntriesMin: get("cache_entries_min"),
      cacheEntriesMax: get("cache_entries_max"),
      cacheEntriesDefault: get("cache_entries_default"),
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

const DEFAULT_FIXTURE_RESULT = resolveContractLimits("test");
if (!DEFAULT_FIXTURE_RESULT.ok) {
  throw new Error(DEFAULT_FIXTURE_RESULT.error.detail);
}
export const FIXTURE_CONTRACT_LIMITS: ResolvedContractLimits = DEFAULT_FIXTURE_RESULT.value;

export const SUPPORTED_CONTRACT_MAJOR = 1;
export const MAX_SUPPORTED_CONTRACT_MINOR = 0;

export const FORBIDDEN_R2_FIELDS: ReadonlySet<string> = new Set([
  "captureEventId",
  "captureProfile",
  "cloudSync",
  "collectionChoice",
  "collectionEnabled",
  "datasetSnapshot",
  "exportDestination",
  "exportProvider",
  "icloudRecordId",
  "importedSiteDocument",
  "importedSiteRevision",
  "minusAction",
  "okSample",
  "premiumAccess",
  "premiumEntitlement",
  "redactedText",
  "redactionProfile",
  "resetEpoch",
  "retentionPolicy",
  "subscriptionStatus",
  "syncState",
  "trainingDataset",
  "trainingJobId",
]);

export const GENERIC_ENVELOPE_FIELDS: ReadonlySet<string> = new Set([
  "actionEnvelope",
  "args",
  "command",
  "envelope",
  "method",
  "op",
  "operation",
  "params",
  "payload",
  "rpc",
]);

const ENVELOPE_FIELDS = Object.freeze([
  "requestId",
  "requiredCapabilities",
  "schemaVersion",
  "type",
] as const);

function msgFields(...extra: readonly string[]): readonly string[] {
  return Object.freeze([...ENVELOPE_FIELDS, ...extra]);
}

export const R1_MESSAGE_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> = Object.freeze(
  {
    Warmup: msgFields("expectedEffectiveRevision", "platform", "token", "warmupTimeoutMs"),
    WarmupResponse: msgFields("effectiveRevision", "readiness", "token"),
    ItemBatch: msgFields(
      "domain",
      "expectedEffectiveRevision",
      "items",
      "siteId",
      "token",
      "window",
    ),
    ItemBatchResponse: msgFields("effectiveRevision", "results", "stateTransition", "token"),
    Window: msgFields("window"),
    WindowAck: msgFields("acceptedSequence", "token"),
    Supersede: msgFields("token"),
    SupersedeAck: msgFields("token"),
    GetSiteStatus: msgFields("pluginHealth", "safariAccess"),
    GetSiteStatusResponse: msgFields(
      "consentStatus",
      "effectiveRevision",
      "globalFilteringEnabled",
      "modelReadiness",
      "sites",
      "waitSettings",
    ),
    SetSiteFiltering: msgFields("enabled", "expectedRevision", "siteId"),
    SetFiltering: msgFields("enabled", "expectedRevision"),
    SetFilteringResponse: msgFields("committed", "conflictReason", "effectiveRevision"),
    MarkSeen: msgFields("siteIds"),
    MarkSeenAck: msgFields("markedSiteIds"),
    GetPageState: msgFields("origin", "pageSessionId", "siteId"),
    PageStateResponse: msgFields(
      "activationToken",
      "activeQuestions",
      "effectiveRevision",
      "pageSessionId",
      "siteId",
      "status",
      "waitSettings",
    ),
    Activated: msgFields("effectiveRevision", "token", "waitSettings"),
    SiteStateChanged: msgFields(
      "activeQuestions",
      "effectiveRevision",
      "reSubmitVisibleItems",
      "siteId",
      "status",
      "transition",
      "waitSettings",
    ),
    ReportPluginHealth: msgFields("health", "pageSessionId", "siteId"),
    RevealItem: msgFields("itemId", "origin", "pageSessionId", "siteId"),
    GetRevealedItems: msgFields("origin", "siteId"),
    RevealedItemsResponse: msgFields("itemIds", "origin", "siteId"),
    PresentationCommand: msgFields(
      "action",
      "activationToken",
      "effectiveRevision",
      "pageSessionId",
      "requestGeneration",
      "target",
    ),
  },
);
