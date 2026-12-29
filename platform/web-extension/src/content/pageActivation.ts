/**
 * Inert-start content-script page activation and bounded state refresh controller (Task 042).
 * Performs only the approved JS<->JS `GetPageState(siteId, origin)` handshake before any DOM
 * reading or observer exists, stays inert when unauthorized or when `activeQuestions === 0`
 * (ADR-0081), and stops observation, drops transient state, and removes controls on denial or
 * stale generations without polling timers or scroll listeners (SITE-01, PERF-05, PERF-06).
 */

import {
  type ActivationToken,
  type DecisionWaitSettingsDTO,
  type EffectiveStateRevision,
  type PageStateResponseMessage,
  type SiteStateChangedMessage,
  decodeSiteStateChangedObject,
  isOlderRevision,
  revisionsEqual,
} from "@unpolar/shared-contracts";

import {
  getSafariExtensionApi,
  type RuntimeMessageListener,
  type SafariExtensionApi,
} from "../browserApi.js";
import { createContentBridgeClient, type ContentBridgeClient } from "./bridgeClient.js";

export type PageRefreshTrigger = "initial" | "visibilitychange" | "focus" | "pageshow";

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
  | ({ readonly mode: "active"; readonly refreshPending: boolean } & ActivePageContext);

export interface PageWorkSession {
  stopAndTeardown(): void;
  setRefreshPending?(pending: boolean): void;
  updateWaitSettings?(waitSettings: DecisionWaitSettingsDTO): void;
  reEvaluateCached?(effectiveRevision: EffectiveStateRevision): void;
  reClassify?(effectiveRevision: EffectiveStateRevision): void;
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
  refresh(trigger: PageRefreshTrigger): Promise<PageActivationState>;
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
  const send = api?.runtime?.sendMessage;
  const client =
    opts.client ??
    createContentBridgeClient({
      sendRuntimeMessage: send !== undefined ? (m) => send(m) : undefined,
      maxRestartRetries: 1,
    });

  let state: PageActivationState = { mode: "inert", lastRevision: null };
  let session: PageWorkSession | null = null;
  let lastRev: EffectiveStateRevision | null = null;
  let inFlight: Promise<PageActivationState> | null = null;
  let seq = 0;
  let started = false;
  let disposed = false;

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

  const setPending = (pending: boolean): PageActivationState => {
    if (state.mode !== "active") return state;
    session?.setRefreshPending?.(pending);
    return set({ ...state, refreshPending: pending });
  };

  const apply = (m: PageStateResponseMessage | SiteStateChangedMessage): PageActivationState => {
    const rev = m.effectiveRevision;
    if (lastRev !== null && isOlderRevision(rev, lastRev)) {
      return state.mode === "active" && state.refreshPending ? setPending(false) : state;
    }
    lastRev = rev;
    const tr = m.type === "SiteStateChanged" ? m.transition : undefined;
    if (tr === "stopAndReveal" || m.status.kind !== "on" || m.activeQuestions <= 0)
      return teardown();
    const ctx: ActivePageContext = {
      siteId,
      origin,
      pageSessionId,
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
    if (session === null || state.mode !== "active") session = host.startObservation(ctx);
    else if (tr === "updateWaitSettings") session.updateWaitSettings?.(m.waitSettings);
    else if (tr === "reEvaluateCached") session.reEvaluateCached?.(rev);
    else if (!revisionsEqual(state.effectiveRevision, rev) || tr === "reClassify") {
      if (session.reClassify !== undefined) session.reClassify(rev);
      else {
        session.stopAndTeardown();
        session = host.startObservation(ctx);
      }
    }
    session.setRefreshPending?.(false);
    return set({ mode: "active", refreshPending: false, ...ctx });
  };

  const handleRuntimeMessage = (raw: unknown): boolean => {
    const dec = disposed ? null : decodeSiteStateChangedObject(raw);
    if (dec === null || !dec.ok || (dec.value.siteId !== null && dec.value.siteId !== siteId)) {
      return false;
    }
    apply(dec.value);
    return true;
  };

  const refresh = (): Promise<PageActivationState> => {
    if (disposed) return Promise.resolve(state);
    if (inFlight !== null) return inFlight;
    setPending(true);
    seq += 1;
    const p = client
      .requestPageState({
        requestId: `${pageSessionId.slice(0, 112)}-${String(seq)}`,
        siteId,
        origin,
        pageSessionId,
      })
      .then((out) =>
        disposed || out.kind !== "ok" || out.value.siteId !== siteId
          ? teardown()
          : apply(out.value),
      )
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
    if (e?.persisted === true) void refresh();
  };

  const bind = (add: boolean): void => {
    const rt = api?.runtime?.onMessage;
    if (add) rt?.addListener(onMsg);
    else rt?.removeListener?.(onMsg);
    const fn = add ? "addEventListener" : "removeEventListener";
    doc?.[fn]?.("visibilitychange", onVis);
    win?.[fn]?.("focus", onFocus);
    win?.[fn]?.("pageshow", onShow);
    win?.[fn]?.("pagehide", teardown);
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
      if (started) bind(false);
      teardown();
    },
  };
}
