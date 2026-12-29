/**
 * Inert MV3 content-script entry point (Tasks 019 & 042).
 * Starts strictly inert: performs zero DOM reading or observer attachment until the
 * native-backed `GetPageState` handshake authorizes an active site with active filters.
 */

import { EMPTY_SITE_CATALOG_STATE, type SiteCatalogState } from "@unpolar/shared-contracts";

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

export {
  createPageActivationController,
  type ActivePageContext,
  type PageActivationController,
  type PageActivationOptions,
  type PageActivationState,
  type PageLifecycleDocument,
  type PageLifecycleWindow,
  type PageWorkHost,
  type PageWorkSession,
} from "./pageActivation.js";
