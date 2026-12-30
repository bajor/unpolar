/**
 * Typed R1 JS<->JS ExtensionMessage body decoder (Tasks 020 & 021, CON-01).
 */

import {
  type ContractCapability,
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./errorsAndLimits.js";
import type { ExtensionMessage } from "./messages.js";
import {
  PRESENTATION_ACTIONS,
  SITE_STATE_TRANSITIONS,
  validateIdentifier,
  validateSiteId,
} from "./primitives.js";
import {
  type JsonObject,
  decodePluginHealth,
  decodePresentationTarget,
  decodeRevision,
  decodeSiteStatus,
  decodeToken,
  decodeWaitSettings,
  mapResults,
  requireArray,
  requireBool,
  requireEnum,
  requireIdField,
  requireIntRange,
  requireNullable,
  requireOriginField,
  requireSlugField,
} from "./codecHelpers.js";

export function decodeExtensionMessageBody(
  msgType: string,
  obj: JsonObject,
  schemaVersion: string,
  requiredCapabilities: readonly ContractCapability[],
  limits: ResolvedContractLimits,
): ContractResult<ExtensionMessage> {
  const reqId = requireIdField(obj, "requestId");
  if (!reqId.ok) return reqId;
  const header = { schemaVersion, requiredCapabilities, requestId: reqId.value };

  switch (msgType) {
    case "GetPageState": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const origin = requireOriginField(obj);
      if (!origin.ok) return origin;
      const pageSessionId = requireIdField(obj, "pageSessionId");
      return pageSessionId.ok
        ? contractOk({
            ...header,
            type: "GetPageState",
            siteId: siteId.value,
            origin: origin.value,
            pageSessionId: pageSessionId.value,
          })
        : pageSessionId;
    }
    case "ReportPluginHealth": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const pageSessionId = requireIdField(obj, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      const health = decodePluginHealth(obj["health"], "health");
      return health.ok
        ? contractOk({
            ...header,
            type: "ReportPluginHealth",
            siteId: siteId.value,
            pageSessionId: pageSessionId.value,
            health: health.value,
          })
        : health;
    }
    case "RevealItem": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const itemId = requireIdField(obj, "itemId");
      if (!itemId.ok) return itemId;
      const origin = requireOriginField(obj);
      if (!origin.ok) return origin;
      const pageSessionId = requireIdField(obj, "pageSessionId");
      return pageSessionId.ok
        ? contractOk({
            ...header,
            type: "RevealItem",
            siteId: siteId.value,
            itemId: itemId.value,
            origin: origin.value,
            pageSessionId: pageSessionId.value,
          })
        : pageSessionId;
    }
    case "GetRevealedItems": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const origin = requireOriginField(obj);
      return origin.ok
        ? contractOk({
            ...header,
            type: "GetRevealedItems",
            siteId: siteId.value,
            origin: origin.value,
          })
        : origin;
    }
    case "PageStateResponse": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const pageSessionId = requireIdField(obj, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      const status = decodeSiteStatus(obj["status"], "status");
      if (!status.ok) return status;
      const aq = requireIntRange(obj, "activeQuestions", 0, limits.questionsMaxMacOS);
      if (!aq.ok) return aq;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const wait = decodeWaitSettings(obj["waitSettings"], "waitSettings", limits);
      if (!wait.ok) return wait;
      const tokRes = requireNullable(obj, "activationToken", (v) =>
        decodeToken(v, "activationToken"),
      );
      return tokRes.ok
        ? contractOk({
            ...header,
            type: "PageStateResponse",
            siteId: siteId.value,
            pageSessionId: pageSessionId.value,
            status: status.value,
            activeQuestions: aq.value,
            effectiveRevision: rev.value,
            waitSettings: wait.value,
            activationToken: tokRes.value,
          })
        : tokRes;
    }
    case "Activated": {
      const token = decodeToken(obj["token"], "token");
      if (!token.ok) return token;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const wait = decodeWaitSettings(obj["waitSettings"], "waitSettings", limits);
      if (!wait.ok) return wait;
      return contractOk({
        ...header,
        type: "Activated",
        token: token.value,
        effectiveRevision: rev.value,
        waitSettings: wait.value,
      });
    }
    case "SiteStateChanged": {
      const siteIdRes = requireNullable(obj, "siteId", (v) =>
        v.kind === "string"
          ? validateSiteId(v.value, "siteId")
          : contractErr("invalid_type", "siteId", "siteId"),
      );
      if (!siteIdRes.ok) return siteIdRes;
      const status = decodeSiteStatus(obj["status"], "status");
      if (!status.ok) return status;
      const aq = requireIntRange(obj, "activeQuestions", 0, limits.questionsMaxMacOS);
      if (!aq.ok) return aq;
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
        return contractErr("invariant_violation", "reSubmitVisibleItems", "reSubmitVisibleItems");
      }
      return contractOk({
        ...header,
        type: "SiteStateChanged",
        siteId: siteIdRes.value,
        status: status.value,
        activeQuestions: aq.value,
        effectiveRevision: rev.value,
        transition: transition.value,
        waitSettings: wait.value,
        reSubmitVisibleItems: reSubmit.value,
      });
    }
    case "RevealedItemsResponse": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const origin = requireOriginField(obj);
      if (!origin.ok) return origin;
      const rawIds = requireArray(obj["itemIds"], "itemIds");
      if (!rawIds.ok) return rawIds;
      if (rawIds.value.length > limits.revealLruMaxEntries) {
        return contractErr("collection_bound_exceeded", "itemIds", "itemIds");
      }
      const itemIds = mapResults(rawIds.value, (el) =>
        el.kind === "string"
          ? validateIdentifier(el.value, "itemId")
          : contractErr("invalid_type", "itemIds", "itemIds"),
      );
      if (!itemIds.ok) return itemIds;
      return contractOk({
        ...header,
        type: "RevealedItemsResponse",
        siteId: siteId.value,
        origin: origin.value,
        itemIds: itemIds.value,
      });
    }
    case "PresentationCommand": {
      const action = requireEnum(obj, "action", PRESENTATION_ACTIONS);
      if (!action.ok) return action;
      const pageSessionId = requireIdField(obj, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      const token = decodeToken(obj["activationToken"], "activationToken");
      if (!token.ok) return token;
      const rev = decodeRevision(obj["effectiveRevision"], "effectiveRevision");
      if (!rev.ok) return rev;
      const gen = requireIntRange(obj, "requestGeneration", 1);
      if (!gen.ok) return gen;
      const targetRes = requireNullable(obj, "target", decodePresentationTarget);
      if (!targetRes.ok) return targetRes;
      if (
        (action.value === "dim" &&
          (targetRes.value === null ||
            targetRes.value.coveringFilterId === null ||
            targetRes.value.coveringQuestionId === null)) ||
        (action.value === "clearDim" && targetRes.value === null) ||
        (action.value === "revealAll" && targetRes.value !== null)
      ) {
        return contractErr("invariant_violation", "target", "target");
      }
      return contractOk({
        ...header,
        type: "PresentationCommand",
        action: action.value,
        pageSessionId: pageSessionId.value,
        activationToken: token.value,
        effectiveRevision: rev.value,
        requestGeneration: gen.value,
        target: targetRes.value,
      });
    }
    default:
      return contractErr("invalid_enum", "type", msgType);
  }
}
