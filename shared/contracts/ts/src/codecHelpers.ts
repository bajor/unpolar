/**
 * Shared R1 wire decoder helpers used by both extension and native decoders (Tasks 020 & 021, CON-01).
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
} from "./contractCore.js";
import {
  DEGRADED_REASONS,
  MODEL_UNAVAILABLE_REASONS,
  PAUSED_REASONS,
  type ActivationToken,
  type DecisionWaitSettingsDTO,
  type EffectiveStateRevision,
  type PluginHealth,
  type PresentationTarget,
  type SiteStatus,
  createActivationToken,
  createDecisionWaitSettingsDTO,
  createEffectiveStateRevision,
  validateIdentifier,
  validateOrigin,
  validateRegistrableDomain,
} from "./primitives.js";
import type { PureJsonValue } from "./pureJson.js";

export type JsonObject = Readonly<Record<string, PureJsonValue>>;

const REVISION_KEYS = [
  "consentRevision",
  "decisionSettingsRevision",
  "filterRevision",
  "modelGeneration",
  "preferencesRevision",
] as const;

const WAIT_KEYS = ["cacheEntries", "lookaheadItems", "timeoutMs", "windowItems"] as const;

export function rejectForbiddenKeys(obj: JsonObject, isRoot: boolean): ContractResult<true> {
  const keys = Object.keys(obj).sort();
  const r2Key = keys.find((k) => FORBIDDEN_R2_FIELDS.has(k));
  if (r2Key !== undefined) return contractErr("forbidden_r2_field", r2Key, r2Key);
  if (isRoot) {
    const genKey = keys.find((k) => GENERIC_ENVELOPE_FIELDS.has(k));
    if (genKey !== undefined) return contractErr("generic_envelope_forbidden", genKey, genKey);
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
  return unknown !== undefined ? contractErr("unknown_field", unknown, unknown) : contractOk(true);
}

export function requireObject(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<JsonObject> {
  if (value === undefined) return contractErr("missing_field", field, field);
  if (value.kind !== "object") return contractErr("invalid_type", field, field);
  return contractOk(value.value);
}

export function requireArray(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<readonly PureJsonValue[]> {
  if (value === undefined) return contractErr("missing_field", field, field);
  if (value.kind !== "array") return contractErr("invalid_type", field, field);
  return contractOk(value.value);
}

export function requireString(obj: JsonObject, key: string): ContractResult<string> {
  const raw = obj[key];
  if (raw === undefined) return contractErr("missing_field", key, key);
  if (raw.kind !== "string") return contractErr("invalid_type", key, key);
  return contractOk(raw.value);
}

export function requireBool(obj: JsonObject, key: string): ContractResult<boolean> {
  const raw = obj[key];
  if (raw === undefined) return contractErr("missing_field", key, key);
  if (raw.kind !== "bool") return contractErr("invalid_type", key, key);
  return contractOk(raw.value);
}

export function requireInt(obj: JsonObject, key: string): ContractResult<number> {
  const raw = obj[key];
  if (raw === undefined) return contractErr("missing_field", key, key);
  if (raw.kind !== "int" || !Number.isSafeInteger(raw.value)) {
    return contractErr("invalid_type", key, key);
  }
  return contractOk(raw.value);
}

export function requireFiniteNumber(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<number> {
  if (value === undefined) return contractErr("missing_field", field, field);
  if ((value.kind !== "int" && value.kind !== "double") || !Number.isFinite(value.value)) {
    return contractErr("invalid_type", field, field);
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
    return contractErr("invalid_enum", key, key);
  }
  return contractOk(strRes.value as T);
}

export function requireIdField(
  obj: JsonObject,
  key: string,
  fieldName = key,
  maxBytes = 128,
  slugOnly = false,
): ContractResult<string> {
  const raw = requireString(obj, key);
  return raw.ok ? validateIdentifier(raw.value, fieldName, maxBytes, slugOnly) : raw;
}

export function requireSlugField(obj: JsonObject, key: string): ContractResult<string> {
  return requireIdField(obj, key, key, 64, true);
}

export function requireOriginField(obj: JsonObject, key = "origin"): ContractResult<string> {
  const raw = requireString(obj, key);
  return raw.ok ? validateOrigin(raw.value) : raw;
}

export function requireDomainField(obj: JsonObject, key = "domain"): ContractResult<string> {
  const raw = requireString(obj, key);
  return raw.ok ? validateRegistrableDomain(raw.value) : raw;
}

export function requireIntRange(
  obj: JsonObject,
  key: string,
  min: number,
  max?: number,
): ContractResult<number> {
  const raw = requireInt(obj, key);
  if (!raw.ok) return raw;
  if (raw.value < min || (max !== undefined && raw.value > max)) {
    return contractErr("invalid_number", key, key);
  }
  return raw;
}

export function requireNullable<T>(
  obj: JsonObject,
  key: string,
  decode: (value: PureJsonValue) => ContractResult<T>,
): ContractResult<T | null> {
  const raw = obj[key];
  if (raw === undefined) return contractErr("missing_field", key, key);
  return raw.kind === "null" ? contractOk(null) : decode(raw);
}

export function requireObjectWithKeys(
  value: PureJsonValue | undefined,
  field: string,
  keys: readonly string[],
): ContractResult<JsonObject> {
  const obj = requireObject(value, field);
  if (!obj.ok) return obj;
  const check = requireExactKeys(obj.value, keys);
  return check.ok ? obj : check;
}

export function mapResults<A, B>(
  items: readonly A[],
  fn: (item: A) => ContractResult<B>,
): ContractResult<readonly B[]> {
  return items.reduce<ContractResult<readonly B[]>>(
    (acc, item) => {
      if (!acc.ok) return acc;
      const res = fn(item);
      return res.ok ? contractOk([...acc.value, res.value]) : res;
    },
    contractOk([] as readonly B[]),
  );
}

export function decodeCapabilities(obj: JsonObject): ContractResult<readonly ContractCapability[]> {
  const arrRes = requireArray(obj["requiredCapabilities"], "requiredCapabilities");
  if (!arrRes.ok) return arrRes;
  const parsed = mapResults(arrRes.value, (elem): ContractResult<ContractCapability> => {
    if (elem.kind !== "string") {
      return contractErr("invalid_type", "requiredCapabilities", "requiredCapabilities");
    }
    if (!isContractCapability(elem.value)) {
      return contractErr("unknown_required_capability", "requiredCapabilities", elem.value);
    }
    return contractOk(elem.value);
  });
  if (!parsed.ok) return parsed;
  return contractOk(Array.from(new Set(parsed.value)).sort());
}

export function decodeToken(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<ActivationToken> {
  const obj = requireObjectWithKeys(value, field, ["counter", "instanceId"]);
  if (!obj.ok) return obj;
  const idRes = requireString(obj.value, "instanceId");
  if (!idRes.ok) return idRes;
  const counterRes = requireInt(obj.value, "counter");
  return counterRes.ok ? createActivationToken(idRes.value, counterRes.value) : counterRes;
}

export function decodeRevision(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<EffectiveStateRevision> {
  const obj = requireObjectWithKeys(value, field, REVISION_KEYS);
  if (!obj.ok) return obj;
  const pref = requireInt(obj.value, "preferencesRevision");
  if (!pref.ok) return pref;
  const consent = requireInt(obj.value, "consentRevision");
  if (!consent.ok) return consent;
  const filter = requireInt(obj.value, "filterRevision");
  if (!filter.ok) return filter;
  const dec = requireInt(obj.value, "decisionSettingsRevision");
  if (!dec.ok) return dec;
  const model = requireInt(obj.value, "modelGeneration");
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
  const obj = requireObjectWithKeys(value, field, WAIT_KEYS);
  if (!obj.ok) return obj;
  const timeoutMs = requireInt(obj.value, "timeoutMs");
  if (!timeoutMs.ok) return timeoutMs;
  const windowItems = requireInt(obj.value, "windowItems");
  if (!windowItems.ok) return windowItems;
  const lookaheadItems = requireInt(obj.value, "lookaheadItems");
  if (!lookaheadItems.ok) return lookaheadItems;
  const cacheEntries = requireInt(obj.value, "cacheEntries");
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

export function decodeTaggedUnit<T extends string>(
  obj: JsonObject,
  kind: T,
): ContractResult<{ readonly kind: T }> {
  const keysRes = requireExactKeys(obj, ["kind"]);
  return keysRes.ok ? contractOk({ kind }) : keysRes;
}

export function decodeTaggedReason<K extends string, R extends string>(
  obj: JsonObject,
  kind: K,
  allowed: readonly R[],
): ContractResult<{ readonly kind: K; readonly reason: R }> {
  const keysRes = requireExactKeys(obj, ["kind", "reason"]);
  if (!keysRes.ok) return keysRes;
  const reason = requireEnum(obj, "reason", allowed);
  return reason.ok ? contractOk({ kind, reason: reason.value }) : reason;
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
    case "paused":
      return decodeTaggedReason(objRes.value, "paused", PAUSED_REASONS);
    case "off":
    case "needsSafariAccess":
    case "on":
      return decodeTaggedUnit(objRes.value, kind.value);
    case "modelUnavailable":
      return decodeTaggedReason(objRes.value, "modelUnavailable", MODEL_UNAVAILABLE_REASONS);
    case "degraded":
      return decodeTaggedReason(objRes.value, "degraded", DEGRADED_REASONS);
    default:
      return contractErr("invalid_enum", "kind", "kind");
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
  if (kind.value === "ok") return decodeTaggedUnit(objRes.value, "ok");
  if (kind.value === "degraded") {
    return decodeTaggedReason(objRes.value, "degraded", DEGRADED_REASONS);
  }
  return contractErr("invalid_enum", "kind", "kind");
}

export function decodePresentationTarget(value: PureJsonValue): ContractResult<PresentationTarget> {
  const obj = requireObjectWithKeys(value, "target", [
    "contentRevision",
    "coveringFilterId",
    "coveringQuestionId",
    "domBindingId",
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
  const domBindingId = requireIdField(obj.value, "domBindingId");
  if (!domBindingId.ok) return domBindingId;
  const filterRes = requireNullable(obj.value, "coveringFilterId", (v) =>
    v.kind === "string"
      ? validateIdentifier(v.value, "filterId")
      : contractErr("invalid_type", "coveringFilterId", "coveringFilterId"),
  );
  if (!filterRes.ok) return filterRes;
  const questionRes = requireNullable(obj.value, "coveringQuestionId", (v) =>
    v.kind === "string"
      ? validateIdentifier(v.value, "questionId")
      : contractErr("invalid_type", "coveringQuestionId", "coveringQuestionId"),
  );
  if (!questionRes.ok) return questionRes;
  if ((filterRes.value === null) !== (questionRes.value === null)) {
    return contractErr("invariant_violation", "coveringFilterId", "coveringFilterId");
  }
  return contractOk({
    itemId: itemId.value,
    sightingId: sightingId.value,
    contentRevision: contentRevision.value,
    domBindingId: domBindingId.value,
    coveringFilterId: filterRes.value,
    coveringQuestionId: questionRes.value,
  });
}
