/**
 * Strict handwritten TypeScript decoder and canonical encoder for R1 messages (Task 020, CON-01).
 */

import {
  FORBIDDEN_R2_FIELDS,
  GENERIC_ENVELOPE_FIELDS,
  type ContractCapability,
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
  isContractCapability,
} from "./errorsAndLimits.js";
import {
  DEGRADED_REASONS,
  MODEL_UNAVAILABLE_REASONS,
  OBSERVATION_UNAVAILABLE_REASONS,
  PAUSED_REASONS,
  UNDECIDED_REASONS,
  type ActivationToken,
  type BatchItem,
  type BatchItemResult,
  type BoundedItem,
  type DecisionWaitSettingsDTO,
  type EffectiveStateRevision,
  type FilterObservation,
  type ItemDecision,
  type ModelReadiness,
  type PluginHealth,
  type PresentationTarget,
  type SiteStatus,
  type WindowSnapshot,
  createActivationToken,
  createBoundedItem,
  createDecisionWaitSettingsDTO,
  createEffectiveStateRevision,
  validateIdentifier,
  validateProbability,
  validateRemainingMs,
  validateSha256,
} from "./primitives.js";
import { type PureJsonValue } from "./pureJson.js";

export type JsonObject = Readonly<Record<string, PureJsonValue>>;

export function rejectForbiddenKeys(obj: JsonObject, isRoot: boolean): ContractResult<true> {
  const keys = Object.keys(obj).sort();
  const r2Key = keys.find((k) => FORBIDDEN_R2_FIELDS.has(k));
  if (r2Key !== undefined) {
    return contractErr(
      "forbidden_r2_field",
      r2Key,
      `R2/R3 field '${r2Key}' is forbidden in R1 contracts (REL-01).`,
    );
  }
  if (isRoot) {
    const genKey = keys.find((k) => GENERIC_ENVELOPE_FIELDS.has(k));
    if (genKey !== undefined) {
      return contractErr(
        "generic_envelope_forbidden",
        genKey,
        `Generic command envelope key '${genKey}' is forbidden; use typed R1 messages.`,
      );
    }
  }
  return contractOk(true);
}

export function requireExactKeys(
  obj: JsonObject,
  allowed: readonly string[],
): ContractResult<true> {
  const guard = rejectForbiddenKeys(obj, false);
  if (!guard.ok) return guard;
  const allowedSet = new Set(allowed);
  const unknown = Object.keys(obj)
    .sort()
    .find((k) => !allowedSet.has(k));
  if (unknown !== undefined) {
    return contractErr("unknown_field", unknown, `Unknown field '${unknown}'.`);
  }
  return contractOk(true);
}

