/**
 * Content-script typed bridge client enforcing deadline, timeout, cancellation, late-reply
 * suppression, bounded retry ownership, and CON-01 correlation checks (Task 021, B1, B3-B5, A3).
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type ExtensionMessage,
  type PageStateInertReply,
  decodeDefaultPageStateResponseObject,
  decodePageStateInertObject,
  formatContractSchemaVersion,
} from "@unpolar/shared-contracts";

import {
  type BridgeErrorCode,
  type BridgeOutcome,
  type FailedBridgeKind,
  createBridgeError,
  failedOutcome,
  mapContractDecodeError,
  parseBridgeRejectionWire,
} from "../bridgeTypes.js";
import { getSafariExtensionApi } from "../browserApi.js";

export type PageStateReply =
  Extract<ExtensionMessage, { readonly type: "PageStateResponse" }> | PageStateInertReply;

const DEFAULT_CONTENT_TIMEOUT_MS = 5000;

export function isContextInvalidatedError(err: unknown): boolean {
  const msg = err instanceof Error ? err.message : typeof err === "string" ? err : "";
  return /extension context invalidated/i.test(msg);
}

export interface ContentBridgeClientOptions {
  readonly sendRuntimeMessage?: ((message: unknown) => Promise<unknown>) | undefined;
  readonly maxRestartRetries?: number | undefined;
  readonly onContextInvalidated?: (() => void) | undefined;
}

export interface PageStateRequestParams {
  readonly requestId: string;
  readonly siteId: string;
  readonly origin: string;
  readonly pageSessionId: string;
  readonly timeoutMs?: number | undefined;
  readonly deadlineEpochMs?: number | undefined;
  readonly signal?: AbortSignal | undefined;
  readonly onTransientDisconnect?: (() => void) | undefined;
}

export interface ContentBridgeClient {
  requestPageState(params: PageStateRequestParams): Promise<BridgeOutcome<PageStateReply>>;
}

const REJ: FailedBridgeKind = "rejected";

function fail(
  kind: FailedBridgeKind,
  code: BridgeErrorCode,
  field: string | null,
  reqId: string,
  attempts: number,
  retryable = false,
): BridgeOutcome<PageStateReply> {
  return failedOutcome(kind, createBridgeError(code, field, reqId, retryable), attempts);
}

function validatePageStateReply(
  rawReply: unknown,
  reqId: string,
  sessionId: string,
): BridgeOutcome<PageStateReply> {
  if (rawReply === undefined || rawReply === null) {
    return fail(REJ, "transport_unavailable", null, reqId, 1);
  }
  const rejection = parseBridgeRejectionWire(rawReply);
  if (rejection !== null) {
    return failedOutcome(
      rejection.code === "background_restarted" ? "restarted" : REJ,
      rejection,
      1,
    );
  }
  const inertDecoded = decodePageStateInertObject(rawReply);
  if (inertDecoded !== null) {
    if (inertDecoded.requestId !== reqId || inertDecoded.pageSessionId !== sessionId) {
      return fail(REJ, "correlation_mismatch", "requestId", reqId, 1);
    }
    return { kind: "ok", value: inertDecoded, attempts: 1 };
  }
  const decoded = decodeDefaultPageStateResponseObject(rawReply);
  if (!decoded.ok) return failedOutcome(REJ, mapContractDecodeError(decoded.error, reqId), 1);
  if (decoded.value.requestId !== reqId || decoded.value.pageSessionId !== sessionId) {
    return fail(REJ, "correlation_mismatch", "requestId", reqId, 1);
  }
  return { kind: "ok", value: decoded.value, attempts: 1 };
}

/** Create a content-script bridge client with explicit timeout, cancel, and restart retry bounds. */
export function createContentBridgeClient(
  options: ContentBridgeClientOptions = {},
): ContentBridgeClient {
  const maxAttempts = (options.maxRestartRetries ?? 1) + 1;
  const rt = getSafariExtensionApi()?.runtime;
  const sender =
    options.sendRuntimeMessage ??
    (rt?.sendMessage !== undefined
      ? (m: unknown) => rt.sendMessage?.(m) ?? Promise.resolve(undefined)
      : undefined);
  const schemaVersion = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);

  function sendOnce(
    wire: ExtensionMessage,
    reqId: string,
    sessionId: string,
    timeoutMs: number,
    signal: AbortSignal | undefined,
  ): Promise<BridgeOutcome<PageStateReply>> {
    if (sender === undefined) {
      return Promise.resolve(fail(REJ, "transport_unavailable", null, reqId, 0));
    }
    return new Promise<BridgeOutcome<PageStateReply>>((resolve) => {
      let settled = false;
      const finish = (outcome: BridgeOutcome<PageStateReply>): void => {
        if (settled) return;
        settled = true;
        clearTimeout(timerId);
        signal?.removeEventListener("abort", onAbort);
        resolve(outcome);
      };
      const onAbort = (): void => {
        finish(fail("cancelled", "cancelled", null, reqId, 1));
      };
      const onSendError = (err: unknown): void => {
        if (isContextInvalidatedError(err)) {
          options.onContextInvalidated?.();
          finish(fail(REJ, "transport_unavailable", null, reqId, 1, false));
          return;
        }
        finish(fail("restarted", "background_restarted", null, reqId, 1, true));
      };
      const timerId = setTimeout(() => {
        finish(fail("timed_out", "timeout", "deadline", reqId, 1));
      }, timeoutMs);
      signal?.addEventListener("abort", onAbort, { once: true });
      try {
        sender(wire).then((raw) => {
          finish(validatePageStateReply(raw, reqId, sessionId));
        }, onSendError);
      } catch (err) {
        onSendError(err);
      }
    });
  }

  return {
    async requestPageState(p: PageStateRequestParams): Promise<BridgeOutcome<PageStateReply>> {
      const baseTimeout = p.timeoutMs ?? DEFAULT_CONTENT_TIMEOUT_MS;
      for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
        if (p.signal?.aborted === true)
          return fail("cancelled", "cancelled", null, p.requestId, attempt - 1);
        const timeoutMs =
          p.deadlineEpochMs !== undefined
            ? Math.min(baseTimeout, p.deadlineEpochMs - Date.now())
            : baseTimeout;
        if (timeoutMs <= 0)
          return fail("rejected", "deadline_expired", "deadline", p.requestId, attempt - 1);
        const attemptId = attempt === 1 ? p.requestId : `${p.requestId}-r${String(attempt - 1)}`;
        const wire: ExtensionMessage = {
          schemaVersion,
          requiredCapabilities: [],
          requestId: attemptId,
          type: "GetPageState",
          siteId: p.siteId,
          origin: p.origin,
          pageSessionId: p.pageSessionId,
        };
        const out = await sendOnce(wire, attemptId, p.pageSessionId, timeoutMs, p.signal);
        if (out.kind === "ok") return { kind: "ok", value: out.value, attempts: attempt };
        if (out.kind === "restarted") {
          p.onTransientDisconnect?.();
        }
        if (out.kind !== "restarted" || attempt >= maxAttempts) {
          return failedOutcome(out.kind, out.error, attempt);
        }
      }
      return fail("rejected", "retry_budget_exhausted", null, p.requestId, maxAttempts);
    },
  };
}
