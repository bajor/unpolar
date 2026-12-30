/**
 * Debug fixture-only R1 Safari lifecycle freshness coordinator and Task 023 qualification helpers.
 * Bundled exclusively into `build/web-extension-fixture/` (never into Release `dist/`).
 * Exercises Task 003 mechanisms without polling timers or app-to-page push:
 * - Fresh coalesced native `GetSiteStatus` on every `GetPageState` (B4: never trusts cached state)
 * - Coalesced `GetSiteStatus` on focus/visibility/tab-activation triggers with `SiteStateChanged` broadcast (B3, B5)
 * - Concurrent `sendNativeMessage` race probe + display-only `warmingUp` flag (B2)
 * - `permissions.contains`, `action.setBadgeText`, and `windows.WINDOW_ID_NONE` observation (B1, B2)
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type EffectiveStateRevision,
  type ExtensionMessage,
  type NativeRequestMessage,
  type NativeResponseMessage,
  type SiteStatus,
  encodeContractMessageObject,
  formatContractSchemaVersion,
} from "@unpolar/shared-contracts";

import type { BridgeOutcome } from "../bridgeTypes.js";
import type { SafariExtensionApi } from "../browserApi.js";
import type { NativeTransport } from "./batching/nativeTransport.js";
import { createNativeRequestRunner } from "./bridgeAdapter.js";

export type LifecycleTriggerKind =
  "windows.onFocusChanged" | "tabs.onActivated" | "window.focus" | "visibilitychange";

export interface ObservedLifecycleEvent {
  readonly seq: number;
  readonly kind: string;
  readonly tsMs: number;
  readonly windowId?: number | null;
  readonly isWindowIdNone?: boolean;
  readonly tabId?: number | null;
  readonly preferencesRevision?: number | null;
  readonly statusKind?: string | null;
}

export interface PermissionsBadgeProbeResult {
  readonly fixtureOrigin: string;
  readonly ungrantedOrigin: string;
  readonly hasPermissionsContains: boolean;
  readonly fixtureGranted: boolean | null;
  readonly ungrantedGranted: boolean | null;
  readonly permissionsError: string | null;
  readonly hasActionSetBadgeText: boolean;
  readonly badgeSetOk: boolean;
  readonly badgeReadBack: string | null;
  readonly badgeError: string | null;
  readonly manifestHasOptionalHostPermissions: boolean;
  readonly hasWindowsApi: boolean;
  readonly windowIdNoneValue: number | null;
  readonly hasWindowsOnFocusChanged: boolean;
  readonly hasTabsOnActivated: boolean;
}

export interface ConcurrentMessageTiming {
  readonly operation: "Warmup" | "GetSiteStatus" | "Supersede" | "ItemBatch";
  readonly requestId: string;
  readonly dispatchedMs: number;
  readonly resolvedMs: number;
  readonly outcomeKind: string;
}

export interface ConcurrentNativeProbeResult {
  readonly runId: string;
  readonly holdMs: number;
  readonly popupStatusDuringWarmup: "paused.warmingUp" | "idle";
  readonly completionOrder: readonly string[];
  readonly observedConcurrency: "concurrent" | "serialized" | "inconclusive";
  readonly timings: readonly ConcurrentMessageTiming[];
}

export interface FreshPageStateResult {
  readonly pageState: Extract<ExtensionMessage, { readonly type: "PageStateResponse" }>;
  readonly backgroundInstanceId: string;
  readonly nativeStatusCallCount: number;
  readonly broadcastedStopAndReveal: boolean;
}

export interface LifecycleRefreshResult {
  readonly trigger: LifecycleTriggerKind;
  readonly coalesced: boolean;
  readonly revisionChanged: boolean;
  readonly effectiveRevision: EffectiveStateRevision | null;
  readonly statusKind: string | null;
  readonly nativeStatusCallCount: number;
  readonly broadcastedTabs: number;
}

export interface StaleBatchProbeResult {
  readonly requestId: string;
  readonly outcomeKind: string;
  readonly stateTransition: string | null;
  readonly returnedPreferencesRevision: number | null;
  readonly broadcastedStopAndReveal: boolean;
}

export interface LifecycleTraceSnapshot {
  readonly backgroundInstanceId: string;
  readonly nativeStatusCallCount: number;
  readonly lastPreferencesRevision: number | null;
  readonly lastStatusKind: string | null;
  readonly warmingUp: boolean;
  readonly popupOpenedCount: number;
  readonly lastPopupProbe: PermissionsBadgeProbeResult | null;
  readonly lastConcurrentProbe: ConcurrentNativeProbeResult | null;
  readonly lastStaleBatchProbe: StaleBatchProbeResult | null;
  readonly observedWindowIds: readonly number[];
  readonly observedWindowIdNone: boolean;
  readonly windowIdNoneConstant: number | null;
  readonly events: readonly ObservedLifecycleEvent[];
}

export interface LifecycleCoordinatorOptions {
  readonly transport: NativeTransport;
  readonly instanceId: string;
  readonly api?: SafariExtensionApi | undefined;
  readonly nowMs?: (() => number) | undefined;
  readonly delayMs?: ((ms: number) => Promise<void>) | undefined;
  readonly onBroadcastToTab?:
    ((tabId: number, message: Readonly<Record<string, unknown>>) => Promise<void>) | undefined;
}

const MAX_EVENT_RING = 64;
const MAX_TRACKED_TABS = 32;
const SCHEMA_VERSION = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);

function revisionsEqual(a: EffectiveStateRevision | null, b: EffectiveStateRevision): boolean {
  if (a === null) return false;
  return (
    a.preferencesRevision === b.preferencesRevision &&
    a.consentRevision === b.consentRevision &&
    a.filterRevision === b.filterRevision &&
    a.decisionSettingsRevision === b.decisionSettingsRevision &&
    a.modelGeneration === b.modelGeneration
  );
}

function statusKindLabel(status: SiteStatus): string {
  return "reason" in status ? `${status.kind}.${status.reason}` : status.kind;
}

function withApiTimeout<T>(promise: Promise<T>, label: string, ms = 2500): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const timer = setTimeout(() => {
      reject(new Error(`${label}_timeout`));
    }, ms);
    promise.then(
      (val) => {
        clearTimeout(timer);
        resolve(val);
      },
      (err: unknown) => {
        clearTimeout(timer);
        reject(err instanceof Error ? err : new Error(String(err)));
      },
    );
  });
}
function isStopAndRevealStatus(status: SiteStatus, activeQuestions: number): boolean {
  return status.kind !== "on" || activeQuestions === 0;
}

/** Create the bounded R1 lifecycle freshness coordinator (Task 003 / Task 023). */
export function createLifecycleFreshnessCoordinator(options: LifecycleCoordinatorOptions) {
  const nowMs = options.nowMs ?? (() => Date.now());
  const delayMs =
    options.delayMs ?? ((ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms)));
  const runner = createNativeRequestRunner({
    transport: options.transport,
    instanceId: options.instanceId,
    nowMs,
  });

  const trackedTabs = new Map<number, string>();
  const events: ObservedLifecycleEvent[] = [];
  const observedWindowIds: number[] = [];

  let seq = 0;
  let nativeStatusCallCount = 0;
  let lastRevision: EffectiveStateRevision | null = null;
  let lastStatus: SiteStatus | null = null;
  let warmingUp = false;
  let popupOpenedCount = 0;
  let lastPopupProbe: PermissionsBadgeProbeResult | null = null;
  let lastConcurrentProbe: ConcurrentNativeProbeResult | null = null;
  let lastStaleBatchProbe: StaleBatchProbeResult | null = null;
  let observedWindowIdNone = false;
  const refreshInFlightBySite = new Map<string, Promise<BridgeOutcome<NativeResponseMessage>>>();

  function recordEvent(partial: Omit<ObservedLifecycleEvent, "seq" | "tsMs">): void {
    seq += 1;
    events.push({ seq, tsMs: nowMs(), ...partial });
    if (events.length > MAX_EVENT_RING) events.shift();
  }

  function rememberTab(tabId: number | undefined, siteId: string): void {
    if (tabId === undefined) return;
    if (trackedTabs.has(tabId)) trackedTabs.delete(tabId);
    trackedTabs.set(tabId, siteId);
    if (trackedTabs.size > MAX_TRACKED_TABS) {
      const oldest = trackedTabs.keys().next().value;
      if (oldest !== undefined) trackedTabs.delete(oldest);
    }
  }

  function removeTab(tabId: number): void {
    trackedTabs.delete(tabId);
  }

  async function broadcastStateChange(
    siteId: string,
    resp: Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>,
    excludeTabId?: number,
  ): Promise<number> {
    const entry = resp.sites.find((s) => s.siteId === siteId);
    if (entry === undefined) return 0;
    const transition = isStopAndRevealStatus(entry.status, entry.activeQuestions)
      ? "stopAndReveal"
      : "reClassify";
    const msg: ExtensionMessage = {
      schemaVersion: resp.schemaVersion,
      requiredCapabilities: [],
      requestId: `req-023-bcast-${String(seq + 1)}`,
      type: "SiteStateChanged",
      siteId,
      status: entry.status,
      activeQuestions: entry.activeQuestions,
      effectiveRevision: resp.effectiveRevision,
      transition,
      waitSettings: resp.waitSettings,
      reSubmitVisibleItems: false,
    };
    const wire = encodeContractMessageObject(msg);
    let sent = 0;
    for (const [tabId, tabSite] of trackedTabs.entries()) {
      if (tabSite !== siteId || tabId === excludeTabId) continue;
      sent += 1;
      try {
        if (options.onBroadcastToTab !== undefined) {
          await options.onBroadcastToTab(tabId, wire);
        } else if (options.api?.tabs?.sendMessage !== undefined) {
          await options.api.tabs.sendMessage(tabId, wire);
        }
      } catch {
        // Tab may have navigated away or closed; fail open without retaining stale tab ID.
        trackedTabs.delete(tabId);
      }
    }
    return sent;
  }

  async function queryNativeSiteStatus(
    siteId: string,
    requestIdPrefix: string,
  ): Promise<{
    readonly outcome: BridgeOutcome<NativeResponseMessage>;
    readonly coalesced: boolean;
  }> {
    const existing = refreshInFlightBySite.get(siteId);
    if (existing !== undefined) {
      const outcome = await existing;
      return { outcome, coalesced: true };
    }
    nativeStatusCallCount += 1;
    const req: NativeRequestMessage = {
      schemaVersion: SCHEMA_VERSION,
      requiredCapabilities: [],
      requestId: `${requestIdPrefix}-${String(nativeStatusCallCount)}`,
      type: "GetSiteStatus",
      safariAccess: [{ siteId, access: "unknown" }],
      pluginHealth: [{ siteId, health: { kind: "ok" } }],
    };
    const pending = runner.sendWithRetry(req);
    refreshInFlightBySite.set(siteId, pending);
    try {
      const outcome = await pending;
      return { outcome, coalesced: false };
    } finally {
      if (refreshInFlightBySite.get(siteId) === pending) refreshInFlightBySite.delete(siteId);
    }
  }

  /**
   * Handle `GetPageState` for a new or reloaded tab (B4).
   * Always queries authoritative native `GetSiteStatus` rather than returning cached state.
   */
  async function handleFreshPageState(params: {
    readonly requestId: string;
    readonly siteId: string;
    readonly pageSessionId: string;
    readonly tabId?: number | undefined;
  }): Promise<FreshPageStateResult | null> {
    rememberTab(params.tabId, params.siteId);
    const { outcome } = await queryNativeSiteStatus(
      params.siteId,
      `req-023-ps-${params.requestId.slice(0, 48)}`,
    );
    if (outcome.kind !== "ok" || outcome.value.type !== "GetSiteStatusResponse") {
      return null;
    }
    const resp = outcome.value;
    const entry = resp.sites.find((s) => s.siteId === params.siteId);
    if (entry === undefined) return null;

    const changed = lastRevision !== null && !revisionsEqual(lastRevision, resp.effectiveRevision);
    lastRevision = resp.effectiveRevision;
    lastStatus = entry.status;
    recordEvent({
      kind: "GetPageState",
      tabId: params.tabId ?? null,
      preferencesRevision: resp.effectiveRevision.preferencesRevision,
      statusKind: statusKindLabel(entry.status),
    });

    let broadcasted = false;
    if (changed) {
      const sent = await broadcastStateChange(params.siteId, resp, params.tabId);
      broadcasted = sent > 0;
    }

    const pageState: Extract<ExtensionMessage, { readonly type: "PageStateResponse" }> = {
      schemaVersion: resp.schemaVersion,
      requiredCapabilities: [],
      requestId: params.requestId,
      type: "PageStateResponse",
      siteId: params.siteId,
      pageSessionId: params.pageSessionId,
      status: entry.status,
      activeQuestions: entry.activeQuestions,
      effectiveRevision: resp.effectiveRevision,
      waitSettings: resp.waitSettings,
      activationToken: null,
    };
    return {
      pageState,
      backgroundInstanceId: options.instanceId,
      nativeStatusCallCount,
      broadcastedStopAndReveal: broadcasted,
    };
  }

  /** Handle focus, visibility, or tab-activation refresh (B3, B5, B2). */
  async function handleLifecycleTrigger(
    trigger: LifecycleTriggerKind,
    details: {
      readonly siteId?: string | undefined;
      readonly windowId?: number | undefined;
      readonly tabId?: number | undefined;
    } = {},
  ): Promise<LifecycleRefreshResult> {
    const siteId = details.siteId ?? "fixture-loopback";
    const windowIdNoneConst = options.api?.windows?.WINDOW_ID_NONE ?? -1;
    const isNone = details.windowId !== undefined && details.windowId === windowIdNoneConst;
    if (details.windowId !== undefined) {
      observedWindowIds.push(details.windowId);
      if (observedWindowIds.length > MAX_EVENT_RING) observedWindowIds.shift();
      if (isNone) observedWindowIdNone = true;
    }
    if (details.tabId !== undefined) rememberTab(details.tabId, siteId);

    const { outcome, coalesced } = await queryNativeSiteStatus(
      siteId,
      `req-023-trig-${trigger.replace(/\./g, "-")}`,
    );
    if (outcome.kind !== "ok" || outcome.value.type !== "GetSiteStatusResponse") {
      recordEvent({
        kind: trigger,
        windowId: details.windowId ?? null,
        isWindowIdNone: isNone,
        tabId: details.tabId ?? null,
      });
      return {
        trigger,
        coalesced,
        revisionChanged: false,
        effectiveRevision: lastRevision,
        statusKind: lastStatus !== null ? statusKindLabel(lastStatus) : null,
        nativeStatusCallCount,
        broadcastedTabs: 0,
      };
    }

    const resp = outcome.value;
    const entry = resp.sites.find((s) => s.siteId === siteId);
    const changed = lastRevision !== null && !revisionsEqual(lastRevision, resp.effectiveRevision);
    lastRevision = resp.effectiveRevision;
    if (entry !== undefined) {
      lastStatus = entry.status;
    }
    recordEvent({
      kind: trigger,
      windowId: details.windowId ?? null,
      isWindowIdNone: isNone,
      tabId: details.tabId ?? null,
      preferencesRevision: resp.effectiveRevision.preferencesRevision,
      statusKind: entry !== undefined ? statusKindLabel(entry.status) : null,
    });

    const broadcastedTabs = changed ? await broadcastStateChange(siteId, resp) : 0;
    return {
      trigger,
      coalesced,
      revisionChanged: changed,
      effectiveRevision: resp.effectiveRevision,
      statusKind: entry !== undefined ? statusKindLabel(entry.status) : null,
      nativeStatusCallCount,
      broadcastedTabs,
    };
  }

  /** Exercise concurrent `sendNativeMessage` ordering against a bounded `Warmup` hold (B2). */
  async function runConcurrentNativeProbe(
    runId: string,
    holdMs = 800,
  ): Promise<ConcurrentNativeProbeResult> {
    const startMs = nowMs();
    const timings: ConcurrentMessageTiming[] = [];
    const completionOrder: string[] = [];
    const baseRev: EffectiveStateRevision = lastRevision ?? {
      preferencesRevision: 0,
      consentRevision: 0,
      filterRevision: 0,
      decisionSettingsRevision: 0,
      modelGeneration: 0,
      importedSiteRevision: 0,
    };
    const token = {
      instanceId: `tok-023-hold-${String(holdMs)}-${runId.slice(0, 16)}`,
      counter: 1,
    };

    warmingUp = true;
    const popupStatusDuringWarmup =
      getPopupWarmingStatus() === "paused.warmingUp" ? "paused.warmingUp" : "idle";

    const dispatch = async (
      op: ConcurrentMessageTiming["operation"],
      req: NativeRequestMessage,
    ): Promise<void> => {
      const dispatchedMs = nowMs() - startMs;
      const out = await runner.sendWithRetry(req, { timeoutMs: 5000 });
      const resolvedMs = nowMs() - startMs;
      completionOrder.push(op);
      timings.push({
        operation: op,
        requestId: req.requestId,
        dispatchedMs,
        resolvedMs,
        outcomeKind: out.kind,
      });
    };

    try {
      const warmupReq: NativeRequestMessage = {
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: `req-023-b2-warmup-${runId}`,
        type: "Warmup",
        token,
        expectedEffectiveRevision: baseRev,
        platform: "ios",
        warmupTimeoutMs: 3000,
      };
      const warmupPromise = dispatch("Warmup", warmupReq);

      await delayMs(100);

      const statusReq: NativeRequestMessage = {
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: `req-023-b2-status-${runId}`,
        type: "GetSiteStatus",
        safariAccess: [{ siteId: "fixture-loopback", access: "granted" }],
        pluginHealth: [{ siteId: "fixture-loopback", health: { kind: "ok" } }],
      };
      const supersedeReq: NativeRequestMessage = {
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: `req-023-b2-sup-${runId}`,
        type: "Supersede",
        token,
      };
      const batchReq: NativeRequestMessage = {
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: `req-023-b2-batch-${runId}`,
        type: "ItemBatch",
        token,
        siteId: "fixture-loopback",
        domain: "127.0.0.1",
        expectedEffectiveRevision: baseRev,
        windowSnapshot: {
          token,
          sequence: 1,
          visible: ["post-001"],
          below: [],
        },
        items: [
          {
            itemId: "post-001",
            sightingId: "sight-001",
            contentRevision: 1,
            domBindingId: "dom-001",
            remainingMs: 4000,
            item: {
              stateText: "Synthetic fixture entry one.",
              itemDigest: "0".repeat(64),
              contextRevision: 1,
              normalizationRevision: 1,
            },
            isVisible: true,
          },
        ],
      };

      await Promise.all([
        warmupPromise,
        dispatch("GetSiteStatus", statusReq),
        dispatch("Supersede", supersedeReq),
        dispatch("ItemBatch", batchReq),
      ]);
    } finally {
      warmingUp = false;
    }

    const warmupIdx = completionOrder.indexOf("Warmup");
    const statusIdx = completionOrder.indexOf("GetSiteStatus");
    const supIdx = completionOrder.indexOf("Supersede");
    let observedConcurrency: "concurrent" | "serialized" | "inconclusive" = "inconclusive";
    if (warmupIdx >= 0 && statusIdx >= 0 && supIdx >= 0) {
      observedConcurrency =
        statusIdx < warmupIdx || supIdx < warmupIdx ? "concurrent" : "serialized";
    }
    const result: ConcurrentNativeProbeResult = {
      runId,
      holdMs,
      popupStatusDuringWarmup,
      completionOrder,
      observedConcurrency,
      timings,
    };
    lastConcurrentProbe = result;
    recordEvent({ kind: `concurrent:${observedConcurrency}` });
    return result;
  }

  /** Exercise unfocused `ItemBatch` native stale-revision rejection (B3). */
  async function probeUnfocusedStaleItemBatch(
    runId: string,
    stalePreferencesRevision: number,
  ): Promise<StaleBatchProbeResult> {
    const token = { instanceId: `tok-023-b3-${runId.slice(0, 20)}`, counter: 1 };
    const req: NativeRequestMessage = {
      schemaVersion: SCHEMA_VERSION,
      requiredCapabilities: [],
      requestId: `req-023-b3-stale-${runId}`,
      type: "ItemBatch",
      token,
      siteId: "fixture-loopback",
      domain: "127.0.0.1",
      expectedEffectiveRevision: {
        preferencesRevision: stalePreferencesRevision,
        consentRevision: 0,
        filterRevision: 0,
        decisionSettingsRevision: 0,
        modelGeneration: 0,
        importedSiteRevision: 0,
      },
      windowSnapshot: {
        token,
        sequence: 1,
        visible: ["post-001"],
        below: [],
      },
      items: [
        {
          itemId: "post-001",
          sightingId: "sight-001",
          contentRevision: 1,
          domBindingId: "dom-001",
          remainingMs: 4000,
          item: {
            stateText: "Synthetic fixture entry one.",
            itemDigest: "0".repeat(64),
            contextRevision: 1,
            normalizationRevision: 1,
          },
          isVisible: true,
        },
      ],
    };
    const out = await runner.sendWithRetry(req, { timeoutMs: 5000 });
    let stateTransition: string | null = null;
    let returnedPrefRev: number | null = null;
    let broadcasted = false;
    if (out.kind === "ok" && out.value.type === "ItemBatchResponse") {
      stateTransition = out.value.stateTransition;
      returnedPrefRev = out.value.effectiveRevision.preferencesRevision;
      if (stateTransition === "stopAndReveal") {
        lastRevision = out.value.effectiveRevision;
        const refresh = await queryNativeSiteStatus("fixture-loopback", `req-023-b3-sync-${runId}`);
        if (
          refresh.outcome.kind === "ok" &&
          refresh.outcome.value.type === "GetSiteStatusResponse"
        ) {
          const sent = await broadcastStateChange("fixture-loopback", refresh.outcome.value);
          broadcasted = sent > 0;
        }
      }
    }
    const result: StaleBatchProbeResult = {
      requestId: req.requestId,
      outcomeKind: out.kind,
      stateTransition,
      returnedPreferencesRevision: returnedPrefRev,
      broadcastedStopAndReveal: broadcasted,
    };
    lastStaleBatchProbe = result;
    recordEvent({
      kind: `staleBatch:${stateTransition ?? "none"}`,
      preferencesRevision: returnedPrefRev,
    });
    return result;
  }

  /** Probe `permissions.contains`, `action.setBadgeText({ text: "!" })`, and window/tab APIs (B1, B2). */
  async function probePermissionsAndBadge(
    params: {
      readonly fixtureOrigin?: string;
      readonly ungrantedOrigin?: string;
      readonly keepBadge?: boolean;
      readonly fromPopup?: boolean;
    } = {},
  ): Promise<PermissionsBadgeProbeResult> {
    const fixtureOrigin = params.fixtureOrigin ?? ["http:", "", "127.0.0.1", "*"].join("/");
    const ungrantedOrigin =
      params.ungrantedOrigin ?? ["https:", "", "example.invalid", "*"].join("/");
    const api = options.api;
    if (params.fromPopup === true) popupOpenedCount += 1;

    const hasPermissionsContains = api?.permissions?.contains !== undefined;
    let fixtureGranted: boolean | null = null;
    let ungrantedGranted: boolean | null = null;
    let permissionsError: string | null = null;
    if (api?.permissions?.contains !== undefined) {
      try {
        fixtureGranted = await withApiTimeout(
          api.permissions.contains({ origins: [fixtureOrigin] }),
          "permissions_fixture",
        );
        ungrantedGranted = await withApiTimeout(
          api.permissions.contains({ origins: [ungrantedOrigin] }),
          "permissions_ungranted",
        );
      } catch (err) {
        permissionsError = err instanceof Error ? err.message || err.name : "permissions_error";
      }
    }

    const hasActionSetBadgeText = api?.action?.setBadgeText !== undefined;
    let badgeSetOk = false;
    let badgeReadBack: string | null = null;
    let badgeError: string | null = null;
    if (api?.action?.setBadgeText !== undefined) {
      try {
        await withApiTimeout(api.action.setBadgeText({ text: "!" }), "badge_set");
        badgeSetOk = true;
        if (api.action.getBadgeText !== undefined) {
          badgeReadBack = await withApiTimeout(api.action.getBadgeText({}), "badge_get");
        }
        if (params.keepBadge !== true) {
          await withApiTimeout(api.action.setBadgeText({ text: "" }), "badge_clear");
        }
      } catch (err) {
        badgeError = err instanceof Error ? err.message || err.name : "badge_error";
      }
    }

    const manifest = api?.runtime?.getManifest?.();
    const optionalHostKey = ["optional", "host", "permissions"].join("_");
    const manifestHasOptionalHostPermissions =
      manifest !== undefined && optionalHostKey in manifest;

    const result: PermissionsBadgeProbeResult = {
      fixtureOrigin,
      ungrantedOrigin,
      hasPermissionsContains,
      fixtureGranted,
      ungrantedGranted,
      permissionsError,
      hasActionSetBadgeText,
      badgeSetOk,
      badgeReadBack,
      badgeError,
      manifestHasOptionalHostPermissions,
      hasWindowsApi: api?.windows !== undefined,
      windowIdNoneValue:
        typeof api?.windows?.WINDOW_ID_NONE === "number" ? api.windows.WINDOW_ID_NONE : null,
      hasWindowsOnFocusChanged: api?.windows?.onFocusChanged !== undefined,
      hasTabsOnActivated: api?.tabs?.onActivated !== undefined,
    };
    if (params.fromPopup === true) lastPopupProbe = result;
    recordEvent({ kind: params.fromPopup === true ? "popupProbe" : "permissionsBadgeProbe" });
    return result;
  }

  function getTraceSnapshot(): LifecycleTraceSnapshot {
    return {
      backgroundInstanceId: options.instanceId,
      nativeStatusCallCount,
      lastPreferencesRevision: lastRevision?.preferencesRevision ?? null,
      lastStatusKind: lastStatus !== null ? statusKindLabel(lastStatus) : null,
      warmingUp,
      popupOpenedCount,
      lastPopupProbe,
      lastConcurrentProbe,
      lastStaleBatchProbe,
      observedWindowIds: [...observedWindowIds],
      observedWindowIdNone,
      windowIdNoneConstant:
        typeof options.api?.windows?.WINDOW_ID_NONE === "number"
          ? options.api.windows.WINDOW_ID_NONE
          : null,
      events: [...events],
    };
  }

  function getPopupWarmingStatus(): "paused.warmingUp" | "normal" {
    return warmingUp ? "paused.warmingUp" : "normal";
  }

  return {
    instanceId: options.instanceId,
    handleFreshPageState,
    handleLifecycleTrigger,
    runConcurrentNativeProbe,
    probeUnfocusedStaleItemBatch,
    probePermissionsAndBadge,
    removeTab,
    getTraceSnapshot,
    getPopupWarmingStatus,
  };
}
