/**
 * Debug fixture-only MV3 background entry point wiring both the Task 021 typed bridge
 * and the Task 023 Safari lifecycle qualification canary.
 * Bundled exclusively into `build/web-extension-fixture/background.js`;
 * never imported by production Release `platform/web-extension/dist/background.js`.
 */

import {
  type SafariAccessState,
  type SiteCatalog,
  type SiteCatalogEntry,
  type SiteCatalogState,
} from "@unpolar/shared-contracts";

import { createBridgeError, toBridgeRejectionWire } from "../bridgeTypes.js";
import {
  getSafariExtensionApi,
  type ExtensionMessageSender,
  type SafariExtensionApi,
} from "../browserApi.js";
import { isPopupRequest } from "../popupProtocol.js";
import {
  createSafariNativeTransport,
  type SafariNativeTransportOptions,
} from "./batching/nativeTransport.js";
import { createBackgroundBridgeAdapter, extractTrustedSenderOrigin } from "./bridgeAdapter.js";
import { BUNDLED_SITE_CATALOG, siteCatalogStateFrom } from "./bundledCatalog.js";
import {
  createLifecycleFreshnessCoordinator,
  type LifecycleTriggerKind,
} from "./lifecycleFreshness.js";
import { createBackgroundNativeRelay } from "./nativeRelay.js";
import { createPopupBackgroundController } from "./popupController.js";
import { DEFAULT_REVEAL_LRU_CAPACITY } from "./revealLru.js";
import { matchTabUrlToSiteId, resolveSafariAccessForSite } from "./statusPresentation.js";

const FIXTURE_LOOPBACK_ORIGIN = ["http:", "", "127.0.0.1:41973"].join("/");
const FIXTURE_LOOPBACK_PATTERN = ["http:", "", "127.0.0.1", "*"].join("/");
const FIXTURE_045A_PREFIX = "/fixture-045a/";
const SAFARI_EXT_PREFIX = ["safari-web-extension:", "", ""].join("/");

export function matchFixtureTabUrlToSiteId(
  tabUrl: string | undefined,
  catalog: SiteCatalog,
): string | null {
  if (typeof tabUrl === "string" && tabUrl.length > 0) {
    try {
      const parsed = new URL(tabUrl);
      if (parsed.hostname === "127.0.0.1" && parsed.pathname.startsWith(FIXTURE_045A_PREFIX)) {
        const segment = parsed.pathname.slice(FIXTURE_045A_PREFIX.length).split("/")[0];
        const match = catalog.sites.find((s) => s.siteId === segment);
        if (match !== undefined) return match.siteId;
      }
    } catch {
      return null;
    }
  }
  return matchTabUrlToSiteId(tabUrl, catalog);
}

export async function resolveFixtureSafariAccess(
  site: SiteCatalogEntry,
  api: SafariExtensionApi | undefined,
  pageUrl?: string,
): Promise<SafariAccessState> {
  if (typeof pageUrl === "string" && pageUrl.length > 0) {
    try {
      if (new URL(pageUrl).hostname === "127.0.0.1") {
        if (typeof api?.permissions?.contains !== "function") return "unknown";
        return (await api.permissions.contains({ origins: [FIXTURE_LOOPBACK_PATTERN] }))
          ? "granted"
          : "notGranted";
      }
    } catch {
      return "unknown";
    }
  }
  return resolveSafariAccessForSite(site, api, pageUrl);
}

export interface FixtureBackgroundStatus {
  readonly mode: "inert";
  readonly siteCatalog: SiteCatalogState;
  readonly revealLruCapacity: number;
}

interface CanaryCommandMessage {
  readonly type: "Canary023";
  readonly action: string;
  readonly scenario?: string;
  readonly runId?: string;
  readonly search?: string;
  readonly trigger?: LifecycleTriggerKind;
}

function isCanaryCommand(raw: unknown): raw is CanaryCommandMessage {
  return (
    typeof raw === "object" &&
    raw !== null &&
    (raw as { readonly type?: unknown }).type === "Canary023" &&
    typeof (raw as { readonly action?: unknown }).action === "string"
  );
}

