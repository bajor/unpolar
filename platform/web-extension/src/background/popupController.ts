/**
 * Background-side popup state & preference-command controller (Task 039, B1-B8, A1-A3).
 * Routes every query and mutation through the native bridge, renders localized status wording in JS,
 * manages the Safari toolbar badge, and holds zero browser preference storage.
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type ContractCapability,
  type ImportedSiteWireEntry,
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
import type { PopupRequest, PopupResponse, PopupStatePayload } from "../popupProtocol.js";
import type { BackgroundBridgeOptions, BridgeCallOptions } from "./bridgeAdapter.js";
import type { SiteStatusCoordinator } from "./siteStatusCoordinator.js";
import {
  computeToolbarBadgeText,
  findMatchingImportedSite,
  formatConflictMessage,
  formatSiteStatusLine,
  matchTabUrlToSiteId,
  orderSitesForPopup,
  resolveSafariAccessForPatterns,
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
  readonly getImportedSites?: (() => readonly ImportedSiteWireEntry[]) | undefined;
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
  return (
    sender?.tab == null && (!expectedId || sender?.id === undefined || sender.id === expectedId)
  );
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
    if (!tabs.length) tabs = await tabsApi.query({ active: true, currentWindow: true });
    const t = tabs.find((x) => x.active) ?? tabs[0];
    return { tabId: t?.id, tabUrl: t?.url };
  } catch {
    return { tabId: undefined, tabUrl: undefined };
  }
}

function buildPopupPayload(
  catalog: SiteCatalog,
  tabUrl: string | undefined,
  tabId: number | undefined,
  accessMap: ReadonlyMap<string, SafariAccessState>,
  resp: Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>,
  hasReport: (tabId: number | undefined, siteId: string) => boolean,
  matchTabSite: (tabUrl: string | undefined, catalog: SiteCatalog) => string | null,
  api: SafariExtensionApi | undefined,
): PopupStatePayload {
  const {
    effectiveRevision,
    consentStatus,
    globalFilteringEnabled,
    modelReadiness,
    sites: respSites,
    importedSites,
  } = resp;
  const active = (id: string | null | undefined) =>
    id && respSites.some((e) => e.siteId === id) ? id : null;
  const cur =
    active(matchTabSite(tabUrl, catalog)) ??
    active(findMatchingImportedSite(tabUrl, importedSites)?.siteId);
  const sites = orderSitesForPopup(respSites, cur).flatMap(
    ({ siteId, status, activeQuestions, isNew }) => {
      const b = catalog.sites.find((s) => s.siteId === siteId);
      const imp = importedSites.find((d) => d.siteId === siteId);
      if (!b && !imp) return [];
      const safariAccess = accessMap.get(siteId) ?? "unknown";
      const isCurrentTab = siteId === cur;
      const needsAccess = status.kind === "needsSafariAccess";
      return [
        {
          siteId,
          name: imp?.name ?? b?.name ?? siteId,
          reads: imp?.matches ?? b?.reads ?? [],
          isImported: imp !== undefined,
          matches: imp?.matches ?? b?.matches.map((m) => m.pattern) ?? [],
          canRequestSafariAccess: imp !== undefined && needsAccess,
          isCurrentTab,
          status,
          statusText: formatSiteStatusLine(
            status,
            {
              activeQuestions,
              safariAccess,
              hasCurrentTabPluginReport: isCurrentTab && hasReport(tabId, siteId),
            },
            api,
          ),
          activeQuestions,
          isNew,
          safariAccess,
          needsSafariGuidance: needsAccess,
        },
      ];
    },
  );
  const gKey = "popup_safari_access_guidance";
  return {
    catalogEmpty: !catalog.sites.length && !importedSites.length,
    currentSiteId: cur,
    currentPageState: cur !== null ? "supported" : tabUrl ? "unsupported" : "unknown",
    effectiveRevision,
    consentStatus,
    globalFilteringEnabled,
    modelReadiness,
    sites,
    newSiteIds: sites.filter((s) => s.isNew).map((s) => s.siteId),
    safariAccessGuidance: resolveLocalizedMessage(api, gKey, gKey),
  };
}

/** Create the background controller serving popup queries and preference mutations over the native bridge. */
export function createPopupBackgroundController(
  config: PopupBackgroundControllerOptions,
): PopupBackgroundController {
  const catalog = config.catalog ?? EMPTY_CATALOG;
  const hasReport = config.hasTabPluginReport ?? (() => false);
  const resolveAccess = config.resolveSafariAccess ?? resolveSafariAccessForSite;
  const matchTabSite = config.resolveCurrentSiteId ?? matchTabUrlToSiteId;
  const schemaVersion = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);
  const coord = config.coordinator;
  const reqHead = (
    requestId: string,
    requiredCapabilities: readonly ContractCapability[] = [],
  ) => ({
    schemaVersion,
    requiredCapabilities,
    requestId,
  });
  const sendControl = (req: NativeRequestMessage, opts?: BridgeCallOptions) =>
    coord
      ? coord.sendControlRequest(req, opts)
      : config.runner
        ? config.runner.sendWithRetry(req, opts)
        : config.transport.send(req, { timeoutMs: opts?.timeoutMs ?? 5000, signal: opts?.signal });
  const queryStatus = (
    requestId: string,
    accessMap: ReadonlyMap<string, SafariAccessState>,
    tabId: number | undefined,
    opts?: BridgeCallOptions,
  ) => {
    const safariAccess = [...accessMap].map(([siteId, access]) => ({ siteId, access }));
    return coord
      ? coord.querySiteStatus({ requestId, safariAccess, tabId, options: opts })
      : sendControl(
          {
            ...reqHead(requestId),
            type: "GetSiteStatus",
            safariAccess,
            pluginHealth: safariAccess.map(({ siteId }) => ({
              siteId,
              health: config.getTabPluginHealth(tabId, siteId),
            })),
          },
          opts,
        );
  };

  const MALFORMED = "malformed_payload";

  async function fetchState(
    requestId: string,
    tabReq: { readonly tabId?: number | undefined; readonly tabUrl?: string | undefined },
    opts?: BridgeCallOptions,
  ): Promise<
    | { readonly ok: true; readonly payload: PopupStatePayload }
    | { readonly ok: false; readonly errorCode: string }
  > {
    const tab = await resolveActiveTab(tabReq, config.api);
    const accessMap = new Map<string, SafariAccessState>();
    const addImported = async (docs: readonly ImportedSiteWireEntry[]) => {
      for (const d of docs) {
        if (!accessMap.has(d.siteId)) {
          accessMap.set(
            d.siteId,
            await resolveSafariAccessForPatterns(d.matches, config.api, tab.tabUrl),
          );
        }
      }
    };
    for (const s of catalog.sites) {
      accessMap.set(s.siteId, await resolveAccess(s, config.api, tab.tabUrl));
    }
    await addImported(config.getImportedSites?.() ?? []);
    const out = await queryStatus(requestId, accessMap, tab.tabId, opts);
    if (out.kind !== "ok") return { ok: false, errorCode: out.error.code };
    if (out.value.type !== "GetSiteStatusResponse") return { ok: false, errorCode: MALFORMED };
    let resp = out.value;
    if (resp.importedSites.some((d) => !accessMap.has(d.siteId))) {
      await addImported(resp.importedSites);
      const r2 = await queryStatus(`${requestId.slice(0, 120)}-imp`, accessMap, tab.tabId, opts);
      if (r2.kind === "ok" && r2.value.type === "GetSiteStatusResponse") resp = r2.value;
    }
    if (config.onSiteStatusResponse) await config.onSiteStatusResponse(resp, tab.tabId);
    else await syncToolbarBadge(config.api, computeToolbarBadgeText(resp));
    return {
      ok: true,
      payload: buildPopupPayload(
        catalog,
        tab.tabUrl,
        tab.tabId,
        accessMap,
        resp,
        hasReport,
        matchTabSite,
        config.api,
      ),
    };
  }

  async function handlePopupMessage(
    req: PopupRequest,
    sender: ExtensionMessageSender | undefined,
    opts?: BridgeCallOptions,
  ): Promise<PopupResponse> {
    const { requestId, type } = req;
    const T_STATE = "PopupStateReply";
    const T_SEEN = "PopupMarkSeenReply";
    const T_CMD = "PopupCommandReply";
    const rType = type === "PopupGetState" ? T_STATE : type === "PopupMarkSeen" ? T_SEEN : T_CMD;
    const fail = (errorCode: string) =>
      ({ type: rType, ok: false, requestId, errorCode }) as PopupResponse;
    if (!isTrustedPopupSender(sender, config.expectedExtensionId)) return fail("untrusted_sender");
    if (type === "PopupGetState") {
      const res = await fetchState(requestId, req, opts);
      return res.ok
        ? { type: T_STATE, ok: true, requestId, state: res.payload }
        : fail(res.errorCode);
    }
    if (type === "PopupMarkSeen") {
      const res = coord
        ? await coord.markSeen(requestId, req.siteIds, opts)
        : await sendControl(
            { ...reqHead(requestId), type: "MarkSeen", siteIds: req.siteIds },
            opts,
          );
      if (res.kind !== "ok") return fail(res.error.code);
      return res.value.type === "MarkSeenAck"
        ? { type: T_SEEN, ok: true, requestId, markedSiteIds: res.value.markedSiteIds }
        : fail(MALFORMED);
    }
    const base = {
      ...reqHead(requestId, [...CONTROL_CAPABILITIES]),
      enabled: req.enabled,
      expectedRevision: req.expectedRevision,
    };
    const out = await sendControl(
      type === "PopupSetSiteFiltering"
        ? { ...base, type: "SetSiteFiltering", siteId: req.siteId }
        : { ...base, type: "SetFiltering" },
      opts,
    );
    if (out.kind !== "ok") return fail(out.error.code);
    if (out.value.type !== "SetFilteringResponse") return fail(MALFORMED);
    const r = out.value;
    const synced = await fetchState(`${requestId.slice(0, 120)}-sync`, req, opts);
    const rev = r.effectiveRevision.preferencesRevision;
    return {
      type: T_CMD,
      ok: true,
      requestId,
      committed: r.committed,
      committedRevision: rev,
      conflictReason: r.conflictReason,
      conflictMessage:
        !r.committed && r.conflictReason !== null
          ? formatConflictMessage(r.conflictReason, rev, config.api)
          : null,
      state: synced.ok ? synced.payload : null,
    };
  }

  return { handlePopupMessage };
}
