/**
 * Tree-shakable inbound content->background R1 extension plain-object decoder
 * (Tasks 021, 039 & 042, CON-01, PERF-04).
 */

import { type ContractResult, contractErr, contractOk } from "./contractCore.js";
import type { ExtensionMessage } from "./messages.js";
import {
  ENVELOPE_KEYS,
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

const F_SITE = "siteId";
const F_SESS = "pageSessionId";
const F_ORIG = "origin";

export const INBOUND_EXTENSION_MESSAGE_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> =
  {
    GetPageState: [...ENVELOPE_KEYS, F_ORIG, F_SESS, F_SITE],
    ReportPluginHealth: [...ENVELOPE_KEYS, "health", F_SESS, F_SITE],
    RevealItem: [...ENVELOPE_KEYS, "itemId", F_ORIG, F_SESS, F_SITE],
    GetRevealedItems: [...ENVELOPE_KEYS, F_ORIG, F_SITE],
  };

/** Strictly decode a plain JS object into an inbound content->background `ExtensionMessage` (`CON-01`, `PERF-04`). */
export function decodeInboundExtensionMessageObject(
  raw: unknown,
): ContractResult<InboundExtensionMessage> {
  const env = parsePlainEnvelope(raw, INBOUND_EXTENSION_MESSAGE_FIELD_REGISTRY);
  if (!env.ok) return env;
  const { msgType, obj, schemaVersion, requiredCapabilities, requestId } = env.value;
  const siteId = reqPlainSlug(obj, F_SITE);
  if (!siteId.ok) return siteId;
  const base = { schemaVersion, requiredCapabilities, requestId, siteId: siteId.value };
  if (msgType === "GetRevealedItems") {
    const o = reqPlainOrigin(obj);
    return o.ok ? contractOk({ ...base, type: msgType, origin: o.value }) : o;
  }
  const sess = reqPlainId(obj, F_SESS);
  if (!sess.ok) return sess;
  if (msgType === "ReportPluginHealth") {
    const h = decPlainHealth(obj["health"], "health");
    return h.ok
      ? contractOk({ ...base, type: msgType, pageSessionId: sess.value, health: h.value })
      : h;
  }
  const o = reqPlainOrigin(obj);
  if (!o.ok) return o;
  if (msgType === "GetPageState") {
    return contractOk({ ...base, type: msgType, origin: o.value, pageSessionId: sess.value });
  }
  if (msgType !== "RevealItem") return contractErr("invalid_enum", "type", msgType);
  const itemId = reqPlainId(obj, "itemId");
  return itemId.ok
    ? contractOk({
        ...base,
        type: msgType,
        itemId: itemId.value,
        origin: o.value,
        pageSessionId: sess.value,
      })
    : itemId;
}
