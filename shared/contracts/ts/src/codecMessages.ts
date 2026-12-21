/**
 * Typed R1 wire message body decoder (Task 020, CON-01).
 */

import {
  type ContractCapability,
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./errorsAndLimits.js";
import type { ContractMessage } from "./messages.js";
import {
  CONSENT_STATUSES,
  PRESENTATION_ACTIONS,
  REVISION_CONFLICT_REASONS,
  SAFARI_ACCESS_STATES,
  SITE_STATE_TRANSITIONS,
  TARGET_PLATFORMS,
  type PresentationTarget,
  type SitePluginHealth,
  type SiteSafariAccess,
  type SiteStatusEntry,
  validateIdentifier,
  validateOrigin,
  validateRegistrableDomain,
} from "./primitives.js";
import {
  type JsonObject,
  checkControlCap,
  decodeBatchItem,
  decodeBatchItemResult,
  decodeModelReadiness,
  decodePluginHealth,
  decodePresentationTarget,
  decodeRevision,
  decodeSiteIds,
  decodeSiteStatus,
  decodeToken,
  decodeWaitSettings,
  decodeWindow,
  mapResults,
  requireArray,
  requireBool,
  requireEnum,
  requireExactKeys,
  requireInt,
  requireObject,
  requireString,
} from "./codecHelpers.js";

export function decodeTypedMessage(
  msgType: string,
  obj: JsonObject,
  schemaVersion: string,
  requiredCapabilities: readonly ContractCapability[],
  rawByteCount: number,
  limits: ResolvedContractLimits,
): ContractResult<ContractMessage> {
  const reqIdRaw = requireString(obj, "requestId");
  if (!reqIdRaw.ok) return reqIdRaw;
  const reqId = validateIdentifier(reqIdRaw.value, "requestId");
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
      const timeout = requireInt(obj, "warmupTimeoutMs");
      if (!timeout.ok) return timeout;
      const cap =
        platform.value === "ios" ? limits.iosSyncWarmupCapMs : limits.loadWarmupTimeoutMsMacOS;
      if (timeout.value < 1 || timeout.value > cap) {
        return contractErr("invalid_number", "warmupTimeoutMs", "warmupTimeoutMs out of bounds.");
      }
      return contractOk(
        Object.freeze({
          ...header,
          type: "Warmup",
          token: token.value,
          expectedEffectiveRevision: rev.value,
          platform: platform.value,
          warmupTimeoutMs: timeout.value,
        }),
      );
    }
    case "WarmupResponse": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const readiness = decodeModelReadiness(obj["readiness"], "readiness");
      if (!readiness.ok) return readiness;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      return contractOk(
        Object.freeze({
          ...header,
          type: "WarmupResponse",
          token: token.value,
          readiness: readiness.value,
          effectiveRevision: rev.value,
        }),
      );
    }
    case "ItemBatch": {
      if (rawByteCount > limits.nativeBatchMaxBytes) {
        return contractErr("utf8_byte_bound_exceeded", "root", "ItemBatch exceeds byte cap.");
      }
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const siteRaw = requireString(obj, "siteId");
      if (!siteRaw.ok) return siteRaw;
      const siteId = validateIdentifier(siteRaw.value, "siteId", 64, true);
      if (!siteId.ok) return siteId;
      const domRaw = requireString(obj, "domain");
      if (!domRaw.ok) return domRaw;
      const domain = validateRegistrableDomain(domRaw.value);
      if (!domain.ok) return domain;
      const rev = decodeRevision(obj["expectedEffectiveRevision"], "expectedEffectiveRevision");
      if (!rev.ok) return rev;
      const win = decodeWindow(obj["window"], "window", limits);
      if (!win.ok) return win;
      if (
        win.value.token.instanceId !== token.value.instanceId ||
        win.value.token.counter !== token.value.counter
      ) {
        return contractErr("invariant_violation", "window", "Window token must match ItemBatch.");
      }
      const rawItems = requireArray(obj["items"], "items");
      if (!rawItems.ok) return rawItems;
      if (rawItems.value.length === 0 || rawItems.value.length > limits.nativeBatchMaxItems) {
        return contractErr("collection_bound_exceeded", "items", "Invalid ItemBatch item count.");
      }
      const items = mapResults(rawItems.value, (el) => decodeBatchItem(el, limits));
      if (!items.ok) return items;
      return contractOk(
        Object.freeze({
          ...header,
          type: "ItemBatch",
          token: token.value,
          siteId: siteId.value,
          domain: domain.value,
          expectedEffectiveRevision: rev.value,
          windowSnapshot: win.value,
          items: items.value,
        }),
      );
    }
    case "ItemBatchResponse": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const rawResults = requireArray(obj["results"], "results");
      if (!rawResults.ok) return rawResults;
      if (rawResults.value.length > limits.nativeBatchMaxItems) {
        return contractErr("collection_bound_exceeded", "results", "results exceeds max items.");
      }
      const results = mapResults(rawResults.value, (el) => decodeBatchItemResult(el, limits));
      if (!results.ok) return results;
      const rawTrans = obj["stateTransition"];
      if (rawTrans === undefined) {
        return contractErr("missing_field", "stateTransition", "Missing 'stateTransition'.");
      }
      const transitionRes =
        rawTrans.kind === "null"
          ? contractOk(null)
          : requireEnum(obj, "stateTransition", SITE_STATE_TRANSITIONS);
      if (!transitionRes.ok) return transitionRes;
      return contractOk(
        Object.freeze({
          ...header,
          type: "ItemBatchResponse",
          token: token.value,
          effectiveRevision: rev.value,
          results: results.value,
          stateTransition: transitionRes.value,
        }),
      );
    }
    case "Window": {
      const win = decodeWindow(obj["window"], "window", limits);
      if (!win.ok) return win;
      return contractOk(Object.freeze({ ...header, type: "Window", windowSnapshot: win.value }));
    }
    case "WindowAck": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const seq = requireInt(obj, "acceptedSequence");
      if (!seq.ok) return seq;
      if (seq.value < 1) {
        return contractErr("invalid_number", "acceptedSequence", "acceptedSequence must be >= 1.");
      }
      return contractOk(
        Object.freeze({
          ...header,
          type: "WindowAck",
          token: token.value,
          acceptedSequence: seq.value,
        }),
      );
    }
    case "Supersede":
    case "SupersedeAck": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      return contractOk(Object.freeze({ ...header, type: msgType, token: token.value }));
    }
    case "GetSiteStatus": {
      const cap = checkControlCap(rawByteCount, limits);
      if (!cap.ok) return cap;
      const rawAcc = requireArray(obj["safariAccess"], "safariAccess");
      if (!rawAcc.ok) return rawAcc;
      const safariAccess = mapResults(rawAcc.value, (el): ContractResult<SiteSafariAccess> => {
        const entry = requireObject(el, "safariAccess");
        if (!entry.ok) return entry;
        const keys = requireExactKeys(entry.value, ["access", "siteId"]);
        if (!keys.ok) return keys;
        const sRaw = requireString(entry.value, "siteId");
        if (!sRaw.ok) return sRaw;
        const sId = validateIdentifier(sRaw.value, "siteId", 64, true);
        if (!sId.ok) return sId;
        const acc = requireEnum(entry.value, "access", SAFARI_ACCESS_STATES);
        if (!acc.ok) return acc;
        return contractOk(Object.freeze({ siteId: sId.value, access: acc.value }));
      });
      if (!safariAccess.ok) return safariAccess;
      if (new Set(safariAccess.value.map((e) => e.siteId)).size !== safariAccess.value.length) {
        return contractErr("invariant_violation", "safariAccess", "Duplicate siteId.");
      }
      const rawHealth = requireArray(obj["pluginHealth"], "pluginHealth");
      if (!rawHealth.ok) return rawHealth;
      const pluginHealth = mapResults(rawHealth.value, (el): ContractResult<SitePluginHealth> => {
        const entry = requireObject(el, "pluginHealth");
        if (!entry.ok) return entry;
        const keys = requireExactKeys(entry.value, ["health", "siteId"]);
        if (!keys.ok) return keys;
        const sRaw = requireString(entry.value, "siteId");
        if (!sRaw.ok) return sRaw;
        const sId = validateIdentifier(sRaw.value, "siteId", 64, true);
        if (!sId.ok) return sId;
        const health = decodePluginHealth(entry.value["health"], "health");
        if (!health.ok) return health;
        return contractOk(Object.freeze({ siteId: sId.value, health: health.value }));
      });
      if (!pluginHealth.ok) return pluginHealth;
      if (new Set(pluginHealth.value.map((e) => e.siteId)).size !== pluginHealth.value.length) {
        return contractErr("invariant_violation", "pluginHealth", "Duplicate siteId.");
      }
      return contractOk(
        Object.freeze({
          ...header,
          type: "GetSiteStatus",
          safariAccess: safariAccess.value,
          pluginHealth: pluginHealth.value,
        }),
      );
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
        const entry = requireObject(el, "sites");
        if (!entry.ok) return entry;
        const keys = requireExactKeys(entry.value, [
          "activeQuestions",
          "isNew",
          "siteId",
          "status",
        ]);
        if (!keys.ok) return keys;
        const sRaw = requireString(entry.value, "siteId");
        if (!sRaw.ok) return sRaw;
        const sId = validateIdentifier(sRaw.value, "siteId", 64, true);
        if (!sId.ok) return sId;
        const status = decodeSiteStatus(entry.value["status"], "status");
        if (!status.ok) return status;
        const aq = requireInt(entry.value, "activeQuestions");
        if (!aq.ok) return aq;
        if (aq.value < 0 || aq.value > limits.questionsMaxMacOS) {
          return contractErr("invalid_number", "activeQuestions", "activeQuestions out of bounds.");
        }
        const isNew = requireBool(entry.value, "isNew");
        if (!isNew.ok) return isNew;
        return contractOk(
          Object.freeze({
            siteId: sId.value,
            status: status.value,
            activeQuestions: aq.value,
            isNew: isNew.value,
          }),
        );
      });
      if (!sites.ok) return sites;
      if (new Set(sites.value.map((e) => e.siteId)).size !== sites.value.length) {
        return contractErr("invariant_violation", "sites", "Duplicate siteId.");
      }
      return contractOk(
        Object.freeze({
          ...header,
          type: "GetSiteStatusResponse",
          effectiveRevision: rev.value,
          consentStatus: consent.value,
          globalFilteringEnabled: globalEnabled.value,
          modelReadiness: readiness.value,
          waitSettings: wait.value,
          sites: sites.value,
        }),
      );
    }
    case "SetSiteFiltering": {
      const cap = checkControlCap(rawByteCount, limits);
      if (!cap.ok) return cap;
      const sRaw = requireString(obj, "siteId");
      if (!sRaw.ok) return sRaw;
      const siteId = validateIdentifier(sRaw.value, "siteId", 64, true);
      if (!siteId.ok) return siteId;
      const enabled = requireBool(obj, "enabled");
      if (!enabled.ok) return enabled;
      const expectedRevision = requireInt(obj, "expectedRevision");
      if (!expectedRevision.ok) return expectedRevision;
      if (expectedRevision.value < 0) {
        return contractErr("invalid_number", "expectedRevision", "expectedRevision must be >= 0.");
      }
      return contractOk(
        Object.freeze({
          ...header,
          type: "SetSiteFiltering",
          siteId: siteId.value,
          enabled: enabled.value,
          expectedRevision: expectedRevision.value,
        }),
      );
    }
    case "SetFiltering": {
      const cap = checkControlCap(rawByteCount, limits);
      if (!cap.ok) return cap;
      const enabled = requireBool(obj, "enabled");
      if (!enabled.ok) return enabled;
      const expectedRevision = requireInt(obj, "expectedRevision");
      if (!expectedRevision.ok) return expectedRevision;
      if (expectedRevision.value < 0) {
        return contractErr("invalid_number", "expectedRevision", "expectedRevision must be >= 0.");
      }
      return contractOk(
        Object.freeze({
          ...header,
          type: "SetFiltering",
          enabled: enabled.value,
          expectedRevision: expectedRevision.value,
        }),
      );
    }
    case "SetFilteringResponse": {
      const committed = requireBool(obj, "committed");
      if (!committed.ok) return committed;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const rawConflict = obj["conflictReason"];
      if (rawConflict === undefined) {
        return contractErr("missing_field", "conflictReason", "Missing 'conflictReason'.");
      }
      const conflictRes =
        rawConflict.kind === "null"
          ? contractOk(null)
          : requireEnum(obj, "conflictReason", REVISION_CONFLICT_REASONS);
      if (!conflictRes.ok) return conflictRes;
      if (committed.value && conflictRes.value !== null) {
        return contractErr(
          "invariant_violation",
          "conflictReason",
          "Committed response cannot include conflictReason.",
        );
      }
      if (!committed.value && conflictRes.value === null) {
        return contractErr(
          "invariant_violation",
          "conflictReason",
          "Uncommitted response must include conflictReason.",
        );
      }
      return contractOk(
        Object.freeze({
          ...header,
          type: "SetFilteringResponse",
          committed: committed.value,
          effectiveRevision: rev.value,
          conflictReason: conflictRes.value,
        }),
      );
    }
    case "MarkSeen": {
      const cap = checkControlCap(rawByteCount, limits);
      if (!cap.ok) return cap;
      const siteIds = decodeSiteIds(obj["siteIds"], "siteIds", true);
      if (!siteIds.ok) return siteIds;
      return contractOk(Object.freeze({ ...header, type: "MarkSeen", siteIds: siteIds.value }));
    }
    case "MarkSeenAck": {
      const markedSiteIds = decodeSiteIds(obj["markedSiteIds"], "markedSiteIds", false);
      if (!markedSiteIds.ok) return markedSiteIds;
      return contractOk(
        Object.freeze({ ...header, type: "MarkSeenAck", markedSiteIds: markedSiteIds.value }),
      );
    }
    case "GetPageState": {
      const sRaw = requireString(obj, "siteId");
      if (!sRaw.ok) return sRaw;
      const siteId = validateIdentifier(sRaw.value, "siteId", 64, true);
      if (!siteId.ok) return siteId;
      const oRaw = requireString(obj, "origin");
      if (!oRaw.ok) return oRaw;
      const origin = validateOrigin(oRaw.value);
      if (!origin.ok) return origin;
      const pRaw = requireString(obj, "pageSessionId");
      if (!pRaw.ok) return pRaw;
      const pageSessionId = validateIdentifier(pRaw.value, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      return contractOk(
        Object.freeze({
          ...header,
          type: "GetPageState",
          siteId: siteId.value,
          origin: origin.value,
          pageSessionId: pageSessionId.value,
        }),
      );
    }
    case "PageStateResponse": {
      const sRaw = requireString(obj, "siteId");
      if (!sRaw.ok) return sRaw;
      const siteId = validateIdentifier(sRaw.value, "siteId", 64, true);
      if (!siteId.ok) return siteId;
      const pRaw = requireString(obj, "pageSessionId");
      if (!pRaw.ok) return pRaw;
      const pageSessionId = validateIdentifier(pRaw.value, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      const status = decodeSiteStatus(obj["status"], "status");
      if (!status.ok) return status;
      const aq = requireInt(obj, "activeQuestions");
      if (!aq.ok) return aq;
      if (aq.value < 0 || aq.value > limits.questionsMaxMacOS) {
        return contractErr("invalid_number", "activeQuestions", "activeQuestions out of bounds.");
      }
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const wait = decodeWaitSettings(obj["waitSettings"], "waitSettings", limits);
      if (!wait.ok) return wait;
      const rawTok = obj["activationToken"];
      if (rawTok === undefined) {
        return contractErr("missing_field", "activationToken", "Missing 'activationToken'.");
      }
      const tokRes =
        rawTok.kind === "null" ? contractOk(null) : decodeToken(rawTok, "activationToken");
      if (!tokRes.ok) return tokRes;
      return contractOk(
        Object.freeze({
          ...header,
          type: "PageStateResponse",
          siteId: siteId.value,
          pageSessionId: pageSessionId.value,
          status: status.value,
          activeQuestions: aq.value,
          effectiveRevision: rev.value,
          waitSettings: wait.value,
          activationToken: tokRes.value,
        }),
      );
    }
    case "Activated": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const wait = decodeWaitSettings(obj["waitSettings"], "waitSettings", limits);
      if (!wait.ok) return wait;
      return contractOk(
        Object.freeze({
          ...header,
          type: "Activated",
          token: token.value,
          effectiveRevision: rev.value,
          waitSettings: wait.value,
        }),
      );
    }
    case "SiteStateChanged": {
      const rawSite = obj["siteId"];
      if (rawSite === undefined) {
        return contractErr("missing_field", "siteId", "Missing 'siteId'.");
      }
      const siteIdRes =
        rawSite.kind === "null"
          ? contractOk(null)
          : rawSite.kind === "string"
            ? validateIdentifier(rawSite.value, "siteId", 64, true)
            : contractErr("invalid_type", "siteId", "Expected string or null for 'siteId'.");
      if (!siteIdRes.ok) return siteIdRes;
      const status = decodeSiteStatus(obj["status"], "status");
      if (!status.ok) return status;
      const aq = requireInt(obj, "activeQuestions");
      if (!aq.ok) return aq;
      if (aq.value < 0 || aq.value > limits.questionsMaxMacOS) {
        return contractErr("invalid_number", "activeQuestions", "activeQuestions out of bounds.");
      }
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const transition = requireEnum(obj, "transition", SITE_STATE_TRANSITIONS);
      if (!transition.ok) return transition;
      const wait = decodeWaitSettings(obj["waitSettings"], "waitSettings", limits);
      if (!wait.ok) return wait;
      const reSubmit = requireBool(obj, "reSubmitVisibleItems");
      if (!reSubmit.ok) return reSubmit;
      const expectedResubmit =
        transition.value === "reEvaluateCached" || transition.value === "reClassify";
      if (reSubmit.value !== expectedResubmit) {
        return contractErr(
          "invariant_violation",
          "reSubmitVisibleItems",
          "reSubmitVisibleItems must be true iff transition is reEvaluateCached or reClassify.",
        );
      }
      return contractOk(
        Object.freeze({
          ...header,
          type: "SiteStateChanged",
          siteId: siteIdRes.value,
          status: status.value,
          activeQuestions: aq.value,
          effectiveRevision: rev.value,
          transition: transition.value,
          waitSettings: wait.value,
          reSubmitVisibleItems: reSubmit.value,
        }),
      );
    }
    case "ReportPluginHealth": {
      const sRaw = requireString(obj, "siteId");
      if (!sRaw.ok) return sRaw;
      const siteId = validateIdentifier(sRaw.value, "siteId", 64, true);
      if (!siteId.ok) return siteId;
      const pRaw = requireString(obj, "pageSessionId");
      if (!pRaw.ok) return pRaw;
      const pageSessionId = validateIdentifier(pRaw.value, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      const health = decodePluginHealth(obj["health"], "health");
      if (!health.ok) return health;
      return contractOk(
        Object.freeze({
          ...header,
          type: "ReportPluginHealth",
          siteId: siteId.value,
          pageSessionId: pageSessionId.value,
          health: health.value,
        }),
      );
    }
    case "RevealItem": {
      const sRaw = requireString(obj, "siteId");
      if (!sRaw.ok) return sRaw;
      const siteId = validateIdentifier(sRaw.value, "siteId", 64, true);
      if (!siteId.ok) return siteId;
      const iRaw = requireString(obj, "itemId");
      if (!iRaw.ok) return iRaw;
      const itemId = validateIdentifier(iRaw.value, "itemId");
      if (!itemId.ok) return itemId;
      const oRaw = requireString(obj, "origin");
      if (!oRaw.ok) return oRaw;
      const origin = validateOrigin(oRaw.value);
      if (!origin.ok) return origin;
      const pRaw = requireString(obj, "pageSessionId");
      if (!pRaw.ok) return pRaw;
      const pageSessionId = validateIdentifier(pRaw.value, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      return contractOk(
        Object.freeze({
          ...header,
          type: "RevealItem",
          siteId: siteId.value,
          itemId: itemId.value,
          origin: origin.value,
          pageSessionId: pageSessionId.value,
        }),
      );
    }
    case "GetRevealedItems": {
      const sRaw = requireString(obj, "siteId");
      if (!sRaw.ok) return sRaw;
      const siteId = validateIdentifier(sRaw.value, "siteId", 64, true);
      if (!siteId.ok) return siteId;
      const oRaw = requireString(obj, "origin");
      if (!oRaw.ok) return oRaw;
      const origin = validateOrigin(oRaw.value);
      if (!origin.ok) return origin;
      return contractOk(
        Object.freeze({
          ...header,
          type: "GetRevealedItems",
          siteId: siteId.value,
          origin: origin.value,
        }),
      );
    }
    case "RevealedItemsResponse": {
      const sRaw = requireString(obj, "siteId");
      if (!sRaw.ok) return sRaw;
      const siteId = validateIdentifier(sRaw.value, "siteId", 64, true);
      if (!siteId.ok) return siteId;
      const oRaw = requireString(obj, "origin");
      if (!oRaw.ok) return oRaw;
      const origin = validateOrigin(oRaw.value);
      if (!origin.ok) return origin;
      const rawIds = requireArray(obj["itemIds"], "itemIds");
      if (!rawIds.ok) return rawIds;
      if (rawIds.value.length > limits.revealLruMaxEntries) {
        return contractErr(
          "collection_bound_exceeded",
          "itemIds",
          "itemIds exceeds reveal LRU cap.",
        );
      }
      const itemIds = mapResults(rawIds.value, (el) =>
        el.kind === "string"
          ? validateIdentifier(el.value, "itemId")
          : contractErr("invalid_type", "itemIds", "Expected string itemId."),
      );
      if (!itemIds.ok) return itemIds;
      return contractOk(
        Object.freeze({
          ...header,
          type: "RevealedItemsResponse",
          siteId: siteId.value,
          origin: origin.value,
          itemIds: itemIds.value,
        }),
      );
    }
    case "PresentationCommand": {
      const action = requireEnum(obj, "action", PRESENTATION_ACTIONS);
      if (!action.ok) return action;
      const pRaw = requireString(obj, "pageSessionId");
      if (!pRaw.ok) return pRaw;
      const pageSessionId = validateIdentifier(pRaw.value, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      const token = decodeToken(obj["activationToken"], "activationToken");
      if (!token.ok) return token;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const gen = requireInt(obj, "requestGeneration");
      if (!gen.ok) return gen;
      if (gen.value < 1) {
        return contractErr(
          "invalid_number",
          "requestGeneration",
          "requestGeneration must be >= 1.",
        );
      }
      const rawTarget = obj["target"];
      if (rawTarget === undefined) {
        return contractErr("missing_field", "target", "Missing 'target'.");
      }
      const targetRes: ContractResult<PresentationTarget | null> =
        rawTarget.kind === "null" ? contractOk(null) : decodePresentationTarget(rawTarget);
      if (!targetRes.ok) return targetRes;
      if (
        action.value === "dim" &&
        (targetRes.value === null ||
          targetRes.value.coveringFilterId === null ||
          targetRes.value.coveringQuestionId === null)
      ) {
        return contractErr(
          "invariant_violation",
          "target",
          "dim requires target with coveringFilterId and coveringQuestionId.",
        );
      }
      if (action.value === "clearDim" && targetRes.value === null) {
        return contractErr("invariant_violation", "target", "clearDim requires a target.");
      }
      if (action.value === "revealAll" && targetRes.value !== null) {
        return contractErr("invariant_violation", "target", "revealAll forbids per-item target.");
      }
      return contractOk(
        Object.freeze({
          ...header,
          type: "PresentationCommand",
          action: action.value,
          pageSessionId: pageSessionId.value,
          activationToken: token.value,
          effectiveRevision: rev.value,
          requestGeneration: gen.value,
          target: targetRes.value,
        }),
      );
    }
    default:
      return contractErr("invalid_enum", "type", `Unknown R1 message type '${msgType}'.`);
  }
}
