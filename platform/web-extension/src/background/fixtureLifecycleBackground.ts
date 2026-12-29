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
): FixtureBackgroundStatus {
  const status: FixtureBackgroundStatus = Object.freeze({
    mode: "inert",
    siteCatalog: siteCatalogStateFrom(catalog),
    revealLruCapacity: DEFAULT_REVEAL_LRU_CAPACITY,
  });
  const instanceId = `bg-${String(Date.now())}-${String(Math.floor(Math.random() * 10000))}`;
  const transport = createSafariNativeTransport(api, transportOptions);
  const bridge = createBackgroundBridgeAdapter({
    transport,
    instanceId,
    expectedExtensionId: api?.runtime?.id,
    catalog,
    api,
    resolveSiteAccess: (siteId, pageUrl) => {
      const site = catalog.sites.find((s) => s.siteId === siteId);
      return site !== undefined
        ? resolveFixtureSafariAccess(site, api, pageUrl)
        : Promise.resolve("unknown");
    },
  });
  const lifecycle = createLifecycleFreshnessCoordinator({
    transport,
    instanceId,
    api,
  });
  const popup = createPopupBackgroundController({
    transport,
    instanceId,
    expectedExtensionId: api?.runtime?.id,
    api,
    catalog,
    runner: bridge.runner,
    getTabPluginHealth: (tabId, siteId) => bridge.getTabPluginHealth(tabId, siteId),
    hasTabPluginReport: (tabId, siteId) => bridge.hasTabPluginReport(tabId, siteId),
    resolveCurrentSiteId: matchFixtureTabUrlToSiteId,
    resolveSafariAccess: resolveFixtureSafariAccess,
    onSiteStatusResponse: (resp, tabId) =>
      bridge.applyAuthoritativeStatus(resp, { excludeTabId: tabId, sourceTabId: tabId }),
  });

  api?.runtime?.onInstalled?.addListener(() => {
    // Inert bootstrap shell; zero storage writes.
  });

  try {
    api?.windows?.onFocusChanged?.addListener((windowId) => {
      void lifecycle.handleLifecycleTrigger("windows.onFocusChanged", { windowId });
      void bridge.refreshTrackedTabs("focus", { windowId });
    });
  } catch {
    // Recorded via permissionsBadge probe if unsupported on a platform.
  }

  try {
    api?.tabs?.onActivated?.addListener((activeInfo) => {
      void lifecycle.handleLifecycleTrigger("tabs.onActivated", {
        tabId: activeInfo.tabId,
        windowId: activeInfo.windowId,
      });
      void bridge.refreshTrackedTabs("tabActivated", { tabId: activeInfo.tabId });
    });
    api?.tabs?.onRemoved?.addListener((tabId) => {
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
    if (!isCanaryCommand(message)) {
      return bridge.handleContentMessage(message, sender);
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
