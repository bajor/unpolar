/**
 * Content-filtering adapter wrapping `@unpolar/sites/site-document-engine` (Task 082a, `082a-bdd` A1).
 * Keeps the site-document engine dependency strictly inside `content-filtering` (`DEP-01`).
 */

import { validateSiteId } from "@unpolar/shared-contracts";
import type { SiteId as SitesSiteId } from "@unpolar/sites";
import {
  type SiteDocumentEngineResult,
  createSiteDocumentEngine,
  matchSiteDocumentUrl,
} from "@unpolar/sites/site-document-engine";

import type { SitePlugin } from "./domTypes.js";

export interface SiteDocumentPublicSuffixResolver {
  registrableDomain(host: string): string | null;
}

/**
 * Lightweight PSL resolver for hosts already validated by native Swift against the full Mozilla PSL.
 * Avoids bundling the 280 KiB `public_suffix_list.dat` inside `content-imported.js` (`PERF-04`).
 */
export function createValidatedHostPublicSuffixResolver(
  validatedMatches: readonly string[],
  validatedDomains?: readonly string[],
): SiteDocumentPublicSuffixResolver {
  const allowedHosts = new Set<string>();
  for (const pattern of validatedMatches) {
    if (!pattern.startsWith("https://")) continue;
    const rest = pattern.slice(8);
    const slash = rest.indexOf("/");
    if (slash > 0) allowedHosts.add(rest.slice(0, slash).toLowerCase());
  }
  const domainsBySpecificity = [...(validatedDomains ?? [])]
    .map((d) => d.toLowerCase())
    .sort((a, b) => b.length - a.length);
  return {
    registrableDomain(host: string): string | null {
      const lower = host.toLowerCase();
      if (allowedHosts.size > 0 && !allowedHosts.has(lower)) return null;
      const matched = domainsBySpecificity.find((d) => lower === d || lower.endsWith(`.${d}`));
      if (matched !== undefined) return matched;
      const labels = lower.split(".");
      return labels.length >= 2 ? labels.slice(-2).join(".") : null;
    },
  };
}

export type ImportedSitePluginResult =
  | { readonly ok: true; readonly plugin: SitePlugin; readonly matches: readonly string[] }
  | {
      readonly ok: false;
      readonly field: string;
      readonly limit: string;
      readonly message: string;
    };

/** Build a `SitePlugin` from a declarative `format: 1` site document through the pinned engine (`082a`). */
export function createSiteDocumentPluginFromJson(
  documentJson: string | Uint8Array,
  siteId: string,
  psl: SiteDocumentPublicSuffixResolver,
): ImportedSitePluginResult {
  const checkedId = validateSiteId(siteId, "siteId");
  if (!checkedId.ok) {
    return {
      ok: false,
      field: "siteId",
      limit: "siteId.syntax",
      message: checkedId.error.code,
    };
  }
  const result: SiteDocumentEngineResult = createSiteDocumentEngine(
    documentJson,
    checkedId.value as unknown as SitesSiteId,
    psl,
  );
  if (!result.ok) {
    return {
      ok: false,
      field: result.error.field,
      limit: result.error.limit,
      message: result.error.message,
    };
  }
  return {
    ok: true,
    plugin: result.plugin,
    matches: result.document.matches,
  };
}

export { matchSiteDocumentUrl };
