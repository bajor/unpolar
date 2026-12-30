/**
 * Lightweight direct plain-object CON-01 validators for Safari Web Extension IPC
 * (`contentCodec.ts`, `inboundExtensionCodec.ts`, `controlResponseCodec.ts`, PERF-04).
 * Reuses all primitive invariants, limits, and forbidden-key sets from `primitives.ts` and `contractCore.ts`.
 */

import {
  FORBIDDEN_R2_FIELDS,
  GENERIC_ENVELOPE_FIELDS,
  MAX_SUPPORTED_CONTRACT_MINOR,
  SUPPORTED_CONTRACT_MAJOR,
  type ContractCapability,
  type ContractDecodeErrorCode,
  type ContractResult,
  contractErr,
  contractOk,
  isContractCapability,
} from "./contractCore.js";
import {
  DEGRADED_REASONS,
  EFFECTIVE_REVISION_KEYS,
  LATE_DECISION_ACTIONS,
  MODEL_UNAVAILABLE_REASONS,
  PAUSED_REASONS,
  WAIT_ACTION_KEY,
  WAIT_INT_KEYS,
  type ActivationToken,
  type DecisionWaitSettingsDTO,
  type EffectiveStateRevision,
  type ModelReadiness,
  type PluginHealth,
  type SiteStatus,
  type WaitLimits,
  createActivationToken,
  createDecisionWaitSettingsDTO,
  createEffectiveStateRevision,
  hasUnpairedSurrogate,
  validateDefaultDecisionWaitSettings,
  validateIdentifier,
  validateOrigin,
  validateSiteId,
} from "./primitives.js";
import { parseContractSchemaVersion } from "./schemaVersion.js";

export type PlainObj = Readonly<Record<string, unknown>>;

const E_MISS: ContractDecodeErrorCode = "missing_field";
export const E_TYPE: ContractDecodeErrorCode = "invalid_type";
const E_NUM: ContractDecodeErrorCode = "invalid_number";
export const E_ENUM: ContractDecodeErrorCode = "invalid_enum";
const E_UTF8: ContractDecodeErrorCode = "invalid_utf8";
export const E_INV: ContractDecodeErrorCode = "invariant_violation";

export const ce = (code: ContractDecodeErrorCode, f: string): ContractResult<never> =>
  contractErr(code, f, f);

function isPlainObject(v: unknown): v is PlainObj {
  if (typeof v !== "object" || v === null || Array.isArray(v)) return false;
  const p: unknown = Object.getPrototypeOf(v);
  return p === Object.prototype || p === null;
}

function reqVal<T>(v: unknown, f: string, ok: boolean): ContractResult<T> {
  return v === undefined ? ce(E_MISS, f) : ok ? contractOk(v as T) : ce(E_TYPE, f);
}

const F_CAPS = "requiredCapabilities";
const F_VER = "schemaVersion";
const F_ROOT = "root";
const F_KIND = "kind";
const F_TYPE = "type";
export const ENVELOPE_KEYS = ["requestId", F_CAPS, F_VER, F_TYPE] as const;

function checkTree(v: unknown, d: number, n0: number): ContractResult<number> {
  const n1 = n0 + 1;
  if (d > 16 || n1 > 4096) return ce("malformed_json", F_ROOT);
  const t = typeof v;
  if (v === null || t === "boolean") return contractOk(n1);
  if (t === "string")
    return hasUnpairedSurrogate(v as string) ? ce(E_UTF8, F_ROOT) : contractOk(n1);
  if (t === "number") return Number.isFinite(v) ? contractOk(n1) : ce(E_NUM, F_ROOT);
  if (Array.isArray(v)) {
    return v.reduce<ContractResult<number>>(
      (acc, x) => (acc.ok ? checkTree(x, d + 1, acc.value) : acc),
      contractOk(n1),
    );
  }
  if (!isPlainObject(v)) return ce(E_TYPE, F_ROOT);
  return Object.entries(v).reduce<ContractResult<number>>(
    (acc, [k, x]) =>
      !acc.ok ? acc : hasUnpairedSurrogate(k) ? ce(E_UTF8, F_ROOT) : checkTree(x, d + 1, acc.value),
    contractOk(n1),
  );
}

function checkKeys(
  obj: PlainObj,
  allowed: readonly string[] | null,
  isRoot: boolean,
): ContractResult<true> {
  for (const k of Object.keys(obj).sort()) {
    if (FORBIDDEN_R2_FIELDS.has(k)) return ce("forbidden_r2_field", k);
    if (isRoot && GENERIC_ENVELOPE_FIELDS.has(k)) return ce("generic_envelope_forbidden", k);
    if (allowed !== null && !allowed.includes(k)) return ce("unknown_field", k);
  }
  return contractOk(true);
}

export const reqPlainObj = (v: unknown, f: string): ContractResult<PlainObj> =>
  reqVal(v, f, isPlainObject(v));

export const reqPlainArr = (v: unknown, f: string): ContractResult<readonly unknown[]> =>
  reqVal(v, f, Array.isArray(v));

