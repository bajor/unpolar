/**
 * Typed R1 JS<->Native request and response body decoders (Tasks 020 & 021, CON-01).
 */

import {
  type ContractCapability,
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./errorsAndLimits.js";
import type { NativeRequestMessage, NativeResponseMessage } from "./messages.js";
import {
  CONSENT_STATUSES,
  REVISION_CONFLICT_REASONS,
  SAFARI_ACCESS_STATES,
  SITE_STATE_TRANSITIONS,
  TARGET_PLATFORMS,
  type SitePluginHealth,
  type SiteSafariAccess,
  type SiteStatusEntry,
} from "./primitives.js";
import {
  type JsonObject,
  decodeImportedSiteWireEntry,
  decodePluginHealth,
  decodeRevision,
  decodeSiteStatus,
  decodeToken,
  decodeWaitSettings,
  mapResults,
  requireArray,
  requireBool,
  requireDomainField,
  requireEnum,
  requireIdField,
  requireIntRange,
  requireNullable,
  requireObjectWithKeys,
  requireSlugField,
} from "./codecHelpers.js";
import {
  checkControlCap,
  decodeBatchItem,
  decodeBatchItemResult,
  decodeModelReadiness,
  decodeSiteIds,
  decodeWindow,
} from "./codecNativeHelpers.js";

function hasDuplicateSiteId(items: readonly { readonly siteId: string }[]): boolean {
  return new Set(items.map((e) => e.siteId)).size !== items.length;
}

const MAX_PREFETCH_DELTA = 2147483647;

function decodeOptionalPrefetchedDelta(obj: JsonObject): ContractResult<number> {
  const raw = obj["prefetchedEnteredViewportDelta"];
  if (raw === undefined) return contractOk(0);
  return requireIntRange(obj, "prefetchedEnteredViewportDelta", 0, MAX_PREFETCH_DELTA);
}

export function decodeNativeRequestBody(
  msgType: string,
  obj: JsonObject,
  schemaVersion: string,
  requiredCapabilities: readonly ContractCapability[],
  rawByteCount: number,
  limits: ResolvedContractLimits,
): ContractResult<NativeRequestMessage> {
  const reqId = requireIdField(obj, "requestId");
  if (!reqId.ok) return reqId;
  const header = { schemaVersion, requiredCapabilities, requestId: reqId.value };

  switch (msgType) {
    case "Warmup": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const rev = decodeRevision(obj["expectedEffectiveRevision"], "expectedEffectiveRevision");
      if (!rev.ok) return rev;
      const platform = requireEnum(obj, "platform", TARGET_PLATFORMS);
      if (!platform.ok) return platform;
      const cap =
        platform.value === "ios" ? limits.iosSyncWarmupCapMs : limits.loadWarmupTimeoutMsMacOS;
      const timeout = requireIntRange(obj, "warmupTimeoutMs", 1, cap);
      if (!timeout.ok) return timeout;
      return contractOk({
        ...header,
        type: "Warmup",
        token: token.value,
        expectedEffectiveRevision: rev.value,
        platform: platform.value,
        warmupTimeoutMs: timeout.value,
      });
    }
    case "ItemBatch": {
      if (rawByteCount > limits.nativeBatchMaxBytes) {
        return contractErr("utf8_byte_bound_exceeded", "root", "native_batch_max_bytes");
      }
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const domain = requireDomainField(obj);
      if (!domain.ok) return domain;
      const rev = decodeRevision(obj["expectedEffectiveRevision"], "expectedEffectiveRevision");
      if (!rev.ok) return rev;
      const win = decodeWindow(obj["window"], "window", limits);
      if (!win.ok) return win;
      if (
        win.value.token.instanceId !== token.value.instanceId ||
        win.value.token.counter !== token.value.counter
      ) {
        return contractErr("invariant_violation", "window", "window");
      }
      const rawItems = requireArray(obj["items"], "items");
      if (!rawItems.ok) return rawItems;
      if (rawItems.value.length === 0 || rawItems.value.length > limits.nativeBatchMaxItems) {
        return contractErr("collection_bound_exceeded", "items", "items");
      }
      const items = mapResults(rawItems.value, (el) => decodeBatchItem(el, limits));
      if (!items.ok) return items;
      const delta = decodeOptionalPrefetchedDelta(obj);
      if (!delta.ok) return delta;
      return contractOk({
        ...header,
        type: "ItemBatch",
        token: token.value,
        siteId: siteId.value,
        domain: domain.value,
        expectedEffectiveRevision: rev.value,
        windowSnapshot: win.value,
        items: items.value,
        ...(delta.value > 0 ? { prefetchedEnteredViewportDelta: delta.value } : {}),
      });
    }
    case "Window": {
      const win = decodeWindow(obj["window"], "window", limits);
      if (!win.ok) return win;
      const delta = decodeOptionalPrefetchedDelta(obj);
      if (!delta.ok) return delta;
      return contractOk({
        ...header,
        type: "Window",
        windowSnapshot: win.value,
        ...(delta.value > 0 ? { prefetchedEnteredViewportDelta: delta.value } : {}),
      });
    }
    case "Supersede": {
      const token = decodeToken(obj["token"], "token");
      return token.ok ? contractOk({ ...header, type: "Supersede", token: token.value }) : token;
    }
    case "GetSiteStatus": {
      const cap = checkControlCap(rawByteCount, limits);
      if (!cap.ok) return cap;
      const rawAcc = requireArray(obj["safariAccess"], "safariAccess");
      if (!rawAcc.ok) return rawAcc;
      const safariAccess = mapResults(rawAcc.value, (el): ContractResult<SiteSafariAccess> => {
        const entry = requireObjectWithKeys(el, "safariAccess", ["access", "siteId"]);
        if (!entry.ok) return entry;
        const sId = requireSlugField(entry.value, "siteId");
        if (!sId.ok) return sId;
        const acc = requireEnum(entry.value, "access", SAFARI_ACCESS_STATES);
        return acc.ok ? contractOk({ siteId: sId.value, access: acc.value }) : acc;
      });
      if (!safariAccess.ok) return safariAccess;
      if (hasDuplicateSiteId(safariAccess.value)) {
        return contractErr("invariant_violation", "safariAccess", "safariAccess");
      }
      const rawHealth = requireArray(obj["pluginHealth"], "pluginHealth");
      if (!rawHealth.ok) return rawHealth;
      const pluginHealth = mapResults(rawHealth.value, (el): ContractResult<SitePluginHealth> => {
        const entry = requireObjectWithKeys(el, "pluginHealth", ["health", "siteId"]);
        if (!entry.ok) return entry;
        const sId = requireSlugField(entry.value, "siteId");
        if (!sId.ok) return sId;
        const health = decodePluginHealth(entry.value["health"], "health");
        return health.ok ? contractOk({ siteId: sId.value, health: health.value }) : health;
      });
      if (!pluginHealth.ok) return pluginHealth;
      if (hasDuplicateSiteId(pluginHealth.value)) {
        return contractErr("invariant_violation", "pluginHealth", "pluginHealth");
      }
      return contractOk({
        ...header,
        type: "GetSiteStatus",
        safariAccess: safariAccess.value,
        pluginHealth: pluginHealth.value,
      });
    }
    case "SetSiteFiltering": {
      const cap = checkControlCap(rawByteCount, limits);
      if (!cap.ok) return cap;
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const enabled = requireBool(obj, "enabled");
      if (!enabled.ok) return enabled;
      const expectedRevision = requireIntRange(obj, "expectedRevision", 0);
      if (!expectedRevision.ok) return expectedRevision;
      return contractOk({
        ...header,
        type: "SetSiteFiltering",
        siteId: siteId.value,
        enabled: enabled.value,
        expectedRevision: expectedRevision.value,
      });
    }
    case "SetFiltering": {
      const cap = checkControlCap(rawByteCount, limits);
      if (!cap.ok) return cap;
      const enabled = requireBool(obj, "enabled");
      if (!enabled.ok) return enabled;
      const expectedRevision = requireIntRange(obj, "expectedRevision", 0);
      if (!expectedRevision.ok) return expectedRevision;
      return contractOk({
        ...header,
        type: "SetFiltering",
        enabled: enabled.value,
        expectedRevision: expectedRevision.value,
      });
    }
    case "MarkSeen": {
      const cap = checkControlCap(rawByteCount, limits);
      if (!cap.ok) return cap;
      const siteIds = decodeSiteIds(obj["siteIds"], "siteIds", true);
      return siteIds.ok
        ? contractOk({ ...header, type: "MarkSeen", siteIds: siteIds.value })
        : siteIds;
    }
    default:
      return contractErr("invalid_enum", "type", msgType);
  }
}