function isTrustedCanarySender(
  sender: ExtensionMessageSender | undefined,
  expectedExtensionId: string | undefined,
): boolean {
  if (
    expectedExtensionId !== undefined &&
    expectedExtensionId.length > 0 &&
    sender?.id !== undefined &&
    sender.id !== expectedExtensionId
  ) {
    return false;
  }
  if (typeof sender?.url === "string" && sender.url.startsWith(SAFARI_EXT_PREFIX)) {
    return true;
  }
  const trusted = extractTrustedSenderOrigin(sender, expectedExtensionId);
  return trusted.ok && trusted.origin === FIXTURE_LOOPBACK_ORIGIN;
}

function parseQueryParam(search: string | undefined, key: string, fallback: string): string {
  if (typeof search !== "string" || search.length === 0) return fallback;
  const val = new URLSearchParams(search).get(key);
  return val !== null && /^[A-Za-z0-9_-]{1,32}$/.test(val) ? val : fallback;
}

/** Register Debug fixture background listeners combining Task 021 bridge and Task 023 lifecycle canary. */
export function initializeFixtureLifecycleBackground(
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
  transportOptions: SafariNativeTransportOptions = {},
  catalog: SiteCatalog = BUNDLED_SITE_CATALOG,
  relayTimeoutMs?: number,
  resolveSiteAccess: typeof resolveFixtureSafariAccess = resolveFixtureSafariAccess,
): FixtureBackgroundStatus {
  const status: FixtureBackgroundStatus = Object.freeze({
    mode: "inert",
    siteCatalog: siteCatalogStateFrom(catalog),
    revealLruCapacity: DEFAULT_REVEAL_LRU_CAPACITY,
  });
  const instanceId = `bg-${String(Date.now())}-${String(Math.floor(Math.random() * 10000))}`;
  const transport = createSafariNativeTransport(api, transportOptions);
  // `undefined` = unresolved startup, `null` = confirmed focus loss (WINDOW_ID_NONE), number = focused window.
  let focusedWindowId: number | null | undefined;
  let activeTabId: number | undefined;
  let priorActiveId: number | undefined;
  let activeToken: { readonly instanceId: string; readonly counter: number } | undefined;
  let focusGen = 0;
  let pendingFocusCheck: Promise<void> | undefined;
  const tabHsGen = new Map<number, number>();
  const tabWindow = new Map<number, number>();
  const tabTokens = new Map<number, { readonly instanceId: string; readonly counter: number }>();

  const bridge = createBackgroundBridgeAdapter({
    transport,
    instanceId,
    expectedExtensionId: api?.runtime?.id,
    catalog,
    api,
    resolveSiteAccess: (siteId, pageUrl) => {
      const site = catalog.sites.find((s) => s.siteId === siteId);
      return site !== undefined
        ? resolveSiteAccess(site, api, pageUrl)
        : Promise.resolve("unknown");
    },
    onBroadcastToTab: async (tabId, msg) => {
      const m = msg as {
        readonly type?: unknown;
        readonly status?: { readonly kind?: unknown };
        readonly transition?: unknown;
        readonly activeQuestions?: unknown;
      };
      if (
        m.type === "SiteStateChanged" &&
        (m.transition === "stopAndReveal" ||
          m.status?.kind !== "on" ||
          (typeof m.activeQuestions === "number" && m.activeQuestions <= 0))
      ) {
        tabTokens.delete(tabId);
        tabHsGen.set(tabId, (tabHsGen.get(tabId) ?? 0) + 1);
        if (activeTabId === tabId) activeToken = undefined;
      }
      await api?.tabs?.sendMessage?.(tabId, msg);
    },
  });
  const lifecycle = createLifecycleFreshnessCoordinator({
    transport,
    instanceId,
    api,
  });
  const relay = createBackgroundNativeRelay({
    transport,
    instanceId,
    expectedExtensionId: api?.runtime?.id,
    api,
    isAllowedItemBatchDomain: (senderUrl, siteId, domain) => {
      try {
        const parsed = new URL(senderUrl);
        if (parsed.hostname !== "127.0.0.1" || !parsed.pathname.startsWith(FIXTURE_045A_PREFIX)) {
          return false;
        }
        if (matchFixtureTabUrlToSiteId(senderUrl, catalog) !== siteId) return false;
        const site = catalog.sites.find((s) => s.siteId === siteId);
        return site !== undefined && site.matches.some((m) => m.canonicalDomain === domain);
      } catch {
        return false;
      }
    },
  });
  const popup = createPopupBackgroundController({
    transport,
    instanceId,
    expectedExtensionId: api?.runtime?.id,
    api,
    catalog,
    runner: bridge.runner,
    getTabPluginHealth: (tabId, siteId, pageUrl) =>
      bridge.getTabPluginHealth(tabId, siteId, pageUrl),
    hasTabPluginReport: (tabId, siteId) => bridge.hasTabPluginReport(tabId, siteId),
    bumpTabGen: bridge.bumpTabGen,
    resolveCurrentSiteId: matchFixtureTabUrlToSiteId,
    resolveSafariAccess: resolveSiteAccess,
    onSiteStatusResponse: (resp, opts) => bridge.applyAuthoritativeStatus(resp, opts),
  });

  const invalidateTabHandshake = (tabId: number): void => {
    tabTokens.delete(tabId);
    tabHsGen.set(tabId, (tabHsGen.get(tabId) ?? 0) + 1);
  };

  const invalidateWindowHandshakes = (winId: number): void => {
    for (const [tid, wId] of tabWindow) {
      if (wId === winId) invalidateTabHandshake(tid);
    }
  };

  const promoteActiveTab = (nextTabId: number): void => {
    if (priorActiveId !== undefined && priorActiveId !== nextTabId) {
      invalidateTabHandshake(priorActiveId);
    }
    priorActiveId = undefined;
    if (activeTabId === nextTabId) return;
    if (activeTabId !== undefined) invalidateTabHandshake(activeTabId);
    activeTabId = nextTabId;
    activeToken = tabTokens.get(nextTabId);
  };

  const resolveFocusedActiveTab = (windowId?: number): void => {
    const query = api?.tabs?.query;
    if (typeof query !== "function") return;
    const myGen = focusGen;
    const filter =
      windowId !== undefined
        ? { active: true, windowId }
        : { active: true, lastFocusedWindow: true };
    const check = query(filter)
      .then((found) => {
        if (myGen !== focusGen || focusedWindowId === null) return;
        const tab = found.find((t) => t.active) ?? found[0];
        if (tab?.id === undefined) return;
        focusGen += 1;
        if (tab.windowId !== undefined) focusedWindowId = tab.windowId;
        promoteActiveTab(tab.id);
      })
      .catch(() => undefined)
      .finally(() => {
        if (pendingFocusCheck === check) pendingFocusCheck = undefined;
      });
    pendingFocusCheck = check;
  };
  const waitForPendingFocus = async (): Promise<void> => {
    while (
      focusedWindowId !== null &&
      activeTabId === undefined &&
      pendingFocusCheck !== undefined
    ) {
      const currentCheck = pendingFocusCheck;
      await currentCheck;
      if (pendingFocusCheck === currentCheck) break;
    }
  };
  resolveFocusedActiveTab();

  api?.runtime?.onInstalled?.addListener(() => {
    // Inert bootstrap shell; zero storage writes.
  });

  try {
    api?.windows?.onFocusChanged?.addListener((windowId) => {
      focusGen += 1;
      if (windowId === (api.windows?.WINDOW_ID_NONE ?? -1)) {
        focusedWindowId = null;
        activeTabId = undefined;
        priorActiveId = undefined;
        activeToken = undefined;
        tabTokens.clear();
        for (const [id, gen] of tabHsGen) tabHsGen.set(id, gen + 1);
      } else if (windowId !== focusedWindowId || typeof api.tabs?.query === "function") {
        // Confirmed window switch immediately revokes the old window's owner token & pending
        // handshake so A -> B -> A before queries settle cannot reuse a pre-switch token.
        if (focusedWindowId !== undefined && windowId !== focusedWindowId) {
          if (activeTabId !== undefined) invalidateTabHandshake(activeTabId);
          if (priorActiveId !== undefined) invalidateTabHandshake(priorActiveId);
          if (focusedWindowId !== null) invalidateWindowHandshakes(focusedWindowId);
          priorActiveId = undefined;
        } else if (activeTabId !== undefined) {
          priorActiveId = activeTabId;
        }
        focusedWindowId = windowId;
        activeTabId = undefined;
        activeToken = undefined;
        resolveFocusedActiveTab(windowId);
      }
      void lifecycle.handleLifecycleTrigger("windows.onFocusChanged", { windowId });
      void bridge.refreshTrackedTabs("focus", { windowId });
    });
  } catch {
    // Recorded via permissionsBadge probe if unsupported on a platform.
  }

  try {
    api?.tabs?.onActivated?.addListener((activeInfo) => {
      if (focusedWindowId !== null) {
        if (typeof api.tabs?.query === "function") {
          if (focusedWindowId === undefined) {
            // Startup window focus is still unresolved: invalidate stale startup query and re-query
            // live foreground ownership without treating activeInfo.windowId as proof of window focus.
            focusGen += 1;
            resolveFocusedActiveTab();
          } else if (activeInfo.windowId === focusedWindowId) {
            focusGen += 1;
            promoteActiveTab(activeInfo.tabId);
          }
        } else if (focusedWindowId === undefined || activeInfo.windowId === focusedWindowId) {
          focusGen += 1;
          focusedWindowId = activeInfo.windowId;
          promoteActiveTab(activeInfo.tabId);
        }
      }
      void lifecycle.handleLifecycleTrigger("tabs.onActivated", {
        tabId: activeInfo.tabId,
        windowId: activeInfo.windowId,
      });
      void bridge.refreshTrackedTabs("tabActivated", { tabId: activeInfo.tabId });
    });
    api?.tabs?.onRemoved?.addListener((tabId) => {
      tabHsGen.delete(tabId);
      tabWindow.delete(tabId);
      tabTokens.delete(tabId);
      if (priorActiveId === tabId) priorActiveId = undefined;
      if (activeTabId === tabId) {
        activeTabId = undefined;
        activeToken = undefined;
      }
      lifecycle.removeTab(tabId);
      bridge.clearTabHealth(tabId);
    });
  } catch {
    // Recorded via permissionsBadge probe if unsupported on a platform.
  }

  api?.runtime?.onMessage?.addListener((message, sender) => {
    if (isPopupRequest(message)) {
      return popup.handlePopupMessage(message, sender);
    }
    if ((message as { readonly type?: unknown } | null)?.type === "ItemBatch") {
      const msg = message as {
        readonly requestId?: unknown;
        readonly token?: { readonly instanceId?: unknown; readonly counter?: unknown };
      };
      const senderTabId = sender.tab?.id;
      const reqId = typeof msg.requestId === "string" ? msg.requestId : null;
      const matchesToken = (
        expected: { readonly instanceId: string; readonly counter: number } | undefined,
      ): boolean =>
        expected !== undefined &&
        msg.token?.instanceId === expected.instanceId &&
        msg.token.counter === expected.counter;
      const relayOpts = relayTimeoutMs !== undefined ? { timeoutMs: relayTimeoutMs } : undefined;
      if (senderTabId !== undefined && senderTabId === activeTabId && matchesToken(activeToken)) {
        return relay.relayNativeRequest(message, sender, relayOpts);
      }
      // If Tab B's handshake + initial batch raced ahead of Safari's tabs.onActivated(B), verify
      // live foreground tab ownership via tabs.query before rejecting so initial visible items are not lost.
      const candidateTok = senderTabId !== undefined ? tabTokens.get(senderTabId) : undefined;
      if (
        focusedWindowId !== null &&
        senderTabId !== undefined &&
        matchesToken(candidateTok) &&
        typeof api.tabs?.query === "function"
      ) {
        const queryFocusGen = focusGen;
        return api.tabs
          .query({ active: true, lastFocusedWindow: true })
          .then<unknown>(async (found) => {
            const liveTab = found.find((t) => t.active) ?? found[0];
            if (
              focusedWindowId !== null &&
              liveTab?.id === senderTabId &&
              matchesToken(tabTokens.get(senderTabId))
            ) {
              if (queryFocusGen === focusGen) {
                focusGen += 1;
                if (liveTab.windowId !== undefined) focusedWindowId = liveTab.windowId;
                promoteActiveTab(senderTabId);
              } else {
                await waitForPendingFocus();
              }
              if (
                activeTabId === senderTabId &&
                matchesToken(tabTokens.get(senderTabId)) &&
                matchesToken(activeToken)
              ) {
                return relay.relayNativeRequest(message, sender, relayOpts);
              }
            }
            return toBridgeRejectionWire(createBridgeError("cancelled", "token", reqId));
          })
          .catch(() => toBridgeRejectionWire(createBridgeError("cancelled", "token", reqId)));
      }
      return Promise.resolve(toBridgeRejectionWire(createBridgeError("cancelled", "token", reqId)));
    }
    if (!isCanaryCommand(message)) {
      const senderTabId = sender.tab?.id;
      const senderWinId = sender.tab?.windowId;
      const isGetPageState =
        (message as { readonly type?: unknown } | null)?.type === "GetPageState";
      const myHsGen =
        isGetPageState && senderTabId !== undefined
          ? (tabHsGen.get(senderTabId) ?? 0) + 1
          : undefined;
      if (myHsGen !== undefined && senderTabId !== undefined) {
        tabHsGen.set(senderTabId, myHsGen);
        if (senderWinId !== undefined) tabWindow.set(senderTabId, senderWinId);
      }
      const myFocusGen = focusGen;
      return bridge.handleContentMessage(message, sender).then((reply) => {
        const r = reply as {
          readonly type?: unknown;
          readonly activationToken?: {
            readonly instanceId?: unknown;
            readonly counter?: unknown;
          } | null;
        };
        const matchesFocusedWin =
          focusedWindowId !== null &&
          (focusedWindowId === undefined ||
            senderWinId === undefined ||
            senderWinId === focusedWindowId);
        // Require Safari foreground confirmation (tabs.query / tabs.onActivated) before claiming an
        // unresolved active slot whenever tabs.query is available; keep token as a candidate until confirmed.
        const canClaimActive =
          activeTabId === senderTabId ||
          (activeTabId === undefined &&
            myFocusGen === focusGen &&
            typeof api.tabs?.query !== "function");
        if (
          senderTabId !== undefined &&
          r.type === "PageStateResponse" &&
          myHsGen === tabHsGen.get(senderTabId) &&
          focusedWindowId !== null
        ) {
          const tok = r.activationToken;
          if (tok && typeof tok.instanceId === "string" && typeof tok.counter === "number") {
            const nextToken = { instanceId: tok.instanceId, counter: tok.counter };
            tabTokens.set(senderTabId, nextToken);
            if (matchesFocusedWin && canClaimActive) {
              activeTabId = senderTabId;
              if (senderWinId !== undefined) focusedWindowId = senderWinId;
              activeToken = nextToken;
            }
          } else {
            tabTokens.delete(senderTabId);
            if (activeTabId === senderTabId) activeToken = undefined;
          }
        }
        return reply;
      });
    }
    if (!isTrustedCanarySender(sender, api.runtime?.id)) {
      return Promise.resolve({ marker: "unpolar-023-error:untrusted_canary_sender" });
    }
    return dispatchCanaryCommand(lifecycle, message, sender, api);
  });

  return status;
}

