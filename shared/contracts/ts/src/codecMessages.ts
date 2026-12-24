/**
 * Typed R1 wire message body decoder dispatching to native and extension decoders (Task 020, CON-01).
 */

import type {
  ContractCapability,
  ContractResult,
  ResolvedContractLimits,
} from "./errorsAndLimits.js";
import type { ContractMessage } from "./messages.js";
import type { JsonObject } from "./codecHelpers.js";
import { decodeExtensionMessageBody } from "./codecExtensionMessages.js";
import { decodeNativeRequestBody, decodeNativeResponseBody } from "./codecNativeMessages.js";

const NATIVE_REQUEST_TYPES: ReadonlySet<string> = new Set([
  "Warmup",
  "ItemBatch",
  "Window",
  "Supersede",
  "GetSiteStatus",
  "SetSiteFiltering",
  "SetFiltering",
  "MarkSeen",
]);

const NATIVE_RESPONSE_TYPES: ReadonlySet<string> = new Set([
  "WarmupResponse",
  "ItemBatchResponse",
  "WindowAck",
  "SupersedeAck",
  "GetSiteStatusResponse",
  "SetFilteringResponse",
  "MarkSeenAck",
]);

export function decodeTypedMessage(
  msgType: string,
  obj: JsonObject,
  schemaVersion: string,
  requiredCapabilities: readonly ContractCapability[],
  rawByteCount: number,
  limits: ResolvedContractLimits,
): ContractResult<ContractMessage> {
  if (NATIVE_REQUEST_TYPES.has(msgType)) {
    return decodeNativeRequestBody(
      msgType,
      obj,
      schemaVersion,
      requiredCapabilities,
      rawByteCount,
      limits,
    );
  }
  if (NATIVE_RESPONSE_TYPES.has(msgType)) {
    return decodeNativeResponseBody(msgType, obj, schemaVersion, requiredCapabilities, limits);
  }
  return decodeExtensionMessageBody(msgType, obj, schemaVersion, requiredCapabilities, limits);
}
