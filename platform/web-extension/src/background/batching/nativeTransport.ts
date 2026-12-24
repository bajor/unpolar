/**
 * Dedicated `NativeTransport` port inside `batching/` (Task 021, ADR-0085, PERF-05).
 * Sole module permitted to invoke `browser.runtime.sendNativeMessage`.
 */

import {
  type NativeRequestMessage,
  type NativeResponseMessage,
  decodeNativeResponseObject,
  encodeContractMessageObject,
} from "@unpolar/shared-contracts";

import {
  type BridgeOutcome,
  createBridgeError,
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
): BridgeOutcome<NativeResponseMessage> {
  if (rawReply === undefined || rawReply === null) {
    return Object.freeze({
      kind: "rejected",
      error: createBridgeError("transport_unavailable", null, expectedRequestId, true),
      attempts: 1,
      saved: false,
    });
  }
  const wireRejection = parseBridgeRejectionWire(rawReply);
  if (wireRejection !== null) {
    return Object.freeze({
      kind: "rejected",
      error: wireRejection,
      attempts: 1,
      saved: false,
    });
  }
  const decoded = decodeNativeResponseObject(rawReply);
  if (!decoded.ok) {
    return Object.freeze({
      kind: "rejected",
      error: mapContractDecodeError(decoded.error, expectedRequestId),
      attempts: 1,
      saved: false,
    });
  }
  if (decoded.value.requestId !== expectedRequestId) {
    return Object.freeze({
      kind: "rejected",
      error: createBridgeError("correlation_mismatch", "requestId", expectedRequestId, false),
      attempts: 1,
      saved: false,
    });
  }
  return Object.freeze({
    kind: "ok",
    value: decoded.value,
    attempts: 1,
  });
}

export type RawNativeInvoker = (application: string, message: unknown) => Promise<unknown>;

interface SafariNativeRuntimeApi {
  readonly sendNativeMessage?: RawNativeInvoker;
}

export interface SafariNativeTransportOptions {
  readonly applicationId?: string;
  readonly invokeNative?: RawNativeInvoker;
}

/** Create the Safari `browser.runtime.sendNativeMessage` transport with timeout, cancel, and late-reply guards. */
export function createSafariNativeTransport(
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
  optionsOrAppId: string | SafariNativeTransportOptions = DEFAULT_NATIVE_APPLICATION_ID,
): NativeTransport {
  const opts: SafariNativeTransportOptions =
    typeof optionsOrAppId === "string" ? { applicationId: optionsOrAppId } : optionsOrAppId;
  const applicationId = opts.applicationId ?? DEFAULT_NATIVE_APPLICATION_ID;

  return {
    send(
      request: NativeRequestMessage,
      options: NativeSendOptions,
    ): Promise<BridgeOutcome<NativeResponseMessage>> {
      const nativeRuntime = api?.runtime as SafariNativeRuntimeApi | undefined;
      const sendNative: RawNativeInvoker | undefined =
        opts.invokeNative ??
        (nativeRuntime?.sendNativeMessage !== undefined
          ? (app, msg) => nativeRuntime.sendNativeMessage?.(app, msg) ?? Promise.resolve(undefined)
          : undefined);
      if (sendNative === undefined) {
        return Promise.resolve(
          Object.freeze({
            kind: "rejected",
            error: createBridgeError("transport_unavailable", null, request.requestId, false),
            attempts: 0,
            saved: false,
          }),
        );
      }
      if (options.signal?.aborted === true) {
        return Promise.resolve(
          Object.freeze({
            kind: "cancelled",
            error: createBridgeError("cancelled", null, request.requestId, false),
            attempts: 0,
            saved: false,
          }),
        );
      }
      if (!Number.isFinite(options.timeoutMs) || options.timeoutMs <= 0) {
        return Promise.resolve(
          Object.freeze({
            kind: "rejected",
            error: createBridgeError("deadline_expired", "timeoutMs", request.requestId, false),
            attempts: 0,
            saved: false,
          }),
        );
      }

      const wireRequest = encodeContractMessageObject(request);
      return new Promise<BridgeOutcome<NativeResponseMessage>>((resolve) => {
        let settled = false;

        const onAbort = (): void => {
          finish(
            Object.freeze({
              kind: "cancelled",
              error: createBridgeError("cancelled", null, request.requestId, false),
              attempts: 1,
              saved: false,
            }),
          );
        };

        const timerId = setTimeout(() => {
          finish(
            Object.freeze({
              kind: "timed_out",
              error: createBridgeError("timeout", "deadline", request.requestId, false),
              attempts: 1,
              saved: false,
            }),
          );
        }, options.timeoutMs);

        const finish = (outcome: BridgeOutcome<NativeResponseMessage>): void => {
          if (settled) return;
          settled = true;
          clearTimeout(timerId);
          options.signal?.removeEventListener("abort", onAbort);
          resolve(outcome);
        };

        options.signal?.addEventListener("abort", onAbort, { once: true });

        let pending: Promise<unknown>;
        try {
          pending = sendNative(applicationId, wireRequest);
        } catch {
          finish(
            Object.freeze({
              kind: "rejected",
              error: createBridgeError("transport_unavailable", null, request.requestId, true),
              attempts: 1,
              saved: false,
            }),
          );
          return;
        }

        pending.then(
          (rawReply) => {
            if (settled) {
              options.onLateReply?.(request.requestId);
              return;
            }
            finish(validateNativeReply(rawReply, request.requestId));
          },
          () => {
            if (settled) {
              options.onLateReply?.(request.requestId);
              return;
            }
            finish(
              Object.freeze({
                kind: "rejected",
                error: createBridgeError("transport_unavailable", null, request.requestId, true),
                attempts: 1,
                saved: false,
              }),
            );
          },
        );
      });
    },
  };
}
