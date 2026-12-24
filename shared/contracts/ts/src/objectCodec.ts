/**
 * Tree-shakable plain-object R1 contract decoders for Safari Web Extension IPC (Task 021, CON-01).
 */

import {
  EXTENSION_MESSAGE_FIELD_REGISTRY,
  FIXTURE_CONTRACT_LIMITS,
  NATIVE_REQUEST_FIELD_REGISTRY,
  NATIVE_RESPONSE_FIELD_REGISTRY,
  type ContractResult,
  type ResolvedContractLimits,
} from "./errorsAndLimits.js";
import type { ExtensionMessage, NativeRequestMessage, NativeResponseMessage } from "./messages.js";
import { decodeExtensionMessageBody } from "./codecExtensionMessages.js";
import { decodeNativeRequestBody, decodeNativeResponseBody } from "./codecNativeMessages.js";
import { parseObjectEnvelopeWithRegistry } from "./objectEnvelope.js";

export { encodeContractMessageObject } from "./objectEnvelope.js";

/** Strictly decode a plain JS object into an R1 `ExtensionMessage` (`CON-01`). */
export function decodeExtensionMessageObject(
  raw: unknown,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<ExtensionMessage> {
  const env = parseObjectEnvelopeWithRegistry(raw, EXTENSION_MESSAGE_FIELD_REGISTRY);
  return env.ok
    ? decodeExtensionMessageBody(
        env.value.msgType,
        env.value.obj,
        env.value.schemaVersion,
        env.value.requiredCapabilities,
        limits,
      )
    : env;
}

/** Strictly decode a plain JS object into an R1 `NativeRequestMessage` (`CON-01`). */
export function decodeNativeRequestObject(
  raw: unknown,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<NativeRequestMessage> {
  const env = parseObjectEnvelopeWithRegistry(raw, NATIVE_REQUEST_FIELD_REGISTRY);
  return env.ok
    ? decodeNativeRequestBody(
        env.value.msgType,
        env.value.obj,
        env.value.schemaVersion,
        env.value.requiredCapabilities,
        env.value.estimatedBytes,
        limits,
      )
    : env;
}

/** Strictly decode a plain JS object into an R1 `NativeResponseMessage` (`CON-01`). */
export function decodeNativeResponseObject(
  raw: unknown,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<NativeResponseMessage> {
  const env = parseObjectEnvelopeWithRegistry(raw, NATIVE_RESPONSE_FIELD_REGISTRY);
  return env.ok
    ? decodeNativeResponseBody(
        env.value.msgType,
        env.value.obj,
        env.value.schemaVersion,
        env.value.requiredCapabilities,
        limits,
      )
    : env;
}