export function decodeNativeResponseBody(
  msgType: string,
  obj: JsonObject,
  schemaVersion: string,
  requiredCapabilities: readonly ContractCapability[],
  limits: ResolvedContractLimits,
): ContractResult<NativeResponseMessage> {
  const reqId = requireIdField(obj, "requestId");
  if (!reqId.ok) return reqId;
  const header = { schemaVersion, requiredCapabilities, requestId: reqId.value };

  switch (msgType) {
    case "WarmupResponse": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const readiness = decodeModelReadiness(obj["readiness"], "readiness");
      if (!readiness.ok) return readiness;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      return rev.ok
        ? contractOk({
            ...header,
            type: "WarmupResponse",
            token: token.value,
            readiness: readiness.value,
            effectiveRevision: rev.value,
          })
        : rev;
    }
    case "ItemBatchResponse": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const rawResults = requireArray(obj["results"], "results");
      if (!rawResults.ok) return rawResults;
      if (rawResults.value.length > limits.nativeBatchMaxItems) {
        return contractErr("collection_bound_exceeded", "results", "results");
      }
      const results = mapResults(rawResults.value, (el) => decodeBatchItemResult(el, limits));
      if (!results.ok) return results;
      const transitionRes = requireNullable(obj, "stateTransition", () =>
        requireEnum(obj, "stateTransition", SITE_STATE_TRANSITIONS),
      );
      if (!transitionRes.ok) return transitionRes;
      return contractOk({
        ...header,
        type: "ItemBatchResponse",
        token: token.value,
        effectiveRevision: rev.value,
        results: results.value,
        stateTransition: transitionRes.value,
      });
    }
    case "WindowAck": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const seq = requireIntRange(obj, "acceptedSequence", 1);
      return seq.ok
        ? contractOk({
            ...header,
            type: "WindowAck",
            token: token.value,
            acceptedSequence: seq.value,
          })
        : seq;
    }
    case "SupersedeAck": {
      const token = decodeToken(obj["token"], "token");
      return token.ok ? contractOk({ ...header, type: "SupersedeAck", token: token.value }) : token;
    }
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
        const e = requireObjectWithKeys(el, "sites", [
          "activeQuestions",
          "isNew",
          "siteId",
          "status",
        ]);
        if (!e.ok) return e;
        const sId = requireSlugField(e.value, "siteId");
        if (!sId.ok) return sId;
        const status = decodeSiteStatus(e.value["status"], "status");
        if (!status.ok) return status;
        const aq = requireIntRange(e.value, "activeQuestions", 0, limits.questionsMaxMacOS);
        if (!aq.ok) return aq;
        const isNew = requireBool(e.value, "isNew");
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
      const rawImported = requireArray(obj["importedSites"], "importedSites");
      if (!rawImported.ok) return rawImported;
      if (rawImported.value.length > 32) {
        return contractErr("collection_bound_exceeded", "importedSites", "importedSites");
      }
      const importedSites = mapResults(rawImported.value, decodeImportedSiteWireEntry);
      if (!importedSites.ok) return importedSites;
      if (hasDuplicateSiteId(importedSites.value)) {
        return contractErr("invariant_violation", "importedSites", "importedSites");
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
        importedSites: importedSites.value,
      });
    }
    case "SetFilteringResponse": {
      const committed = requireBool(obj, "committed");
      if (!committed.ok) return committed;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const conflict = requireNullable(obj, "conflictReason", () =>
        requireEnum(obj, "conflictReason", REVISION_CONFLICT_REASONS),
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
    case "MarkSeenAck": {
      const ids = decodeSiteIds(obj["markedSiteIds"], "markedSiteIds", false);
      return ids.ok
        ? contractOk({ ...header, type: "MarkSeenAck", markedSiteIds: ids.value })
        : ids;
    }
    default:
      return contractErr("invalid_enum", "type", msgType);
  }
}
