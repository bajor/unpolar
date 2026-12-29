/**
 * Single-source generated bundled site catalog loader for the extension background (Task 045a, GEN-01).
 * Imports `shared/contracts/sites/catalog.json` (validated at build time by `GEN-01`/`SITE-01`) directly
 * with zero hand-written site IDs or hosts.
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  EMPTY_SITE_CATALOG_STATE,
  type SiteCatalog,
  type SiteCatalogState,
  formatContractSchemaVersion,
} from "@unpolar/shared-contracts";

import rawSiteCatalog from "../../../../shared/contracts/sites/catalog.json" with { type: "json" };

/** Authoritative scope-only site catalog generated from pinned `@unpolar/sites` (`GEN-01`). */
export const BUNDLED_SITE_CATALOG: SiteCatalog = Object.freeze(
  rawSiteCatalog as unknown as SiteCatalog,
);

/** Derive the explicit `SiteCatalogState` summary for a given `SiteCatalog`. */
export function siteCatalogStateFrom(catalog: SiteCatalog): SiteCatalogState {
  if (catalog.sites.length === 0) return EMPTY_SITE_CATALOG_STATE;
  return Object.freeze({
    kind: "configured",
    sites: Object.freeze(catalog.sites.map((entry) => entry.siteId)),
    contractSchemaVersion: formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION),
  });
}
