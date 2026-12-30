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
  type ActivePageContext,
  type PageActivationController,
  type PageLifecycleWindow,
  type PageWorkSession,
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

export interface RouteNavigationTarget {
  addEventListener(type: string, listener: () => void): void;
  removeEventListener?(type: string, listener: () => void): void;
}

export interface SiteRouteWindow extends PageLifecycleWindow {
  readonly navigation?: RouteNavigationTarget | undefined;
}

export interface BundledSiteBootstrapOptions {
  readonly api?: SafariExtensionApi | undefined;
  readonly document?: Document | undefined;
  readonly window?: SiteRouteWindow | undefined;
  readonly url?: URL | undefined;
  readonly getUrl?: (() => URL) | undefined;
  readonly originOverride?: string | undefined;
  readonly domainOverride?: string | undefined;
  readonly observerFactories?: ContentObservationHostOptions["observerFactories"] | undefined;
  readonly sendItemBatch?: ContentObservationHostOptions["sendItemBatch"] | undefined;
  readonly sendRuntimeMessage?: ContentObservationHostOptions["sendRuntimeMessage"] | undefined;
  readonly autoStart?: boolean | undefined;
}

export interface BundledSiteRuntime {
  readonly plugin: SitePlugin;
  readonly host: ContentObservationHost;
  readonly controller: PageActivationController;
  recheckRoute(nextUrl?: URL): void;
}

/**
 * Bootstrap one bundled `@unpolar/sites` plugin inside Safari's content-script world.
 * Remains strictly inert (`0` DOM reads, `0` observers) until native-backed `GetPageState` returns `on`
 * with `activeQuestions > 0`, and re-evaluates `matchesPage` across same-document SPA route changes.
 */
export function bootstrapBundledSiteContentScript(
  siteModule: Readonly<Record<string, unknown>>,
  options: BundledSiteBootstrapOptions = {},
): BundledSiteRuntime | null {
  return bootstrapSitePluginContentScript(resolveSitePluginFromModule(siteModule), options);
}

/**
 * Shared content-script runtime host for both bundled plugins (`045a`) and declarative imported
 * site-document plugins (`082a`), ensuring identical inert start, bounded extraction (`BUDGET-04`),
 * and `SiteStateChanged` teardown.
 */
export function bootstrapSitePluginContentScript(
  plugin: SitePlugin,
  options: BundledSiteBootstrapOptions = {},
): BundledSiteRuntime | null {
  const doc = options.document ?? (typeof document !== "undefined" ? document : undefined);
  const readLiveUrl = (): URL | undefined => {
    if (options.getUrl !== undefined) return options.getUrl();
    if (options.url !== undefined) return options.url;
    return typeof window !== "undefined" && typeof window.location.href === "string"
      ? new URL(window.location.href)
      : undefined;
  };
  const initialUrl = readLiveUrl();
  if (doc === undefined || initialUrl === undefined) return null;

  let currentUrl = initialUrl;
  const api = options.api ?? getSafariExtensionApi();
  const domain =
    options.domainOverride ?? resolveCanonicalDomainForPlugin(plugin, initialUrl.hostname);
  const pageSessionId = `sess-${plugin.manifest.siteId}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;

  let activeContext: ActivePageContext | null = null;
  let activeSession: PageWorkSession | null = null;
  let lastObservedHref = currentUrl.href;

  const innerHost = createContentObservationHost({
    plugin,
    document: doc,
    url: initialUrl,
    getUrl: () => {
      const live = readLiveUrl() ?? currentUrl;
      currentUrl = live;
      lastObservedHref = live.href;
      return live;
    },
    domain,
    api,
    observerFactories: options.observerFactories,
    sendItemBatch: options.sendItemBatch,
    sendRuntimeMessage: options.sendRuntimeMessage,
  });

  const recheckRoute = (nextUrl?: URL): void => {
    const resolved = nextUrl ?? readLiveUrl();
    if (resolved === undefined) return;
    const prevHref = lastObservedHref;
    const sessionInactive = innerHost.innerHost.getActiveSession()?.getStats().active !== true;
    currentUrl = resolved;
    if (resolved.href === prevHref && !sessionInactive) return;
    lastObservedHref = resolved.href;
    if (activeContext === null) return;
    activeSession?.stopAndTeardown();
    activeSession = innerHost.startObservation(activeContext);
  };

  const onRouteEvent = (): void => {
    recheckRoute();
  };
  const onPassiveClick = (): void => {
    queueMicrotask(() => {
      recheckRoute();
    });
  };
  const win: SiteRouteWindow | undefined =
    options.window ?? (typeof window !== "undefined" ? window : undefined);
  let routeListenersAttached = false;

  const attachRouteListeners = (): void => {
    if (routeListenersAttached || win === undefined) return;
    routeListenersAttached = true;
    win.addEventListener("popstate", onRouteEvent);
    win.addEventListener("hashchange", onRouteEvent);
    win.addEventListener("click", onPassiveClick);
    win.navigation?.addEventListener("navigatesuccess", onRouteEvent);
  };
  const detachRouteListeners = (): void => {
    if (!routeListenersAttached || win === undefined) return;
    routeListenersAttached = false;
    win.removeEventListener?.("popstate", onRouteEvent);
    win.removeEventListener?.("hashchange", onRouteEvent);
    win.removeEventListener?.("click", onPassiveClick);
    win.navigation?.removeEventListener?.("navigatesuccess", onRouteEvent);
  };

  const routeAwareHost: ContentObservationHost = {
    innerHost: innerHost.innerHost,
    startObservation(context: ActivePageContext): PageWorkSession {
      activeContext = context;
      const latest = readLiveUrl();
      if (latest !== undefined) {
        currentUrl = latest;
        lastObservedHref = latest.href;
      }
      activeSession?.stopAndTeardown();
      activeSession = innerHost.startObservation(context);
      attachRouteListeners();
      return {
        stopAndTeardown: () => {
          detachRouteListeners();
          activeSession?.stopAndTeardown();
          activeSession = null;
          if (activeContext?.pageSessionId === context.pageSessionId) {
            activeContext = null;
          }
        },
      };
    },
  };

  const controller = createPageActivationController({
    siteId: plugin.manifest.siteId,
    origin: options.originOverride ?? initialUrl.origin,
    pageSessionId,
    host: routeAwareHost,
    api,
    doc,
    win,
  });

  if (options.autoStart !== false && api?.runtime?.sendMessage !== undefined) {
    void controller.start();
  }

  return Object.freeze({ plugin, host: routeAwareHost, controller, recheckRoute });
}