export function requireObject(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<JsonObject> {
  if (value === undefined) {
    return contractErr("missing_field", field, `Missing '${field}'.`);
  }
  if (value.kind !== "object") {
    return contractErr("invalid_type", field, `Expected object for '${field}'.`);
  }
  return contractOk(value.value);
}

export function requireArray(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<readonly PureJsonValue[]> {
  if (value === undefined) {
    return contractErr("missing_field", field, `Missing '${field}'.`);
  }
  if (value.kind !== "array") {
    return contractErr("invalid_type", field, `Expected array for '${field}'.`);
  }
  return contractOk(value.value);
}

export function requireString(obj: JsonObject, key: string): ContractResult<string> {
  const raw = obj[key];
  if (raw === undefined) {
    return contractErr("missing_field", key, `Missing '${key}'.`);
  }
  if (raw.kind !== "string") {
    return contractErr("invalid_type", key, `Expected string for '${key}'.`);
  }
  return contractOk(raw.value);
}

export function requireBool(obj: JsonObject, key: string): ContractResult<boolean> {
  const raw = obj[key];
  if (raw === undefined) {
    return contractErr("missing_field", key, `Missing '${key}'.`);
  }
  if (raw.kind !== "bool") {
    return contractErr("invalid_type", key, `Expected boolean for '${key}'.`);
  }
  return contractOk(raw.value);
}

export function requireInt(obj: JsonObject, key: string): ContractResult<number> {
  const raw = obj[key];
  if (raw === undefined) {
    return contractErr("missing_field", key, `Missing '${key}'.`);
  }
  if (raw.kind !== "int" || !Number.isSafeInteger(raw.value)) {
    return contractErr("invalid_type", key, `Expected integer for '${key}'.`);
  }
  return contractOk(raw.value);
}

export function requireFiniteNumber(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<number> {
  if (value === undefined) {
    return contractErr("missing_field", field, `Missing '${field}'.`);
  }
  if ((value.kind !== "int" && value.kind !== "double") || !Number.isFinite(value.value)) {
    return contractErr("invalid_type", field, `Expected finite number for '${field}'.`);
  }
  return contractOk(value.value);
}

export function requireEnum<T extends string>(
  obj: JsonObject,
  key: string,
  allowed: readonly T[],
): ContractResult<T> {
  const strRes = requireString(obj, key);
  if (!strRes.ok) return strRes;
  if (!(allowed as readonly string[]).includes(strRes.value)) {
    return contractErr("invalid_enum", key, `Invalid enum value '${strRes.value}' for '${key}'.`);
  }
  return contractOk(strRes.value as T);
}

export function mapResults<A, B>(
  items: readonly A[],
  fn: (item: A) => ContractResult<B>,
): ContractResult<readonly B[]> {
  return items.reduce<ContractResult<readonly B[]>>(
    (acc, item) => {
      if (!acc.ok) return acc;
      const res = fn(item);
      if (!res.ok) return res;
      return contractOk(Object.freeze([...acc.value, res.value]));
    },
    contractOk(Object.freeze([] as readonly B[])),
  );
}

export function decodeCapabilities(obj: JsonObject): ContractResult<readonly ContractCapability[]> {
  const arrRes = requireArray(obj["requiredCapabilities"], "requiredCapabilities");
  if (!arrRes.ok) return arrRes;
  const parsed = mapResults(arrRes.value, (elem): ContractResult<ContractCapability> => {
    if (elem.kind !== "string") {
      return contractErr(
        "invalid_type",
        "requiredCapabilities",
        "Capability entries must be strings.",
      );
    }
    if (!isContractCapability(elem.value)) {
      return contractErr(
        "unknown_required_capability",
        "requiredCapabilities",
        `Unknown required capability '${elem.value}'.`,
      );
    }
    return contractOk(elem.value);
  });
  if (!parsed.ok) return parsed;
  const uniqueSorted = Array.from(new Set(parsed.value)).sort();
  return contractOk(Object.freeze(uniqueSorted));
}

export function decodeToken(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<ActivationToken> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const keysRes = requireExactKeys(objRes.value, ["counter", "instanceId"]);
  if (!keysRes.ok) return keysRes;
  const idRes = requireString(objRes.value, "instanceId");
  if (!idRes.ok) return idRes;
  const counterRes = requireInt(objRes.value, "counter");
  if (!counterRes.ok) return counterRes;
  return createActivationToken(idRes.value, counterRes.value);
}

export function decodeRevision(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<EffectiveStateRevision> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const keysRes = requireExactKeys(objRes.value, [
    "consentRevision",
    "decisionSettingsRevision",
    "filterRevision",
    "modelGeneration",
    "preferencesRevision",
  ]);
  if (!keysRes.ok) return keysRes;
  const pref = requireInt(objRes.value, "preferencesRevision");
  if (!pref.ok) return pref;
  const consent = requireInt(objRes.value, "consentRevision");
  if (!consent.ok) return consent;
  const filter = requireInt(objRes.value, "filterRevision");
  if (!filter.ok) return filter;
  const dec = requireInt(objRes.value, "decisionSettingsRevision");
  if (!dec.ok) return dec;
  const model = requireInt(objRes.value, "modelGeneration");
  if (!model.ok) return model;
  return createEffectiveStateRevision({
    preferencesRevision: pref.value,
    consentRevision: consent.value,
    filterRevision: filter.value,
    decisionSettingsRevision: dec.value,
    modelGeneration: model.value,
  });
}

export function decodeWaitSettings(
  value: PureJsonValue | undefined,
  field: string,
  limits: ResolvedContractLimits,
): ContractResult<DecisionWaitSettingsDTO> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const keysRes = requireExactKeys(objRes.value, [
    "cacheEntries",
    "lookaheadItems",
    "timeoutMs",
    "windowItems",
  ]);
  if (!keysRes.ok) return keysRes;
  const timeoutMs = requireInt(objRes.value, "timeoutMs");
  if (!timeoutMs.ok) return timeoutMs;
  const windowItems = requireInt(objRes.value, "windowItems");
  if (!windowItems.ok) return windowItems;
  const lookaheadItems = requireInt(objRes.value, "lookaheadItems");
  if (!lookaheadItems.ok) return lookaheadItems;
  const cacheEntries = requireInt(objRes.value, "cacheEntries");
  if (!cacheEntries.ok) return cacheEntries;
  return createDecisionWaitSettingsDTO(
    {
      timeoutMs: timeoutMs.value,
      windowItems: windowItems.value,
      lookaheadItems: lookaheadItems.value,
      cacheEntries: cacheEntries.value,
    },
    limits,
  );
}

export function decodeWindow(
  value: PureJsonValue | undefined,
  field: string,
  limits: ResolvedContractLimits,
): ContractResult<WindowSnapshot> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const keysRes = requireExactKeys(objRes.value, ["below", "sequence", "token", "visible"]);
  if (!keysRes.ok) return keysRes;
  const token = decodeToken(objRes.value["token"], "token");
  if (!token.ok) return token;
  const seq = requireInt(objRes.value, "sequence");
  if (!seq.ok) return seq;
  if (seq.value < 1) {
    return contractErr("invalid_number", "sequence", "Window sequence must be >= 1.");
  }
  const visArr = requireArray(objRes.value["visible"], "visible");
  if (!visArr.ok) return visArr;
  if (visArr.value.length > limits.windowMaxVisibleItems) {
    return contractErr("collection_bound_exceeded", "visible", "visible exceeds window limit.");
  }
  const visible = mapResults(visArr.value, (el) =>
    el.kind === "string"
      ? validateIdentifier(el.value, "sightingId")
      : contractErr("invalid_type", "visible", "Expected string sightingId."),
  );
  if (!visible.ok) return visible;
  const belArr = requireArray(objRes.value["below"], "below");
  if (!belArr.ok) return belArr;
  if (belArr.value.length > limits.windowMaxBelowItems) {
    return contractErr("collection_bound_exceeded", "below", "below exceeds window limit.");
  }
  const below = mapResults(belArr.value, (el) =>
    el.kind === "string"
      ? validateIdentifier(el.value, "sightingId")
      : contractErr("invalid_type", "below", "Expected string sightingId."),
  );
  if (!below.ok) return below;
  return contractOk(
    Object.freeze({
      token: token.value,
      sequence: seq.value,
      visible: visible.value,
      below: below.value,
    }),
  );
}

export function decodeModelReadiness(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<ModelReadiness> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const kind = requireString(objRes.value, "kind");
  if (!kind.ok) return kind;
  if (kind.value === "ready" || kind.value === "warmingUp" || kind.value === "needsPreparation") {
    const keysRes = requireExactKeys(objRes.value, ["kind"]);
    if (!keysRes.ok) return keysRes;
    return contractOk(Object.freeze({ kind: kind.value }));
  }
  if (kind.value === "unavailable") {
    const keysRes = requireExactKeys(objRes.value, ["kind", "reason"]);
    if (!keysRes.ok) return keysRes;
    const reason = requireEnum(objRes.value, "reason", MODEL_UNAVAILABLE_REASONS);
    if (!reason.ok) return reason;
    return contractOk(Object.freeze({ kind: "unavailable", reason: reason.value }));
  }
  return contractErr("invalid_enum", "kind", `Invalid ModelReadiness '${kind.value}'.`);
}

export function decodeSiteStatus(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<SiteStatus> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const kind = requireString(objRes.value, "kind");
  if (!kind.ok) return kind;
  switch (kind.value) {
    case "paused": {
      const keysRes = requireExactKeys(objRes.value, ["kind", "reason"]);
      if (!keysRes.ok) return keysRes;
      const reason = requireEnum(objRes.value, "reason", PAUSED_REASONS);
      if (!reason.ok) return reason;
      return contractOk(Object.freeze({ kind: "paused", reason: reason.value }));
    }
    case "off":
    case "needsSafariAccess":
    case "on": {
      const keysRes = requireExactKeys(objRes.value, ["kind"]);
      if (!keysRes.ok) return keysRes;
      return contractOk(Object.freeze({ kind: kind.value }));
    }
    case "modelUnavailable": {
      const keysRes = requireExactKeys(objRes.value, ["kind", "reason"]);
      if (!keysRes.ok) return keysRes;
      const reason = requireEnum(objRes.value, "reason", MODEL_UNAVAILABLE_REASONS);
      if (!reason.ok) return reason;
      return contractOk(Object.freeze({ kind: "modelUnavailable", reason: reason.value }));
    }
    case "degraded": {
      const keysRes = requireExactKeys(objRes.value, ["kind", "reason"]);
      if (!keysRes.ok) return keysRes;
      const reason = requireEnum(objRes.value, "reason", DEGRADED_REASONS);
      if (!reason.ok) return reason;
      return contractOk(Object.freeze({ kind: "degraded", reason: reason.value }));
    }
    default:
      return contractErr("invalid_enum", "kind", `Invalid SiteStatus '${kind.value}'.`);
  }
}

export function decodePluginHealth(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<PluginHealth> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const kind = requireString(objRes.value, "kind");
  if (!kind.ok) return kind;
  if (kind.value === "ok") {
    const keysRes = requireExactKeys(objRes.value, ["kind"]);
    if (!keysRes.ok) return keysRes;
    return contractOk(Object.freeze({ kind: "ok" }));
  }
  if (kind.value === "degraded") {
    const keysRes = requireExactKeys(objRes.value, ["kind", "reason"]);
    if (!keysRes.ok) return keysRes;
    const reason = requireEnum(objRes.value, "reason", DEGRADED_REASONS);
    if (!reason.ok) return reason;
    return contractOk(Object.freeze({ kind: "degraded", reason: reason.value }));
  }
  return contractErr("invalid_enum", "kind", `Invalid PluginHealth '${kind.value}'.`);
}

export function decodeBoundedItem(
  value: PureJsonValue | undefined,
  field: string,
  limits: ResolvedContractLimits,
): ContractResult<BoundedItem> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const keysRes = requireExactKeys(objRes.value, [
    "contextRevision",
    "itemDigest",
    "normalizationRevision",
    "stateText",
  ]);
  if (!keysRes.ok) return keysRes;
  const stateText = requireString(objRes.value, "stateText");
  if (!stateText.ok) return stateText;
  const itemDigest = requireString(objRes.value, "itemDigest");
  if (!itemDigest.ok) return itemDigest;
  const contextRevision = requireInt(objRes.value, "contextRevision");
  if (!contextRevision.ok) return contextRevision;
  const normalizationRevision = requireInt(objRes.value, "normalizationRevision");
  if (!normalizationRevision.ok) return normalizationRevision;
  return createBoundedItem(
    {
      stateText: stateText.value,
      itemDigest: itemDigest.value,
      contextRevision: contextRevision.value,
      normalizationRevision: normalizationRevision.value,
    },
    limits,
  );
}

