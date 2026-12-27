/**
 * Tree-shakable inbound content->background R1 extension message decoder (Tasks 021 & 039, CON-01, PERF-04).
 * Shared by both the full `ExtensionMessage` codec and `background.js` so background never bundles
 * outbound-only extension message decoders (`PresentationCommand`, `SiteStateChanged`, etc.).
 */

import {
  type ContractCapability,
  type ContractResult,
  contractErr,
  contractOk,
} from "./contractCore.js";
import type { ExtensionMessage } from "./messages.js";
import {
  type JsonObject,
  decodePluginHealth,
  requireIdField,
  requireOriginField,
  requireSlugField,
} from "./codecHelpers.js";
import { parseObjectEnvelopeWithRegistry } from "./objectEnvelope.js";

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

/** Decode validated inbound content->background extension message fields. */
export function decodeInboundExtensionMessageBody(
  msgType: string,
  obj: JsonObject,
  schemaVersion: string,
  requiredCapabilities: readonly ContractCapability[],
  requestId: string,
): ContractResult<InboundExtensionMessage> {
  const header = { schemaVersion, requiredCapabilities, requestId };
  switch (msgType) {
    case "GetPageState": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const origin = requireOriginField(obj);
      if (!origin.ok) return origin;
      const pageSessionId = requireIdField(obj, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      return contractOk({
        ...header,
        type: "GetPageState",
        siteId: siteId.value,
        origin: origin.value,
        pageSessionId: pageSessionId.value,
      });
    }
    case "ReportPluginHealth": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const pageSessionId = requireIdField(obj, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      const health = decodePluginHealth(obj["health"], "health");
      if (!health.ok) return health;
      return contractOk({
        ...header,
        type: "ReportPluginHealth",
        siteId: siteId.value,
        pageSessionId: pageSessionId.value,
        health: health.value,
      });
    }
    case "RevealItem": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const itemId = requireIdField(obj, "itemId");
      if (!itemId.ok) return itemId;
      const origin = requireOriginField(obj);
      if (!origin.ok) return origin;
      const pageSessionId = requireIdField(obj, "pageSessionId");
      if (!pageSessionId.ok) return pageSessionId;
      return contractOk({
        ...header,
        type: "RevealItem",
        siteId: siteId.value,
        itemId: itemId.value,
        origin: origin.value,
        pageSessionId: pageSessionId.value,
      });
    }
    case "GetRevealedItems": {
      const siteId = requireSlugField(obj, "siteId");
      if (!siteId.ok) return siteId;
      const origin = requireOriginField(obj);
      if (!origin.ok) return origin;
      return contractOk({
        ...header,
        type: "GetRevealedItems",
        siteId: siteId.value,
        origin: origin.value,
      });
    }
    default:
      return contractErr("invalid_enum", "type", msgType);
  }
}

/** Strictly decode a plain JS object into an inbound content->background `ExtensionMessage` (`CON-01`, `PERF-04`). */
export function decodeInboundExtensionMessageObject(
  raw: unknown,
): ContractResult<InboundExtensionMessage> {
  const env = parseObjectEnvelopeWithRegistry(raw, INBOUND_EXTENSION_MESSAGE_FIELD_REGISTRY);
  if (!env.ok) return env;
  const reqId = requireIdField(env.value.obj, "requestId");
  if (!reqId.ok) return reqId;
  return decodeInboundExtensionMessageBody(
    env.value.msgType,
    env.value.obj,
    env.value.schemaVersion,
    env.value.requiredCapabilities,
    reqId.value,
  );
}
