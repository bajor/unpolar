/**
 * Tree-shakable control-plane native response plain-object decoder (`GetSiteStatusResponse`,
 * `SetFilteringResponse`, `MarkSeenAck`) for `background.js` (`PERF-04`, Tasks 039 & 042).
 */

import { type ContractResult, contractErr, contractOk } from "./contractCore.js";
import type { ContentCodecLimits } from "./contentCodec.js";
import type { NativeResponseMessage } from "./messages.js";
import {
  CONSENT_STATUSES,
  type DecisionWaitSettingsDTO,
  type ImportedSiteWireEntry,
  REVISION_CONFLICT_REASONS,
  type SiteStatusEntry,
  utf8ByteLength,
  validateRegistrableDomain,
} from "./primitives.js";
import {
  ENVELOPE_KEYS,
  E_INV,
  E_TYPE,
  ce,
  decPlainReadiness,
  decPlainRevision,
  decPlainSiteIds,
  decPlainStatus,
  decPlainWait,
  decPlainWaitDefault,
  mapPlain,
  parsePlainEnvelope,
  reqPlainArr,
  reqPlainBool,
  reqPlainEnum,
  reqPlainIntRange,
  reqPlainNullable,
  reqPlainObjKeys,
  reqPlainSlug,
  reqPlainStr,
} from "./plainObjectHelpers.js";

export type ControlNativeResponseMessage = Extract<
  NativeResponseMessage,
  { readonly type: "GetSiteStatusResponse" | "SetFilteringResponse" | "MarkSeenAck" }
>;

const F_SITE = "siteId";
const F_SITES = "sites";
const F_IMP = "importedSites";
const F_MATCHES = "matches";
const F_DOMAINS = "domains";
const F_DOC = "documentJson";
const F_REV = "effectiveRevision";
const F_CONFLICT = "conflictReason";
const F_NAME = "name";
const F_FMT = "format";
const F_CONSENT = "consentStatus";
const F_GLOBAL = "globalFilteringEnabled";
const F_READY = "modelReadiness";
const F_WAIT = "waitSettings";
const F_AQ = "activeQuestions";
const F_NEW = "isNew";
const F_STATUS = "status";
const F_MARKED = "markedSiteIds";
const F_COMMIT = "committed";

export const CONTROL_NATIVE_RESPONSE_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> = {
  GetSiteStatusResponse: [
    ...ENVELOPE_KEYS,
    F_CONSENT,
    F_REV,
    F_GLOBAL,
    F_IMP,
    F_READY,
    F_SITES,
    F_WAIT,
  ],
  SetFilteringResponse: [...ENVELOPE_KEYS, F_COMMIT, F_CONFLICT, F_REV],
  MarkSeenAck: [...ENVELOPE_KEYS, F_MARKED],
};

const E_COL = "collection_bound_exceeded" as const;
const E_ID = "invalid_identifier" as const;
const E_UTF8 = "utf8_byte_bound_exceeded" as const;
const hasDupSiteId = (xs: readonly { readonly siteId: string }[]) =>
  new Set(xs.map((x) => x.siteId)).size !== xs.length;

function decBoundedStrList(
  v: unknown,
  f: string,
  check: (s: string) => ContractResult<string>,
): ContractResult<readonly string[]> {
  const arr = reqPlainArr(v, f);
  if (!arr.ok) return arr;
  return !arr.value.length || arr.value.length > 4
    ? ce(E_COL, f)
    : mapPlain(arr.value, (el) => (typeof el === "string" ? check(el) : ce(E_TYPE, f)));
}

function decControlImportedSites(v: unknown): ContractResult<readonly ImportedSiteWireEntry[]> {
  const arr = reqPlainArr(v, F_IMP);
  if (!arr.ok) return arr;
  if (arr.value.length > 32) return ce(E_COL, F_IMP);
  const items = mapPlain(arr.value, (el): ContractResult<ImportedSiteWireEntry> => {
    const o = reqPlainObjKeys(el, F_IMP, [F_DOC, F_DOMAINS, F_FMT, F_MATCHES, F_NAME, F_SITE]);
    if (!o.ok) return o;
    const w = o.value;
    const sId = reqPlainSlug(w, F_SITE);
    if (!sId.ok) return sId;
    if (!sId.value.startsWith("imported-")) return ce(E_ID, F_SITE);
    const rn = reqPlainStr(w, F_NAME);
    if (!rn.ok) return rn;
    const nameLen = Array.from(rn.value).length;
    if (nameLen < 1 || nameLen > 60) return ce("char_bound_exceeded", F_NAME);
    if (utf8ByteLength(rn.value) > 240) return ce(E_UTF8, F_NAME);
    const matches = decBoundedStrList(w[F_MATCHES], F_MATCHES, (m) =>
      m.startsWith("https://") && utf8ByteLength(m) <= 512 ? contractOk(m) : ce(E_ID, F_MATCHES),
    );
    if (!matches.ok) return matches;
    const domains = decBoundedStrList(w[F_DOMAINS], F_DOMAINS, validateRegistrableDomain);
    if (!domains.ok) return domains;
    const format = reqPlainIntRange(w, F_FMT, 1);
    if (!format.ok) return format;
    const rawDoc = reqPlainNullable(w, F_DOC, (d) =>
      typeof d !== "string"
        ? ce(E_TYPE, F_DOC)
        : utf8ByteLength(d) > 8192
          ? ce(E_UTF8, F_DOC)
          : contractOk(d),
    );
    if (!rawDoc.ok) return rawDoc;
    return contractOk({
      siteId: sId.value,
      name: rn.value,
      matches: matches.value,
      domains: domains.value,
      format: format.value,
      documentJson: rawDoc.value,
    });
  });
  return items.ok && hasDupSiteId(items.value) ? ce(E_INV, F_IMP) : items;
}

