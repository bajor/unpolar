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
  failedOutcome,
  mapContractDecodeError,
  parseBridgeRejectionWire,
} from "../bridgeTypes.js";
import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";

export type PageStateReply = Extract<ExtensionMessage, { readonly type: "PageStateResponse" }>;

const DEFAULT_CONTENT_TIMEOUT_MS = 5000;

export interface ContentBridgeClientOptions {
  readonly sendRuntimeMessage?: ((message: unknown) => Promise<unknown>) | undefined;
  readonly maxRestartRetries?: number | undefined;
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
    return failedOutcome("rejected", createBridgeError("transport_unavailable", null, reqId), 1);
  }
  const rejection = parseBridgeRejectionWire(rawReply);
  if (rejection !== null) {
    return failedOutcome(
      rejection.code === "background_restarted" ? "restarted" : "rejected",
      rejection,
      1,
    );
  }
  const decoded = decodePageStateResponseObject(rawReply);
  if (!decoded.ok) {
    return failedOutcome("rejected", mapContractDecodeError(decoded.error, reqId), 1);
  }
  if (decoded.value.requestId !== reqId || decoded.value.pageSessionId !== sessionId) {
    return failedOutcome(
      "rejected",
      createBridgeError("correlation_mismatch", "requestId", reqId),
      1,
    );
  }
  return { kind: "ok", value: decoded.value, attempts: 1 };
}

/** Create a content-script bridge client with explicit timeout, cancel, and restart retry bounds. */
export function createContentBridgeClient(
  options: ContentBridgeClientOptions = {},
): ContentBridgeClient {
  const maxRestartRetries = options.maxRestartRetries ?? 1;
  const sender = options.sendRuntimeMessage ?? defaultRuntimeSender(getSafariExtensionApi());

  function sendOnce(
    wireMessage: Readonly<Record<string, unknown>>,
    reqId: string,
    sessionId: string,
    timeoutMs: number,
    signal: AbortSignal | undefined,
  ): Promise<BridgeOutcome<PageStateReply>> {
    if (sender === undefined) {
      return Promise.resolve(
        failedOutcome("rejected", createBridgeError("transport_unavailable", null, reqId), 0),
      );
    }
    return new Promise<BridgeOutcome<PageStateReply>>((resolve) => {
      let settled = false;
      const onAbort = (): void => {
        finish(failedOutcome("cancelled", createBridgeError("cancelled", null, reqId), 1));
      };
      const timerId = setTimeout(() => {
        finish(failedOutcome("timed_out", createBridgeError("timeout", "deadline", reqId), 1));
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
        if (settled) return;
        finish(
          failedOutcome(
            "restarted",
            createBridgeError("background_restarted", null, reqId, true),
            1,
          ),
        );
      };

      let pending: Promise<unknown>;
      try {
        pending = sender(wireMessage);
      } catch {
        onRestartError();
        return;
      }

      pending.then((rawReply) => {
        if (settled) return;
        finish(validatePageStateReply(rawReply, reqId, sessionId));
      }, onRestartError);
    });
  }

  async function requestPageState(
    params: PageStateRequestParams,
  ): Promise<BridgeOutcome<PageStateReply>> {
    const maxAttempts = maxRestartRetries + 1;
    const baseTimeout = params.timeoutMs ?? DEFAULT_CONTENT_TIMEOUT_MS;

    for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
      if (params.signal?.aborted === true) {
        return failedOutcome(
          "cancelled",
          createBridgeError("cancelled", null, params.requestId),
          attempt - 1,
        );
      }
      const timeoutMs =
        params.deadlineEpochMs !== undefined
          ? Math.min(baseTimeout, params.deadlineEpochMs - Date.now())
          : baseTimeout;
      if (timeoutMs <= 0) {
        return failedOutcome(
          "rejected",
          createBridgeError("deadline_expired", "deadline", params.requestId),
          attempt - 1,
        );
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
      return failedOutcome(outcome.kind, outcome.error, attempt);
    }

    return failedOutcome(
      "rejected",
      createBridgeError("retry_budget_exhausted", null, params.requestId),
      maxAttempts,
    );
  }

  return { requestPageState };
}
