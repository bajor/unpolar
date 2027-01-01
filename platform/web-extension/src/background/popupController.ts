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
import type {
  ApplyStatusOptions,
  BackgroundBridgeOptions,
  BridgeCallOptions,
} from "./bridgeAdapter.js";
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
  readonly getTabPluginHealth: (
    tabId: number | undefined,
    siteId: string,
    pageUrl?: string,
  ) => PluginHealth;
  readonly getImportedSites?: (() => readonly ImportedSiteWireEntry[]) | undefined;
  readonly hasTabPluginReport?:
    ((tabId: number | undefined, siteId: string) => boolean) | undefined;
  readonly bumpTabGen?: ((tabId: number | undefined) => number | undefined) | undefined;
  readonly onSiteStatusResponse?:
    | ((
        response: Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>,
        options?: ApplyStatusOptions,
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

const EMPTY_TAB = { tabId: undefined, tabUrl: undefined } as const;

export interface PopupBackgroundController {
  handlePopupMessage(
    request: PopupRequest,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<PopupResponse>;
}

/** Create the background controller serving popup queries and preference mutations over the native bridge. */
export function createPopupBackgroundController(
  config: PopupBackgroundControllerOptions,
): PopupBackgroundController {
  const {
    api,
    coordinator: coord,
    onSiteStatusResponse,
    expectedExtensionId,
    getTabPluginHealth,
    hasTabPluginReport,
    bumpTabGen,
    getImportedSites,
    runner,
    transport,
  } = config;
  const catalog = config.catalog ?? EMPTY_CATALOG;
  const resolveAccess = config.resolveSafariAccess ?? resolveSafariAccessForSite;
  const matchTabSite = config.resolveCurrentSiteId ?? matchTabUrlToSiteId;

  const isTrustedPopupSender = (sender: ExtensionMessageSender | undefined): boolean =>
    sender?.tab == null &&
    (!expectedExtensionId || sender?.id == null || sender.id === expectedExtensionId);

  async function resolveActiveTab(req: {
    readonly tabId?: number | undefined;
    readonly tabUrl?: string | undefined;
  }): Promise<{ readonly tabId: number | undefined; readonly tabUrl: string | undefined }> {
    if (req.tabId != null || req.tabUrl != null) {
      return { tabId: req.tabId, tabUrl: req.tabUrl };
    }
    const tabsApi = api?.tabs;
    if (!tabsApi?.query) return EMPTY_TAB;
    try {
      let tabs = await tabsApi.query({ active: true, lastFocusedWindow: true });
      if (!tabs.length) tabs = await tabsApi.query({ active: true, currentWindow: true });
      const t = tabs.find((x) => x.active) ?? tabs[0];
      return { tabId: t?.id, tabUrl: t?.url };
    } catch {
      return EMPTY_TAB;
    }
  }

  function buildPopupPayload(
    tabUrl: string | undefined,
    tabId: number | undefined,
    accessMap: ReadonlyMap<string, SafariAccessState>,
    resp: Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>,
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
        const isImported = !!imp;
        const needsAccess = status.kind === "needsSafariAccess";
        return [
          {
            siteId,
            name: imp?.name ?? b?.name ?? siteId,
            reads: imp?.matches ?? b?.reads ?? [],
            isImported,
            matches: imp?.matches ?? b?.matches.map((m) => m.pattern) ?? [],
            canRequestSafariAccess: isImported && needsAccess,
            isCurrentTab,
            status,
            statusText: formatSiteStatusLine(
              status,
              {
                activeQuestions,
                safariAccess,
                hasCurrentTabPluginReport: isCurrentTab && !!hasTabPluginReport?.(tabId, siteId),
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
      currentPageState: cur != null ? "supported" : tabUrl ? "unsupported" : "unknown",
      effectiveRevision,
      consentStatus,
      globalFilteringEnabled,
      modelReadiness,
      sites,
      newSiteIds: sites.filter((s) => s.isNew).map((s) => s.siteId),
      safariAccessGuidance: resolveLocalizedMessage(api, gKey, gKey),
    };
  }
  const schemaVersion = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);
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
      : runner
        ? runner.sendWithRetry(req, opts)
        : transport.send(req, { timeoutMs: opts?.timeoutMs ?? 5000, signal: opts?.signal });

  const MALFORMED = "malformed_payload";

  async function fetchState(
    requestId: string,
    tabReq: { readonly tabId?: number | undefined; readonly tabUrl?: string | undefined },
    opts?: BridgeCallOptions,
  ): Promise<
    | { readonly ok: true; readonly payload: PopupStatePayload }
    | { readonly ok: false; readonly errorCode: string }
  > {
    const { tabId, tabUrl } = await resolveActiveTab(tabReq);
    const tGen = bumpTabGen?.(tabId);
    const accessMap = new Map<string, SafariAccessState>();
    const addImported = async (docs: readonly ImportedSiteWireEntry[]) => {
      for (const d of docs) {
        if (!accessMap.has(d.siteId)) {
          accessMap.set(d.siteId, await resolveSafariAccessForPatterns(d.matches, api, tabUrl));
        }
      }
    };
    const queryStatus = (rid: string) => {
      const safariAccess = [...accessMap].map(([siteId, access]) => ({ siteId, access }));
      return coord
        ? coord.querySiteStatus({ requestId: rid, safariAccess, tabId, options: opts })
        : sendControl(
            {
              ...reqHead(rid),
              type: "GetSiteStatus",
              safariAccess,
              pluginHealth: safariAccess.map(({ siteId }) => ({
                siteId,
                health: getTabPluginHealth(tabId, siteId, tabUrl),
              })),
            },
            opts,
          );
    };
    for (const s of catalog.sites) {
      accessMap.set(s.siteId, await resolveAccess(s, api, tabUrl));
    }
    await addImported(getImportedSites?.() ?? []);
    const T_GSS = "GetSiteStatusResponse";
    const err = (errorCode: string) => ({ ok: false as const, errorCode });
    const out = await queryStatus(requestId);
    if (out.kind !== "ok") return err(out.error.code);
    if (out.value.type !== T_GSS) return err(MALFORMED);
    let resp = out.value;
    if (resp.importedSites.some((d) => !accessMap.has(d.siteId))) {
      await addImported(resp.importedSites);
      const r2 = await queryStatus(`${requestId.slice(0, 120)}-imp`);
      if (r2.kind === "ok" && r2.value.type === T_GSS) resp = r2.value;
    }
    if (onSiteStatusResponse) {
      await onSiteStatusResponse(resp, { sourceTabId: tabId, sourceUrl: tabUrl, tabGen: tGen });
    } else {
      await syncToolbarBadge(api, computeToolbarBadgeText(resp));
    }
    return {
      ok: true,
      payload: buildPopupPayload(tabUrl, tabId, accessMap, resp),
    };
  }

  async function handlePopupMessage(
    req: PopupRequest,
    sender: ExtensionMessageSender | undefined,
    opts?: BridgeCallOptions,
  ): Promise<PopupResponse> {
    const { requestId, type } = req;
    const rType =
      type === "PopupGetState"
        ? "PopupStateReply"
        : type === "PopupMarkSeen"
          ? "PopupMarkSeenReply"
          : "PopupCommandReply";
    const reply = (ok: boolean, extra: Readonly<Record<string, unknown>>) =>
      ({ type: rType, ok, requestId, ...extra }) as PopupResponse;
    const fail = (errorCode: string) => reply(false, { errorCode });
    if (!isTrustedPopupSender(sender)) return fail("untrusted_sender");
    if (type === "PopupGetState") {
      const res = await fetchState(requestId, req, opts);
      return res.ok ? reply(true, { state: res.payload }) : fail(res.errorCode);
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
        ? reply(true, { markedSiteIds: res.value.markedSiteIds })
        : fail(MALFORMED);
    }
    const base = {
      ...reqHead(requestId, CONTROL_CAPABILITIES),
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
    return reply(true, {
      committed: r.committed,
      committedRevision: rev,
      conflictReason: r.conflictReason,
      conflictMessage:
        !r.committed && r.conflictReason !== null
          ? formatConflictMessage(r.conflictReason, rev, api)
          : null,
      state: synced.ok ? synced.payload : null,
    });
  }

  return { handlePopupMessage };
}
