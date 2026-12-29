/**
 * Inert MV3 content-script entry point (Tasks 019 & 042).
 * Starts strictly inert: performs zero DOM reading or observer attachment until the
 * native-backed `GetPageState` handshake authorizes an active site with active filters.
 */

import { EMPTY_SITE_CATALOG_STATE, type SiteCatalogState } from "@unpolar/shared-contracts";

import {
  createPageActivationController,
  type PageActivationController,
  type PageActivationOptions,
  type PageWorkHost,
} from "./pageActivation.js";

export interface InertContentState {
  readonly mode: "inert";
  readonly extracting: false;
  readonly siteCatalog: SiteCatalogState;
}

export const INERT_CONTENT_STATE: InertContentState = Object.freeze({
  mode: "inert",
  extracting: false,
  siteCatalog: EMPTY_SITE_CATALOG_STATE,
});

/** Default inert-only work host used before task 044 mounts bounded site-plugin observation. */
export const NOOP_PAGE_WORK_HOST: PageWorkHost = Object.freeze({
  startObservation: () => ({
    stopAndTeardown: () => undefined,
  }),
});

/** Create and start an inert content-script activation controller for a matched site. */
export function initializeContentPageActivation(
  options: Omit<PageActivationOptions, "host"> & { readonly host?: PageWorkHost | undefined },
): PageActivationController {
  const controller = createPageActivationController({
    ...options,
    host: options.host ?? NOOP_PAGE_WORK_HOST,
  });
  void controller.start();
  return controller;
}

export {
  createPageActivationController,
  type ActivePageContext,
  type PageActivationController,
  type PageActivationOptions,
  type PageActivationState,
  type PageLifecycleDocument,
  type PageLifecycleWindow,
  type PageRefreshTrigger,
  type PageWorkHost,
  type PageWorkSession,
} from "./pageActivation.js";