export function decodeFilterObservation(
  value: PureJsonValue | undefined,
  field: string,
  limits: ResolvedContractLimits,
): ContractResult<FilterObservation> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const kind = requireString(objRes.value, "kind");
  if (!kind.ok) return kind;
  if (kind.value === "answered") {
    const keysRes = requireExactKeys(objRes.value, [
      "kind",
      "modelTupleSha256",
      "probabilities",
      "questionDigest",
    ]);
    if (!keysRes.ok) return keysRes;
    const rawProbs = requireArray(objRes.value["probabilities"], "probabilities");
    if (!rawProbs.ok) return rawProbs;
    if (rawProbs.value.length < limits.answersMin || rawProbs.value.length > limits.answersMax) {
      return contractErr(
        "collection_bound_exceeded",
        "probabilities",
        "Invalid probability count.",
      );
    }
    const probs = mapResults(rawProbs.value, (el) => {
      const n = requireFiniteNumber(el, "probabilities");
      if (!n.ok) return n;
      return validateProbability(n.value, "probabilities");
    });
    if (!probs.ok) return probs;
    const qRaw = requireString(objRes.value, "questionDigest");
    if (!qRaw.ok) return qRaw;
    const qDigest = validateSha256(qRaw.value, "questionDigest");
    if (!qDigest.ok) return qDigest;
    const mRaw = requireString(objRes.value, "modelTupleSha256");
    if (!mRaw.ok) return mRaw;
    const mHash = validateSha256(mRaw.value, "modelTupleSha256");
    if (!mHash.ok) return mHash;
    return contractOk(
      Object.freeze({
        kind: "answered",
        probabilities: probs.value,
        questionDigest: qDigest.value,
        modelTupleSha256: mHash.value,
      }),
    );
  }
  if (kind.value === "unavailable") {
    const keysRes = requireExactKeys(objRes.value, ["kind", "reason"]);
    if (!keysRes.ok) return keysRes;
    const reason = requireEnum(objRes.value, "reason", OBSERVATION_UNAVAILABLE_REASONS);
    if (!reason.ok) return reason;
    return contractOk(Object.freeze({ kind: "unavailable", reason: reason.value }));
  }
  return contractErr("invalid_enum", "kind", `Invalid FilterObservation '${kind.value}'.`);
}

