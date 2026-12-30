/**
 * Lightweight core contract error/result/limit primitives (Task 020 & 021, CON-01, PERF-04).
 * Separated from the 24-message field registry so `content.js` tree-shakes unused registries.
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
  return { ok: true, value };
}

export function contractErr(
  code: ContractDecodeErrorCode,
  field: string | null,
  detail: string,
): ContractResult<never> {
  return { ok: false, error: { code, field, detail } };
}

export const R1_CONTRACT_CAPABILITIES = [
  "r1.control.bypass",
  "r1.inference.core",
  "r1.reveal.session-lru",
  "r1.window.piggyback",
] as const;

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
  readonly windowItemsDefault: number;
  readonly lookaheadItemsMax: number;
  readonly lookaheadItemsDefault: number;
  readonly timeoutMsMin: number;
  readonly timeoutMsMax: number;
  readonly timeoutMsDefault: number;
  readonly timeoutMsStep: number;
  readonly loadWarmupTimeoutMsMacOS: number;
  readonly classificationCapPerMinuteMin: number;
  readonly classificationCapPerMinuteMax: number;
  readonly classificationCapPerMinuteDefault: number;
  readonly classificationCapPerMinuteStep: number;
  readonly cacheEntriesMin: number;
  readonly cacheEntriesMax: number;
  readonly cacheEntriesDefault: number;
  readonly cacheEntriesStep: number;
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

export const FIXTURE_CONTRACT_LIMITS: ResolvedContractLimits = {
  storageCharLimit: 1200,
  itemTextByteCap: 2400,
  nativeBatchMaxItems: 8,
  nativeBatchMaxBytes: 32768,
  windowMaxVisibleItems: 16,
  windowMaxBelowItems: 20,
  windowItemsDefault: 10,
  lookaheadItemsMax: 10,
  lookaheadItemsDefault: 3,
  timeoutMsMin: 1000,
  timeoutMsMax: 60000,
  timeoutMsDefault: 5000,
  timeoutMsStep: 1000,
  loadWarmupTimeoutMsMacOS: 15000,
  classificationCapPerMinuteMin: 10,
  classificationCapPerMinuteMax: 120,
  classificationCapPerMinuteDefault: 60,
  classificationCapPerMinuteStep: 5,
  cacheEntriesMin: 0,
  cacheEntriesMax: 10000,
  cacheEntriesDefault: 2000,
  cacheEntriesStep: 100,
  questionsMaxIOS: 3,
  questionsMaxMacOS: 9,
  questionCharsMax: 300,
  answersMin: 2,
  answersMax: 5,
  answerCharsMax: 60,
  iosSyncWarmupCapMs: 3000,
  maxNativeControlPayloadBytes: 16384,
  revealLruMaxEntries: 512,
};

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
