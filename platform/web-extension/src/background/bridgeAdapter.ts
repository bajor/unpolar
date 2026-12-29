/**
 * Background-side native bridge adapter validating trusted sender origin, CON-01 schema,
 * bounds, deadlines, duplicates, bounded retry ownership, coalesced authoritative refresh,
 * tracked-tab `SiteStateChanged` broadcast, and nonpersistent restarts (Tasks 021, 038 & 042).
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  EFFECTIVE_REVISION_KEYS,
  type EffectiveStateRevision,
  type NativeRequestMessage,
  type NativeResponseMessage,
  type PluginHealth,
  type SiteCatalog,
  type SiteStateTransition,
  type SiteStatus,
  type SiteStatusEntry,
  decodeInboundExtensionMessageObject,
  encodeContractMessageObject,
  formatContractSchemaVersion,
  isOlderRevision,
  revisionsEqual,
  validateOrigin,
} from "@unpolar/shared-contracts";

import {
  type BridgeError,
  type BridgeErrorCode,
  type BridgeOutcome,
  type BridgeRejectionWire,
  createBoundedRequestRing,
  createBridgeError,
  failedOutcome,
  mapContractDecodeError,
  toBridgeRejectionWire,
} from "../bridgeTypes.js";
import type { ExtensionMessageSender, SafariExtensionApi } from "../browserApi.js";
import type { NativeTransport } from "./batching/nativeTransport.js";
import {
  computeToolbarBadgeText,
  matchTabUrlToSiteId,
  resolveSafariAccessForSite,
  syncToolbarBadge,
} from "./statusPresentation.js";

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

function siteIdMatchesTrustedHost(
  siteId: string,
  host: string,
  senderUrl: string,
  catalog: SiteCatalog | undefined,
): boolean {
  if (host === "127.0.0.1") {
    return (
      siteId === "fixture-loopback" ||
      (catalog !== undefined && catalog.sites.some((entry) => entry.siteId === siteId))
    );
  }
  if (catalog !== undefined && catalog.sites.length > 0) {
    return matchTabUrlToSiteId(senderUrl, catalog) === siteId;
  }
  return host === siteId || host.startsWith(`${siteId}.`);
}

const RETRYABLE_OPS = new Set(["GetSiteStatus", "Window", "Supersede", "MarkSeen"]);

export interface BackgroundBridgeOptions {
  readonly transport: NativeTransport;
  readonly instanceId: string;
  readonly expectedExtensionId?: string | undefined;
  readonly catalog?: SiteCatalog | undefined;
  readonly api?: SafariExtensionApi | undefined;
  readonly runner?: NativeRequestRunner | undefined;
  readonly nowMs?: (() => number) | undefined;
  readonly onLateReply?: ((requestId: string) => void) | undefined;
  readonly onBroadcastToTab?:
    ((tabId: number, message: Readonly<Record<string, unknown>>) => Promise<void>) | undefined;
  readonly resolveSiteAccess?:
    | ((
        siteId: string,
        pageUrl: string | undefined,
      ) => Promise<"granted" | "notGranted" | "unknown">)
    | undefined;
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

function failOutcome<T>(
  kind: "rejected" | "timed_out" | "cancelled" | "restarted",
  code: BridgeErrorCode,
  field: string | null,
  reqId: string | null,
  attempts: number,
  retryable = false,
): BridgeOutcome<T> {
  return failedOutcome(kind, createBridgeError(code, field, reqId, retryable), attempts);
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
      (RETRYABLE_OPS.has(request.type) ? BACKGROUND_MAX_IDEMPOTENT_RETRIES : 0) + 1;
    const reqId = request.requestId;

    for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
      if (isShutdown()) {
        return failOutcome("restarted", "background_restarted", null, reqId, attempt - 1, true);
      }
      if (options?.signal?.aborted === true) {
        return failOutcome("cancelled", "cancelled", null, reqId, attempt - 1);
      }
      const timeoutMs = resolveEffectiveTimeout(DEFAULT_BRIDGE_TIMEOUT_MS, options, nowMs);
      if (timeoutMs === null) {
        return failOutcome("rejected", "deadline_expired", "deadline", reqId, attempt - 1);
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
          : { ...request, requestId: `${reqId.slice(0, 124)}-r${String(attempt - 1)}` };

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
        return failOutcome("restarted", "background_restarted", null, reqId, attempt, true);
      }
      if (outcome.kind === "ok") return { kind: "ok", value: outcome.value, attempts: attempt };
      if (outcome.kind !== "rejected" || !outcome.error.retryable || attempt >= maxAttempts) {
        return failedOutcome(outcome.kind, outcome.error, attempt);
      }
    }

    return failOutcome("rejected", "retry_budget_exhausted", null, reqId, maxAttempts);
  }

  function shutdownForRestart(): void {
    lifecycle.shutdown = true;
    for (const controller of activeControllers) controller.abort();
    activeControllers.clear();
  }

  return { isShutdown, sendWithRetry, shutdownForRestart };
}

type SiteStatusReply = Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>;

export type BackgroundRefreshTrigger = "focus" | "tabActivated";

export interface ApplyStatusOptions {
  readonly excludeTabId?: number | undefined;
  readonly sourceTabId?: number | undefined;
}

export interface BackgroundBridgeAdapter {
  readonly instanceId: string;
  readonly runner: NativeRequestRunner;
  handleContentMessage(
    rawMessage: unknown,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<BridgeRejectionWire | Readonly<Record<string, unknown>>>;
  applyAuthoritativeStatus(
    response: SiteStatusReply,
    excludeOrOptions?: number | ApplyStatusOptions,
  ): Promise<number>;
  refreshTrackedTabs(
    trigger: BackgroundRefreshTrigger,
    details?: { readonly windowId?: number | undefined; readonly tabId?: number | undefined },
    options?: BridgeCallOptions,
  ): Promise<number>;
  clearTabHealth(tabId: number): void;
  getTabPluginHealth(tabId: number | undefined, siteId: string): PluginHealth;
  hasTabPluginReport(tabId: number | undefined, siteId: string): boolean;
  shutdownForRestart(): void;
}

const MAX_TRACKED_ENTRIES = 64;
const SCHEMA_VERSION = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);

function setBounded<K, V>(map: Map<K, V>, key: K, value: V): void {
  map.delete(key);
  map.set(key, value);
  if (map.size > MAX_TRACKED_ENTRIES) {
    const oldest = map.keys().next().value;
    if (oldest !== undefined) map.delete(oldest);
  }
}

function statusSignature(status: SiteStatus, activeQuestions: number): string {
  const kind = "reason" in status ? `${status.kind}.${status.reason}` : status.kind;
  return `${kind}:${String(activeQuestions)}`;
}

function resolveTransition(
  prevRev: EffectiveStateRevision | null,
  nextRev: EffectiveStateRevision,
  entry: SiteStatusEntry,
): SiteStateTransition {
  if (entry.status.kind !== "on" || entry.activeQuestions <= 0) return "stopAndReveal";
  const onlyWaitChanged =
    prevRev !== null &&
    EFFECTIVE_REVISION_KEYS.every((k) =>
      k === "decisionSettingsRevision" ? prevRev[k] !== nextRev[k] : prevRev[k] === nextRev[k],
    );
  // ponytail: Conservative reClassify on filterRevision changes until task 075 adds cached reEvaluateCached.
  return onlyWaitChanged ? "updateWaitSettings" : "reClassify";
}

function rej(
  code: BridgeErrorCode,
  field: string | null = null,
  requestId: string | null = null,
  retryable = false,
): BridgeRejectionWire {
  return toBridgeRejectionWire(createBridgeError(code, field, requestId, retryable));
}

/** Create the background bridge adapter for content->background->native handshakes and refresh broadcasts. */
export function createBackgroundBridgeAdapter(
  config: BackgroundBridgeOptions,
): BackgroundBridgeAdapter {
  const nowMs = config.nowMs ?? (() => Date.now());
  const requestRing = createBoundedRequestRing();
  const runner = config.runner ?? createNativeRequestRunner(config);
  interface RecordedTabHealth {
    readonly pageSessionId: string;
    readonly health: PluginHealth;
  }
  const tabHealth = new Map<string, RecordedTabHealth>();
  const tabActiveSession = new Map<string, string>();
  const trackedTabs = new Map<number, string>();
  const trackedTabUrls = new Map<number, string>();
  const lastSiteSignature = new Map<string, string>();
  const inFlightStatus = new Map<string, Promise<BridgeOutcome<NativeResponseMessage>>>();
  let lastRevision: EffectiveStateRevision | null = null;
  let seq = 0;
  let activationCounter = 0;

  function tabSiteKey(tabId: number, siteId: string): string {
    return `${String(tabId)}:${siteId}`;
  }

  function recordTabHealth(
    tabId: number | undefined,
    siteId: string,
    pageSessionId: string,
    health: PluginHealth,
  ): void {
    if (tabId === undefined) return;
    const key = tabSiteKey(tabId, siteId);
    const activeSession = tabActiveSession.get(key);
    if (activeSession !== undefined && activeSession !== pageSessionId) return;
    setBounded(tabHealth, key, { pageSessionId, health });
  }

  function resetStaleTabHealthForSession(
    tabId: number | undefined,
    siteId: string,
    pageSessionId: string,
  ): void {
    if (tabId === undefined) return;
    const key = tabSiteKey(tabId, siteId);
    const prevSession = tabActiveSession.get(key);
    setBounded(tabActiveSession, key, pageSessionId);
    const existing = tabHealth.get(key);
    if (
      (prevSession !== undefined && prevSession !== pageSessionId) ||
      (existing !== undefined && existing.pageSessionId !== pageSessionId)
    ) {
      tabHealth.delete(key);
    }
  }

  function getTabPluginHealth(tabId: number | undefined, siteId: string): PluginHealth {
    return tabId === undefined
      ? { kind: "ok" }
      : (tabHealth.get(tabSiteKey(tabId, siteId))?.health ?? { kind: "ok" });
  }

  function hasTabPluginReport(tabId: number | undefined, siteId: string): boolean {
    return tabId !== undefined && tabHealth.has(tabSiteKey(tabId, siteId));
  }

  function clearTabHealth(tabId: number): void {
    trackedTabs.delete(tabId);
    trackedTabUrls.delete(tabId);
    const prefix = `${String(tabId)}:`;
    for (const key of [...tabHealth.keys()]) {
      if (key.startsWith(prefix)) tabHealth.delete(key);
    }
    for (const key of [...tabActiveSession.keys()]) {
      if (key.startsWith(prefix)) tabActiveSession.delete(key);
    }
  }

  function msgHeader(requestId: string, schemaVersion = SCHEMA_VERSION) {
    return { schemaVersion, requiredCapabilities: [] as const, requestId };
  }

  async function broadcastSiteState(
    entry: SiteStatusEntry,
    resp: SiteStatusReply,
    prevRev: EffectiveStateRevision | null,
    excludeTabId?: number,
  ): Promise<number> {
    const transition = resolveTransition(prevRev, resp.effectiveRevision, entry);
    seq += 1;
    const wire = encodeContractMessageObject({
      ...msgHeader(`req-bg-bcast-${String(seq)}`, resp.schemaVersion),
      type: "SiteStateChanged",
      siteId: entry.siteId,
      status: entry.status,
      activeQuestions: entry.activeQuestions,
      effectiveRevision: resp.effectiveRevision,
      transition,
      waitSettings: resp.waitSettings,
      reSubmitVisibleItems: transition === "reEvaluateCached" || transition === "reClassify",
    });
    const deliveries: Promise<unknown>[] = [];
    for (const [tabId, tabSite] of [...trackedTabs.entries()]) {
      if (tabSite !== entry.siteId || tabId === excludeTabId) continue;
      if (config.onBroadcastToTab !== undefined) {
        deliveries.push(config.onBroadcastToTab(tabId, wire));
      } else if (config.api?.tabs?.sendMessage !== undefined) {
        deliveries.push(config.api.tabs.sendMessage(tabId, wire));
      }
    }
    if (deliveries.length > 0) await Promise.allSettled(deliveries);
    return deliveries.length;
  }

  async function applyAuthoritativeStatus(
    response: SiteStatusReply,
    excludeOrOptions?: number | ApplyStatusOptions,
  ): Promise<number> {
    if (lastRevision !== null && isOlderRevision(response.effectiveRevision, lastRevision)) {
      return 0;
    }
    const excludeTabId =
      typeof excludeOrOptions === "number" ? excludeOrOptions : excludeOrOptions?.excludeTabId;
    const prevRev = lastRevision;
    const revChanged = prevRev !== null && !revisionsEqual(prevRev, response.effectiveRevision);
    lastRevision = response.effectiveRevision;
    await syncToolbarBadge(config.api, computeToolbarBadgeText(response));

    let sent = 0;
    for (const entry of response.sites) {
      // Page-local extraction degradation and host-specific Safari access apply only to the checked tab/host.
      if (
        (entry.status.kind === "degraded" && entry.status.reason === "extractionBroken") ||
        entry.status.kind === "needsSafariAccess"
      ) {
        continue;
      }
      const nextSig = statusSignature(entry.status, entry.activeQuestions);
      const prevSig = lastSiteSignature.get(entry.siteId);
      setBounded(lastSiteSignature, entry.siteId, nextSig);
      if (revChanged || (prevSig !== undefined && prevSig !== nextSig)) {
        sent += await broadcastSiteState(entry, response, prevRev, excludeTabId);
      }
    }
    return sent;
  }

  async function resolveSiteAccess(
    siteId: string,
    pageUrl?: string,
  ): Promise<"granted" | "notGranted" | "unknown"> {
    if (config.resolveSiteAccess !== undefined) return config.resolveSiteAccess(siteId, pageUrl);
    const site = config.catalog?.sites.find((s) => s.siteId === siteId);
    if (site === undefined) return "unknown";
    return resolveSafariAccessForSite(site, config.api, pageUrl);
  }

  async function queryCoalescedStatus(
    siteQueries: readonly {
      readonly siteId: string;
      readonly health: PluginHealth;
      readonly pageUrl?: string | undefined;
    }[],
    requestId: string,
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>> {
    const sorted = [...siteQueries].sort((a, b) => a.siteId.localeCompare(b.siteId));
    const safariAccess = await Promise.all(
      sorted.map(async (q) => ({
        siteId: q.siteId,
        access: await resolveSiteAccess(q.siteId, q.pageUrl),
      })),
    );
    const coalesceKey = sorted
      .map(
        (q, idx) =>
          `${q.siteId}:${safariAccess[idx]?.access ?? "unknown"}:${q.health.kind === "ok" ? "ok" : q.health.reason}`,
      )
      .join(",");
    const existing = inFlightStatus.get(coalesceKey);
    if (existing !== undefined) return existing;

    const nativeReq: NativeRequestMessage = {
      ...msgHeader(requestId),
      type: "GetSiteStatus",
      safariAccess,
      pluginHealth: sorted.map((q) => ({ siteId: q.siteId, health: q.health })),
    };
    const pending = runner.sendWithRetry(nativeReq, options);
    inFlightStatus.set(coalesceKey, pending);
    try {
      return await pending;
    } finally {
      if (inFlightStatus.get(coalesceKey) === pending) inFlightStatus.delete(coalesceKey);
    }
  }

  async function refreshTrackedTabs(
    trigger: BackgroundRefreshTrigger,
    details?: { readonly windowId?: number | undefined; readonly tabId?: number | undefined },
    options?: BridgeCallOptions,
  ): Promise<number> {
    if (runner.isShutdown() || trackedTabs.size === 0) return 0;
    if (
      trigger === "focus" &&
      details?.windowId !== undefined &&
      details.windowId === (config.api?.windows?.WINDOW_ID_NONE ?? -1)
    ) {
      return 0;
    }
    const siteIds =
      trigger === "tabActivated"
        ? details?.tabId !== undefined && trackedTabs.has(details.tabId)
          ? [trackedTabs.get(details.tabId) as string]
          : []
        : [...new Set(trackedTabs.values())];
    if (siteIds.length === 0) return 0;

    seq += 1;
    const queries = siteIds.map((siteId) => ({
      siteId,
      health:
        trigger === "tabActivated"
          ? getTabPluginHealth(details?.tabId, siteId)
          : ({ kind: "ok" } as const),
      pageUrl:
        trigger === "tabActivated" && details?.tabId !== undefined
          ? trackedTabUrls.get(details.tabId)
          : undefined,
    }));
    const outcome = await queryCoalescedStatus(
      queries,
      `req-bg-${trigger}-${String(seq)}`,
      options,
    );
    return outcome.kind === "ok" && outcome.value.type === "GetSiteStatusResponse"
      ? applyAuthoritativeStatus(outcome.value)
      : 0;
  }

  async function handleContentMessage(
    rawMessage: unknown,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<BridgeRejectionWire | Readonly<Record<string, unknown>>> {
    if (runner.isShutdown()) return rej("background_restarted", null, null, true);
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
      return rej("origin_mismatch", "origin", message.requestId);
    }
    if (options?.deadlineEpochMs !== undefined && nowMs() >= options.deadlineEpochMs) {
      return rej("deadline_expired", "deadline", message.requestId);
    }
    if (!requestRing.recordIfNew(message.requestId)) {
      return rej("duplicate_request", "requestId", message.requestId);
    }
    if (message.type !== "ReportPluginHealth" && message.type !== "GetPageState") {
      return rej("unsupported_operation", "type", message.requestId);
    }
    const senderUrl = sender?.url ?? sender?.tab?.url ?? senderRes.origin;
    if (!siteIdMatchesTrustedHost(message.siteId, senderRes.host, senderUrl, config.catalog)) {
      return rej("origin_mismatch", "siteId", message.requestId);
    }
    const tabId = sender?.tab?.id;
    if (message.type === "ReportPluginHealth") {
      recordTabHealth(tabId, message.siteId, message.pageSessionId, message.health);
      return { ok: true, requestId: message.requestId };
    }
    resetStaleTabHealthForSession(tabId, message.siteId, message.pageSessionId);
    if (tabId !== undefined) {
      setBounded(trackedTabs, tabId, message.siteId);
      setBounded(trackedTabUrls, tabId, senderUrl);
    }

    const nativeOutcome = await queryCoalescedStatus(
      [
        {
          siteId: message.siteId,
          health: getTabPluginHealth(tabId, message.siteId),
          pageUrl: senderUrl,
        },
      ],
      message.requestId,
      options,
    );
    if (nativeOutcome.kind !== "ok") return toBridgeRejectionWire(nativeOutcome.error);
    if (nativeOutcome.value.type !== "GetSiteStatusResponse") {
      return rej("malformed_payload", "type", message.requestId);
    }

    const entry = nativeOutcome.value.sites.find((s) => s.siteId === message.siteId);
    if (entry === undefined) return rej("malformed_payload", "sites", message.requestId);
    // Do not block the requesting tab's PageStateResponse on sibling tab broadcasts or badge updates.
    void applyAuthoritativeStatus(nativeOutcome.value, tabId);

    const activationToken =
      entry.status.kind === "on" && entry.activeQuestions > 0
        ? { instanceId: config.instanceId, counter: ++activationCounter }
        : null;

    return encodeContractMessageObject({
      ...msgHeader(message.requestId, nativeOutcome.value.schemaVersion),
      type: "PageStateResponse",
      siteId: message.siteId,
      pageSessionId: message.pageSessionId,
      status: entry.status,
      activeQuestions: entry.activeQuestions,
      effectiveRevision: nativeOutcome.value.effectiveRevision,
      waitSettings: nativeOutcome.value.waitSettings,
      activationToken,
    });
  }

  return {
    instanceId: config.instanceId,
    runner,
    handleContentMessage,
    applyAuthoritativeStatus,
    refreshTrackedTabs,
    clearTabHealth,
    getTabPluginHealth,
    hasTabPluginReport,
    shutdownForRestart: () => {
      runner.shutdownForRestart();
    },
  };
}
