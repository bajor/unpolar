/**
 * Non-persistent MV3 background entry point wiring the typed native bridge, authoritative
 * focus/tab-activation refresh broadcasts, and popup controller (Tasks 019, 021, 038, 039 & 042).
 * Keeps zero domain decisions, zero browser preference storage, and native messaging strictly in `batching/`.
 */

import {
  EMPTY_SITE_CATALOG_STATE,
  decodeControlNativeResponseObject,
  type SiteCatalog,
  type SiteCatalogState,
} from "@unpolar/shared-contracts";

import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";
import { isPopupRequest } from "../popupProtocol.js";
import { createSafariNativeTransportWithDecoder } from "./batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "./bridgeAdapter.js";
import { createPopupBackgroundController } from "./popupController.js";
import { DEFAULT_REVEAL_LRU_CAPACITY } from "./revealLru.js";

export interface InertBackgroundStatus {
  readonly mode: "inert";
  readonly siteCatalog: SiteCatalogState;
  readonly revealLruCapacity: number;
}

const LIVE_EMPTY_CATALOG: SiteCatalog = Object.freeze({
  schema: 1,
  sites: Object.freeze([]),
});

/** Return the explicit inert background state for the empty R1 bootstrap site catalog. */
export function createNoSiteBackgroundStatus(): InertBackgroundStatus {
  return Object.freeze({
    mode: "inert",
    siteCatalog: EMPTY_SITE_CATALOG_STATE,
    revealLruCapacity: DEFAULT_REVEAL_LRU_CAPACITY,
  });
}

/** Register non-persistent MV3 lifecycle hooks, typed bridge relay, refresh listeners, and popup controller. */
export function initializeInertBackground(
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
  catalog: SiteCatalog = LIVE_EMPTY_CATALOG,
): InertBackgroundStatus {
  const status = createNoSiteBackgroundStatus();
  const instanceId = `bg-${String(Date.now())}`;
  // ponytail: Uses decodeControlNativeResponseObject while R1 background sends only control/status
  // commands; switch to full or item-batch decoder when ItemBatch wiring lands.
  const transport = createSafariNativeTransportWithDecoder(decodeControlNativeResponseObject, api);
  const bridge = createBackgroundBridgeAdapter({
    transport,
    instanceId,
    expectedExtensionId: api?.runtime?.id,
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
    onSiteStatusResponse: (resp) => bridge.applyAuthoritativeStatus(resp),
  });

  api?.runtime?.onInstalled?.addListener(() => {
    // Inert bootstrap shell: no background storage writes or site activation yet.
  });
  api?.runtime?.onMessage?.addListener((message, sender) =>
    isPopupRequest(message)
      ? popup.handlePopupMessage(message, sender)
      : bridge.handleContentMessage(message, sender),
  );
  api?.windows?.onFocusChanged?.addListener((windowId) => {
    void bridge.refreshTrackedTabs("focus", { windowId });
  });
  api?.tabs?.onActivated?.addListener(({ tabId }) => {
    void bridge.refreshTrackedTabs("tabActivated", { tabId });
  });
  api?.tabs?.onRemoved?.addListener((tabId) => {
    bridge.clearTabHealth(tabId);
  });
  return status;
}

if (getSafariExtensionApi() !== undefined) {
  initializeInertBackground();
}