export function decodeItemDecision(
  value: PureJsonValue | undefined,
  field: string,
  limits: ResolvedContractLimits,
): ContractResult<ItemDecision> {
  const objRes = requireObject(value, field);
  if (!objRes.ok) return objRes;
  const kind = requireString(objRes.value, "kind");
  if (!kind.ok) return kind;
  if (kind.value === "covered") {
    const keysRes = requireExactKeys(objRes.value, [
      "byFilterId",
      "kind",
      "observations",
      "questionId",
    ]);
    if (!keysRes.ok) return keysRes;
    const fRaw = requireString(objRes.value, "byFilterId");
    if (!fRaw.ok) return fRaw;
    const byFilterId = validateIdentifier(fRaw.value, "filterId");
    if (!byFilterId.ok) return byFilterId;
    const qRaw = requireString(objRes.value, "questionId");
    if (!qRaw.ok) return qRaw;
    const questionId = validateIdentifier(qRaw.value, "questionId");
    if (!questionId.ok) return questionId;
    const obsArr = requireArray(objRes.value["observations"], "observations");
    if (!obsArr.ok) return obsArr;
    const observations = mapResults(obsArr.value, (el) =>
      decodeFilterObservation(el, "observations", limits),
    );
    if (!observations.ok) return observations;
    return contractOk(
      Object.freeze({
        kind: "covered",
        byFilterId: byFilterId.value,
        questionId: questionId.value,
        observations: observations.value,
      }),
    );
  }
  if (kind.value === "visible") {
    const keysRes = requireExactKeys(objRes.value, ["kind", "observations"]);
    if (!keysRes.ok) return keysRes;
    const obsArr = requireArray(objRes.value["observations"], "observations");
    if (!obsArr.ok) return obsArr;
    const observations = mapResults(obsArr.value, (el) =>
      decodeFilterObservation(el, "observations", limits),
    );
    if (!observations.ok) return observations;
    return contractOk(Object.freeze({ kind: "visible", observations: observations.value }));
  }
  if (kind.value === "undecided") {
    const keysRes = requireExactKeys(objRes.value, ["kind", "reason"]);
    if (!keysRes.ok) return keysRes;
    const reason = requireEnum(objRes.value, "reason", UNDECIDED_REASONS);
    if (!reason.ok) return reason;
    return contractOk(Object.freeze({ kind: "undecided", reason: reason.value }));
  }
  return contractErr("invalid_enum", "kind", `Invalid ItemDecision '${kind.value}'.`);
}