async function handleCanaryPageLoad(
  lifecycle: ReturnType<typeof createLifecycleFreshnessCoordinator>,
  search: string | undefined,
  tabId: number | undefined,
  api: SafariExtensionApi | undefined,
): Promise<{ readonly marker: string; readonly trace?: string }> {
  const scenario = parseQueryParam(search, "scenario", "b4");
  const runId = parseQueryParam(search, "run", "1");

  if (scenario === "b1-permissions-badge") {
    const keepBadge = parseQueryParam(search, "keepBadge", "0") === "1";
    const res = await lifecycle.probePermissionsAndBadge({ keepBadge, fromPopup: false });
    return { marker: "unpolar-023-b1-done", trace: `unpolar-023-b1:${JSON.stringify(res)}` };
  }
  if (scenario === "b2-concurrent") {
    const holdMs = Number(parseQueryParam(search, "holdMs", "800")) || 800;
    const probe = await lifecycle.runConcurrentNativeProbe(runId, holdMs);
    const trace = lifecycle.getTraceSnapshot();
    return {
      marker: `unpolar-023-b2-done:${probe.observedConcurrency}`,
      trace: `unpolar-023-b2:${JSON.stringify({ probe, trace })}`,
    };
  }
  if (scenario === "b3-stale-batch") {
    const staleRev = Number(parseQueryParam(search, "staleRev", "1")) || 1;
    const res = await lifecycle.probeUnfocusedStaleItemBatch(runId, staleRev);
    return {
      marker: `unpolar-023-b3-stale-done:${res.stateTransition ?? "none"}:rev=${String(res.returnedPreferencesRevision ?? -1)}`,
      trace: `unpolar-023-b3-stale:${JSON.stringify(res)}`,
    };
  }
  if (scenario === "clear-badge") {
    if (typeof api?.action?.setBadgeText === "function") {
      await api.action.setBadgeText({ text: "" });
    }
    return { marker: "unpolar-023-badge-cleared" };
  }
  if (scenario === "dump-trace") {
    return {
      marker: "unpolar-023-trace-done",
      trace: `unpolar-023-trace:${JSON.stringify(lifecycle.getTraceSnapshot())}`,
    };
  }

  const reply = await lifecycle.handleFreshPageState({
    requestId: `req-023-${scenario}-${runId}`,
    siteId: "fixture-loopback",
    pageSessionId: `sess-023-${scenario}-${runId}`,
    tabId,
  });
  if (reply === null) return { marker: "unpolar-023-error:no-page-state" };
  const status = reply.pageState.status;
  const kind = "reason" in status ? `${status.kind}.${status.reason}` : status.kind;
  const mode = kind === "on" ? "active" : "inert";
  const rev = reply.pageState.effectiveRevision.preferencesRevision;
  return {
    marker: `unpolar-023-state:${mode}:rev=${String(rev)}:${kind}:bg=${reply.backgroundInstanceId}:calls=${String(reply.nativeStatusCallCount)}`,
  };
}

