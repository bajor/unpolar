/**
 * Tree-shakable control-plane native response decoder (`GetSiteStatusResponse`, `SetFilteringResponse`,
 * `MarkSeenAck`) shared between full `CON-01` codecs and `background.js` (`PERF-04`, Task 039).
 */

import {
  FIXTURE_CONTRACT_LIMITS,
  type ContractCapability,
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./contractCore.js";
import type { NativeResponseMessage } from "./messages.js";
import { CONSENT_STATUSES, REVISION_CONFLICT_REASONS, type SiteStatusEntry } from "./primitives.js";
import {
  type JsonObject,
  decodeRevision,
  decodeSiteStatus,
  decodeWaitSettings,
  mapResults,
  requireArray,
  requireBool,
  requireEnum,
  requireIdField,
  requireIntRange,
  requireNullable,
  requireObjectWithKeys,
  requireSlugField,
} from "./codecHelpers.js";
import { decodeModelReadiness, decodeSiteIds } from "./codecNativeHelpers.js";
import { parseObjectEnvelopeWithRegistry } from "./objectEnvelope.js";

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

function hasDuplicateSiteId(items: readonly { readonly siteId: string }[]): boolean {
  return new Set(items.map((e) => e.siteId)).size !== items.length;
}

/** Decode validated control-plane native response fields shared with `codecNativeMessages.ts`. */
export function decodeControlNativeResponseBody(
  msgType: string,
  obj: JsonObject,
  schemaVersion: string,
  requiredCapabilities: readonly ContractCapability[],
  requestId: string,
  limits: ResolvedContractLimits,
): ContractResult<ControlNativeResponseMessage> {
  const header = { schemaVersion, requiredCapabilities, requestId };
  switch (msgType) {
    case "GetSiteStatusResponse": {
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const consent = requireEnum(obj, "consentStatus", CONSENT_STATUSES);
      if (!consent.ok) return consent;
      const globalEnabled = requireBool(obj, "globalFilteringEnabled");
      if (!globalEnabled.ok) return globalEnabled;
      const readiness = decodeModelReadiness(obj["modelReadiness"], "modelReadiness");
      if (!readiness.ok) return readiness;
      const wait = decodeWaitSettings(obj["waitSettings"], "waitSettings", limits);
      if (!wait.ok) return wait;
      const rawSites = requireArray(obj["sites"], "sites");
      if (!rawSites.ok) return rawSites;
      const sites = mapResults(rawSites.value, (el): ContractResult<SiteStatusEntry> => {
        const entry = requireObjectWithKeys(el, "sites", [
          "activeQuestions",
          "isNew",
          "siteId",
          "status",
        ]);
        if (!entry.ok) return entry;
        const sId = requireSlugField(entry.value, "siteId");
        if (!sId.ok) return sId;
        const status = decodeSiteStatus(entry.value["status"], "status");
        if (!status.ok) return status;
        const aq = requireIntRange(entry.value, "activeQuestions", 0, limits.questionsMaxMacOS);
        if (!aq.ok) return aq;
        const isNew = requireBool(entry.value, "isNew");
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
      if (hasDuplicateSiteId(sites.value)) {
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
    case "SetFilteringResponse": {
      const committed = requireBool(obj, "committed");
      if (!committed.ok) return committed;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const conflictRes = requireNullable(obj, "conflictReason", () =>
        requireEnum(obj, "conflictReason", REVISION_CONFLICT_REASONS),
      );
      if (!conflictRes.ok) return conflictRes;
      if (committed.value === (conflictRes.value !== null)) {
        return contractErr("invariant_violation", "conflictReason", "conflictReason");
      }
      return contractOk({
        ...header,
        type: "SetFilteringResponse",
        committed: committed.value,
        effectiveRevision: rev.value,
        conflictReason: conflictRes.value,
      });
    }
    case "MarkSeenAck": {
      const markedSiteIds = decodeSiteIds(obj["markedSiteIds"], "markedSiteIds", false);
      return markedSiteIds.ok
        ? contractOk({ ...header, type: "MarkSeenAck", markedSiteIds: markedSiteIds.value })
        : markedSiteIds;
    }
    default:
      return contractErr("invalid_enum", "type", msgType);
  }
}

/** Strictly decode a plain JS object into a control-plane `NativeResponseMessage` (`CON-01`, `PERF-04`). */
export function decodeControlNativeResponseObject(
  raw: unknown,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<ControlNativeResponseMessage> {
  const env = parseObjectEnvelopeWithRegistry(raw, CONTROL_NATIVE_RESPONSE_FIELD_REGISTRY);
  if (!env.ok) return env;
  const reqId = requireIdField(env.value.obj, "requestId");
  if (!reqId.ok) return reqId;
  return decodeControlNativeResponseBody(
    env.value.msgType,
    env.value.obj,
    env.value.schemaVersion,
    env.value.requiredCapabilities,
    reqId.value,
    limits,
  );
}
