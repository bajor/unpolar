/**
 * Inert-start content-script activation and qualified state-refresh controller (Task 042).
 * Performs only the approved `GetPageState(siteId, origin)` handshake before any DOM reading
 * or observer exists (`B1`), stays inert when `activeQuestions === 0` (`B7`), refreshes on
 * qualified lifecycle events (`B2`, `B3`, `B4`, `B5`), invalidates in-flight handshakes across
 * `pagehide`/bfcache transitions, and tears down fail-open on denial, error, or stale revision.
 */

import {
  type ActivationToken,
  type DecisionWaitSettingsDTO,
  type EffectiveStateRevision,
  type PageStateInertReply,
  type PageStateResponseMessage,
  type SiteStateChangedMessage,
  decodeDefaultSiteStateChangedObject,
  isOlderRevision,
  revisionsEqual,
} from "@unpolar/shared-contracts";

import {
  type RuntimeMessageListener,
  type SafariExtensionApi,
  getSafariExtensionApi,
} from "../browserApi.js";
import { type ContentBridgeClient, createContentBridgeClient } from "./bridgeClient.js";

export interface ActivePageContext {
  readonly siteId: string;
  readonly origin: string;
  readonly pageSessionId: string;
  readonly effectiveRevision: EffectiveStateRevision;
  readonly waitSettings: DecisionWaitSettingsDTO;
  readonly activeQuestions: number;
  readonly activationToken: ActivationToken | null;
}

export type PageActivationState =
  | { readonly mode: "inert"; readonly lastRevision: EffectiveStateRevision | null }
  | (ActivePageContext & { readonly mode: "active" });

export interface PageWorkSession {
  stopAndTeardown(): void;
  setForeground?(isForeground: boolean): void;
  updateActivationToken?(token: ActivationToken): void;
}

export interface PageWorkHost {
  startObservation(context: ActivePageContext): PageWorkSession;
}

/** Minimal lifecycle-only document surface (exposes zero DOM content read APIs to activation). */
export interface PageLifecycleDocument {
  readonly visibilityState?: string;
  hasFocus?(): boolean;
  addEventListener(type: string, listener: () => void): void;
  removeEventListener?(type: string, listener: () => void): void;
}

/** Minimal lifecycle-only window surface (exposes zero DOM content read APIs to activation). */
export interface PageLifecycleWindow {
  addEventListener(
    type: string,
    listener: (event?: { readonly persisted?: boolean }) => void,
  ): void;
  removeEventListener?(
    type: string,
    listener: (event?: { readonly persisted?: boolean }) => void,
  ): void;
}

export interface PageActivationOptions {
  readonly siteId: string;
  readonly origin: string;
  readonly pageSessionId: string;
  readonly host: PageWorkHost;
  readonly client?: ContentBridgeClient | undefined;
  readonly api?: SafariExtensionApi | undefined;
  readonly doc?: PageLifecycleDocument | undefined;
  readonly win?: PageLifecycleWindow | undefined;
  readonly getHref?: (() => string | undefined) | undefined;
  readonly getDegradedHref?: (() => string | null | undefined) | undefined;
  readonly onDispose?: (() => void) | undefined;
  readonly onStateChange?: ((state: PageActivationState) => void) | undefined;
}

export interface PageActivationController {
  start(): Promise<PageActivationState>;
  refresh(): Promise<PageActivationState>;
  handleRuntimeMessage(rawMessage: unknown): boolean;
  failOpenDisconnect(permanent?: boolean): PageActivationState;
  isForegroundAuthorized(): boolean;
  isAwaitingRouteRecovery(): boolean;
  getState(): PageActivationState;
  dispose(): void;
}

