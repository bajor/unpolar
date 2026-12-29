/**
 * Debug fixture-only loopback content-script bootstrapper for Task 045a (020a isolated route).
 * Maps `http://127.0.0.1:<port>/fixture-045a/<siteId>/<subpath>` to the plugin's declared canonical
 * HTTPS URL while preserving `origin: window.location.origin` for trusted loopback bridge checks.
 * Bundled exclusively into `build/web-extension-fixture/content-<siteId>.js`; never shipped in Release.
 */

import type { SitePlugin } from "@unpolar/content-filtering/Composition";

import {
  type BundledSiteBootstrapOptions,
  type BundledSiteRuntime,
  bootstrapBundledSiteContentScript,
  resolveSitePluginFromModule,
} from "./siteEntry.js";

const FIXTURE_ROUTE_PREFIX = "/fixture-045a/";

/** Derive the logical canonical HTTPS URL for a `020a` loopback fixture path using only `plugin.manifest`. */
export function mapLoopbackFixtureUrlToPluginUrl(plugin: SitePlugin, loopbackUrl: URL): URL | null {
  if (loopbackUrl.hostname !== "127.0.0.1") return null;
  const sitePrefix = `${FIXTURE_ROUTE_PREFIX}${plugin.manifest.siteId}`;
  if (loopbackUrl.pathname !== sitePrefix && !loopbackUrl.pathname.startsWith(`${sitePrefix}/`)) {
    return null;
  }
  const firstMatch = plugin.manifest.matches[0];
  if (typeof firstMatch !== "string" || !firstMatch.startsWith("https://")) return null;
  const baseOrigin = new URL(firstMatch.replace(/\*$/, "")).origin;
  const remainder = loopbackUrl.pathname.slice(sitePrefix.length);
  const targetPath = remainder.length === 0 ? "/" : remainder;
  return new URL(`${baseOrigin}${targetPath}${loopbackUrl.search}${loopbackUrl.hash}`);
}

/** Bootstrap one bundled `@unpolar/sites` plugin on the isolated `020a` loopback fixture route. */
export function bootstrapFixtureSiteContentScript(
  siteModule: Readonly<Record<string, unknown>>,
  options: Omit<BundledSiteBootstrapOptions, "getUrl" | "originOverride"> = {},
): BundledSiteRuntime | null {
  const plugin = resolveSitePluginFromModule(siteModule);
  const readLoopbackUrl = (): URL | undefined =>
    options.url ??
    (typeof window !== "undefined" && typeof window.location.href === "string"
      ? new URL(window.location.href)
      : undefined);

  const initialLoopback = readLoopbackUrl();
  if (initialLoopback === undefined) return null;
  const initialMapped = mapLoopbackFixtureUrlToPluginUrl(plugin, initialLoopback);
  if (initialMapped === null) return null;

  return bootstrapBundledSiteContentScript(siteModule, {
    ...options,
    url: initialMapped,
    getUrl: () => {
      const latest = readLoopbackUrl();
      return (
        (latest !== undefined ? mapLoopbackFixtureUrlToPluginUrl(plugin, latest) : null) ??
        initialMapped
      );
    },
    originOverride: initialLoopback.origin,
  });
}
