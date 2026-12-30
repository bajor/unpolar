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
  LATE_DECISION_ACTIONS,
  MODEL_UNAVAILABLE_REASONS,
  PAUSED_REASONS,
  WAIT_ACTION_KEY,
  WAIT_INT_KEYS,
  type ActivationToken,
  type DecisionWaitSettingsDTO,
  type EffectiveStateRevision,
  type ImportedSiteWireEntry,
  type PluginHealth,
  type PresentationTarget,
  type SiteStatus,
  createActivationToken,
  createDecisionWaitSettingsDTO,
  createEffectiveStateRevision,
  utf8ByteLength,
  validateBoundedText,
  validateIdentifier,
  validateOrigin,
  validateRegistrableDomain,
  validateSiteId,
} from "./primitives.js";
import type { PureJsonValue } from "./pureJson.js";

export type JsonObject = Readonly<Record<string, PureJsonValue>>;

const REVISION_KEYS = [
  "consentRevision",
  "decisionSettingsRevision",
  "filterRevision",
  "importedSiteRevision",
  "modelGeneration",
  "preferencesRevision",
] as const;

const WAIT_KEYS = [...WAIT_INT_KEYS, WAIT_ACTION_KEY] as const;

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

function requireKind<K extends PureJsonValue["kind"]>(
  value: PureJsonValue | undefined,
  field: string,
  kind: K,
): ContractResult<Extract<PureJsonValue, { readonly kind: K }>> {
  if (value === undefined) return contractErr("missing_field", field, field);
  return value.kind === kind
    ? contractOk(value as Extract<PureJsonValue, { readonly kind: K }>)
    : contractErr("invalid_type", field, field);
}

