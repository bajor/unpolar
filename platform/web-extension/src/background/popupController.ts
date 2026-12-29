/**
 * Background-side popup state & preference-command controller (Task 039, B1-B8, A1-A3).
 * Routes every query and mutation through the native bridge, renders localized status wording in JS,
 * manages the Safari toolbar badge, and holds zero browser preference storage.
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type NativeRequestMessage,
  type NativeResponseMessage,
  type PluginHealth,
  type SafariAccessState,
  type SiteCatalog,
  type SiteCatalogEntry,
  formatContractSchemaVersion,
} from "@unpolar/shared-contracts";

import {
  resolveLocalizedMessage,
  type ExtensionMessageSender,
  type SafariExtensionApi,
} from "../browserApi.js";
import type {
  PopupCommandReply,
  PopupRequest,
  PopupResponse,
  PopupStatePayload,
} from "../popupProtocol.js";
import type { BackgroundBridgeOptions, BridgeCallOptions } from "./bridgeAdapter.js";
import {
  createSiteStatusCoordinator,
  type SiteStatusCoordinator,
} from "./siteStatusCoordinator.js";
import {
  computeToolbarBadgeText,
  formatConflictMessage,
  formatSiteStatusLine,
  matchTabUrlToSiteId,
  orderSitesForPopup,
  resolveSafariAccessForSite,
  syncToolbarBadge,
} from "./statusPresentation.js";

const CONTROL_CAPABILITIES = ["r1.control.bypass"] as const;
const EMPTY_CATALOG: SiteCatalog = { schema: 1, sites: [] };

export interface PopupBackgroundControllerOptions extends BackgroundBridgeOptions {
  readonly api?: SafariExtensionApi | undefined;
  readonly catalog?: SiteCatalog | undefined;
  readonly coordinator?: SiteStatusCoordinator | undefined;
  readonly getTabPluginHealth: (tabId: number | undefined, siteId: string) => PluginHealth;
  readonly hasTabPluginReport?:
    ((tabId: number | undefined, siteId: string) => boolean) | undefined;
  readonly onSiteStatusResponse?:
    | ((
        response: Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>,
        tabId?: number,
      ) => Promise<number> | Promise<undefined> | undefined)
    | undefined;
  readonly resolveSafariAccess?:
    | ((
        site: SiteCatalogEntry,
        api: SafariExtensionApi | undefined,
        currentTabUrl?: string,
      ) => Promise<SafariAccessState>)
    | undefined;
  readonly resolveCurrentSiteId?:
    ((tabUrl: string | undefined, catalog: SiteCatalog) => string | null) | undefined;
}

export interface PopupBackgroundController {
  handlePopupMessage(
    request: PopupRequest,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<PopupResponse>;
}

function isTrustedPopupSender(
  sender: ExtensionMessageSender | undefined,
  expectedId: string | undefined,
): boolean {
  const senderTab: unknown = sender?.tab;
  return (
    (senderTab === undefined || senderTab === null) &&
    (expectedId === undefined ||
      expectedId.length === 0 ||
      sender?.id === undefined ||
      sender.id === expectedId)
  );
}

async function defaultResolveSafariAccess(
  site: SiteCatalogEntry,
  api: SafariExtensionApi | undefined,
  currentTabUrl?: string,
): Promise<SafariAccessState> {
  return resolveSafariAccessForSite(site, api, currentTabUrl);
}

async function resolveActiveTab(
  req: { readonly tabId?: number | undefined; readonly tabUrl?: string | undefined },
  api: SafariExtensionApi | undefined,
): Promise<{ readonly tabId: number | undefined; readonly tabUrl: string | undefined }> {
  if (req.tabId !== undefined || req.tabUrl !== undefined) {
    return { tabId: req.tabId, tabUrl: req.tabUrl };
  }
  const tabsApi = api?.tabs;
  if (typeof tabsApi?.query !== "function") return { tabId: undefined, tabUrl: undefined };
  try {
    let tabs = await tabsApi.query({ active: true, lastFocusedWindow: true });
    if (tabs.length === 0) tabs = await tabsApi.query({ active: true, currentWindow: true });
    const first = tabs.find((t) => t.active === true) ?? tabs[0];
    return { tabId: first?.id, tabUrl: first?.url };
  } catch {
    return { tabId: undefined, tabUrl: undefined };
  }
}

function buildPopupPayload(
  catalog: SiteCatalog,
  currentSiteId: string | null,
  tabUrl: string | undefined,
  tabId: number | undefined,
  accessMap: ReadonlyMap<string, SafariAccessState>,
  response: Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>,
  hasReport: (tabId: number | undefined, siteId: string) => boolean,
  api: SafariExtensionApi | undefined,
): PopupStatePayload {
  const byId = new Map(response.sites.map((e) => [e.siteId, e] as const));
  const sites = orderSitesForPopup(catalog, currentSiteId).map((site) => {
    const entry = byId.get(site.siteId);
    const status = entry?.status ?? ({ kind: "paused", reason: "storageError" } as const);
    const activeQuestions = entry?.activeQuestions ?? 0;
    const safariAccess = accessMap.get(site.siteId) ?? "unknown";
    const isCurrentTab = site.siteId === currentSiteId;
    return {
      siteId: site.siteId,
      name: site.name,
      reads: site.reads,
      isCurrentTab,
      status,
      statusText: formatSiteStatusLine(
        status,
        {
          activeQuestions,
          safariAccess,
          hasCurrentTabPluginReport: isCurrentTab && hasReport(tabId, site.siteId),
        },
        api,
      ),
      activeQuestions,
      isNew: entry?.isNew ?? false,
      safariAccess,
      needsSafariGuidance: status.kind === "needsSafariAccess",
    };
  });
  const currentPageState =
    currentSiteId !== null
      ? "supported"
      : typeof tabUrl === "string" && tabUrl.length > 0
        ? "unsupported"
        : "unknown";
  return {
    catalogEmpty: catalog.sites.length === 0,
    currentSiteId,
    currentPageState,
    effectiveRevision: response.effectiveRevision,
    consentStatus: response.consentStatus,
    globalFilteringEnabled: response.globalFilteringEnabled,
    modelReadiness: response.modelReadiness,
    sites,
    newSiteIds: sites.filter((s) => s.isNew).map((s) => s.siteId),
    safariAccessGuidance: resolveLocalizedMessage(
      api,
      "popup_safari_access_guidance",
      "popup_safari_access_guidance",
    ),
  };
}

function failReply<T extends PopupResponse["type"]>(
  type: T,
  requestId: string,
  errorCode: string,
): Extract<PopupResponse, { readonly type: T; readonly ok: false }> {
  return { type, ok: false, requestId, errorCode } as Extract<
    PopupResponse,
    { readonly type: T; readonly ok: false }
  >;
}

/** Create the background controller serving popup queries and preference mutations over the native bridge. */
export function createPopupBackgroundController(
  config: PopupBackgroundControllerOptions,
): PopupBackgroundController {
  const catalog = config.catalog ?? EMPTY_CATALOG;
  const coordinator = config.coordinator ?? createSiteStatusCoordinator(config);
  const hasReport = config.hasTabPluginReport ?? (() => false);
  const resolveAccess = config.resolveSafariAccess ?? defaultResolveSafariAccess;
  const matchTabSite = config.resolveCurrentSiteId ?? matchTabUrlToSiteId;
  const schemaVersion = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);

  async function fetchState(
    requestId: string,
    tabReq: { readonly tabId?: number | undefined; readonly tabUrl?: string | undefined },
    options?: BridgeCallOptions,
  ): Promise<
    | { readonly ok: true; readonly payload: PopupStatePayload }
    | { readonly ok: false; readonly errorCode: string }
  > {
    const tab = await resolveActiveTab(tabReq, config.api);
    const currentSiteId = matchTabSite(tab.tabUrl, catalog);
    const accessPairs = await Promise.all(
      catalog.sites.map(async (site): Promise<readonly [string, SafariAccessState]> => [
        site.siteId,
        await resolveAccess(site, config.api, tab.tabUrl),
      ]),
    );
    const outcome = await coordinator.querySiteStatus({
      requestId,
      safariAccess: accessPairs.map(([siteId, access]) => ({ siteId, access })),
      tabId: tab.tabId,
      options,
    });
    if (outcome.kind !== "ok") return { ok: false, errorCode: outcome.error.code };
    if (outcome.value.type !== "GetSiteStatusResponse") {
      return { ok: false, errorCode: "malformed_payload" };
    }
    if (config.onSiteStatusResponse !== undefined) {
      await config.onSiteStatusResponse(outcome.value, tab.tabId);
    } else {
      await syncToolbarBadge(config.api, computeToolbarBadgeText(outcome.value));
    }
    return {
      ok: true,
      payload: buildPopupPayload(
        catalog,
        currentSiteId,
        tab.tabUrl,
        tab.tabId,
        new Map(accessPairs),
        outcome.value,
        hasReport,
        config.api,
      ),
    };
  }

  async function handleMutation(
    req: Extract<PopupRequest, { readonly type: "PopupSetSiteFiltering" | "PopupSetFiltering" }>,
    options?: BridgeCallOptions,
  ): Promise<PopupCommandReply> {
    const base = {
      schemaVersion,
      requiredCapabilities: [...CONTROL_CAPABILITIES],
      requestId: req.requestId,
      enabled: req.enabled,
      expectedRevision: req.expectedRevision,
    };
    const nativeReq: NativeRequestMessage =
      req.type === "PopupSetSiteFiltering"
        ? { ...base, type: "SetSiteFiltering", siteId: req.siteId }
        : { ...base, type: "SetFiltering" };

    const out = await coordinator.sendControlRequest(nativeReq, options);
    if (out.kind !== "ok") return failReply("PopupCommandReply", req.requestId, out.error.code);
    if (out.value.type !== "SetFilteringResponse") {
      return failReply("PopupCommandReply", req.requestId, "malformed_payload");
    }
    const reply = out.value;
    const refreshed = await fetchState(`${req.requestId.slice(0, 120)}-sync`, req, options);
    const rev = reply.effectiveRevision.preferencesRevision;
    return {
      type: "PopupCommandReply",
      ok: true,
      requestId: req.requestId,
      committed: reply.committed,
      committedRevision: rev,
      conflictReason: reply.conflictReason,
      conflictMessage:
        !reply.committed && reply.conflictReason !== null
          ? formatConflictMessage(reply.conflictReason, rev, config.api)
          : null,
      state: refreshed.ok ? refreshed.payload : null,
    };
  }

  async function handlePopupMessage(
    req: PopupRequest,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<PopupResponse> {
    if (!isTrustedPopupSender(sender, config.expectedExtensionId)) {
      const replyType =
        req.type === "PopupGetState"
          ? "PopupStateReply"
          : req.type === "PopupMarkSeen"
            ? "PopupMarkSeenReply"
            : "PopupCommandReply";
      return failReply(replyType, req.requestId, "untrusted_sender");
    }
    if (req.type === "PopupGetState") {
      const res = await fetchState(req.requestId, req, options);
      return res.ok
        ? { type: "PopupStateReply", ok: true, requestId: req.requestId, state: res.payload }
        : failReply("PopupStateReply", req.requestId, res.errorCode);
    }
    if (req.type === "PopupMarkSeen") {
      const res = await coordinator.markSeen(req.requestId, req.siteIds, options);
      if (res.kind !== "ok") return failReply("PopupMarkSeenReply", req.requestId, res.error.code);
      return res.value.type === "MarkSeenAck"
        ? {
            type: "PopupMarkSeenReply",
            ok: true,
            requestId: req.requestId,
            markedSiteIds: res.value.markedSiteIds,
          }
        : failReply("PopupMarkSeenReply", req.requestId, "malformed_payload");
    }
    return handleMutation(req, options);
  }

  return {
    handlePopupMessage,
  };
}