export function decodeSiteIds(
  value: PureJsonValue | undefined,
  field: string,
  requireUnique: boolean,
): ContractResult<readonly string[]> {
  const arr = requireArray(value, field);
  if (!arr.ok) return arr;
  if (arr.value.length === 0 || arr.value.length > 32) {
    return contractErr("collection_bound_exceeded", field, `${field} must contain 1..32 entries.`);
  }
  const ids = mapResults(arr.value, (el) =>
    el.kind === "string"
      ? validateIdentifier(el.value, "siteId", 64, true)
      : contractErr("invalid_type", field, "Expected string siteId."),
  );
  if (!ids.ok) return ids;
  if (requireUnique && new Set(ids.value).size !== ids.value.length) {
    return contractErr("invariant_violation", field, `Duplicate siteId in ${field}.`);
  }
  return ids;
}

export function decodeBatchItem(
  value: PureJsonValue,
  limits: ResolvedContractLimits,
): ContractResult<BatchItem> {
  const obj = requireObject(value, "items");
  if (!obj.ok) return obj;
  const keys = requireExactKeys(obj.value, [
    "contentRevision",
    "domBindingId",
    "isVisible",
    "item",
    "itemId",
    "remainingMs",
    "sightingId",
  ]);
  if (!keys.ok) return keys;
  const itemIdRaw = requireString(obj.value, "itemId");
  if (!itemIdRaw.ok) return itemIdRaw;
  const itemId = validateIdentifier(itemIdRaw.value, "itemId");
  if (!itemId.ok) return itemId;
  const sightingRaw = requireString(obj.value, "sightingId");
  if (!sightingRaw.ok) return sightingRaw;
  const sightingId = validateIdentifier(sightingRaw.value, "sightingId");
  if (!sightingId.ok) return sightingId;
  const contentRevision = requireInt(obj.value, "contentRevision");
  if (!contentRevision.ok) return contentRevision;
  if (contentRevision.value < 1) {
    return contractErr("invalid_number", "contentRevision", "contentRevision must be >= 1.");
  }
  const domRaw = requireString(obj.value, "domBindingId");
  if (!domRaw.ok) return domRaw;
  const domBindingId = validateIdentifier(domRaw.value, "domBindingId");
  if (!domBindingId.ok) return domBindingId;
  const remRaw = requireInt(obj.value, "remainingMs");
  if (!remRaw.ok) return remRaw;
  const remainingMs = validateRemainingMs(remRaw.value, limits.timeoutMsMax);
  if (!remainingMs.ok) return remainingMs;
  const item = decodeBoundedItem(obj.value["item"], "item", limits);
  if (!item.ok) return item;
  const isVisible = requireBool(obj.value, "isVisible");
  if (!isVisible.ok) return isVisible;
  return contractOk(
    Object.freeze({
      itemId: itemId.value,
      sightingId: sightingId.value,
      contentRevision: contentRevision.value,
      domBindingId: domBindingId.value,
      remainingMs: remainingMs.value,
      item: item.value,
      isVisible: isVisible.value,
    }),
  );
}