export function requireObject(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<JsonObject> {
  const res = requireKind(value, field, "object");
  return res.ok ? contractOk(res.value.value) : res;
}

export function requireArray(
  value: PureJsonValue | undefined,
  field: string,
): ContractResult<readonly PureJsonValue[]> {
  const res = requireKind(value, field, "array");
  return res.ok ? contractOk(res.value.value) : res;
}

export function requireString(obj: JsonObject, key: string): ContractResult<string> {
  const res = requireKind(obj[key], key, "string");
  return res.ok ? contractOk(res.value.value) : res;
}

export function requireBool(obj: JsonObject, key: string): ContractResult<boolean> {
  const res = requireKind(obj[key], key, "bool");
  return res.ok ? contractOk(res.value.value) : res;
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
  const raw = requireString(obj, key);
  return raw.ok ? validateSiteId(raw.value, key) : raw;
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
  const nums = mapResults(REVISION_KEYS, (k) => requireInt(obj.value, k));
  if (!nums.ok) return nums;
  const [
    consentRevision,
    decisionSettingsRevision,
    filterRevision,
    importedSiteRevision,
    modelGeneration,
    preferencesRevision,
  ] = nums.value as readonly [number, number, number, number, number, number];
  return createEffectiveStateRevision({
    preferencesRevision,
    consentRevision,
    filterRevision,
    decisionSettingsRevision,
    modelGeneration,
    importedSiteRevision,
  });
}

export function decodeWaitSettings(
  value: PureJsonValue | undefined,
  field: string,
  limits: ResolvedContractLimits,
): ContractResult<DecisionWaitSettingsDTO> {
  const obj = requireObjectWithKeys(value, field, WAIT_KEYS);
  if (!obj.ok) return obj;
  const lateAction = requireEnum(obj.value, WAIT_ACTION_KEY, LATE_DECISION_ACTIONS);
  if (!lateAction.ok) return lateAction;
  const nums = mapResults(WAIT_INT_KEYS, (k) => requireInt(obj.value, k));
  if (!nums.ok) return nums;
  const [
    timeoutMs,
    windowItems,
    lookaheadItems,
    maxVisibleItems,
    classificationCapPerMinute,
    cacheEntries,
  ] = nums.value as readonly [number, number, number, number, number, number];
  return createDecisionWaitSettingsDTO(
    {
      timeoutMs,
      lateDecisionAction: lateAction.value,
      windowItems,
      lookaheadItems,
      maxVisibleItems,
      classificationCapPerMinute,
      cacheEntries,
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
  const k = kind.value;
  if (k === "unsupported") {
    const keysRes = requireExactKeys(objRes.value, ["format", "kind"]);
    if (!keysRes.ok) return keysRes;
    const fmt = requireIntRange(objRes.value, "format", 1);
    return fmt.ok ? contractOk({ kind: "unsupported", format: fmt.value }) : fmt;
  }
  if (k === "off" || k === "needsSafariAccess" || k === "on")
    return decodeTaggedUnit(objRes.value, k);
  if (k === "paused") return decodeTaggedReason(objRes.value, k, PAUSED_REASONS);
  if (k === "modelUnavailable")
    return decodeTaggedReason(objRes.value, k, MODEL_UNAVAILABLE_REASONS);
  if (k === "degraded") return decodeTaggedReason(objRes.value, k, DEGRADED_REASONS);
  return contractErr("invalid_enum", "kind", "kind");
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
  if (kind.value === "degraded")
    return decodeTaggedReason(objRes.value, "degraded", DEGRADED_REASONS);
  return contractErr("invalid_enum", "kind", "kind");
}

export function decodeImportedSiteWireEntry(
  value: PureJsonValue,
): ContractResult<ImportedSiteWireEntry> {
  const obj = requireObjectWithKeys(value, "importedSites", [
    "documentJson",
    "domains",
    "format",
    "matches",
    "name",
    "siteId",
  ]);
  if (!obj.ok) return obj;
  const sId = requireSlugField(obj.value, "siteId");
  if (!sId.ok) return sId;
  if (!sId.value.startsWith("imported-")) {
    return contractErr("invalid_identifier", "siteId", "siteId");
  }
  const rawName = requireString(obj.value, "name");
  if (!rawName.ok) return rawName;
  const name = validateBoundedText(rawName.value, "name", 1, 60, 240);
  if (!name.ok) return name;
  const rawMatches = requireArray(obj.value["matches"], "matches");
  if (!rawMatches.ok) return rawMatches;
  if (rawMatches.value.length === 0 || rawMatches.value.length > 4) {
    return contractErr("collection_bound_exceeded", "matches", "matches");
  }
  const matches = mapResults(rawMatches.value, (el) => {
    if (el.kind !== "string") return contractErr("invalid_type", "matches", "matches");
    if (!el.value.startsWith("https://") || utf8ByteLength(el.value) > 512) {
      return contractErr("invalid_identifier", "matches", "matches");
    }
    return contractOk(el.value);
  });
  if (!matches.ok) return matches;
  const rawDomains = requireArray(obj.value["domains"], "domains");
  if (!rawDomains.ok) return rawDomains;
  if (rawDomains.value.length === 0 || rawDomains.value.length > 4) {
    return contractErr("collection_bound_exceeded", "domains", "domains");
  }
  const domains = mapResults(rawDomains.value, (el) => {
    if (el.kind !== "string") return contractErr("invalid_type", "domains", "domains");
    return validateRegistrableDomain(el.value);
  });
  if (!domains.ok) return domains;
  const format = requireIntRange(obj.value, "format", 1);
  if (!format.ok) return format;
  const docJson = requireNullable(obj.value, "documentJson", (v) => {
    if (v.kind !== "string") return contractErr("invalid_type", "documentJson", "documentJson");
    if (utf8ByteLength(v.value) > 8192) {
      return contractErr("utf8_byte_bound_exceeded", "documentJson", "documentJson");
    }
    return contractOk(v.value);
  });
  if (!docJson.ok) return docJson;
  return contractOk({
    siteId: sId.value,
    name: name.value,
    matches: matches.value,
    domains: domains.value,
    format: format.value,
    documentJson: docJson.value,
  });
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
