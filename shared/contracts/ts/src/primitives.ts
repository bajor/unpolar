/**
 * Pure R1 contract value primitives and mirror DTOs matching Swift `SharedContracts` (Task 020).
 */

import {
  FIXTURE_CONTRACT_LIMITS,
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./errorsAndLimits.js";

const SLUG_ID_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;
const OPAQUE_ID_RE = /^[A-Za-z0-9._:-]{1,128}$/;
const SHA256_RE = /^[0-9a-f]{64}$/;
const DOMAIN_LABEL_RE = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
const PRINTABLE_ASCII_RE = /^[\x21-\x7e]+$/;

/** Count UTF-8 bytes of a validated JS string without platform globals (`PURE-01`). */
export function utf8ByteLength(text: string): number {
  return Array.from(text).reduce((acc, ch) => {
    const cp = ch.codePointAt(0) ?? 0;
    if (cp <= 0x7f) return acc + 1;
    if (cp <= 0x7ff) return acc + 2;
    if (cp <= 0xffff) return acc + 3;
    return acc + 4;
  }, 0);
}

/** Check that a string contains no unpaired UTF-16 surrogates. */
export function hasUnpairedSurrogate(text: string): boolean {
  return Array.from(text).some((ch) => {
    const cp = ch.codePointAt(0) ?? 0;
    return cp >= 0xd800 && cp <= 0xdfff;
  });
}

export function validateIdentifier(
  raw: string,
  field: string,
  maxUtf8Bytes = 128,
  lowercaseSlugOnly = false,
): ContractResult<string> {
  if (raw.length === 0) {
    return contractErr("invalid_identifier", field, `Identifier '${field}' must be non-empty.`);
  }
  const bytes = utf8ByteLength(raw);
  if (bytes > maxUtf8Bytes) {
    return contractErr(
      "utf8_byte_bound_exceeded",
      field,
      `Identifier '${field}' exceeds ${String(maxUtf8Bytes)} UTF-8 bytes.`,
    );
  }
  const pattern = lowercaseSlugOnly ? SLUG_ID_RE : OPAQUE_ID_RE;
  if (!pattern.test(raw)) {
    return contractErr(
      "invalid_identifier",
      field,
      `Identifier '${field}' contains disallowed character.`,
    );
  }
  return contractOk(raw);
}

export function validateSha256(raw: string, field = "sha256"): ContractResult<string> {
  if (!SHA256_RE.test(raw)) {
    return contractErr(
      "invalid_identifier",
      field,
      "SHA-256 digest must be 64 lowercase hexadecimal characters.",
    );
  }
  return contractOk(raw);
}

export function validateRegistrableDomain(raw: string): ContractResult<string> {
  const bytes = utf8ByteLength(raw);
  if (bytes < 4 || bytes > 253) {
    return contractErr("invalid_identifier", "domain", "Domain must be 4..253 ASCII bytes.");
  }
  const labels = raw.split(".");
  if (labels.length < 2 || labels.some((label) => !DOMAIN_LABEL_RE.test(label))) {
    return contractErr("invalid_identifier", "domain", "Invalid registrable domain.");
  }
  return contractOk(raw);
}

const PORT_RE = /^[1-9][0-9]{0,4}$/;

function parseOriginAuthority(authority: string): ContractResult<string> {
  if (
    authority.length === 0 ||
    authority.includes("/") ||
    authority.includes("?") ||
    authority.includes("#") ||
    authority.includes("@")
  ) {
    return contractErr(
      "invalid_identifier",
      "origin",
      "Origin must contain scheme and host[:port] only.",
    );
  }
  const colonIdx = authority.indexOf(":");
  if (colonIdx === -1) {
    return contractOk(authority);
  }
  if (authority.indexOf(":", colonIdx + 1) !== -1) {
    return contractErr("invalid_identifier", "origin", "Origin authority has multiple colons.");
  }
  const host = authority.slice(0, colonIdx);
  const portText = authority.slice(colonIdx + 1);
  if (!PORT_RE.test(portText) || Number(portText) > 65535) {
    return contractErr("invalid_identifier", "origin", "Origin port must be 1..65535.");
  }
  return contractOk(host);
}

export function validateOrigin(raw: string): ContractResult<string> {
  const bytes = utf8ByteLength(raw);
  if (bytes === 0 || bytes > 256 || !PRINTABLE_ASCII_RE.test(raw)) {
    return contractErr("invalid_identifier", "origin", "Invalid origin.");
  }
  if (raw.startsWith("https://")) {
    const hostRes = parseOriginAuthority(raw.slice("https://".length));
    if (!hostRes.ok) return hostRes;
    const domainRes = validateRegistrableDomain(hostRes.value);
    if (!domainRes.ok) {
      return contractErr(
        "invalid_identifier",
        "origin",
        "HTTPS origin host must be a valid domain.",
      );
    }
    return contractOk(raw);
  }
  if (raw.startsWith("http://")) {
    const hostRes = parseOriginAuthority(raw.slice("http://".length));
    if (!hostRes.ok) return hostRes;
    if (hostRes.value !== "127.0.0.1") {
      return contractErr(
        "invalid_identifier",
        "origin",
        "HTTP origin is allowed only for 127.0.0.1.",
      );
    }
    return contractOk(raw);
  }
  return contractErr(
    "invalid_identifier",
    "origin",
    "Origin must use https:// or loopback http://127.0.0.1.",
  );
}

export function validateBoundedText(
  raw: string,
  field: string,
  minChars: number,
  maxChars: number,
  maxUtf8Bytes: number,
): ContractResult<string> {
  if (hasUnpairedSurrogate(raw)) {
    return contractErr("invalid_utf8", field, `Unpaired UTF-16 surrogate in '${field}'.`);
  }
  if (utf8ByteLength(raw) > maxUtf8Bytes) {
    return contractErr(
      "utf8_byte_bound_exceeded",
      field,
      `Text '${field}' exceeds ${String(maxUtf8Bytes)} UTF-8 bytes.`,
    );
  }
  const scalarCount = Array.from(raw).length;
  if (scalarCount < minChars || scalarCount > maxChars) {
    return contractErr(
      "char_bound_exceeded",
      field,
      `Text '${field}' must be ${String(minChars)}..${String(maxChars)} Unicode scalars.`,
    );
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
    return contractErr("invalid_number", "counter", "ActivationToken counter must be >= 1.");
  }
  return contractOk(Object.freeze({ instanceId: idRes.value, counter }));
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
  maxTimeoutMs = 30000,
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

/** 5-field R1 combined effective state revision (strictly monotonic on reset, no resetEpoch). */
export interface EffectiveStateRevision {
  readonly preferencesRevision: number;
  readonly consentRevision: number;
  readonly filterRevision: number;
  readonly decisionSettingsRevision: number;
  readonly modelGeneration: number;
}

export function createEffectiveStateRevision(
  input: EffectiveStateRevision,
): ContractResult<EffectiveStateRevision> {
  const checks: readonly (readonly [string, number])[] = [
    ["preferencesRevision", input.preferencesRevision],
    ["consentRevision", input.consentRevision],
    ["filterRevision", input.filterRevision],
    ["decisionSettingsRevision", input.decisionSettingsRevision],
    ["modelGeneration", input.modelGeneration],
  ];
  const bad = checks.find(([, v]) => !Number.isSafeInteger(v) || v < 0);
  if (bad !== undefined) {
    return contractErr("invalid_number", bad[0], `${bad[0]} must be a non-negative integer.`);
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

export const TARGET_PLATFORMS = Object.freeze(["ios", "macos"] as const);
export type TargetPlatform = (typeof TARGET_PLATFORMS)[number];

export const MODEL_PROFILES = Object.freeze(["ios-decision", "macos-decision"] as const);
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

export const MODEL_UNAVAILABLE_REASONS = Object.freeze([
  "memory",
  "thermal",
  "lowPowerMode",
  "repeatedCrashes",
  "slowDevicePause",
  "noMetal",
  "invalidArtifact",
] as const);
export type ModelUnavailableReason = (typeof MODEL_UNAVAILABLE_REASONS)[number];

export type ModelReadiness =
  | { readonly kind: "ready" }
  | { readonly kind: "warmingUp" }
  | { readonly kind: "needsPreparation" }
  | { readonly kind: "unavailable"; readonly reason: ModelUnavailableReason };

export const DEGRADED_REASONS = Object.freeze([
  "extractionBroken",
  "slowDevice",
  "memoryPressure",
] as const);
export type DegradedReason = (typeof DEGRADED_REASONS)[number];

export const PAUSED_REASONS = Object.freeze([
  "locked",
  "storageError",
  "agreementMissing",
  "filteringOff",
  "settingsPending",
  "needsPreparation",
  "warmingUp",
] as const);
export type PausedReason = (typeof PAUSED_REASONS)[number];

export type SiteStatus =
  | { readonly kind: "paused"; readonly reason: PausedReason }
  | { readonly kind: "off" }
  | { readonly kind: "modelUnavailable"; readonly reason: ModelUnavailableReason }
  | { readonly kind: "needsSafariAccess" }
  | { readonly kind: "degraded"; readonly reason: DegradedReason }
  | { readonly kind: "on" };

/** Precedence rank matching section 6/7 ordering (`off` strictly precedes `modelUnavailable`). */
export function siteStatusPrecedenceRank(status: SiteStatus): number {
  switch (status.kind) {
    case "paused":
      return 0;
    case "off":
      return 1;
    case "modelUnavailable":
      return 2;
    case "needsSafariAccess":
      return 3;
    case "degraded":
      return 4;
    case "on":
      return 5;
  }
}

export const SAFARI_ACCESS_STATES = Object.freeze(["granted", "notGranted", "unknown"] as const);
export type SafariAccessState = (typeof SAFARI_ACCESS_STATES)[number];

export type PluginHealth =
  { readonly kind: "ok" } | { readonly kind: "degraded"; readonly reason: DegradedReason };

export const CONSENT_STATUSES = Object.freeze(["missing", "current", "outdated"] as const);
export type ConsentStatus = (typeof CONSENT_STATUSES)[number];

export interface DecisionWaitSettingsDTO {
  readonly timeoutMs: number;
  readonly windowItems: number;
  readonly lookaheadItems: number;
  readonly cacheEntries: number;
}

export function createDecisionWaitSettingsDTO(
  input: DecisionWaitSettingsDTO,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<DecisionWaitSettingsDTO> {
  if (
    !Number.isSafeInteger(input.timeoutMs) ||
    input.timeoutMs < limits.timeoutMsMin ||
    input.timeoutMs > limits.timeoutMsMax ||
    (input.timeoutMs - limits.timeoutMsMin) % limits.timeoutMsStep !== 0
  ) {
    return contractErr("invalid_number", "timeoutMs", "Invalid timeoutMs.");
  }
  if (
    !Number.isSafeInteger(input.windowItems) ||
    input.windowItems < 1 ||
    input.windowItems > limits.windowMaxBelowItems
  ) {
    return contractErr("invalid_number", "windowItems", "Invalid windowItems.");
  }
  if (
    !Number.isSafeInteger(input.lookaheadItems) ||
    input.lookaheadItems < 1 ||
    input.lookaheadItems > input.windowItems
  ) {
    return contractErr("invalid_number", "lookaheadItems", "Invalid lookaheadItems.");
  }
  if (
    !Number.isSafeInteger(input.cacheEntries) ||
    input.cacheEntries < limits.cacheEntriesMin ||
    input.cacheEntries > limits.cacheEntriesMax
  ) {
    return contractErr("invalid_number", "cacheEntries", "Invalid cacheEntries.");
  }
  return contractOk(Object.freeze({ ...input }));
}

export const OBSERVATION_UNAVAILABLE_REASONS = Object.freeze([
  "promptTooLong",
  "modelNotReady",
  "timeoutExpired",
  "superseded",
  "inferenceFailed",
] as const);
export type ObservationUnavailableReason = (typeof OBSERVATION_UNAVAILABLE_REASONS)[number];

export type FilterObservation =
  | {
      readonly kind: "answered";
      readonly probabilities: readonly number[];
      readonly questionDigest: string;
      readonly modelTupleSha256: string;
    }
  | { readonly kind: "unavailable"; readonly reason: ObservationUnavailableReason };

export const UNDECIDED_REASONS = Object.freeze([
  "deferred",
  "expired",
  "superseded",
  "staleRevision",
  "unavailable",
] as const);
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

export const REVISION_CONFLICT_REASONS = Object.freeze([
  "staleRevision",
  "unknownSite",
  "agreementMissing",
  "storageError",
] as const);
export type RevisionConflictReason = (typeof REVISION_CONFLICT_REASONS)[number];

export const SITE_STATE_TRANSITIONS = Object.freeze([
  "stopAndReveal",
  "reEvaluateCached",
  "reClassify",
  "updateWaitSettings",
] as const);
export type SiteStateTransition = (typeof SITE_STATE_TRANSITIONS)[number];

export const PRESENTATION_ACTIONS = Object.freeze(["dim", "clearDim", "revealAll"] as const);
export type PresentationAction = (typeof PRESENTATION_ACTIONS)[number];

export interface PresentationTarget {
  readonly itemId: string;
  readonly sightingId: string;
  readonly contentRevision: number;
  readonly domBindingId: string;
  readonly coveringFilterId: string | null;
  readonly coveringQuestionId: string | null;
}
