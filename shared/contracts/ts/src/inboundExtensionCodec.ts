/**
 * Tree-shakable inbound content->background R1 extension plain-object decoder
 * (Tasks 021, 039 & 042, CON-01, PERF-04).
 */

import { type ContractResult, contractErr, contractOk } from "./contractCore.js";
import type { ExtensionMessage } from "./messages.js";
import {
  decPlainHealth,
  parsePlainEnvelope,
  reqPlainId,
  reqPlainOrigin,
  reqPlainSlug,
} from "./plainObjectHelpers.js";

export type InboundExtensionMessage = Extract<
  ExtensionMessage,
  { readonly type: "GetPageState" | "ReportPluginHealth" | "RevealItem" | "GetRevealedItems" }
>;

const ENVELOPE = ["requestId", "requiredCapabilities", "schemaVersion", "type"] as const;

export const INBOUND_EXTENSION_MESSAGE_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> =
  {
    GetPageState: [...ENVELOPE, "origin", "pageSessionId", "siteId"],
    ReportPluginHealth: [...ENVELOPE, "health", "pageSessionId", "siteId"],
    RevealItem: [...ENVELOPE, "itemId", "origin", "pageSessionId", "siteId"],
    GetRevealedItems: [...ENVELOPE, "origin", "siteId"],
  };

/** Strictly decode a plain JS object into an inbound content->background `ExtensionMessage` (`CON-01`, `PERF-04`). */
export function decodeInboundExtensionMessageObject(
  raw: unknown,
): ContractResult<InboundExtensionMessage> {
  const env = parsePlainEnvelope(raw, INBOUND_EXTENSION_MESSAGE_FIELD_REGISTRY);
  if (!env.ok) return env;
  const { msgType, obj, schemaVersion, requiredCapabilities, requestId } = env.value;
  const header = { schemaVersion, requiredCapabilities, requestId };
  const siteId = reqPlainSlug(obj, "siteId");
  if (!siteId.ok) return siteId;
  if (msgType === "GetRevealedItems") {
    const origin = reqPlainOrigin(obj);
    return origin.ok
      ? contractOk({ ...header, type: msgType, siteId: siteId.value, origin: origin.value })
      : origin;
  }
  const pageSessionId = reqPlainId(obj, "pageSessionId");
  if (!pageSessionId.ok) return pageSessionId;
  if (msgType === "ReportPluginHealth") {
    const health = decPlainHealth(obj["health"], "health");
    return health.ok
      ? contractOk({
          ...header,
          type: msgType,
          siteId: siteId.value,
          pageSessionId: pageSessionId.value,
          health: health.value,
        })
      : health;
  }
  const origin = reqPlainOrigin(obj);
  if (!origin.ok) return origin;
  if (msgType === "GetPageState") {
    return contractOk({
      ...header,
      type: msgType,
      siteId: siteId.value,
      origin: origin.value,
      pageSessionId: pageSessionId.value,
    });
  }
  if (msgType !== "RevealItem") return contractErr("invalid_enum", "type", msgType);
  const itemId = reqPlainId(obj, "itemId");
  return itemId.ok
    ? contractOk({
        ...header,
        type: msgType,
        siteId: siteId.value,
        itemId: itemId.value,
        origin: origin.value,
        pageSessionId: pageSessionId.value,
      })
    : itemId;
}
