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

function validateNativeReply(
  rawReply: unknown,
  expectedRequestId: string,
  decodeResponse: (raw: unknown) => ContractResult<NativeResponseMessage>,
): BridgeOutcome<NativeResponseMessage> {
  if (rawReply === undefined || rawReply === null) {
    return failedOutcome(
      "rejected",
      createBridgeError("transport_unavailable", null, expectedRequestId, true),
      1,
    );
  }
  const wireRejection = parseBridgeRejectionWire(rawReply);
  if (wireRejection !== null) return failedOutcome("rejected", wireRejection, 1);
  const decoded = decodeResponse(rawReply);
  if (!decoded.ok) {
    return failedOutcome("rejected", mapContractDecodeError(decoded.error, expectedRequestId), 1);
  }
  if (decoded.value.requestId !== expectedRequestId) {
    return failedOutcome(
      "rejected",
      createBridgeError("correlation_mismatch", "requestId", expectedRequestId),
      1,
    );
  }
  return Object.freeze({ kind: "ok", value: decoded.value, attempts: 1 });
}

export type RawNativeInvoker = (application: string, message: unknown) => Promise<unknown>;

interface SafariNativeRuntimeApi {
  readonly sendNativeMessage?: RawNativeInvoker;
}

export interface SafariNativeTransportOptions {
  readonly invokeNative?: RawNativeInvoker;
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
      const nativeRuntime = api?.runtime as SafariNativeRuntimeApi | undefined;
      const sendNative: RawNativeInvoker | undefined =
        options.invokeNative ??
        (nativeRuntime?.sendNativeMessage !== undefined
          ? (app, msg) => nativeRuntime.sendNativeMessage?.(app, msg) ?? Promise.resolve(undefined)
          : undefined);
      if (sendNative === undefined) {
        return Promise.resolve(
          failedOutcome(
            "rejected",
            createBridgeError("transport_unavailable", null, request.requestId),
            0,
          ),
        );
      }
      if (sendOpts.signal?.aborted === true) {
        return Promise.resolve(
          failedOutcome("cancelled", createBridgeError("cancelled", null, request.requestId), 0),
        );
      }
      if (!Number.isFinite(sendOpts.timeoutMs) || sendOpts.timeoutMs <= 0) {
        return Promise.resolve(
          failedOutcome(
            "rejected",
            createBridgeError("deadline_expired", "timeoutMs", request.requestId),
            0,
          ),
        );
      }

      const wireRequest = encodeContractMessageObject(request);
      return new Promise<BridgeOutcome<NativeResponseMessage>>((resolve) => {
        let settled = false;
        const onAbort = (): void => {
          finish(
            failedOutcome("cancelled", createBridgeError("cancelled", null, request.requestId), 1),
          );
        };
        const timerId = setTimeout(() => {
          finish(
            failedOutcome(
              "timed_out",
              createBridgeError("timeout", "deadline", request.requestId),
              1,
            ),
          );
        }, sendOpts.timeoutMs);
        const finish = (outcome: BridgeOutcome<NativeResponseMessage>): void => {
          if (settled) return;
          settled = true;
          clearTimeout(timerId);
          sendOpts.signal?.removeEventListener("abort", onAbort);
          resolve(outcome);
        };
        sendOpts.signal?.addEventListener("abort", onAbort, { once: true });

        let pending: Promise<unknown>;
        try {
          pending = sendNative(DEFAULT_NATIVE_APPLICATION_ID, wireRequest);
        } catch {
          finish(
            failedOutcome(
              "rejected",
              createBridgeError("transport_unavailable", null, request.requestId, true),
              1,
            ),
          );
          return;
        }

        pending.then(
          (rawReply) => {
            if (settled) {
              sendOpts.onLateReply?.(request.requestId);
              return;
            }
            finish(validateNativeReply(rawReply, request.requestId, decodeResponse));
          },
          () => {
            if (settled) {
              sendOpts.onLateReply?.(request.requestId);
              return;
            }
            finish(
              failedOutcome(
                "rejected",
                createBridgeError("transport_unavailable", null, request.requestId, true),
                1,
              ),
            );
          },
        );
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
