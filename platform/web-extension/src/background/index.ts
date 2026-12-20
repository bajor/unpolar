/**
 * Minimal non-persistent MV3 background entry point (Task 019).
 * Keeps the no-site state explicit; zero domain decisions or native messaging outside batching.
 */

import { EMPTY_SITE_CATALOG_STATE, type SiteCatalogState } from "@unpolar/shared-contracts";

import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";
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

/** Register minimal non-persistent MV3 lifecycle hooks without initiating extraction or messaging. */
export function initializeInertBackground(
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
): InertBackgroundStatus {
  const status = createNoSiteBackgroundStatus();
  api?.runtime?.onInstalled?.addListener(() => {
    // Inert bootstrap shell: no background storage writes or site activation yet.
  });
  return status;
}

if (getSafariExtensionApi() !== undefined) {
  initializeInertBackground();
}
