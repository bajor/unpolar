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
  readonly resolveSafariAccess?:
    | ((site: SiteCatalogEntry, api: SafariExtensionApi | undefined) => Promise<SafariAccessState>)
    | undefined;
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
): Promise<SafariAccessState> {
  if (typeof api?.permissions?.contains !== "function") return "unknown";
  try {
    return (await api.permissions.contains({ origins: site.matches.map((m) => m.pattern) }))
      ? "granted"
      : "notGranted";
  } catch {
    return "unknown";
  }
}

async function resolveActiveTab(
  req: { readonly tabId?: number | undefined; readonly tabUrl?: string | undefined },
  api: SafariExtensionApi | undefined,
): Promise<{ readonly tabId: number | undefined; readonly tabUrl: string | undefined }> {
  if (req.tabId !== undefined || req.tabUrl !== undefined) {
    return { tabId: req.tabId, tabUrl: req.tabUrl };
  }
  if (typeof api?.tabs?.query !== "function") return { tabId: undefined, tabUrl: undefined };
  try {
    let tabs = await api.tabs.query({ active: true, lastFocusedWindow: true });
    if (tabs.length === 0) {
      tabs = await api.tabs.query({ active: true, currentWindow: true });
    }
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
    const currentSiteId = matchTabUrlToSiteId(tab.tabUrl, catalog);
    const accessPairs = await Promise.all(
      catalog.sites.map(async (site): Promise<readonly [string, SafariAccessState]> => [
        site.siteId,
        await resolveAccess(site, config.api),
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
    await syncToolbarBadge(config.api, computeToolbarBadgeText(outcome.value));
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
    const header = {
      schemaVersion,
      requiredCapabilities: [...CONTROL_CAPABILITIES],
      requestId: req.requestId,
    };
    const nativeReq: NativeRequestMessage =
      req.type === "PopupSetSiteFiltering"
        ? {
            ...header,
            type: "SetSiteFiltering",
            siteId: req.siteId,
            enabled: req.enabled,
            expectedRevision: req.expectedRevision,
          }
        : {
            ...header,
            type: "SetFiltering",
            enabled: req.enabled,
            expectedRevision: req.expectedRevision,
          };

    const cmdOutcome = await coordinator.sendControlRequest(nativeReq, options);
    if (cmdOutcome.kind !== "ok") {
      return failReply("PopupCommandReply", req.requestId, cmdOutcome.error.code);
    }
    if (cmdOutcome.value.type !== "SetFilteringResponse") {
      return failReply("PopupCommandReply", req.requestId, "malformed_payload");
    }
    const reply = cmdOutcome.value;
    const refreshed = await fetchState(`${req.requestId.slice(0, 120)}-sync`, req, options);
    const committedRevision = reply.effectiveRevision.preferencesRevision;
    return {
      type: "PopupCommandReply",
      ok: true,
      requestId: req.requestId,
      committed: reply.committed,
      committedRevision,
      conflictReason: reply.conflictReason,
      conflictMessage:
        !reply.committed && reply.conflictReason !== null
          ? formatConflictMessage(reply.conflictReason, committedRevision, config.api)
          : null,
      state: refreshed.ok ? refreshed.payload : null,
    };
  }

  async function handlePopupMessage(
    request: PopupRequest,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<PopupResponse> {
    if (!isTrustedPopupSender(sender, config.expectedExtensionId)) {
      const type =
        request.type === "PopupGetState"
          ? "PopupStateReply"
          : request.type === "PopupMarkSeen"
            ? "PopupMarkSeenReply"
            : "PopupCommandReply";
      return failReply(type, request.requestId, "untrusted_sender");
    }
    if (request.type === "PopupGetState") {
      const res = await fetchState(request.requestId, request, options);
      return res.ok
        ? { type: "PopupStateReply", ok: true, requestId: request.requestId, state: res.payload }
        : failReply("PopupStateReply", request.requestId, res.errorCode);
    }
    if (request.type === "PopupMarkSeen") {
      const res = await coordinator.markSeen(request.requestId, request.siteIds, options);
      if (res.kind !== "ok")
        return failReply("PopupMarkSeenReply", request.requestId, res.error.code);
      return res.value.type === "MarkSeenAck"
        ? {
            type: "PopupMarkSeenReply",
            ok: true,
            requestId: request.requestId,
            markedSiteIds: res.value.markedSiteIds,
          }
        : failReply("PopupMarkSeenReply", request.requestId, "malformed_payload");
    }
    return handleMutation(request, options);
  }

  return {
    handlePopupMessage,
  };
}
