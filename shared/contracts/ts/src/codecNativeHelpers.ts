/**
 * Native-only R1 wire decoder helpers separated so content scripts tree-shake them (`PERF-04`).
 */

import {
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./errorsAndLimits.js";
import {
  MODEL_UNAVAILABLE_REASONS,
  OBSERVATION_UNAVAILABLE_REASONS,
  UNDECIDED_REASONS,
  type BatchItem,
  type BatchItemResult,
  type BoundedItem,
  type FilterObservation,
  type ItemDecision,
  type ModelReadiness,
  type WindowSnapshot,
  createBoundedItem,
  validateIdentifier,
  validateProbability,
  validateRemainingMs,
  validateSha256,
  validateSiteId,
} from "./primitives.js";
import type { PureJsonValue } from "./pureJson.js";
import {
  decodeTaggedReason,
  decodeTaggedUnit,
  decodeToken,
  mapResults,
  requireArray,
  requireBool,
  requireExactKeys,
  requireFiniteNumber,
  requireIdField,
  requireInt,
  requireIntRange,
  requireObject,
  requireObjectWithKeys,
  requireString,
} from "./codecHelpers.js";

const WINDOW_KEYS = ["below", "sequence", "token", "visible"] as const;

export function decodeWindow(
  value: PureJsonValue | undefined,
  field: string,
  limits: ResolvedContractLimits,
): ContractResult<WindowSnapshot> {
  const obj = requireObjectWithKeys(value, field, WINDOW_KEYS);
  if (!obj.ok) return obj;
  const token = decodeToken(obj.value["token"], "token");
  if (!token.ok) return token;
  const seq = requireIntRange(obj.value, "sequence", 1);
  if (!seq.ok) return seq;
  const visArr = requireArray(obj.value["visible"], "visible");
  if (!visArr.ok) return visArr;
  if (visArr.value.length > limits.windowMaxVisibleItems) {
    return contractErr("collection_bound_exceeded", "visible", "visible");
  }
  const visible = mapResults(visArr.value, (el) =>
    el.kind === "string"
      ? validateIdentifier(el.value, "sightingId")
      : contractErr("invalid_type", "visible", "visible"),
  );
  if (!visible.ok) return visible;
  const belArr = requireArray(obj.value["below"], "below");
  if (!belArr.ok) return belArr;
  if (belArr.value.length > limits.windowMaxBelowItems) {
    return contractErr("collection_bound_exceeded", "below", "below");
  }
  const below = mapResults(belArr.value, (el) =>
    el.kind === "string"
      ? validateIdentifier(el.value, "sightingId")
      : contractErr("invalid_type", "below", "below"),
  );
  if (!below.ok) return below;
  return contractOk({
    token: token.value,
    sequence: seq.value,
    visible: visible.value,
    below: below.value,
  });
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
    return decodeTaggedUnit(objRes.value, kind.value);
  }
  if (kind.value === "unavailable") {
    return decodeTaggedReason(objRes.value, "unavailable", MODEL_UNAVAILABLE_REASONS);
  }
  return contractErr("invalid_enum", "kind", "kind");
}

export function decodeBoundedItem(
  value: PureJsonValue | undefined,
  field: string,
  limits: ResolvedContractLimits,
): ContractResult<BoundedItem> {
  const obj = requireObjectWithKeys(value, field, [
    "contextRevision",
    "itemDigest",
    "normalizationRevision",
    "stateText",
  ]);
  if (!obj.ok) return obj;
  const stateText = requireString(obj.value, "stateText");
  if (!stateText.ok) return stateText;
  const itemDigest = requireString(obj.value, "itemDigest");
  if (!itemDigest.ok) return itemDigest;
  const contextRevision = requireInt(obj.value, "contextRevision");
  if (!contextRevision.ok) return contextRevision;
  const normalizationRevision = requireInt(obj.value, "normalizationRevision");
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
      return contractErr("collection_bound_exceeded", "probabilities", "probabilities");
    }
    const probs = mapResults(rawProbs.value, (el) => {
      const n = requireFiniteNumber(el, "probabilities");
      return n.ok ? validateProbability(n.value, "probabilities") : n;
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
    return contractOk({
      kind: "answered",
      probabilities: probs.value,
      questionDigest: qDigest.value,
      modelTupleSha256: mHash.value,
    });
  }
  if (kind.value === "unavailable") {
    return decodeTaggedReason(objRes.value, "unavailable", OBSERVATION_UNAVAILABLE_REASONS);
  }
  return contractErr("invalid_enum", "kind", "kind");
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
    const byFilterId = requireIdField(objRes.value, "byFilterId", "filterId");
    if (!byFilterId.ok) return byFilterId;
    const questionId = requireIdField(objRes.value, "questionId");
    if (!questionId.ok) return questionId;
    const obsArr = requireArray(objRes.value["observations"], "observations");
    if (!obsArr.ok) return obsArr;
    const observations = mapResults(obsArr.value, (el) =>
      decodeFilterObservation(el, "observations", limits),
    );
    return observations.ok
      ? contractOk({
          kind: "covered",
          byFilterId: byFilterId.value,
          questionId: questionId.value,
          observations: observations.value,
        })
      : observations;
  }
  if (kind.value === "visible") {
    const keysRes = requireExactKeys(objRes.value, ["kind", "observations"]);
    if (!keysRes.ok) return keysRes;
    const obsArr = requireArray(objRes.value["observations"], "observations");
    if (!obsArr.ok) return obsArr;
    const observations = mapResults(obsArr.value, (el) =>
      decodeFilterObservation(el, "observations", limits),
    );
    return observations.ok
      ? contractOk({ kind: "visible", observations: observations.value })
      : observations;
  }
  if (kind.value === "undecided") {
    return decodeTaggedReason(objRes.value, "undecided", UNDECIDED_REASONS);
  }
  return contractErr("invalid_enum", "kind", "kind");
}

