/**
 * Background-side native bridge adapter validating trusted sender origin, CON-01 schema,
 * bounds, deadlines, duplicates, bounded retry ownership, and nonpersistent restarts (Task 021).
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type ExtensionMessage,
  type NativeRequestMessage,
  type NativeResponseMessage,
  type PluginHealth,
  decodeInboundExtensionMessageObject,
  encodeContractMessageObject,
  formatContractSchemaVersion,
  validateOrigin,
} from "@unpolar/shared-contracts";

import {
  type BridgeError,
  type BridgeOutcome,
  type BridgeRejectionWire,
  createBoundedRequestRing,
  createBridgeError,
  failedOutcome,
  mapContractDecodeError,
  toBridgeRejectionWire,
} from "../bridgeTypes.js";
import type { ExtensionMessageSender } from "../browserApi.js";
import type { NativeTransport } from "./batching/nativeTransport.js";

export const DEFAULT_BRIDGE_TIMEOUT_MS = 5000;
export const BACKGROUND_MAX_IDEMPOTENT_RETRIES = 1;

export type TrustedOriginResult =
  | { readonly ok: true; readonly origin: string; readonly host: string }
  | { readonly ok: false; readonly error: BridgeError };

function parseOriginFromUrl(rawUrl: string | undefined): string | null {
  if (typeof rawUrl !== "string" || rawUrl.length === 0) return null;
  try {
    const parsed = new URL(rawUrl);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.origin : null;
  } catch {
    return null;
  }
}

/** Derive trusted sender origin strictly from Safari `runtime.MessageSender`, never message fields (B2). */
export function extractTrustedSenderOrigin(
  sender: ExtensionMessageSender | undefined,
  expectedExtensionId?: string,
): TrustedOriginResult {
  if (
    expectedExtensionId !== undefined &&
    expectedExtensionId.length > 0 &&
    sender?.id !== undefined &&
    sender.id !== expectedExtensionId
  ) {
    return { ok: false, error: createBridgeError("untrusted_sender", "sender.id") };
  }

  const fromOrigin = parseOriginFromUrl(sender?.origin);
  const fromUrl = parseOriginFromUrl(sender?.url);
  const fromTabUrl = parseOriginFromUrl(sender?.tab?.url);

  if (fromOrigin !== null && fromUrl !== null && fromOrigin !== fromUrl) {
    return { ok: false, error: createBridgeError("origin_mismatch", "origin") };
  }

  const candidate = fromOrigin ?? fromUrl ?? fromTabUrl;
  if (candidate === null) {
    return { ok: false, error: createBridgeError("origin_unavailable", "origin") };
  }

  const validated = validateOrigin(candidate);
  if (!validated.ok) {
    return { ok: false, error: createBridgeError("origin_mismatch", "origin") };
  }

  return {
    ok: true,
    origin: validated.value,
    host: new URL(validated.value).hostname.toLowerCase(),
  };
}

function siteIdMatchesTrustedHost(siteId: string, host: string): boolean {
  if (host === "127.0.0.1") return siteId === "fixture-loopback";
  return host === siteId || host.startsWith(`${siteId}.`);
}

function isRetryableNativeOperation(request: NativeRequestMessage): boolean {
  return (
    request.type === "GetSiteStatus" ||
    request.type === "Window" ||
    request.type === "Supersede" ||
    request.type === "MarkSeen"
  );
}

export interface BackgroundBridgeOptions {
  readonly transport: NativeTransport;
  readonly instanceId: string;
  readonly expectedExtensionId?: string | undefined;
  readonly nowMs?: (() => number) | undefined;
  readonly onLateReply?: ((requestId: string) => void) | undefined;
}

export interface BridgeCallOptions {
  readonly timeoutMs?: number | undefined;
  readonly deadlineEpochMs?: number | undefined;
  readonly signal?: AbortSignal | undefined;
}

