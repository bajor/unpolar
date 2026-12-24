/**
 * Content-script typed bridge client enforcing deadline, timeout, cancellation, late-reply
 * suppression, bounded retry ownership, and CON-01 correlation checks (Task 021, B1, B3-B5, A3).
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type ExtensionMessage,
  decodePageStateResponseObject,
  encodeContractMessageObject,
  formatContractSchemaVersion,
} from "@unpolar/shared-contracts";

import {
  type BridgeOutcome,
  createBridgeError,
  mapContractDecodeError,
  parseBridgeRejectionWire,
} from "../bridgeTypes.js";
import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";

export type PageStateReply = Extract<ExtensionMessage, { readonly type: "PageStateResponse" }>;

export interface ContentBridgeClientOptions {
  readonly sendRuntimeMessage?: ((message: unknown) => Promise<unknown>) | undefined;
  readonly defaultTimeoutMs?: number | undefined;
  readonly maxRestartRetries?: number | undefined;
  readonly nowMs?: (() => number) | undefined;
  readonly onLateReply?: ((requestId: string) => void) | undefined;
}

export interface PageStateRequestParams {
  readonly requestId: string;
  readonly siteId: string;
  readonly origin: string;
  readonly pageSessionId: string;
  readonly timeoutMs?: number | undefined;
  readonly deadlineEpochMs?: number | undefined;
  readonly signal?: AbortSignal | undefined;
}

export interface ContentBridgeClient {
  requestPageState(params: PageStateRequestParams): Promise<BridgeOutcome<PageStateReply>>;
}

function defaultRuntimeSender(
  api: SafariExtensionApi | undefined,
): ((message: unknown) => Promise<unknown>) | undefined {
  const runtime = api?.runtime;
  if (runtime?.sendMessage === undefined) return undefined;
  return (message: unknown) => runtime.sendMessage?.(message) ?? Promise.resolve(undefined);
}

function validatePageStateReply(
  rawReply: unknown,
  reqId: string,
  sessionId: string,
): BridgeOutcome<PageStateReply> {
  if (rawReply === undefined || rawReply === null) {
    return {
      kind: "rejected",
      error: createBridgeError("transport_unavailable", null, reqId),
      attempts: 1,
      saved: false,
    };
  }
  const rejection = parseBridgeRejectionWire(rawReply);
  if (rejection !== null) {
    return {
      kind: rejection.code === "background_restarted" ? "restarted" : "rejected",
      error: rejection,
      attempts: 1,
      saved: false,
    };
  }
  const decoded = decodePageStateResponseObject(rawReply);
  if (!decoded.ok) {
    return {
      kind: "rejected",
      error: mapContractDecodeError(decoded.error, reqId),
      attempts: 1,
      saved: false,
    };
  }
  if (decoded.value.requestId !== reqId || decoded.value.pageSessionId !== sessionId) {
    return {
      kind: "rejected",
      error: createBridgeError("correlation_mismatch", "requestId", reqId),
      attempts: 1,
      saved: false,
    };
  }
  return { kind: "ok", value: decoded.value, attempts: 1 };
}

/** Create a content-script bridge client with explicit timeout, cancel, and restart retry bounds. */
export function createContentBridgeClient(
  options: ContentBridgeClientOptions = {},
): ContentBridgeClient {
  const defaultTimeoutMs = options.defaultTimeoutMs ?? 5000;
  const maxRestartRetries = options.maxRestartRetries ?? 1;
  const nowMs = options.nowMs ?? (() => Date.now());
  const sender = options.sendRuntimeMessage ?? defaultRuntimeSender(getSafariExtensionApi());

  function sendOnce(
    wireMessage: Readonly<Record<string, unknown>>,
    reqId: string,
    sessionId: string,
    timeoutMs: number,
    signal: AbortSignal | undefined,
  ): Promise<BridgeOutcome<PageStateReply>> {
    if (sender === undefined) {
      return Promise.resolve({
        kind: "rejected",
        error: createBridgeError("transport_unavailable", null, reqId),
        attempts: 0,
        saved: false,
      });
    }
    return new Promise<BridgeOutcome<PageStateReply>>((resolve) => {
      let settled = false;
      const onAbort = (): void => {
        finish({
          kind: "cancelled",
          error: createBridgeError("cancelled", null, reqId),
          attempts: 1,
          saved: false,
        });
      };
      const timerId = setTimeout(() => {
        finish({
          kind: "timed_out",
          error: createBridgeError("timeout", "deadline", reqId),
          attempts: 1,
          saved: false,
        });
      }, timeoutMs);
      const finish = (outcome: BridgeOutcome<PageStateReply>): void => {
        if (settled) return;
        settled = true;
        clearTimeout(timerId);
        signal?.removeEventListener("abort", onAbort);
        resolve(outcome);
      };
      signal?.addEventListener("abort", onAbort, { once: true });

      const onRestartError = (): void => {
        if (settled) {
          options.onLateReply?.(reqId);
          return;
        }
        finish({
          kind: "restarted",
          error: createBridgeError("background_restarted", null, reqId, true),
          attempts: 1,
          saved: false,
        });
      };

      let pending: Promise<unknown>;
      try {
        pending = sender(wireMessage);
      } catch {
        onRestartError();
        return;
      }

      pending.then((rawReply) => {
        if (settled) {
          options.onLateReply?.(reqId);
          return;
        }
        finish(validatePageStateReply(rawReply, reqId, sessionId));
      }, onRestartError);
    });
  }

  async function requestPageState(
    params: PageStateRequestParams,
  ): Promise<BridgeOutcome<PageStateReply>> {
    const maxAttempts = maxRestartRetries + 1;
    const baseTimeout = params.timeoutMs ?? defaultTimeoutMs;

    for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
      if (params.signal?.aborted === true) {
        return {
          kind: "cancelled",
          error: createBridgeError("cancelled", null, params.requestId),
          attempts: attempt - 1,
          saved: false,
        };
      }
      const timeoutMs =
        params.deadlineEpochMs !== undefined
          ? Math.min(baseTimeout, params.deadlineEpochMs - nowMs())
          : baseTimeout;
      if (timeoutMs <= 0) {
        return {
          kind: "rejected",
          error: createBridgeError("deadline_expired", "deadline", params.requestId),
          attempts: attempt - 1,
          saved: false,
        };
      }

      const attemptId =
        attempt === 1 ? params.requestId : `${params.requestId}-r${String(attempt - 1)}`;
      const msg: ExtensionMessage = {
        schemaVersion: formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION),
        requiredCapabilities: [],
        requestId: attemptId,
        type: "GetPageState",
        siteId: params.siteId,
        origin: params.origin,
        pageSessionId: params.pageSessionId,
      };

      const outcome = await sendOnce(
        encodeContractMessageObject(msg),
        attemptId,
        params.pageSessionId,
        timeoutMs,
        params.signal,
      );
      if (outcome.kind === "ok") return { kind: "ok", value: outcome.value, attempts: attempt };
      if (outcome.kind === "restarted" && attempt < maxAttempts) continue;
      return { ...outcome, attempts: attempt, saved: false };
    }

    return {
      kind: "rejected",
      error: createBridgeError("retry_budget_exhausted", null, params.requestId),
      attempts: maxAttempts,
      saved: false,
    };
  }

  return { requestPageState };
}