export function decodeSiteIds(
  value: PureJsonValue | undefined,
  field: string,
  requireUnique: boolean,
): ContractResult<readonly string[]> {
  const arr = requireArray(value, field);
  if (!arr.ok) return arr;
  if (arr.value.length === 0 || arr.value.length > 32) {
    return contractErr("collection_bound_exceeded", field, field);
  }
  const ids = mapResults(arr.value, (el) =>
    el.kind === "string"
      ? validateSiteId(el.value, "siteId")
      : contractErr("invalid_type", field, field),
  );
  if (!ids.ok) return ids;
  if (requireUnique && new Set(ids.value).size !== ids.value.length) {
    return contractErr("invariant_violation", field, field);
  }
  return ids;
}

export function decodeBatchItem(
  value: PureJsonValue,
  limits: ResolvedContractLimits,
): ContractResult<BatchItem> {
  const obj = requireObjectWithKeys(value, "items", [
    "contentRevision",
    "domBindingId",
    "isVisible",
    "item",
    "itemId",
    "remainingMs",
    "sightingId",
  ]);
  if (!obj.ok) return obj;
  const itemId = requireIdField(obj.value, "itemId");
  if (!itemId.ok) return itemId;
  const sightingId = requireIdField(obj.value, "sightingId");
  if (!sightingId.ok) return sightingId;
  const contentRevision = requireIntRange(obj.value, "contentRevision", 1);
  if (!contentRevision.ok) return contentRevision;
  const domBindingId = requireIdField(obj.value, "domBindingId");
  if (!domBindingId.ok) return domBindingId;
  const remRaw = requireInt(obj.value, "remainingMs");
  if (!remRaw.ok) return remRaw;
  const remainingMs = validateRemainingMs(remRaw.value, limits.timeoutMsMax);
  if (!remainingMs.ok) return remainingMs;
  const item = decodeBoundedItem(obj.value["item"], "item", limits);
  if (!item.ok) return item;
  const isVisible = requireBool(obj.value, "isVisible");
  if (!isVisible.ok) return isVisible;
  return contractOk({
    itemId: itemId.value,
    sightingId: sightingId.value,
    contentRevision: contentRevision.value,
    domBindingId: domBindingId.value,
    remainingMs: remainingMs.value,
    item: item.value,
    isVisible: isVisible.value,
  });
}

export function decodeBatchItemResult(
  value: PureJsonValue,
  limits: ResolvedContractLimits,
): ContractResult<BatchItemResult> {
  const obj = requireObjectWithKeys(value, "results", [
    "contentRevision",
    "decision",
    "itemId",
    "sightingId",
  ]);
  if (!obj.ok) return obj;
  const itemId = requireIdField(obj.value, "itemId");
  if (!itemId.ok) return itemId;
  const sightingId = requireIdField(obj.value, "sightingId");
  if (!sightingId.ok) return sightingId;
  const contentRevision = requireIntRange(obj.value, "contentRevision", 1);
  if (!contentRevision.ok) return contentRevision;
  const decision = decodeItemDecision(obj.value["decision"], "decision", limits);
  if (!decision.ok) return decision;
  return contractOk({
    itemId: itemId.value,
    sightingId: sightingId.value,
    contentRevision: contentRevision.value,
    decision: decision.value,
  });
}

export function checkControlCap(
  rawByteCount: number,
  limits: ResolvedContractLimits,
): ContractResult<true> {
  return rawByteCount > limits.maxNativeControlPayloadBytes
    ? contractErr("utf8_byte_bound_exceeded", "root", "max_native_control_payload_bytes")
    : contractOk(true);
}