export function decodeBatchItemResult(
  value: PureJsonValue,
  limits: ResolvedContractLimits,
): ContractResult<BatchItemResult> {
  const obj = requireObject(value, "results");
  if (!obj.ok) return obj;
  const keys = requireExactKeys(obj.value, ["contentRevision", "decision", "itemId", "sightingId"]);
  if (!keys.ok) return keys;
  const itemIdRaw = requireString(obj.value, "itemId");
  if (!itemIdRaw.ok) return itemIdRaw;
  const itemId = validateIdentifier(itemIdRaw.value, "itemId");
  if (!itemId.ok) return itemId;
  const sightingRaw = requireString(obj.value, "sightingId");
  if (!sightingRaw.ok) return sightingRaw;
  const sightingId = validateIdentifier(sightingRaw.value, "sightingId");
  if (!sightingId.ok) return sightingId;
  const contentRevision = requireInt(obj.value, "contentRevision");
  if (!contentRevision.ok) return contentRevision;
  if (contentRevision.value < 1) {
    return contractErr("invalid_number", "contentRevision", "contentRevision must be >= 1.");
  }
  const decision = decodeItemDecision(obj.value["decision"], "decision", limits);
  if (!decision.ok) return decision;
  return contractOk(
    Object.freeze({
      itemId: itemId.value,
      sightingId: sightingId.value,
      contentRevision: contentRevision.value,
      decision: decision.value,
    }),
  );
}

