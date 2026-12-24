/**
 * Inert MV3 content-script entry point (Task 019).
 * Extracts zero page content and performs zero DOM mutations while the site catalog is empty.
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
