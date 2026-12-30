/**
 * Pure R1 contract value primitives and mirror DTOs matching Swift `SharedContracts` (Task 020).
 */

import {
  FIXTURE_CONTRACT_LIMITS,
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./contractCore.js";

const SLUG_ID_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;
const IMPORTED_SITE_ID_RE = /^imported-[0-9a-f]{64}$/;
const OPAQUE_ID_RE = /^[A-Za-z0-9._:-]{1,128}$/;
const SHA256_RE = /^[0-9a-f]{64}$/;
const DOMAIN_LABEL_RE = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
const PRINTABLE_ASCII_RE = /^[\x21-\x7e]+$/;
const E_ID = "invalid_identifier" as const;

/** Count UTF-8 bytes of a validated JS string without platform globals (`PURE-01`). */
export function utf8ByteLength(text: string): number {
  return Array.from(text).reduce((n, ch) => {
    const cp = ch.codePointAt(0) ?? 0;
    return n + (cp <= 0x7f ? 1 : cp <= 0x7ff ? 2 : cp <= 0xffff ? 3 : 4);
  }, 0);
}

/** Check that a string contains no unpaired UTF-16 surrogates. */
export function hasUnpairedSurrogate(text: string): boolean {
  for (const ch of text) {
    const cp = ch.codePointAt(0) ?? 0;
    if (cp >= 0xd800 && cp <= 0xdfff) return true;
  }
  return false;
}

export function validateIdentifier(
  raw: string,
  field: string,
  maxUtf8Bytes = 128,
  lowercaseSlugOnly = false,
): ContractResult<string> {
  if (!raw.length) return contractErr(E_ID, field, field);
  if (utf8ByteLength(raw) > maxUtf8Bytes)
    return contractErr("utf8_byte_bound_exceeded", field, field);
  const pattern = lowercaseSlugOnly ? SLUG_ID_RE : OPAQUE_ID_RE;
  return pattern.test(raw) ? contractOk(raw) : contractErr(E_ID, field, field);
}

/** Validate a wire `siteId`: either a bundled catalog slug (<= 64 B) or `imported-<64-hex>` (73 B). */
export function validateSiteId(raw: string, field = "siteId"): ContractResult<string> {
  if (raw.startsWith("imported-")) {
    return IMPORTED_SITE_ID_RE.test(raw) ? contractOk(raw) : contractErr(E_ID, field, field);
  }
  return validateIdentifier(raw, field, 64, true);
}

export function validateSha256(raw: string, field = "sha256"): ContractResult<string> {
  return SHA256_RE.test(raw) ? contractOk(raw) : contractErr(E_ID, field, field);
}

export function validateRegistrableDomain(raw: string): ContractResult<string> {
  const bytes = utf8ByteLength(raw);
  const labels = raw.split(".");
  if (
    bytes < 4 ||
    bytes > 253 ||
    labels.length < 2 ||
    labels.some((label) => !DOMAIN_LABEL_RE.test(label))
  ) {
    return contractErr(E_ID, "domain", "domain");
  }
  return contractOk(raw);
}

const AUTHORITY_RE = /^([a-z0-9.-]+)(?::([1-9][0-9]{0,4}))?$/;

export function validateOrigin(raw: string): ContractResult<string> {
  const err = (): ContractResult<never> => contractErr(E_ID, "origin", "origin");
  const bytes = utf8ByteLength(raw);
  if (bytes === 0 || bytes > 256 || !PRINTABLE_ASCII_RE.test(raw)) return err();
  const isHttps = raw.startsWith("https://");
  if (!isHttps && !raw.startsWith("http://")) return err();
  const m = AUTHORITY_RE.exec(raw.slice(isHttps ? 8 : 7));
  if (m === null || (m[2] !== undefined && Number(m[2]) > 65535)) return err();
  const host = m[1] ?? "";
  return isHttps
    ? validateRegistrableDomain(host).ok
      ? contractOk(raw)
      : err()
    : host === "127.0.0.1"
      ? contractOk(raw)
      : err();
}

export function validateBoundedText(
  raw: string,
  field: string,
  minChars: number,
  maxChars: number,
  maxUtf8Bytes: number,
): ContractResult<string> {
  if (hasUnpairedSurrogate(raw)) return contractErr("invalid_utf8", field, field);
  if (utf8ByteLength(raw) > maxUtf8Bytes)
    return contractErr("utf8_byte_bound_exceeded", field, field);
  const scalarCount = Array.from(raw).length;
  if (scalarCount < minChars || scalarCount > maxChars) {
    return contractErr("char_bound_exceeded", field, field);
  }
  return contractOk(raw);
}

export interface ActivationToken {
  readonly instanceId: string;
  readonly counter: number;
}

export function createActivationToken(
  instanceId: string,
  counter: number,
): ContractResult<ActivationToken> {
  const idRes = validateIdentifier(instanceId, "instanceId", 64);
  if (!idRes.ok) return idRes;
  if (!Number.isSafeInteger(counter) || counter < 1) {
    return contractErr("invalid_number", "counter", "counter");
  }
  return contractOk({ instanceId: idRes.value, counter });
}

export function validateProbability(value: number, field = "probability"): ContractResult<number> {
  if (!Number.isFinite(value) || value < 0 || value > 1) {
    return contractErr("invalid_number", field, "Probability must be finite and within [0, 1].");
  }
  return contractOk(value === 0 ? 0 : value);
}

export function validateThreshold(value: number): ContractResult<number> {
  if (!Number.isFinite(value) || value < 0.05 - 1e-9 || value > 0.95 + 1e-9) {
    return contractErr("invalid_number", "threshold", "Threshold must be within [0.05, 0.95].");
  }
  const scaled = value * 20;
  const rounded = Math.round(scaled);
  if (Math.abs(scaled - rounded) > 1e-9 || rounded < 1 || rounded > 19) {
    return contractErr("invalid_number", "threshold", "Threshold must be a multiple of 0.05.");
  }
  return contractOk(rounded / 20);
}

export function validateRemainingMs(
  milliseconds: number,
  maxTimeoutMs = 60000,
): ContractResult<number> {
  if (!Number.isSafeInteger(milliseconds) || milliseconds < 0 || milliseconds > maxTimeoutMs) {
    return contractErr(
      "invalid_number",
      "remainingMs",
      `remainingMs must be within [0, ${String(maxTimeoutMs)}].`,
    );
  }
  return contractOk(milliseconds);
}

/** 6-field R1 combined effective state revision (strictly monotonic on reset, no resetEpoch; ADR-0098). */
export interface EffectiveStateRevision {
  readonly preferencesRevision: number;
  readonly consentRevision: number;
  readonly filterRevision: number;
  readonly decisionSettingsRevision: number;
  readonly modelGeneration: number;
  readonly importedSiteRevision: number;
}

export const EFFECTIVE_REVISION_KEYS = [
  "consentRevision",
  "decisionSettingsRevision",
  "filterRevision",
  "importedSiteRevision",
  "modelGeneration",
  "preferencesRevision",
] as const;

export function revisionsEqual(a: EffectiveStateRevision, b: EffectiveStateRevision): boolean {
  return EFFECTIVE_REVISION_KEYS.every((k) => a[k] === b[k]);
}

export function isOlderRevision(
  candidate: EffectiveStateRevision,
  current: EffectiveStateRevision,
): boolean {
  return EFFECTIVE_REVISION_KEYS.some((k) => candidate[k] < current[k]);
}

export function createEffectiveStateRevision(
  input: EffectiveStateRevision,
): ContractResult<EffectiveStateRevision> {
  for (const k of EFFECTIVE_REVISION_KEYS) {
    const v = input[k];
    if (typeof v !== "number" || !Number.isSafeInteger(v) || v < 0) {
      return contractErr("invalid_number", k, k);
    }
  }
  return contractOk(Object.freeze({ ...input }));
}

export function nextEffectiveStateRevisionAfterReset(
  previous: EffectiveStateRevision,
): ContractResult<EffectiveStateRevision> {
  return createEffectiveStateRevision({
    preferencesRevision: previous.preferencesRevision + 1,
    consentRevision: previous.consentRevision + 1,
    filterRevision: previous.filterRevision + 1,
    decisionSettingsRevision: previous.decisionSettingsRevision + 1,
    modelGeneration: previous.modelGeneration + 1,
    importedSiteRevision: previous.importedSiteRevision + 1,
  });
}

export interface BoundedItem {
  readonly stateText: string;
  readonly itemDigest: string;
  readonly contextRevision: number;
  readonly normalizationRevision: number;
}

export function createBoundedItem(
  input: BoundedItem,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<BoundedItem> {
  const textRes = validateBoundedText(
    input.stateText,
    "stateText",
    1,
    limits.storageCharLimit,
    limits.itemTextByteCap,
  );
  if (!textRes.ok) return textRes;
  const digestRes = validateSha256(input.itemDigest, "itemDigest");
  if (!digestRes.ok) return digestRes;
  if (!Number.isSafeInteger(input.contextRevision) || input.contextRevision < 1) {
    return contractErr("invalid_number", "contextRevision", "contextRevision must be >= 1.");
  }
  if (!Number.isSafeInteger(input.normalizationRevision) || input.normalizationRevision < 1) {
    return contractErr(
      "invalid_number",
      "normalizationRevision",
      "normalizationRevision must be >= 1.",
    );
  }
  return contractOk(
    Object.freeze({
      stateText: textRes.value,
      itemDigest: digestRes.value,
      contextRevision: input.contextRevision,
      normalizationRevision: input.normalizationRevision,
    }),
  );
}

export const TARGET_PLATFORMS = ["ios", "macos"] as const;
export type TargetPlatform = (typeof TARGET_PLATFORMS)[number];

export const MODEL_PROFILES = ["ios-decision", "macos-decision"] as const;
export type ModelProfile = (typeof MODEL_PROFILES)[number];

export interface ModelTuple {
  readonly profile: ModelProfile;
  readonly tupleSha256: string;
  readonly runtimeEnvelopeSha256: string;
  readonly tokenizerSha256: string;
}

export interface PromptQuestion {
  readonly questionId: string;
  readonly question: string;
  readonly answers: readonly string[];
  readonly questionDigest: string;
}

export interface PreviewQuestionDTO {
  readonly promptQuestion: PromptQuestion;
  readonly hidingAnswerIndices: readonly number[];
  readonly threshold: number;
}

export function createPromptQuestion(
  input: PromptQuestion,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<PromptQuestion> {
  const qidRes = validateIdentifier(input.questionId, "questionId");
  if (!qidRes.ok) return qidRes;
  const qRes = validateBoundedText(
    input.question,
    "question",
    1,
    limits.questionCharsMax,
    limits.questionCharsMax * 4,
  );
  if (!qRes.ok) return qRes;
  if (input.answers.length < limits.answersMin || input.answers.length > limits.answersMax) {
    return contractErr(
      "collection_bound_exceeded",
      "answers",
      `answers must contain ${String(limits.answersMin)}..${String(limits.answersMax)} items.`,
    );
  }
  const badAnswer = input.answers
    .map((ans) =>
      validateBoundedText(ans, "answers", 1, limits.answerCharsMax, limits.answerCharsMax * 4),
    )
    .find((res) => !res.ok);
  if (badAnswer !== undefined) return badAnswer;
  if (new Set(input.answers).size !== input.answers.length) {
    return contractErr("invariant_violation", "answers", "Answer choices must be distinct.");
  }
  const digestRes = validateSha256(input.questionDigest, "questionDigest");
  if (!digestRes.ok) return digestRes;
  return contractOk(
    Object.freeze({
      questionId: qidRes.value,
      question: qRes.value,
      answers: Object.freeze([...input.answers]),
      questionDigest: digestRes.value,
    }),
  );
}

export function createPreviewQuestionDTO(
  promptQuestion: PromptQuestion,
  hidingAnswerIndices: readonly number[],
  threshold: number,
): ContractResult<PreviewQuestionDTO> {
  const answerCount = promptQuestion.answers.length;
  if (hidingAnswerIndices.length === 0 || hidingAnswerIndices.length >= answerCount) {
    return contractErr(
      "invariant_violation",
      "hidingAnswerIndices",
      "hidingAnswerIndices must be a non-empty proper subset of answer indices.",
    );
  }
  const invalidIndex = hidingAnswerIndices.some(
    (idx, pos) =>
      !Number.isSafeInteger(idx) ||
      idx < 0 ||
      idx >= answerCount ||
      (pos > 0 && idx <= (hidingAnswerIndices[pos - 1] ?? -1)),
  );
  if (invalidIndex) {
    return contractErr(
      "invariant_violation",
      "hidingAnswerIndices",
      "hidingAnswerIndices must be strictly ascending valid answer indices.",
    );
  }
  const thresholdRes = validateThreshold(threshold);
  if (!thresholdRes.ok) return thresholdRes;
  return contractOk(
    Object.freeze({
      promptQuestion,
      hidingAnswerIndices: Object.freeze([...hidingAnswerIndices]),
      threshold: thresholdRes.value,
    }),
  );
}

export const MODEL_UNAVAILABLE_REASONS = [
  "memory",
  "thermal",
  "lowPowerMode",
  "repeatedCrashes",
  "slowDevicePause",
  "noMetal",
  "invalidArtifact",
] as const;
export type ModelUnavailableReason = (typeof MODEL_UNAVAILABLE_REASONS)[number];

export type ModelReadiness =
  | { readonly kind: "ready" }
  | { readonly kind: "warmingUp" }
  | { readonly kind: "needsPreparation" }
  | { readonly kind: "unavailable"; readonly reason: ModelUnavailableReason };

export const DEGRADED_REASONS = ["extractionBroken", "slowDevice", "memoryPressure"] as const;
export type DegradedReason = (typeof DEGRADED_REASONS)[number];

export const PAUSED_REASONS = [
  "locked",
  "storageError",
  "agreementMissing",
  "filteringOff",
  "settingsPending",
  "needsPreparation",
  "warmingUp",
] as const;
export type PausedReason = (typeof PAUSED_REASONS)[number];

export type SiteStatus =
  | { readonly kind: "unsupported"; readonly format: number }
  | { readonly kind: "paused"; readonly reason: PausedReason }
  | { readonly kind: "off" }
  | { readonly kind: "modelUnavailable"; readonly reason: ModelUnavailableReason }
  | { readonly kind: "needsSafariAccess" }
  | { readonly kind: "degraded"; readonly reason: DegradedReason }
  | { readonly kind: "on" };

/** Precedence rank matching section 6/7 ordering (`unsupported` first, `off` before `modelUnavailable`). */
export function siteStatusPrecedenceRank(status: SiteStatus): number {
  switch (status.kind) {
    case "unsupported":
      return 0;
    case "paused":
      return 1;
    case "off":
      return 2;
    case "modelUnavailable":
      return 3;
    case "needsSafariAccess":
      return 4;
    case "degraded":
      return 5;
    case "on":
      return 6;
  }
}

export const SAFARI_ACCESS_STATES = ["granted", "notGranted", "unknown"] as const;
export type SafariAccessState = (typeof SAFARI_ACCESS_STATES)[number];

export type PluginHealth =
  { readonly kind: "ok" } | { readonly kind: "degraded"; readonly reason: DegradedReason };

export const CONSENT_STATUSES = ["missing", "current", "outdated"] as const;
export type ConsentStatus = (typeof CONSENT_STATUSES)[number];

export const LATE_DECISION_ACTIONS = ["keepVisibleCacheOnly", "dimWhenReady"] as const;
export type LateDecisionAction = (typeof LATE_DECISION_ACTIONS)[number];

export interface DecisionWaitSettingsDTO {
  readonly timeoutMs: number;
  readonly lateDecisionAction: LateDecisionAction;
  readonly windowItems: number;
  readonly lookaheadItems: number;
  readonly maxVisibleItems: number;
  readonly classificationCapPerMinute: number;
  readonly cacheEntries: number;
}

export const WAIT_ACTION_KEY = "lateDecisionAction";
export const WAIT_INT_KEYS = [
  "timeoutMs",
  "windowItems",
  "lookaheadItems",
  "maxVisibleItems",
  "classificationCapPerMinute",
  "cacheEntries",
] as const;

export interface WaitLimits {
  readonly timeoutMsMin: number;
  readonly timeoutMsMax: number;
  readonly timeoutMsStep: number;
  readonly windowMaxBelowItems: number;
  readonly lookaheadItemsMax: number;
  readonly windowMaxVisibleItems: number;
  readonly classificationCapPerMinuteMin: number;
  readonly classificationCapPerMinuteMax: number;
  readonly classificationCapPerMinuteStep: number;
  readonly cacheEntriesMin: number;
  readonly cacheEntriesMax: number;
  readonly cacheEntriesStep: number;
}

export const DEFAULT_WAIT_LIMITS: WaitLimits = {
  timeoutMsMin: 1000,
  timeoutMsMax: 60000,
  timeoutMsStep: 1000,
  windowMaxBelowItems: 20,
  lookaheadItemsMax: 10,
  windowMaxVisibleItems: 16,
  classificationCapPerMinuteMin: 10,
  classificationCapPerMinuteMax: 120,
  classificationCapPerMinuteStep: 5,
  cacheEntriesMin: 0,
  cacheEntriesMax: 10000,
  cacheEntriesStep: 100,
};

type WaitRule = readonly [number, number, number];

function checkWaitRules(
  input: DecisionWaitSettingsDTO,
  rules: readonly WaitRule[],
): ContractResult<DecisionWaitSettingsDTO> {
  if (!(LATE_DECISION_ACTIONS as readonly string[]).includes(input.lateDecisionAction)) {
    return contractErr("invalid_enum", WAIT_ACTION_KEY, WAIT_ACTION_KEY);
  }
  const bad = WAIT_INT_KEYS.find((k, i) => {
    const [lo, hi, st] = rules[i] ?? [0, -1, 1];
    const v = input[k];
    return !Number.isSafeInteger(v) || v < lo || v > hi || (v - lo) % st !== 0;
  });
  return bad !== undefined
    ? contractErr("invalid_number", bad, bad)
    : contractOk(Object.freeze({ ...input }));
}

export function validateDefaultDecisionWaitSettings(
  input: DecisionWaitSettingsDTO,
): ContractResult<DecisionWaitSettingsDTO> {
  return checkWaitRules(input, [
    [1000, 60000, 1000],
    [0, 20, 1],
    [0, Math.min(10, input.windowItems), 1],
    [1, 16, 1],
    [10, 120, 5],
    [0, 10000, 1],
  ]);
}

export function createDecisionWaitSettingsDTO(
  input: DecisionWaitSettingsDTO,
  l?: WaitLimits,
): ContractResult<DecisionWaitSettingsDTO> {
  return l
    ? checkWaitRules(input, [
        [l.timeoutMsMin, l.timeoutMsMax, l.timeoutMsStep],
        [0, l.windowMaxBelowItems, 1],
        [0, Math.min(l.lookaheadItemsMax, input.windowItems), 1],
        [1, l.windowMaxVisibleItems, 1],
        [
          l.classificationCapPerMinuteMin,
          l.classificationCapPerMinuteMax,
          l.classificationCapPerMinuteStep,
        ],
        [l.cacheEntriesMin, l.cacheEntriesMax, 1],
      ])
    : validateDefaultDecisionWaitSettings(input);
}

export const OBSERVATION_UNAVAILABLE_REASONS = [
  "promptTooLong",
  "modelNotReady",
  "timeoutExpired",
  "superseded",
  "inferenceFailed",
] as const;
export type ObservationUnavailableReason = (typeof OBSERVATION_UNAVAILABLE_REASONS)[number];

export type FilterObservation =
  | {
      readonly kind: "answered";
      readonly probabilities: readonly number[];
      readonly questionDigest: string;
      readonly modelTupleSha256: string;
    }
  | { readonly kind: "unavailable"; readonly reason: ObservationUnavailableReason };

export const UNDECIDED_REASONS = [
  "deferred",
  "expired",
  "superseded",
  "staleRevision",
  "unavailable",
  "capReached",
  "lateCacheOnly",
] as const;
export type UndecidedReason = (typeof UNDECIDED_REASONS)[number];

export type ItemDecision =
  | {
      readonly kind: "covered";
      readonly byFilterId: string;
      readonly questionId: string;
      readonly observations: readonly FilterObservation[];
    }
  | {
      readonly kind: "visible";
      readonly observations: readonly FilterObservation[];
    }
  | { readonly kind: "undecided"; readonly reason: UndecidedReason };

export interface WindowSnapshot {
  readonly token: ActivationToken;
  readonly sequence: number;
  readonly visible: readonly string[];
  readonly below: readonly string[];
}

export interface BatchItem {
  readonly itemId: string;
  readonly sightingId: string;
  readonly contentRevision: number;
  readonly domBindingId: string;
  readonly remainingMs: number;
  readonly item: BoundedItem;
  readonly isVisible: boolean;
}

export interface BatchItemResult {
  readonly itemId: string;
  readonly sightingId: string;
  readonly contentRevision: number;
  readonly decision: ItemDecision;
}

export interface SiteSafariAccess {
  readonly siteId: string;
  readonly access: SafariAccessState;
}

export interface SitePluginHealth {
  readonly siteId: string;
  readonly health: PluginHealth;
}

export interface SiteStatusEntry {
  readonly siteId: string;
  readonly status: SiteStatus;
  readonly activeQuestions: number;
  readonly isNew: boolean;
}

/** Wire mirror of one saved imported site document returned in `GetSiteStatusResponse` (`080a`, `082a`). */
export interface ImportedSiteWireEntry {
  readonly siteId: string;
  readonly name: string;
  readonly matches: readonly string[];
  readonly domains: readonly string[];
  readonly format: number;
  readonly documentJson: string | null;
}

export const REVISION_CONFLICT_REASONS = [
  "staleRevision",
  "unknownSite",
  "agreementMissing",
  "storageError",
] as const;
export type RevisionConflictReason = (typeof REVISION_CONFLICT_REASONS)[number];

export const SITE_STATE_TRANSITIONS = [
  "stopAndReveal",
  "reEvaluateCached",
  "reClassify",
  "updateWaitSettings",
] as const;
export type SiteStateTransition = (typeof SITE_STATE_TRANSITIONS)[number];

export const PRESENTATION_ACTIONS = ["dim", "clearDim", "revealAll"] as const;
export type PresentationAction = (typeof PRESENTATION_ACTIONS)[number];

export interface PresentationTarget {
  readonly itemId: string;
  readonly sightingId: string;
  readonly contentRevision: number;
  readonly domBindingId: string;
  readonly coveringFilterId: string | null;
  readonly coveringQuestionId: string | null;
}