export const reqPlainStr = (o: PlainObj, k: string): ContractResult<string> =>
  reqVal(o[k], k, typeof o[k] === "string");

export const reqPlainBool = (o: PlainObj, k: string): ContractResult<boolean> =>
  reqVal(o[k], k, typeof o[k] === "boolean");

export const reqPlainInt = (o: PlainObj, k: string): ContractResult<number> =>
  reqVal(o[k], k, typeof o[k] === "number" && Number.isSafeInteger(o[k]));

export function reqPlainObjKeys(
  v: unknown,
  f: string,
  keys: readonly string[],
): ContractResult<PlainObj> {
  const o = reqPlainObj(v, f);
  const ex = o.ok ? checkKeys(o.value, keys, false) : o;
  return ex.ok ? o : ex;
}

export function reqPlainIntRange(
  o: PlainObj,
  k: string,
  min: number,
  max?: number,
): ContractResult<number> {
  const r = reqPlainInt(o, k);
  return r.ok && (r.value < min || (max !== undefined && r.value > max)) ? ce(E_NUM, k) : r;
}

export function reqPlainEnum<T extends string>(
  o: PlainObj,
  k: string,
  allowed: readonly T[],
): ContractResult<T> {
  const s = reqPlainStr(o, k);
  return !s.ok
    ? s
    : (allowed as readonly string[]).includes(s.value)
      ? contractOk(s.value as T)
      : ce(E_ENUM, k);
}

export function reqPlainId(
  o: PlainObj,
  k: string,
  maxBytes = 128,
  slug = false,
): ContractResult<string> {
  const s = reqPlainStr(o, k);
  return s.ok ? validateIdentifier(s.value, k, maxBytes, slug) : s;
}

export const reqPlainSlug = (o: PlainObj, k: string): ContractResult<string> => {
  const s = reqPlainStr(o, k);
  return s.ok ? validateSiteId(s.value, k) : s;
};

export function reqPlainOrigin(o: PlainObj, k = "origin"): ContractResult<string> {
  const s = reqPlainStr(o, k);
  return s.ok ? validateOrigin(s.value) : s;
}

export function reqPlainNullable<T>(
  o: PlainObj,
  k: string,
  fn: (v: unknown) => ContractResult<T>,
): ContractResult<T | null> {
  const v = o[k];
  return v === undefined ? ce(E_MISS, k) : v === null ? contractOk(null) : fn(v);
}

export function mapPlain<A, B>(
  items: readonly A[],
  fn: (item: A) => ContractResult<B>,
): ContractResult<readonly B[]> {
  return items.reduce<ContractResult<readonly B[]>>((acc, item) => {
    if (!acc.ok) return acc;
    const r = fn(item);
    return r.ok ? contractOk([...acc.value, r.value]) : r;
  }, contractOk([]));
}

export interface PlainEnvelope {
  readonly msgType: string;
  readonly obj: PlainObj;
  readonly schemaVersion: string;
  readonly requiredCapabilities: readonly ContractCapability[];
  readonly requestId: string;
}

export function parsePlainEnvelope(
  raw: unknown,
  registry: Readonly<Record<string, readonly string[]>>,
): ContractResult<PlainEnvelope> {
  const chk = checkTree(raw, 0, 0);
  if (!chk.ok) return chk;
  const root = reqPlainObj(raw, F_ROOT);
  if (!root.ok) return root;
  const o = root.value;
  const g = checkKeys(o, null, true);
  if (!g.ok) return g;
  const verStr = reqPlainStr(o, F_VER);
  if (!verStr.ok) return verStr;
  const ver = parseContractSchemaVersion(verStr.value);
  if (
    !ver.ok ||
    ver.value.major !== SUPPORTED_CONTRACT_MAJOR ||
    ver.value.minor > MAX_SUPPORTED_CONTRACT_MINOR
  ) {
    return ce("unsupported_version", F_VER);
  }
  const rawCaps = reqPlainArr(o[F_CAPS], F_CAPS);
  if (!rawCaps.ok) return rawCaps;
  const caps = mapPlain(rawCaps.value, (el): ContractResult<ContractCapability> =>
    typeof el !== "string"
      ? ce(E_TYPE, F_CAPS)
      : isContractCapability(el)
        ? contractOk(el)
        : contractErr("unknown_required_capability", F_CAPS, el),
  );
  if (!caps.ok) return caps;
  const typeRes = reqPlainStr(o, F_TYPE);
  if (!typeRes.ok) return typeRes;
  const allowed = Object.hasOwn(registry, typeRes.value) ? registry[typeRes.value] : undefined;
  if (allowed === undefined) return contractErr(E_ENUM, F_TYPE, typeRes.value);
  const ex = checkKeys(o, allowed, false);
  const reqId = ex.ok ? reqPlainId(o, "requestId") : ex;
  return reqId.ok
    ? contractOk({
        msgType: typeRes.value,
        obj: o,
        schemaVersion: verStr.value,
        requiredCapabilities: [...new Set(caps.value)].toSorted(),
        requestId: reqId.value,
      })
    : reqId;
}

