/**
 * Generic bundled site content-script bootstrapper (Task 045a).
 * Wires any `@unpolar/sites` `SitePlugin` into `PageActivationController` (042) and
 * `createContentObservationHost` (044) with strictly inert startup and zero hardcoded site IDs or hosts.
 */

import type { SitePlugin } from "@unpolar/content-filtering/Composition";

import { type SafariExtensionApi, getSafariExtensionApi } from "../browserApi.js";
import {
  type ContentObservationHost,
  type ContentObservationHostOptions,
  createContentObservationHost,
} from "./observationHost.js";
import {
  type PageActivationController,
  type PageLifecycleDocument,
  type PageLifecycleWindow,
  createPageActivationController,
} from "./pageActivation.js";

function isSitePlugin(value: unknown): value is SitePlugin {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Partial<Record<keyof SitePlugin, unknown>>;
  return (
    typeof candidate.contractVersion === "number" &&
    typeof candidate.manifest === "object" &&
    candidate.manifest !== null &&
    typeof candidate.matchesPage === "function" &&
    typeof candidate.discoverItems === "function" &&
    typeof candidate.extractText === "function" &&
    typeof candidate.identifyItem === "function" &&
    typeof candidate.snapshotItem === "function" &&
    typeof candidate.presentationAnchors === "function"
  );
}

/** Resolve a fresh `SitePlugin` instance from a bundled `@unpolar/sites/plugins/<id>` namespace export. */
export function resolveSitePluginFromModule(
  siteModule: Readonly<Record<string, unknown>>,
): SitePlugin {
  for (const [key, exported] of Object.entries(siteModule)) {
    if (key.startsWith("create") && key.endsWith("Plugin") && typeof exported === "function") {
      const created: unknown = (exported as () => unknown)();
      if (isSitePlugin(created)) return created;
    }
  }
  for (const exported of Object.values(siteModule)) {
    if (isSitePlugin(exported)) return exported;
  }
  throw new Error("SITE-01: bundled site module does not export a valid SitePlugin");
}

/** Resolve the page's canonical domain using only the plugin's declared manifest aliases and host. */
export function resolveCanonicalDomainForPlugin(plugin: SitePlugin, hostname: string): string {
  const lowerHost = hostname.toLowerCase();
  const aliases = plugin.manifest.canonicalDomainAliases;
  if (aliases !== undefined) {
    for (const [aliasDomain, canonicalDomain] of Object.entries(aliases)) {
      if (lowerHost === aliasDomain || lowerHost.endsWith(`.${aliasDomain}`)) {
        return canonicalDomain;
      }
    }
  }
  for (const pattern of plugin.manifest.matches) {
    try {
      const matchHost = new URL(pattern.replace(/\*$/, "")).hostname.toLowerCase();
      if (lowerHost === matchHost) {
        const labels = matchHost.split(".");
        return labels.length >= 2 ? labels.slice(-2).join(".") : matchHost;
      }
    } catch {
      continue;
    }
  }
  return lowerHost;
}

export interface BundledSiteBootstrapOptions {
  readonly api?: SafariExtensionApi | undefined;
  readonly document?: Document | undefined;
  readonly url?: URL | undefined;
  readonly domain?: string | undefined;
  readonly pageSessionId?: string | undefined;
  readonly lifecycleDocument?: PageLifecycleDocument | undefined;
  readonly lifecycleWindow?: PageLifecycleWindow | undefined;
  readonly observerFactories?: ContentObservationHostOptions["observerFactories"] | undefined;
  readonly sendItemBatch?: ContentObservationHostOptions["sendItemBatch"] | undefined;
  readonly sendRuntimeMessage?: ContentObservationHostOptions["sendRuntimeMessage"] | undefined;
  readonly nowMs?: (() => number) | undefined;
  readonly autoStart?: boolean | undefined;
}

export interface BundledSiteRuntime {
  readonly plugin: SitePlugin;
  readonly host: ContentObservationHost;
  readonly controller: PageActivationController;
}

/**
 * Bootstrap one bundled `@unpolar/sites` plugin inside Safari's content-script world.
 * Remains strictly inert (`0` DOM reads, `0` observers) until native-backed `GetPageState` returns `on`
 * with `activeQuestions > 0`.
 */
export function bootstrapBundledSiteContentScript(
  siteModule: Readonly<Record<string, unknown>>,
  options: BundledSiteBootstrapOptions = {},
): BundledSiteRuntime | null {
  const doc = options.document ?? (typeof document !== "undefined" ? document : undefined);
  const resolvedUrl =
    options.url ??
    (typeof window !== "undefined" && typeof window.location.href === "string"
      ? new URL(window.location.href)
      : undefined);
  if (doc === undefined || resolvedUrl === undefined) return null;

  const plugin = resolveSitePluginFromModule(siteModule);
  const api = options.api ?? getSafariExtensionApi();
  const domain = options.domain ?? resolveCanonicalDomainForPlugin(plugin, resolvedUrl.hostname);
  const pageSessionId =
    options.pageSessionId ??
    `sess-${plugin.manifest.siteId}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;

  const host = createContentObservationHost({
    plugin,
    document: doc,
    url: resolvedUrl,
    domain,
    api,
    observerFactories: options.observerFactories,
    sendItemBatch: options.sendItemBatch,
    sendRuntimeMessage: options.sendRuntimeMessage,
    nowMs: options.nowMs,
  });

  const controller = createPageActivationController({
    siteId: plugin.manifest.siteId,
    origin: resolvedUrl.origin,
    pageSessionId,
    host,
    api,
    doc: options.lifecycleDocument ?? doc,
    win: options.lifecycleWindow ?? (typeof window !== "undefined" ? window : undefined),
  });

  if (options.autoStart !== false && api?.runtime?.sendMessage !== undefined) {
    void controller.start();
  }

  return Object.freeze({ plugin, host, controller });
}