export interface NativeRequestRunner {
  isShutdown(): boolean;
  sendWithRetry(
    request: NativeRequestMessage,
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>>;
  shutdownForRestart(): void;
}

function resolveEffectiveTimeout(
  defaultTimeoutMs: number,
  options: BridgeCallOptions | undefined,
  nowMs: () => number,
): number | null {
  const base = options?.timeoutMs ?? defaultTimeoutMs;
  if (options?.deadlineEpochMs === undefined) return base > 0 ? base : null;
  const remaining = options.deadlineEpochMs - nowMs();
  return remaining > 0 ? Math.min(base, remaining) : null;
}

/** Shared bounded-retry, timeout, cancellation, and restart runner for native requests (B4). */
export function createNativeRequestRunner(config: BackgroundBridgeOptions): NativeRequestRunner {
  const nowMs = config.nowMs ?? (() => Date.now());
  const activeControllers = new Set<AbortController>();
  const lifecycle = { shutdown: false };
  const isShutdown = (): boolean => lifecycle.shutdown;

  async function sendWithRetry(
    request: NativeRequestMessage,
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>> {
    const maxAttempts =
      (isRetryableNativeOperation(request) ? BACKGROUND_MAX_IDEMPOTENT_RETRIES : 0) + 1;

    for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
      if (isShutdown()) {
        return failedOutcome(
          "restarted",
          createBridgeError("background_restarted", null, request.requestId, true),
          attempt - 1,
        );
      }
      if (options?.signal?.aborted === true) {
        return failedOutcome(
          "cancelled",
          createBridgeError("cancelled", null, request.requestId),
          attempt - 1,
        );
      }
      const timeoutMs = resolveEffectiveTimeout(DEFAULT_BRIDGE_TIMEOUT_MS, options, nowMs);
      if (timeoutMs === null) {
        return failedOutcome(
          "rejected",
          createBridgeError("deadline_expired", "deadline", request.requestId),
          attempt - 1,
        );
      }

      const controller = new AbortController();
      const onAbort = (): void => {
        controller.abort();
      };
      options?.signal?.addEventListener("abort", onAbort, { once: true });
      activeControllers.add(controller);

      const attemptRequest: NativeRequestMessage =
        attempt === 1
          ? request
          : {
              ...request,
              requestId: `${request.requestId.slice(0, 124)}-r${String(attempt - 1)}`,
            };

      let outcome: BridgeOutcome<NativeResponseMessage>;
      try {
        outcome = await config.transport.send(attemptRequest, {
          timeoutMs,
          signal: controller.signal,
          onLateReply: config.onLateReply,
        });
      } finally {
        activeControllers.delete(controller);
        options?.signal?.removeEventListener("abort", onAbort);
      }

      if (isShutdown()) {
        return failedOutcome(
          "restarted",
          createBridgeError("background_restarted", null, request.requestId, true),
          attempt,
        );
      }
      if (outcome.kind === "ok") return { kind: "ok", value: outcome.value, attempts: attempt };
      if (outcome.kind !== "rejected" || !outcome.error.retryable || attempt >= maxAttempts) {
        return failedOutcome(outcome.kind, outcome.error, attempt);
      }
    }

    return failedOutcome(
      "rejected",
      createBridgeError("retry_budget_exhausted", null, request.requestId),
      maxAttempts,
    );
  }

  function shutdownForRestart(): void {
    lifecycle.shutdown = true;
    for (const controller of activeControllers) controller.abort();
    activeControllers.clear();
  }

  return { isShutdown, sendWithRetry, shutdownForRestart };
}

export interface BackgroundBridgeAdapter {
  readonly instanceId: string;
  handleContentMessage(
    rawMessage: unknown,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<BridgeRejectionWire | Readonly<Record<string, unknown>>>;
  clearTabHealth(tabId: number): void;
  getTabPluginHealth(tabId: number | undefined, siteId: string): PluginHealth;
  hasTabPluginReport(tabId: number | undefined, siteId: string): boolean;
  shutdownForRestart(): void;
}

const MAX_TAB_HEALTH_ENTRIES = 64;

/** Create the background bridge adapter for content->background->native handshakes. */
export function createBackgroundBridgeAdapter(
  config: BackgroundBridgeOptions,
): BackgroundBridgeAdapter {
  const nowMs = config.nowMs ?? (() => Date.now());
  const requestRing = createBoundedRequestRing();
  const runner = createNativeRequestRunner(config);
  const tabHealth = new Map<string, PluginHealth>();

  function recordTabHealth(tabId: number | undefined, siteId: string, health: PluginHealth): void {
    if (tabId === undefined) return;
    const key = `${String(tabId)}:${siteId}`;
    tabHealth.delete(key);
    tabHealth.set(key, health);
    if (tabHealth.size > MAX_TAB_HEALTH_ENTRIES) {
      const oldest = tabHealth.keys().next().value;
      if (oldest !== undefined) tabHealth.delete(oldest);
    }
  }

  function getTabPluginHealth(tabId: number | undefined, siteId: string): PluginHealth {
    if (tabId === undefined) return { kind: "ok" };
    return tabHealth.get(`${String(tabId)}:${siteId}`) ?? { kind: "ok" };
  }

  function hasTabPluginReport(tabId: number | undefined, siteId: string): boolean {
    return tabId !== undefined && tabHealth.has(`${String(tabId)}:${siteId}`);
  }

  function clearTabHealth(tabId: number): void {
    const prefix = `${String(tabId)}:`;
    for (const key of [...tabHealth.keys()]) {
      if (key.startsWith(prefix)) tabHealth.delete(key);
    }
  }

  async function handleContentMessage(
    rawMessage: unknown,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<BridgeRejectionWire | Readonly<Record<string, unknown>>> {
    if (runner.isShutdown()) {
      return toBridgeRejectionWire(createBridgeError("background_restarted", null, null, true));
    }
    const senderRes = extractTrustedSenderOrigin(sender, config.expectedExtensionId);
    if (!senderRes.ok) return toBridgeRejectionWire(senderRes.error);

    const decoded = decodeInboundExtensionMessageObject(rawMessage);
    if (!decoded.ok) return toBridgeRejectionWire(mapContractDecodeError(decoded.error));
    const message = decoded.value;

    if (
      (message.type === "GetPageState" ||
        message.type === "RevealItem" ||
        message.type === "GetRevealedItems") &&
      message.origin !== senderRes.origin
    ) {
      return toBridgeRejectionWire(
        createBridgeError("origin_mismatch", "origin", message.requestId),
      );
    }
    if (options?.deadlineEpochMs !== undefined && nowMs() >= options.deadlineEpochMs) {
      return toBridgeRejectionWire(
        createBridgeError("deadline_expired", "deadline", message.requestId),
      );
    }
    if (!requestRing.recordIfNew(message.requestId)) {
      return toBridgeRejectionWire(
        createBridgeError("duplicate_request", "requestId", message.requestId),
      );
    }
    if (message.type === "ReportPluginHealth") {
      if (!siteIdMatchesTrustedHost(message.siteId, senderRes.host)) {
        return toBridgeRejectionWire(
          createBridgeError("origin_mismatch", "siteId", message.requestId),
        );
      }
      recordTabHealth(sender?.tab?.id, message.siteId, message.health);
      return { ok: true, requestId: message.requestId };
    }
    if (message.type !== "GetPageState") {
      return toBridgeRejectionWire(
        createBridgeError("unsupported_operation", "type", message.requestId),
      );
    }
    if (!siteIdMatchesTrustedHost(message.siteId, senderRes.host)) {
      return toBridgeRejectionWire(
        createBridgeError("origin_mismatch", "siteId", message.requestId),
      );
    }

    const nativeReq: NativeRequestMessage = {
      schemaVersion: formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION),
      requiredCapabilities: [],
      requestId: message.requestId,
      type: "GetSiteStatus",
      // ponytail: Task 043 wires real browser.permissions.contains into safariAccess.
      safariAccess: [{ siteId: message.siteId, access: "unknown" }],
      pluginHealth: [
        { siteId: message.siteId, health: getTabPluginHealth(sender?.tab?.id, message.siteId) },
      ],
    };

    const nativeOutcome = await runner.sendWithRetry(nativeReq, options);
    if (nativeOutcome.kind !== "ok") return toBridgeRejectionWire(nativeOutcome.error);
    if (nativeOutcome.value.type !== "GetSiteStatusResponse") {
      return toBridgeRejectionWire(
        createBridgeError("malformed_payload", "type", message.requestId),
      );
    }

    const entry = nativeOutcome.value.sites.find((s) => s.siteId === message.siteId);
    if (entry === undefined) {
      return toBridgeRejectionWire(
        createBridgeError("malformed_payload", "sites", message.requestId),
      );
    }
    const pageReply: ExtensionMessage = {
      schemaVersion: nativeOutcome.value.schemaVersion,
      requiredCapabilities: [],
      requestId: message.requestId,
      type: "PageStateResponse",
      siteId: message.siteId,
      pageSessionId: message.pageSessionId,
      status: entry.status,
      activeQuestions: entry.activeQuestions,
      effectiveRevision: nativeOutcome.value.effectiveRevision,
      waitSettings: nativeOutcome.value.waitSettings,
      activationToken: null,
    };
    return encodeContractMessageObject(pageReply);
  }

  return {
    instanceId: config.instanceId,
    handleContentMessage,
    clearTabHealth,
    getTabPluginHealth,
    hasTabPluginReport,
    shutdownForRestart: () => {
      runner.shutdownForRestart();
    },
  };
}