/** Create an inert-start content-script activation and refresh controller. */
export function createPageActivationController(
  opts: PageActivationOptions,
): PageActivationController {
  const {
    siteId,
    origin,
    pageSessionId,
    host,
    doc,
    win,
    getHref,
    getDegradedHref,
    onDispose,
    onStateChange,
  } = opts;
  const api = opts.api ?? getSafariExtensionApi();
  const rt = api?.runtime;
  let state: PageActivationState = { mode: "inert", lastRevision: null };
  let session: PageWorkSession | null = null;
  let lastRev: EffectiveStateRevision | null = null;
  let inFlight: Promise<PageActivationState> | null = null;
  let inFlightAbort: AbortController | null = null;
  let inFlightHref: string | null = null;
  let seq = 0;
  let sessionEpoch = 0;
  let epoch = 0;
  let windowFocused = doc?.hasFocus?.() ?? true;
  let foregroundAuthorized = false;
  let degradedHref: string | null = null;
  let started = false;
  let disposed = false;

  const isLiveForeground = (): boolean =>
    windowFocused && (doc?.hasFocus?.() ?? true) && doc?.visibilityState !== "hidden";
  const isStaleApply = (applyEpoch: number): boolean => disposed || epoch !== applyEpoch;

  const set = (next: PageActivationState): PageActivationState => {
    state = next;
    onStateChange?.(next);
    return next;
  };

  const teardown = (): PageActivationState => {
    foregroundAuthorized = false;
    if (session !== null) {
      const s = session;
      session = null;
      s.stopAndTeardown();
    }
    return state.mode === "inert" && state.lastRevision === lastRev
      ? state
      : set({ mode: "inert", lastRevision: lastRev });
  };

  const bumpEpoch = (): void => {
    epoch += 1;
    inFlightAbort?.abort();
    inFlightAbort = null;
    inFlight = null;
    inFlightHref = null;
  };

  const failOpenDisconnect = (permanent = false): PageActivationState => {
    bumpEpoch();
    if (permanent && !disposed) {
      disposed = true;
      if (started) bind(false);
      onDispose?.();
    }
    return teardown();
  };

  const client =
    opts.client ??
    createContentBridgeClient({
      sendRuntimeMessage:
        rt?.sendMessage !== undefined
          ? (m) => rt.sendMessage?.(m) ?? Promise.resolve(undefined)
          : undefined,
      maxRestartRetries: 1,
      onContextInvalidated: () => {
        failOpenDisconnect(true);
      },
    });

  const currentSessionId = (): string =>
    sessionEpoch === 0 ? pageSessionId : `${pageSessionId.slice(0, 118)}-s${String(sessionEpoch)}`;

  const apply = (
    m: PageStateResponseMessage | PageStateInertReply | SiteStateChangedMessage,
    queriedHref?: string | null,
  ): PageActivationState => {
    const rev = m.effectiveRevision;
    if (lastRev !== null && isOlderRevision(rev, lastRev)) return state;
    if ("kind" in m) {
      lastRev = rev;
      bumpEpoch();
      return teardown();
    }
    const denied =
      (m.type === "SiteStateChanged" && m.transition === "stopAndReveal") ||
      m.status.kind !== "on" ||
      m.activeQuestions <= 0;
    if (denied) {
      let moved = false;
      if (m.status.kind === "degraded") {
        const live = getHref?.() ?? null;
        const deg = m.type === "SiteStateChanged" ? getDegradedHref?.() : undefined;
        if (deg !== undefined && live !== null && deg !== live) return state;
        const bound = queriedHref ?? live;
        if (bound !== null && live !== null && live !== bound) {
          degradedHref = null;
          sessionEpoch += 1;
          moved = true;
        } else {
          degradedHref = bound;
        }
      }
      lastRev = rev;
      bumpEpoch();
      const out = teardown();
      if (moved) void refresh();
      return out;
    }
    if (m.type === "SiteStateChanged" && state.mode !== "active") {
      const live = getHref?.() ?? null;
      if (degradedHref !== null && (live === null || live === degradedHref)) {
        lastRev = rev;
        return state;
      }
      // Turning a site on while inert supersedes any in-flight handshake with a fresh page session.
      degradedHref = null;
      sessionEpoch += 1;
      bumpEpoch();
      void refresh();
      return state;
    }
    degradedHref = null;
    lastRev = rev;
    const ctx: ActivePageContext = {
      siteId,
      origin,
      pageSessionId: m.type === "PageStateResponse" ? m.pageSessionId : currentSessionId(),
      effectiveRevision: rev,
      waitSettings: m.waitSettings,
      activeQuestions: m.activeQuestions,
      activationToken:
        m.type === "PageStateResponse"
          ? m.activationToken
          : state.mode === "active"
            ? state.activationToken
            : null,
    };
    const applyEpoch = epoch;
    const fgNow =
      m.type === "PageStateResponse"
        ? isLiveForeground()
        : foregroundAuthorized && isLiveForeground();
    const becameFg = fgNow && !foregroundAuthorized;
    foregroundAuthorized = fgNow;
    if (
      session === null ||
      state.mode !== "active" ||
      !revisionsEqual(state.effectiveRevision, rev) ||
      becameFg
    ) {
      session?.stopAndTeardown();
      session = null;
      const nextSession = host.startObservation(ctx);
      if (isStaleApply(applyEpoch)) {
        nextSession.stopAndTeardown();
        return teardown();
      }
      session = nextSession;
    } else if (ctx.activationToken !== null) {
      session.updateActivationToken?.(ctx.activationToken);
      if (isStaleApply(applyEpoch)) return state;
    }
    session.setForeground?.(fgNow);
    if (isStaleApply(applyEpoch)) return state;
    return set({ mode: "active", ...ctx });
  };

  const handleRuntimeMessage = (raw: unknown): boolean => {
    const dec = disposed ? null : decodeDefaultSiteStateChangedObject(raw);
    if (dec === null || !dec.ok || (dec.value.siteId !== null && dec.value.siteId !== siteId)) {
      return false;
    }
    apply(dec.value);
    return true;
  };

  const refresh = (): Promise<PageActivationState> => {
    if (disposed) return Promise.resolve(state);
    const reqHref = getHref?.() ?? null;
    if (inFlight !== null) {
      if (reqHref === null || reqHref === inFlightHref) return inFlight;
      bumpEpoch();
    }
    if (degradedHref !== null && reqHref !== null && reqHref !== degradedHref) {
      sessionEpoch += 1;
    }
    const reqEpoch = epoch;
    const activeSessId = currentSessionId();
    const ac = new AbortController();
    inFlightAbort = ac;
    inFlightHref = reqHref;
    seq += 1;
    const p = client
      .requestPageState({
        requestId: `${activeSessId.slice(0, 112)}-${String(seq)}`,
        siteId,
        origin,
        pageSessionId: activeSessId,
        signal: ac.signal,
        onTransientDisconnect: () => {
          if (!disposed && reqEpoch === epoch) teardown();
        },
      })
      .then((out) => {
        if (disposed || reqEpoch !== epoch) return state;
        return out.kind !== "ok" || out.value.siteId !== siteId
          ? teardown()
          : apply(out.value, reqHref);
      })
      .finally(() => {
        if (inFlight === p) {
          inFlight = null;
          inFlightAbort = null;
          inFlightHref = null;
        }
      });
    inFlight = p;
    return p;
  };

  const onMsg: RuntimeMessageListener = (m) => {
    handleRuntimeMessage(m);
    return undefined;
  };
  const clearFg = (): void => {
    foregroundAuthorized = false;
    bumpEpoch();
    session?.setForeground?.(false);
  };

  const onVis = (): void => {
    if (doc?.visibilityState === "hidden") clearFg();
    else if (doc?.visibilityState === "visible") {
      const f = doc.hasFocus?.();
      if (f === true && !windowFocused) bumpEpoch();
      if (f !== undefined) windowFocused = f;
      void refresh();
    }
  };
  const onFocus = (): void => {
    if (!windowFocused) bumpEpoch();
    windowFocused = true;
    void refresh();
  };
  const onBlur = (): void => {
    if (doc?.hasFocus?.() === true) return;
    windowFocused = false;
    clearFg();
  };
  const onShow = (e?: { readonly persisted?: boolean }): void => {
    if (e?.persisted === true) {
      sessionEpoch += 1;
      bumpEpoch();
      void refresh();
    }
  };
  const onHide = (): void => {
    bumpEpoch();
    teardown();
  };

  const bind = (add: boolean): void => {
    const rt = api?.runtime?.onMessage;
    if (add) rt?.addListener(onMsg);
    else rt?.removeListener?.(onMsg);
    const fn = add ? "addEventListener" : "removeEventListener";
    doc?.[fn]?.("visibilitychange", onVis);
    win?.[fn]?.("focus", onFocus);
    win?.[fn]?.("blur", onBlur);
    win?.[fn]?.("pageshow", onShow);
    win?.[fn]?.("pagehide", onHide);
  };

  return {
    start: () => {
      if (disposed) return Promise.resolve(state);
      if (!started) {
        started = true;
        bind(true);
      }
      return refresh();
    },
    refresh,
    handleRuntimeMessage,
    failOpenDisconnect,
    isForegroundAuthorized: () => foregroundAuthorized && isLiveForeground(),
    isAwaitingRouteRecovery: () => !disposed && degradedHref !== null,
    getState: () => state,
    dispose: () => {
      if (disposed) return;
      disposed = true;
      bumpEpoch();
      if (started) bind(false);
      onDispose?.();
      teardown();
    },
  };
}