const WAIT_KEYS = [...WAIT_INT_KEYS, WAIT_ACTION_KEY] as const;

function decIntRecord(
  v: unknown,
  f: string,
  keys: readonly string[],
): ContractResult<Record<string, number>> {
  const o = reqPlainObjKeys(v, f, keys);
  if (!o.ok) return o;
  for (const k of keys) {
    const r = reqPlainInt(o.value, k);
    if (!r.ok) return r;
  }
  return contractOk(o.value as Record<string, number>);
}

export function decPlainRevision(v: unknown, f: string): ContractResult<EffectiveStateRevision> {
  const r = decIntRecord(v, f, EFFECTIVE_REVISION_KEYS);
  return r.ok ? createEffectiveStateRevision(r.value as unknown as EffectiveStateRevision) : r;
}

export function decPlainWaitWith(
  v: unknown,
  f: string,
  validate: (dto: DecisionWaitSettingsDTO) => ContractResult<DecisionWaitSettingsDTO>,
): ContractResult<DecisionWaitSettingsDTO> {
  const o = reqPlainObjKeys(v, f, WAIT_KEYS);
  if (!o.ok) return o;
  const act = reqPlainEnum(o.value, WAIT_ACTION_KEY, LATE_DECISION_ACTIONS);
  if (!act.ok) return act;
  const nums = mapPlain(WAIT_INT_KEYS, (k) => reqPlainInt(o.value, k));
  return nums.ok ? validate(o.value as unknown as DecisionWaitSettingsDTO) : nums;
}

export const decPlainWaitDefault = (
  v: unknown,
  f: string,
): ContractResult<DecisionWaitSettingsDTO> =>
  decPlainWaitWith(v, f, validateDefaultDecisionWaitSettings);

export const decPlainWait = (
  v: unknown,
  f: string,
  limits?: WaitLimits,
): ContractResult<DecisionWaitSettingsDTO> =>
  decPlainWaitWith(v, f, (dto) => createDecisionWaitSettingsDTO(dto, limits));

export function decPlainToken(v: unknown, f: string): ContractResult<ActivationToken> {
  const o = reqPlainObjKeys(v, f, ["counter", "instanceId"]);
  if (!o.ok) return o;
  const id = reqPlainStr(o.value, "instanceId");
  if (!id.ok) return id;
  const c = reqPlainInt(o.value, "counter");
  return c.ok ? createActivationToken(id.value, c.value) : c;
}

function decTagged<T>(
  v: unknown,
  f: string,
  units: readonly string[],
  reasons: Readonly<Record<string, readonly string[]>>,
  extraIntField?: readonly [string, string],
): ContractResult<T> {
  const o = reqPlainObj(v, f);
  if (!o.ok) return o;
  const k = reqPlainStr(o.value, F_KIND);
  if (!k.ok) return k;
  if (extraIntField !== undefined && k.value === extraIntField[0]) {
    const key = extraIntField[1];
    const ex = checkKeys(o.value, [key, F_KIND], false);
    if (!ex.ok) return ex;
    const n = reqPlainIntRange(o.value, key, 1);
    return n.ok ? contractOk({ kind: k.value, [key]: n.value } as T) : n;
  }
  const isUnit = units.includes(k.value);
  const allowed = !isUnit && Object.hasOwn(reasons, k.value) ? reasons[k.value] : undefined;
  if (!isUnit && allowed === undefined) return ce(E_ENUM, F_KIND);
  const ex = checkKeys(o.value, isUnit ? [F_KIND] : [F_KIND, "reason"], false);
  if (!ex.ok) return ex;
  if (isUnit) return contractOk({ kind: k.value } as T);
  const r = reqPlainEnum(o.value, "reason", allowed ?? []);
  return r.ok ? contractOk({ kind: k.value, reason: r.value } as T) : r;
}

export const decPlainStatus = (v: unknown, f: string): ContractResult<SiteStatus> =>
  decTagged(
    v,
    f,
    ["off", "needsSafariAccess", "on"],
    {
      paused: PAUSED_REASONS,
      modelUnavailable: MODEL_UNAVAILABLE_REASONS,
      degraded: DEGRADED_REASONS,
    },
    ["unsupported", "format"],
  );

export const decPlainHealth = (v: unknown, f: string): ContractResult<PluginHealth> =>
  decTagged(v, f, ["ok"], { degraded: DEGRADED_REASONS });

export const decPlainReadiness = (v: unknown, f: string): ContractResult<ModelReadiness> =>
  decTagged(v, f, ["ready", "warmingUp", "needsPreparation"], {
    unavailable: MODEL_UNAVAILABLE_REASONS,
  });

export function decPlainSiteIds(v: unknown, f: string): ContractResult<readonly string[]> {
  const arr = reqPlainArr(v, f);
  if (!arr.ok) return arr;
  const ids = mapPlain(arr.value, (el) =>
    typeof el === "string" ? validateSiteId(el, f) : ce(E_TYPE, f),
  );
  return ids.ok && new Set(ids.value).size !== ids.value.length ? ce(E_INV, f) : ids;
}
