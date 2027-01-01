/**
 * Non-persistent MV3 background entry point wiring the typed native bridge, authoritative
 * focus/tab-activation refresh broadcasts, bundled site catalog, and popup controller
 * (Tasks 019, 021, 038, 039, 042 & 045a).
 * Keeps zero domain decisions, zero browser preference storage, and native messaging strictly in `batching/`.
 */

import {
  EMPTY_SITE_CATALOG_STATE,
  decodeDefaultControlNativeResponseObject,
  type SiteCatalog,
  type SiteCatalogState,
} from "@unpolar/shared-contracts";

import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";
import { isPopupRequest } from "../popupProtocol.js";
import { createSafariNativeTransportWithDecoder } from "./batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "./bridgeAdapter.js";
import { BUNDLED_SITE_CATALOG, siteCatalogStateFrom } from "./bundledCatalog.js";
import { createPopupBackgroundController } from "./popupController.js";
import { DEFAULT_REVEAL_LRU_CAPACITY } from "./revealLru.js";

export interface InertBackgroundStatus {
  readonly mode: "inert";
  readonly siteCatalog: SiteCatalogState;
  readonly revealLruCapacity: number;
}

const makeStatus = (siteCatalog: SiteCatalogState): InertBackgroundStatus =>
  Object.freeze({
    mode: "inert",
    siteCatalog,
    revealLruCapacity: DEFAULT_REVEAL_LRU_CAPACITY,
  });

/** Return the explicit inert background state for the empty site catalog case. */
export const createNoSiteBackgroundStatus = (): InertBackgroundStatus =>
  makeStatus(EMPTY_SITE_CATALOG_STATE);

/** Register non-persistent MV3 lifecycle hooks, typed bridge relay, refresh listeners, and popup controller. */
export function initializeInertBackground(
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
  catalog: SiteCatalog = BUNDLED_SITE_CATALOG,
): InertBackgroundStatus {
  const status = makeStatus(siteCatalogStateFrom(catalog));
  const rt = api?.runtime;
  const tb = api?.tabs;
  const instanceId = `bg-${String(Date.now())}`;
  const expectedExtensionId = rt?.id;
  // ponytail: Uses decodeDefaultControlNativeResponseObject while R1 background sends only control/status
  // commands; switch to full or item-batch decoder when ItemBatch wiring lands.
  const transport = createSafariNativeTransportWithDecoder(
    decodeDefaultControlNativeResponseObject,
    api,
  );
  const base = { transport, instanceId, expectedExtensionId, catalog, api };
  const bridge = createBackgroundBridgeAdapter(base);
  const popup = createPopupBackgroundController({
    ...base,
    ...bridge,
    onSiteStatusResponse: bridge.applyAuthoritativeStatus,
  });

  rt?.onInstalled?.addListener(() => {});
  rt?.onMessage?.addListener((m, s) =>
    isPopupRequest(m) ? popup.handlePopupMessage(m, s) : bridge.handleContentMessage(m, s),
  );
  api?.windows?.onFocusChanged?.addListener((windowId) => {
    void bridge.refreshTrackedTabs("focus", { windowId });
  });
  tb?.onActivated?.addListener(({ tabId }) => {
    void bridge.refreshTrackedTabs("tabActivated", { tabId });
  });
  tb?.onRemoved?.addListener(bridge.clearTabHealth);
  return status;
}

if (getSafariExtensionApi() !== undefined) {
  initializeInertBackground();
}