function decodeControlObj(
  raw: unknown,
  maxQ: number,
  decWait: (v: unknown) => ContractResult<DecisionWaitSettingsDTO>,
): ContractResult<ControlNativeResponseMessage> {
  const env = parsePlainEnvelope(raw, CONTROL_NATIVE_RESPONSE_FIELD_REGISTRY);
  if (!env.ok) return env;
  const { msgType, obj, schemaVersion, requiredCapabilities, requestId } = env.value;
  const header = { schemaVersion, requiredCapabilities, requestId };

  if (msgType === "MarkSeenAck") {
    const ids = decPlainSiteIds(obj[F_MARKED], F_MARKED);
    return ids.ok ? contractOk({ ...header, type: "MarkSeenAck", markedSiteIds: ids.value }) : ids;
  }
  if (msgType === "SetFilteringResponse") {
    const committed = reqPlainBool(obj, F_COMMIT);
    if (!committed.ok) return committed;
    const rev = decPlainRevision(obj[F_REV], F_REV);
    if (!rev.ok) return rev;
    const conflict = reqPlainNullable(obj, F_CONFLICT, () =>
      reqPlainEnum(obj, F_CONFLICT, REVISION_CONFLICT_REASONS),
    );
    if (!conflict.ok) return conflict;
    return committed.value === (conflict.value !== null)
      ? ce(E_INV, F_CONFLICT)
      : contractOk({
          ...header,
          type: "SetFilteringResponse",
          committed: committed.value,
          effectiveRevision: rev.value,
          conflictReason: conflict.value,
        });
  }
  if (msgType !== "GetSiteStatusResponse") return contractErr("invalid_enum", "type", msgType);

  const rev = decPlainRevision(obj[F_REV], F_REV);
  if (!rev.ok) return rev;
  const consent = reqPlainEnum(obj, F_CONSENT, CONSENT_STATUSES);
  if (!consent.ok) return consent;
  const globalEnabled = reqPlainBool(obj, F_GLOBAL);
  if (!globalEnabled.ok) return globalEnabled;
  const readiness = decPlainReadiness(obj[F_READY], F_READY);
  if (!readiness.ok) return readiness;
  const wait = decWait(obj[F_WAIT]);
  if (!wait.ok) return wait;
  const rawSites = reqPlainArr(obj[F_SITES], F_SITES);
  if (!rawSites.ok) return rawSites;
  const sites = mapPlain(rawSites.value, (el): ContractResult<SiteStatusEntry> => {
    const e = reqPlainObjKeys(el, F_SITES, [F_AQ, F_NEW, F_SITE, F_STATUS]);
    if (!e.ok) return e;
    const sId = reqPlainSlug(e.value, F_SITE);
    if (!sId.ok) return sId;
    const status = decPlainStatus(e.value[F_STATUS], F_STATUS);
    if (!status.ok) return status;
    const aq = reqPlainIntRange(e.value, F_AQ, 0, maxQ);
    if (!aq.ok) return aq;
    const isNew = reqPlainBool(e.value, F_NEW);
    return isNew.ok
      ? contractOk({
          siteId: sId.value,
          status: status.value,
          activeQuestions: aq.value,
          isNew: isNew.value,
        })
      : isNew;
  });
  if (!sites.ok) return sites;
  if (hasDupSiteId(sites.value)) return ce(E_INV, F_SITES);
  const importedSites = decControlImportedSites(obj[F_IMP]);
  if (!importedSites.ok) return importedSites;
  return contractOk({
    ...header,
    type: "GetSiteStatusResponse",
    effectiveRevision: rev.value,
    consentStatus: consent.value,
    globalFilteringEnabled: globalEnabled.value,
    modelReadiness: readiness.value,
    waitSettings: wait.value,
    sites: sites.value,
    importedSites: importedSites.value,
  });
}

/** Strictly decode a control-plane `NativeResponseMessage` using default R1 limits (`PERF-04`). */
export const decodeDefaultControlNativeResponseObject = (
  raw: unknown,
): ContractResult<ControlNativeResponseMessage> =>
  decodeControlObj(raw, 9, (v) => decPlainWaitDefault(v, F_WAIT));

/** Strictly decode a plain JS object into a control-plane `NativeResponseMessage` (`CON-01`, `PERF-04`). */
export const decodeControlNativeResponseObject = (
  raw: unknown,
  limits?: ContentCodecLimits,
): ContractResult<ControlNativeResponseMessage> =>
  decodeControlObj(raw, limits?.questionsMaxMacOS ?? 9, (v) => decPlainWait(v, F_WAIT, limits));
