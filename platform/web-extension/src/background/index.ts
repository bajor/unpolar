/**
 * Non-persistent MV3 background entry point wiring the typed native bridge (Tasks 019 & 021).
 * Keeps the no-site state explicit; zero domain decisions and native messaging strictly in `batching/`.
 */

import { EMPTY_SITE_CATALOG_STATE, type SiteCatalogState } from "@unpolar/shared-contracts";

import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";
import { createSafariNativeTransport } from "./batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "./bridgeAdapter.js";
import { DEFAULT_REVEAL_LRU_CAPACITY } from "./revealLru.js";

export interface InertBackgroundStatus {
  readonly mode: "inert";
  readonly siteCatalog: SiteCatalogState;
  readonly revealLruCapacity: number;
}

/** Return the explicit inert background state for the empty R1 bootstrap site catalog. */
export function createNoSiteBackgroundStatus(): InertBackgroundStatus {
  return Object.freeze({
    mode: "inert",
    siteCatalog: EMPTY_SITE_CATALOG_STATE,
    revealLruCapacity: DEFAULT_REVEAL_LRU_CAPACITY,
  });
}

/** Register non-persistent MV3 lifecycle hooks and typed bridge message relay. */
export function initializeInertBackground(
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
): InertBackgroundStatus {
  const status = createNoSiteBackgroundStatus();
  const instanceId = `bg-${String(Date.now())}`;
  const bridge = createBackgroundBridgeAdapter({
    transport: createSafariNativeTransport(api),
    instanceId,
    expectedExtensionId: api?.runtime?.id,
  });

  api?.runtime?.onInstalled?.addListener(() => {
    // Inert bootstrap shell: no background storage writes or site activation yet.
  });
  api?.runtime?.onMessage?.addListener((message, sender) =>
    bridge.handleContentMessage(message, sender),
  );
  api?.tabs?.onRemoved?.addListener((tabId) => {
    bridge.clearTabHealth(tabId);
  });
  return status;
}

if (getSafariExtensionApi() !== undefined) {
  initializeInertBackground();
}