export function checkControlCap(
  rawByteCount: number,
  limits: ResolvedContractLimits,
): ContractResult<true> {
  if (rawByteCount > limits.maxNativeControlPayloadBytes) {
    return contractErr(
      "utf8_byte_bound_exceeded",
      "root",
      "Control message exceeds max_native_control_payload_bytes.",
    );
  }
  return contractOk(true);
}

export function decodePresentationTarget(value: PureJsonValue): ContractResult<PresentationTarget> {
  const obj = requireObject(value, "target");
  if (!obj.ok) return obj;
  const keys = requireExactKeys(obj.value, [
    "contentRevision",
    "coveringFilterId",
    "coveringQuestionId",
    "domBindingId",
    "itemId",
    "sightingId",
  ]);
  if (!keys.ok) return keys;
  const itemRaw = requireString(obj.value, "itemId");
  if (!itemRaw.ok) return itemRaw;
  const itemId = validateIdentifier(itemRaw.value, "itemId");
  if (!itemId.ok) return itemId;
  const sightRaw = requireString(obj.value, "sightingId");
  if (!sightRaw.ok) return sightRaw;
  const sightingId = validateIdentifier(sightRaw.value, "sightingId");
  if (!sightingId.ok) return sightingId;
  const contentRevision = requireInt(obj.value, "contentRevision");
  if (!contentRevision.ok) return contentRevision;
  if (contentRevision.value < 1) {
    return contractErr("invalid_number", "contentRevision", "contentRevision must be >= 1.");
  }
  const domRaw = requireString(obj.value, "domBindingId");
  if (!domRaw.ok) return domRaw;
  const domBindingId = validateIdentifier(domRaw.value, "domBindingId");
  if (!domBindingId.ok) return domBindingId;
  const rawFilter = obj.value["coveringFilterId"];
  if (rawFilter === undefined) {
    return contractErr("missing_field", "coveringFilterId", "Missing 'coveringFilterId'.");
  }
  const filterRes =
    rawFilter.kind === "null"
      ? contractOk(null)
      : rawFilter.kind === "string"
        ? validateIdentifier(rawFilter.value, "filterId")
        : contractErr("invalid_type", "coveringFilterId", "Expected string or null.");
  if (!filterRes.ok) return filterRes;
  const rawQuestion = obj.value["coveringQuestionId"];
  if (rawQuestion === undefined) {
    return contractErr("missing_field", "coveringQuestionId", "Missing 'coveringQuestionId'.");
  }
  const questionRes =
    rawQuestion.kind === "null"
      ? contractOk(null)
      : rawQuestion.kind === "string"
        ? validateIdentifier(rawQuestion.value, "questionId")
        : contractErr("invalid_type", "coveringQuestionId", "Expected string or null.");
  if (!questionRes.ok) return questionRes;
  if ((filterRes.value === null) !== (questionRes.value === null)) {
    return contractErr(
      "invariant_violation",
      "coveringFilterId",
      "coveringFilterId and coveringQuestionId must both be set or both be null.",
    );
  }
  return contractOk(
    Object.freeze({
      itemId: itemId.value,
      sightingId: sightingId.value,
      contentRevision: contentRevision.value,
      domBindingId: domBindingId.value,
      coveringFilterId: filterRes.value,
      coveringQuestionId: questionRes.value,
    }),
  );
}
