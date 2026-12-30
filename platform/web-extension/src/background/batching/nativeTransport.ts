/**
 * Dedicated `NativeTransport` port inside `batching/` (Task 021, ADR-0085, PERF-05).
 * Sole module permitted to invoke `browser.runtime.sendNativeMessage`.
 */

import {
  type ContractResult,
  type NativeRequestMessage,
  type NativeResponseMessage,
  decodeNativeResponseObject,
  encodeContractMessageObject,
} from "@unpolar/shared-contracts";

import {
  type BridgeOutcome,
  createBridgeError,
  failedOutcome,
  mapContractDecodeError,
  parseBridgeRejectionWire,
} from "../../bridgeTypes.js";
import { getSafariExtensionApi, type SafariExtensionApi } from "../../browserApi.js";

export const DEFAULT_NATIVE_APPLICATION_ID = "app.unpolar";

export interface NativeSendOptions {
  readonly timeoutMs: number;
  readonly signal?: AbortSignal | undefined;
  readonly onLateReply?: ((requestId: string) => void) | undefined;
}

/** Thin browser-agnostic native transport port (ADR-0085). */
export interface NativeTransport {
  send(
    request: NativeRequestMessage,
    options: NativeSendOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>>;
}

const K_REJ = "rejected" as const;
const K_CAN = "cancelled" as const;
const E_UNAVAIL = "transport_unavailable" as const;

function validateNativeReply(
  rawReply: unknown,
  expectedRequestId: string,
  decodeResponse: (raw: unknown) => ContractResult<NativeResponseMessage>,
): BridgeOutcome<NativeResponseMessage> {
  if (rawReply == null) return failSend(K_REJ, E_UNAVAIL, null, expectedRequestId, 1, true);
  const wireRejection = parseBridgeRejectionWire(rawReply);
  if (wireRejection !== null) return failedOutcome(K_REJ, wireRejection, 1);
  const decoded = decodeResponse(rawReply);
  if (!decoded.ok) {
    return failedOutcome(K_REJ, mapContractDecodeError(decoded.error, expectedRequestId), 1);
  }
  return decoded.value.requestId !== expectedRequestId
    ? failedOutcome(
        K_REJ,
        createBridgeError("correlation_mismatch", "requestId", expectedRequestId),
        1,
      )
    : Object.freeze({ kind: "ok", value: decoded.value, attempts: 1 });
}

export type RawNativeInvoker = (application: string, message: unknown) => Promise<unknown>;

interface SafariNativeRuntimeApi {
  readonly sendNativeMessage?: RawNativeInvoker;
}

export interface SafariNativeTransportOptions {
  readonly invokeNative?: RawNativeInvoker;
}

function failSend(
  kind: "rejected" | "timed_out" | "cancelled",
  code: "transport_unavailable" | "cancelled" | "deadline_expired" | "timeout",
  field: string | null,
  requestId: string,
  attempts: number,
  retryable = false,
): BridgeOutcome<NativeResponseMessage> {
  return failedOutcome(kind, createBridgeError(code, field, requestId, retryable), attempts);
}

/** Create the Safari `browser.runtime.sendNativeMessage` transport using a caller-supplied CON-01 response decoder. */
export function createSafariNativeTransportWithDecoder(
  decodeResponse: (raw: unknown) => ContractResult<NativeResponseMessage>,
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
  options: SafariNativeTransportOptions = {},
): NativeTransport {
  return {
    send(
      request: NativeRequestMessage,
      sendOpts: NativeSendOptions,
    ): Promise<BridgeOutcome<NativeResponseMessage>> {
      const reqId = request.requestId;
      const rt = api?.runtime as SafariNativeRuntimeApi | undefined;
      const sendNative: RawNativeInvoker | undefined =
        options.invokeNative ??
        (rt?.sendNativeMessage
          ? (app, msg) => rt.sendNativeMessage?.(app, msg) ?? Promise.resolve(undefined)
          : undefined);
      if (!sendNative) return Promise.resolve(failSend(K_REJ, E_UNAVAIL, null, reqId, 0));
      if (sendOpts.signal?.aborted) return Promise.resolve(failSend(K_CAN, K_CAN, null, reqId, 0));
      if (!Number.isFinite(sendOpts.timeoutMs) || sendOpts.timeoutMs <= 0) {
        return Promise.resolve(failSend(K_REJ, "deadline_expired", "timeoutMs", reqId, 0));
      }
      const wireRequest = encodeContractMessageObject(request);
      return new Promise<BridgeOutcome<NativeResponseMessage>>((resolve) => {
        let settled = false;
        const onAbort = () => {
          finish(failSend(K_CAN, K_CAN, null, reqId, 1));
        };
        const timerId = setTimeout(() => {
          finish(failSend("timed_out", "timeout", "deadline", reqId, 1));
        }, sendOpts.timeoutMs);
        const finish = (outcome: BridgeOutcome<NativeResponseMessage>) => {
          if (settled) return;
          settled = true;
          clearTimeout(timerId);
          sendOpts.signal?.removeEventListener("abort", onAbort);
          resolve(outcome);
        };
        const onUnavail = () => {
          if (settled) sendOpts.onLateReply?.(reqId);
          else finish(failSend(K_REJ, E_UNAVAIL, null, reqId, 1, true));
        };
        sendOpts.signal?.addEventListener("abort", onAbort, { once: true });
        try {
          sendNative(DEFAULT_NATIVE_APPLICATION_ID, wireRequest).then((raw) => {
            if (settled) sendOpts.onLateReply?.(reqId);
            else finish(validateNativeReply(raw, reqId, decodeResponse));
          }, onUnavail);
        } catch {
          finish(failSend(K_REJ, E_UNAVAIL, null, reqId, 1, true));
        }
      });
    },
  };
}

/** Create the Safari `browser.runtime.sendNativeMessage` transport with the full R1 native response decoder. */
export function createSafariNativeTransport(
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
  options: SafariNativeTransportOptions = {},
): NativeTransport {
  return createSafariNativeTransportWithDecoder(decodeNativeResponseObject, api, options);
}
