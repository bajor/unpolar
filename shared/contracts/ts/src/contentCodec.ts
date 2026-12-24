/**
 * Lightweight tree-shakable content-script inbound decoder for `PageStateResponse` and
 * `RevealedItemsResponse` (Task 021, CON-01, PERF-04).
 */

import {
  FIXTURE_CONTRACT_LIMITS,
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./contractCore.js";
import type { ExtensionMessage } from "./messages.js";
import {
  decodeRevision,
  decodeSiteStatus,
  decodeToken,
  decodeWaitSettings,
  requireIdField,
  requireIntRange,
  requireNullable,
  requireSlugField,
} from "./codecHelpers.js";
import { parseObjectEnvelopeWithRegistry } from "./objectEnvelope.js";

const PAGE_STATE_RESPONSE_REGISTRY: Readonly<Record<string, readonly string[]>> = {
  PageStateResponse: [
    "activationToken",
    "activeQuestions",
    "effectiveRevision",
    "pageSessionId",
    "requestId",
    "requiredCapabilities",
    "schemaVersion",
    "siteId",
    "status",
    "type",
    "waitSettings",
  ],
};

/** Strictly decode a plain JS object into a `PageStateResponse` (`CON-01`, `PERF-04`). */
export function decodePageStateResponseObject(
  raw: unknown,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<Extract<ExtensionMessage, { readonly type: "PageStateResponse" }>> {
  const env = parseObjectEnvelopeWithRegistry(raw, PAGE_STATE_RESPONSE_REGISTRY);
  if (!env.ok) return env;
  const { obj, schemaVersion, requiredCapabilities } = env.value;
  const reqId = requireIdField(obj, "requestId");
  if (!reqId.ok) return reqId;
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
  const tokRes = requireNullable(obj, "activationToken", (v) => decodeToken(v, "activationToken"));
  if (!tokRes.ok) return tokRes;
  if (env.value.msgType !== "PageStateResponse") {
    return contractErr("invalid_enum", "type", env.value.msgType);
  }
  return contractOk({
    schemaVersion,
    requiredCapabilities,
    requestId: reqId.value,
    type: "PageStateResponse",
    siteId: siteId.value,
    pageSessionId: pageSessionId.value,
    status: status.value,
    activeQuestions: aq.value,
    effectiveRevision: rev.value,
    waitSettings: wait.value,
    activationToken: tokRes.value,
  });
}