async function dispatchCanaryCommand(
  lifecycle: ReturnType<typeof createLifecycleFreshnessCoordinator>,
  cmd: CanaryCommandMessage,
  sender: ExtensionMessageSender | undefined,
  api: SafariExtensionApi | undefined,
): Promise<unknown> {
  switch (cmd.action) {
    case "bgId":
      return { bg: lifecycle.instanceId };
    case "pageLoad":
      return handleCanaryPageLoad(lifecycle, cmd.search, sender?.tab?.id, api);
    case "trigger": {
      const res = await lifecycle.handleLifecycleTrigger(cmd.trigger ?? "visibilitychange", {
        tabId: sender?.tab?.id,
      });
      const rev = res.effectiveRevision?.preferencesRevision ?? -1;
      const kind = res.statusKind ?? "unknown";
      const mode = kind === "on" ? "active" : "inert";
      const tag = res.revisionChanged ? "stopAndReveal" : "unchanged";
      return {
        marker: `unpolar-023-state:${mode}:rev=${String(rev)}:${kind}:${tag}:${res.trigger}:calls=${String(res.nativeStatusCallCount)}`,
      };
    }
    case "popupProbe": {
      const probe = await lifecycle.probePermissionsAndBadge({ keepBadge: true, fromPopup: true });
      const refresh = await lifecycle.handleLifecycleTrigger("window.focus", {
        tabId: sender?.tab?.id,
      });
      return {
        probe,
        warmingStatus: lifecycle.getPopupWarmingStatus(),
        preferencesRevision: refresh.effectiveRevision?.preferencesRevision ?? null,
        statusKind: refresh.statusKind,
      };
    }
    default:
      return { marker: "unpolar-023-error:unknown_action" };
  }
}

if (getSafariExtensionApi() !== undefined) {
  initializeFixtureLifecycleBackground();
}
