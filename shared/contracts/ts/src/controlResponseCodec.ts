/**
 * Tree-shakable control-plane native response plain-object decoder (`GetSiteStatusResponse`,
 * `SetFilteringResponse`, `MarkSeenAck`) for `background.js` (`PERF-04`, Tasks 039 & 042).
 */

import { type ContractResult, contractErr, contractOk } from "./contractCore.js";
import type { ContentCodecLimits } from "./contentCodec.js";
import type { NativeResponseMessage } from "./messages.js";
import {
  CONSENT_STATUSES,
  DEFAULT_WAIT_LIMITS,
  REVISION_CONFLICT_REASONS,
  type SiteStatusEntry,
} from "./primitives.js";
import {
  decPlainReadiness,
  decPlainRevision,
  decPlainSiteIds,
  decPlainStatus,
  decPlainWait,
  mapPlain,
  parsePlainEnvelope,
  reqPlainArr,
  reqPlainBool,
  reqPlainEnum,
  reqPlainIntRange,
  reqPlainNullable,
  reqPlainObjKeys,
  reqPlainSlug,
} from "./plainObjectHelpers.js";

export type ControlNativeResponseMessage = Extract<
  NativeResponseMessage,
  { readonly type: "GetSiteStatusResponse" | "SetFilteringResponse" | "MarkSeenAck" }
>;

const ENVELOPE = ["requestId", "requiredCapabilities", "schemaVersion", "type"] as const;

export const CONTROL_NATIVE_RESPONSE_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> = {
  GetSiteStatusResponse: [
    ...ENVELOPE,
    "consentStatus",
    "effectiveRevision",
    "globalFilteringEnabled",
    "modelReadiness",
    "sites",
    "waitSettings",
  ],
  SetFilteringResponse: [...ENVELOPE, "committed", "conflictReason", "effectiveRevision"],
  MarkSeenAck: [...ENVELOPE, "markedSiteIds"],
};

const DEFAULT_CONTROL_LIMITS: ContentCodecLimits = {
  ...DEFAULT_WAIT_LIMITS,
  questionsMaxMacOS: 9,
};

/** Strictly decode a plain JS object into a control-plane `NativeResponseMessage` (`CON-01`, `PERF-04`). */
export function decodeControlNativeResponseObject(
  raw: unknown,
  limits: ContentCodecLimits = DEFAULT_CONTROL_LIMITS,
): ContractResult<ControlNativeResponseMessage> {
  const env = parsePlainEnvelope(raw, CONTROL_NATIVE_RESPONSE_FIELD_REGISTRY);
  if (!env.ok) return env;
  const { msgType, obj, schemaVersion, requiredCapabilities, requestId } = env.value;
  const header = { schemaVersion, requiredCapabilities, requestId };

  if (msgType === "MarkSeenAck") {
    const ids = decPlainSiteIds(obj["markedSiteIds"], "markedSiteIds");
    return ids.ok ? contractOk({ ...header, type: "MarkSeenAck", markedSiteIds: ids.value }) : ids;
  }
  if (msgType === "SetFilteringResponse") {
    const committed = reqPlainBool(obj, "committed");
    if (!committed.ok) return committed;
    const rev = decPlainRevision(obj["effectiveRevision"], "effectiveRevision");
    if (!rev.ok) return rev;
    const conflict = reqPlainNullable(obj, "conflictReason", () =>
      reqPlainEnum(obj, "conflictReason", REVISION_CONFLICT_REASONS),
    );
    if (!conflict.ok) return conflict;
    return committed.value === (conflict.value !== null)
      ? contractErr("invariant_violation", "conflictReason", "conflictReason")
      : contractOk({
          ...header,
          type: "SetFilteringResponse",
          committed: committed.value,
          effectiveRevision: rev.value,
          conflictReason: conflict.value,
        });
  }
  if (msgType !== "GetSiteStatusResponse") return contractErr("invalid_enum", "type", msgType);

  const rev = decPlainRevision(obj["effectiveRevision"], "effectiveRevision");
  if (!rev.ok) return rev;
  const consent = reqPlainEnum(obj, "consentStatus", CONSENT_STATUSES);
  if (!consent.ok) return consent;
  const globalEnabled = reqPlainBool(obj, "globalFilteringEnabled");
  if (!globalEnabled.ok) return globalEnabled;
  const readiness = decPlainReadiness(obj["modelReadiness"], "modelReadiness");
  if (!readiness.ok) return readiness;
  const wait = decPlainWait(obj["waitSettings"], "waitSettings", limits);
  if (!wait.ok) return wait;
  const rawSites = reqPlainArr(obj["sites"], "sites");
  if (!rawSites.ok) return rawSites;
  const sites = mapPlain(rawSites.value, (el): ContractResult<SiteStatusEntry> => {
    const e = reqPlainObjKeys(el, "sites", ["activeQuestions", "isNew", "siteId", "status"]);
    if (!e.ok) return e;
    const sId = reqPlainSlug(e.value, "siteId");
    if (!sId.ok) return sId;
    const status = decPlainStatus(e.value["status"], "status");
    if (!status.ok) return status;
    const aq = reqPlainIntRange(e.value, "activeQuestions", 0, limits.questionsMaxMacOS);
    if (!aq.ok) return aq;
    const isNew = reqPlainBool(e.value, "isNew");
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
  if (new Set(sites.value.map((e) => e.siteId)).size !== sites.value.length) {
    return contractErr("invariant_violation", "sites", "sites");
  }
  return contractOk({
    ...header,
    type: "GetSiteStatusResponse",
    effectiveRevision: rev.value,
    consentStatus: consent.value,
    globalFilteringEnabled: globalEnabled.value,
    modelReadiness: readiness.value,
    waitSettings: wait.value,
    sites: sites.value,
  });
}
