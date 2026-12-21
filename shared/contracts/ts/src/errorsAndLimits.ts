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

export const DEFAULT_CONTRACT_LIMIT_SPECS: readonly ContractLimitSpec[] = Object.freeze([
  Object.freeze({
    name: "storage_char_limit",
    value: 1200,
    qualification: Object.freeze({ kind: "measured", source: "M-2026-12-09" }),
  }),
  Object.freeze({
    name: "item_text_byte_cap",
    value: 2400,
    qualification: Object.freeze({ kind: "measured", source: "M-2026-12-09" }),
  }),
  Object.freeze({
    name: "native_batch_max_items",
    value: 8,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "native_batch_max_bytes",
    value: 32768,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "window_max_visible_items",
    value: 16,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "window_max_below_items",
    value: 10,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "timeout_ms_min",
    value: 3000,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "timeout_ms_max",
    value: 30000,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "timeout_ms_default",
    value: 5000,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "timeout_ms_step",
    value: 1000,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "load_warmup_timeout_ms_macos",
    value: 15000,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "cache_entries_min",
    value: 100,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "cache_entries_max",
    value: 10000,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "cache_entries_default",
    value: 2000,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "questions_max_ios",
    value: 3,
    qualification: Object.freeze({ kind: "designChoice", source: "ADR-0066" }),
  }),
  Object.freeze({
    name: "questions_max_macos",
    value: 9,
    qualification: Object.freeze({ kind: "designChoice", source: "ADR-0066" }),
  }),
  Object.freeze({
    name: "question_chars_max",
    value: 300,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "answers_min",
    value: 2,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "answers_max",
    value: 5,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "answer_chars_max",
    value: 60,
    qualification: Object.freeze({ kind: "designChoice", source: "perf/budgets.yaml" }),
  }),
  Object.freeze({
    name: "ios_sync_warmup_cap_ms",
    value: 3000,
    qualification: Object.freeze({
      kind: "fixtureOnly",
      reason: "unmeasured until task 023 and 078 iPad qualification",
    }),
  }),
  Object.freeze({
    name: "max_native_control_payload_bytes",
    value: 16384,
    qualification: Object.freeze({
      kind: "fixtureOnly",
      reason: "unmeasured until task 023 and 079 qualification",
    }),
  }),
  Object.freeze({
    name: "reveal_lru_max_entries",
    value: 512,
    qualification: Object.freeze({
      kind: "fixtureOnly",
      reason: "unmeasured until task 023 and 075 qualification",
    }),
  }),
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

  const get = (name: string): number => {
    const spec = merged[name];
    return spec === undefined ? 0 : spec.value;
  };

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
export const FIXTURE_CONTRACT_LIMITS: ResolvedContractLimits = DEFAULT_FIXTURE_RESULT.ok
  ? DEFAULT_FIXTURE_RESULT.value
  : Object.freeze({
      storageCharLimit: 1200,
      itemTextByteCap: 2400,
      nativeBatchMaxItems: 8,
      nativeBatchMaxBytes: 32768,
      windowMaxVisibleItems: 16,
      windowMaxBelowItems: 10,
      timeoutMsMin: 3000,
      timeoutMsMax: 30000,
      timeoutMsDefault: 5000,
      timeoutMsStep: 1000,
      loadWarmupTimeoutMsMacOS: 15000,
      cacheEntriesMin: 100,
      cacheEntriesMax: 10000,
      cacheEntriesDefault: 2000,
      questionsMaxIOS: 3,
      questionsMaxMacOS: 9,
      questionCharsMax: 300,
      answersMin: 2,
      answersMax: 5,
      answerCharsMax: 60,
      iosSyncWarmupCapMs: 3000,
      maxNativeControlPayloadBytes: 16384,
      revealLruMaxEntries: 512,
    });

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

export const R1_MESSAGE_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> = Object.freeze(
  {
    Warmup: Object.freeze([
      "expectedEffectiveRevision",
      "platform",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "token",
      "type",
      "warmupTimeoutMs",
    ]),
    WarmupResponse: Object.freeze([
      "effectiveRevision",
      "readiness",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "token",
      "type",
    ]),
    ItemBatch: Object.freeze([
      "domain",
      "expectedEffectiveRevision",
      "items",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteId",
      "token",
      "type",
      "window",
    ]),
    ItemBatchResponse: Object.freeze([
      "effectiveRevision",
      "requestId",
      "requiredCapabilities",
      "results",
      "schemaVersion",
      "stateTransition",
      "token",
      "type",
    ]),
    Window: Object.freeze(["requestId", "requiredCapabilities", "schemaVersion", "type", "window"]),
    WindowAck: Object.freeze([
      "acceptedSequence",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "token",
      "type",
    ]),
    Supersede: Object.freeze([
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "token",
      "type",
    ]),
    SupersedeAck: Object.freeze([
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "token",
      "type",
    ]),
    GetSiteStatus: Object.freeze([
      "pluginHealth",
      "requestId",
      "requiredCapabilities",
      "safariAccess",
      "schemaVersion",
      "type",
    ]),
    GetSiteStatusResponse: Object.freeze([
      "consentStatus",
      "effectiveRevision",
      "globalFilteringEnabled",
      "modelReadiness",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "sites",
      "type",
      "waitSettings",
    ]),
    SetSiteFiltering: Object.freeze([
      "enabled",
      "expectedRevision",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteId",
      "type",
    ]),
    SetFiltering: Object.freeze([
      "enabled",
      "expectedRevision",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "type",
    ]),
    SetFilteringResponse: Object.freeze([
      "committed",
      "conflictReason",
      "effectiveRevision",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "type",
    ]),
    MarkSeen: Object.freeze([
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteIds",
      "type",
    ]),
    MarkSeenAck: Object.freeze([
      "markedSiteIds",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "type",
    ]),
    GetPageState: Object.freeze([
      "origin",
      "pageSessionId",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteId",
      "type",
    ]),
    PageStateResponse: Object.freeze([
      "activationToken",
      "activeQuestions",
      "effectiveRevision",
      "pageSessionId",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteId",
      "status",
      "type",
      "waitSettings",
    ]),
    Activated: Object.freeze([
      "effectiveRevision",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "token",
      "type",
      "waitSettings",
    ]),
    SiteStateChanged: Object.freeze([
      "activeQuestions",
      "effectiveRevision",
      "reSubmitVisibleItems",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteId",
      "status",
      "transition",
      "type",
      "waitSettings",
    ]),
    ReportPluginHealth: Object.freeze([
      "health",
      "pageSessionId",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteId",
      "type",
    ]),
    RevealItem: Object.freeze([
      "itemId",
      "origin",
      "pageSessionId",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteId",
      "type",
    ]),
    GetRevealedItems: Object.freeze([
      "origin",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteId",
      "type",
    ]),
    RevealedItemsResponse: Object.freeze([
      "itemIds",
      "origin",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "siteId",
      "type",
    ]),
    PresentationCommand: Object.freeze([
      "action",
      "activationToken",
      "effectiveRevision",
      "pageSessionId",
      "requestGeneration",
      "requestId",
      "requiredCapabilities",
      "schemaVersion",
      "target",
      "type",
    ]),
  },
);
