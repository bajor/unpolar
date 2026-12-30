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
}

export interface PageWorkHost {
  startObservation(context: ActivePageContext): PageWorkSession;
}

/** Minimal lifecycle-only document surface (exposes zero DOM content read APIs to activation). */
export interface PageLifecycleDocument {
  readonly visibilityState?: string;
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
  readonly onStateChange?: ((state: PageActivationState) => void) | undefined;
}

export interface PageActivationController {
  start(): Promise<PageActivationState>;
  refresh(): Promise<PageActivationState>;
  handleRuntimeMessage(rawMessage: unknown): boolean;
  getState(): PageActivationState;
  dispose(): void;
}

/** Create an inert-start content-script activation and refresh controller. */
export function createPageActivationController(
  opts: PageActivationOptions,
): PageActivationController {
  const { siteId, origin, pageSessionId, host, doc, win, onStateChange } = opts;
  const api = opts.api ?? getSafariExtensionApi();
  const rt = api?.runtime;
  const client =
    opts.client ??
    createContentBridgeClient({
      sendRuntimeMessage:
        rt?.sendMessage !== undefined
          ? (m) => rt.sendMessage?.(m) ?? Promise.resolve(undefined)
          : undefined,
      maxRestartRetries: 1,
    });

  let state: PageActivationState = { mode: "inert", lastRevision: null };
  let session: PageWorkSession | null = null;
  let lastRev: EffectiveStateRevision | null = null;
  let inFlight: Promise<PageActivationState> | null = null;
  let seq = 0;
  let sessionEpoch = 0;
  let epoch = 0;
  let started = false;
  let disposed = false;

  const currentSessionId = (): string =>
    sessionEpoch === 0 ? pageSessionId : `${pageSessionId.slice(0, 118)}-s${String(sessionEpoch)}`;

  const set = (next: PageActivationState): PageActivationState => {
    state = next;
    onStateChange?.(next);
    return next;
  };

  const teardown = (): PageActivationState => {
    if (session !== null) {
      const s = session;
      session = null;
      s.stopAndTeardown();
    }
    return state.mode === "inert" && state.lastRevision === lastRev
      ? state
      : set({ mode: "inert", lastRevision: lastRev });
  };

  const apply = (
    m: PageStateResponseMessage | PageStateInertReply | SiteStateChangedMessage,
  ): PageActivationState => {
    const rev = m.effectiveRevision;
    if (lastRev !== null && isOlderRevision(rev, lastRev)) return state;
    if ("kind" in m) {
      lastRev = rev;
      return teardown();
    }
    const denied =
      (m.type === "SiteStateChanged" && m.transition === "stopAndReveal") ||
      m.status.kind !== "on" ||
      m.activeQuestions <= 0;
    if (denied) {
      lastRev = rev;
      return teardown();
    }
    if (m.type === "SiteStateChanged" && state.mode !== "active") {
      // Turning a site on while inert supersedes any in-flight handshake with a fresh page session.
      sessionEpoch += 1;
      epoch += 1;
      inFlight = null;
      void refresh();
      return state;
    }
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
    if (session === null || state.mode !== "active") {
      session = host.startObservation(ctx);
    } else if (!revisionsEqual(state.effectiveRevision, rev)) {
      session.stopAndTeardown();
      session = host.startObservation(ctx);
    }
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
    if (inFlight !== null) return inFlight;
    const reqEpoch = epoch;
    const activeSessId = currentSessionId();
    seq += 1;
    const p = client
      .requestPageState({
        requestId: `${activeSessId.slice(0, 112)}-${String(seq)}`,
        siteId,
        origin,
        pageSessionId: activeSessId,
      })
      .then((out) => {
        if (disposed || reqEpoch !== epoch) return state;
        return out.kind !== "ok" || out.value.siteId !== siteId ? teardown() : apply(out.value);
      })
      .finally(() => {
        if (inFlight === p) inFlight = null;
      });
    inFlight = p;
    return p;
  };

  const onMsg: RuntimeMessageListener = (m) => {
    handleRuntimeMessage(m);
    return undefined;
  };
  const onVis = (): void => {
    if (doc?.visibilityState === "visible") void refresh();
  };
  const onFocus = (): void => {
    void refresh();
  };
  const onShow = (e?: { readonly persisted?: boolean }): void => {
    if (e?.persisted === true) {
      epoch += 1;
      inFlight = null;
      void refresh();
    }
  };
  const onHide = (): void => {
    epoch += 1;
    inFlight = null;
    teardown();
  };

  const bind = (add: boolean): void => {
    const rt = api?.runtime?.onMessage;
    if (add) rt?.addListener(onMsg);
    else rt?.removeListener?.(onMsg);
    const fn = add ? "addEventListener" : "removeEventListener";
    doc?.[fn]?.("visibilitychange", onVis);
    win?.[fn]?.("focus", onFocus);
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
    getState: () => state,
    dispose: () => {
      if (disposed) return;
      disposed = true;
      epoch += 1;
      inFlight = null;
      if (started) bind(false);
      teardown();
    },
  };
}
