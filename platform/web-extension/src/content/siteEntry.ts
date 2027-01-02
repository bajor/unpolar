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
  const h = hostname.toLowerCase();
  for (const [alias, canon] of Object.entries(plugin.manifest.canonicalDomainAliases ?? {})) {
    if (h === alias || h.endsWith(`.${alias}`)) return canon;
  }
  for (const p of plugin.manifest.matches) {
    try {
      const m = new URL(p.replace(/\*$/, "")).hostname.toLowerCase();
      if (h === m) return m.split(".").slice(-2).join(".");
    } catch {
      // Ignore unparseable pattern.
    }
  }
  return h;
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

const NOOP_SESSION: PageWorkSession = { stopAndTeardown: () => undefined };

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
  const readLiveUrl = (): URL | undefined =>
    options.getUrl?.() ??
    options.url ??
    (typeof window !== "undefined" && typeof window.location.href === "string"
      ? new URL(window.location.href)
      : undefined);
  const initialUrl = readLiveUrl();
  if (!doc || !initialUrl) return null;

  let currentUrl = initialUrl;
  const api = options.api ?? getSafariExtensionApi();
  const domain =
    options.domainOverride ?? resolveCanonicalDomainForPlugin(plugin, initialUrl.hostname);
  const pageSessionId = `sess-${plugin.manifest.siteId}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;

  let activeContext: ActivePageContext | null = null;
  let activeSession: PageWorkSession | null = null;
  let lastObservedHref = currentUrl.href;
  let localDegradedHref: string | null | undefined;
  let awaitingFreshToken = false;
  let staleTokenKey: string | null = null;
  let disconnectGen = 0;
  let controllerRef: PageActivationController | null = null;

  const tokKey = (tok: ActivePageContext["activationToken"]): string | null =>
    tok ? `${tok.instanceId}:${String(tok.counter)}` : null;
  const acceptToken = (tok: ActivePageContext["activationToken"]): boolean => {
    const k = tokKey(tok);
    if (awaitingFreshToken && (!k || k === staleTokenKey)) return false;
    awaitingFreshToken = false;
    staleTokenKey = null;
    return true;
  };
  const liveHref = (): string => (readLiveUrl() ?? currentUrl).href;
  const clearSession = (): void => {
    activeSession?.stopAndTeardown();
    activeSession = null;
  };

  const innerHost = createContentObservationHost({
    ...options,
    plugin,
    document: doc,
    url: initialUrl,
    getUrl: () => (currentUrl = readLiveUrl() ?? currentUrl),
    domain,
    api,
    isForeground: () => controllerRef?.isForegroundAuthorized() === true,
    onUrlChanged: (nextUrl) => {
      recheckRoute(nextUrl);
    },
    onChannelDisconnected: (permanent) => {
      disconnectGen += 1;
      if (permanent) awaitingFreshToken = false;
      setRouteListeners(false);
      activeSession = null;
      activeContext = null;
      controllerRef?.failOpenDisconnect(permanent);
    },
    onHealthReported: (health) => {
      localDegradedHref = health.kind === "degraded" ? liveHref() : null;
    },
  });

  const startSession = (ctx: ActivePageContext): PageWorkSession | null => {
    const startGen = disconnectGen;
    clearSession();
    if (!acceptToken(ctx.activationToken)) return NOOP_SESSION;
    if (localDegradedHref === liveHref()) {
      innerHost.reportDegraded?.(ctx);
      return NOOP_SESSION;
    }
    const next = innerHost.startObservation(ctx);
    if (disconnectGen !== startGen) {
      next.stopAndTeardown();
      return null;
    }
    return (activeSession = next);
  };

  const recheckRoute = (nextUrl?: URL): void => {
    const resolved = nextUrl ?? readLiveUrl();
    if (!resolved) return;
    const prevHref = lastObservedHref;
    const href = resolved.href;
    currentUrl = resolved;
    const leftDegraded = Boolean(localDegradedHref && href !== localDegradedHref);
    const inactive = innerHost.innerHost.getActiveSession()?.getStats().active !== true;
    if (href === prevHref && (!inactive || localDegradedHref === href || awaitingFreshToken)) {
      return;
    }
    lastObservedHref = href;
    if (leftDegraded || awaitingFreshToken || !activeContext) {
      if (leftDegraded) {
        localDegradedHref = null;
        staleTokenKey = tokKey(activeContext?.activationToken ?? null);
        awaitingFreshToken = true;
        clearSession();
      }
      if (
        leftDegraded ||
        (href !== prevHref && (awaitingFreshToken || controllerRef?.isAwaitingRouteRecovery()))
      ) {
        void controllerRef?.refresh();
      }
      return;
    }
    startSession(activeContext);
  };

  const onRouteEvent = (): void => {
    recheckRoute();
  };
  const onPassiveClick = (): void => {
    queueMicrotask(onRouteEvent);
  };
  const win: SiteRouteWindow | undefined =
    options.window ?? (typeof window !== "undefined" ? window : undefined);
  let routeListenersAttached = false;

  const setRouteListeners = (add: boolean): void => {
    if (routeListenersAttached === add || !win) return;
    routeListenersAttached = add;
    const fn = add ? "addEventListener" : "removeEventListener";
    win[fn]?.("popstate", onRouteEvent);
    win[fn]?.("hashchange", onRouteEvent);
    win[fn]?.("click", onPassiveClick);
    win.navigation?.[fn]?.("navigatesuccess", onRouteEvent);
  };

  const routeAwareHost: ContentObservationHost = {
    innerHost: innerHost.innerHost,
    startObservation(context: ActivePageContext): PageWorkSession {
      activeContext = context;
      const latest = readLiveUrl();
      if (latest) {
        currentUrl = latest;
        lastObservedHref = latest.href;
      }
      if (!startSession(context)) {
        activeContext = null;
        setRouteListeners(false);
        return NOOP_SESSION;
      }
      setRouteListeners(true);
      return {
        stopAndTeardown: () => {
          if (!controllerRef?.isAwaitingRouteRecovery() && !awaitingFreshToken) {
            setRouteListeners(false);
          }
          clearSession();
          if (activeContext?.pageSessionId === context.pageSessionId) activeContext = null;
        },
        setForeground: (isForeground) => {
          activeSession?.setForeground?.(isForeground);
        },
        updateActivationToken: (token) => {
          if (!activeContext || !acceptToken(token)) return;
          activeContext = { ...activeContext, activationToken: token };
          if (activeSession) activeSession.updateActivationToken?.(token);
          else if (localDegradedHref !== liveHref()) startSession(activeContext);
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
    getHref: liveHref,
    getDegradedHref: () => localDegradedHref,
    onDispose: () => {
      setRouteListeners(false);
    },
  });
  controllerRef = controller;

  if (options.autoStart !== false && api?.runtime?.sendMessage !== undefined) {
    void controller.start();
  }

  return Object.freeze({ plugin, host: routeAwareHost, controller, recheckRoute });
}
