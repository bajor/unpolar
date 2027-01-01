/**
 * Behavioral tests for inert page activation, qualified refresh, fail-open teardown,
 * background-restart independence, zero-filter inertness, and bounded messaging
 * (@task-042, @REQ-SITE-CHOICE, @REQ-EFFICIENCY, B1-B3, B6, B7, A1-A3,
 * @entry-platform-web-extension-20261229-01).
 */

import { describe, expect, it } from "vitest";
import {
  type NativeResponseMessage,
  type SiteStatus,
  decodeNativeRequestObject,
  encodeContractMessageObject,
} from "@unpolar/shared-contracts";

import type {
  ExtensionMessageSender,
  RuntimeMessageListener,
  SafariExtensionApi,
} from "../src/browserApi.js";
import { createSafariNativeTransport } from "../src/background/batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { initializeFixtureLifecycleBackground } from "../src/background/fixtureLifecycleBackground.js";
import { createPopupBackgroundController } from "../src/background/popupController.js";
import {
  type PageLifecycleWindow,
  createPageActivationController,
} from "../src/content/pageActivation.js";
import {
  ACTIVATION_MARKER_ID,
  runFixtureBridgeProbeIfApplicable,
} from "../src/content/fixtureBridgeProbe.js";
import {
  DEFAULT_WAIT,
  FIXTURE_CATALOG,
  FIXTURE_ORIGIN,
  FIXTURE_SITE_ID,
  SCHEMA_VERSION,
  SyntheticNativeAuthority,
  createSyntheticExtensionEnv,
  createSyntheticPageHarness,
  makeRevision,
} from "./fixtures/pageActivationHarness.js";

describe("Task 042 inert page activation and state refresh (042-bdd)", () => {
  it("@task-042 @REQ-SITE-CHOICE B1: unauthorized pages perform only the GetPageState handshake with zero DOM reads, observers, or controls", async () => {
    const deniedStatuses: readonly SiteStatus[] = [
      { kind: "paused", reason: "agreementMissing" },
      { kind: "off" },
      { kind: "needsSafariAccess" },
      { kind: "paused", reason: "filteringOff" },
    ];

    for (const [idx, status] of deniedStatuses.entries()) {
      const native = new SyntheticNativeAuthority({ status, activeQuestions: 2 });
      const env = createSyntheticExtensionEnv(native);
      const page = createSyntheticPageHarness(env, 10 + idx, `sess-b1-${String(idx)}`);

      expect(page.controller.getState().mode).toBe("inert");
      expect(page.metrics.domReads).toBe(0);
      expect(page.metrics.observersCreated).toBe(0);
      expect(page.metrics.controlsMounted).toBe(0);

      const finalState = await page.controller.start();
      expect(finalState.mode).toBe("inert");
      expect(page.metrics.runtimeHandshakesSent).toBe(1);
      expect(native.getSiteStatusCount).toBe(1);
      expect(page.metrics.domReads).toBe(0);
      expect(page.metrics.observersCreated).toBe(0);
      expect(page.metrics.activeObservers).toBe(0);
      expect(page.metrics.controlsMounted).toBe(0);
      page.controller.dispose();
    }
  });

  it("@task-042 @REQ-SITE-CHOICE B2: live popup denial stops observation, drops transient state, and removes controls", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const popup = createPopupBackgroundController({
      transport: createSafariNativeTransport(env.api, { invokeNative: native.invokeNative }),
      instanceId: env.bridge.instanceId,
      expectedExtensionId: "unpolar-ext-test",
      api: env.api,
      catalog: FIXTURE_CATALOG,
      runner: env.bridge.runner,
      getTabPluginHealth: (tabId, siteId) => env.bridge.getTabPluginHealth(tabId, siteId),
      onSiteStatusResponse: (response) => env.bridge.applyAuthoritativeStatus(response),
    });
    const page = createSyntheticPageHarness(env, 21, "sess-b2-live");

    expect((await page.controller.start()).mode).toBe("active");
    expect(page.metrics.activeObservers).toBe(1);
    expect(page.metrics.controlsMounted).toBe(1);
    expect(page.metrics.transientEntries).toBeGreaterThan(0);

    const toggleRes = await popup.handlePopupMessage(
      {
        type: "PopupSetSiteFiltering",
        requestId: "popup-toggle-off-1",
        siteId: FIXTURE_SITE_ID,
        enabled: false,
        expectedRevision: 1,
      },
      { id: "unpolar-ext-test" },
    );
    expect(toggleRes.ok).toBe(true);
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    expect(page.metrics.transientEntries).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B2: stale older generation messages never reactivate a denied page", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 22, "sess-b2-stale");

    expect((await page.controller.start()).mode).toBe("active");
    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    expect((await page.controller.refresh()).mode).toBe("inert");

    const staleAccepted = page.controller.handleRuntimeMessage({
      schemaVersion: SCHEMA_VERSION,
      requiredCapabilities: [],
      requestId: "req-stale-rev1",
      type: "SiteStateChanged",
      siteId: FIXTURE_SITE_ID,
      status: { kind: "on" },
      activeQuestions: 2,
      effectiveRevision: makeRevision(1),
      waitSettings: DEFAULT_WAIT,
      transition: "reClassify",
      reSubmitVisibleItems: true,
    });
    expect(staleAccepted).toBe(true);
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    expect(page.metrics.postTeardownDomReads).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B3: hidden-to-visible return checks revision once with concurrent focus coalescing and starts no post-denial work", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 31, "sess-b3-vis");

    expect((await page.controller.start()).mode).toBe("active");
    expect(native.getSiteStatusCount).toBe(1);

    page.doc.visibilityState = "hidden";
    page.doc.dispatch("visibilitychange");
    expect(native.getSiteStatusCount).toBe(1);

    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    page.doc.visibilityState = "visible";
    page.doc.dispatch("visibilitychange");
    page.win.dispatch("focus");
    await page.controller.refresh();

    expect(native.getSiteStatusCount).toBe(2);
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    expect(page.metrics.postTeardownDomReads).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B3: bfcache pageshow refreshes authorization and pagehide immediately tears down active controls", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "off" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 32, "sess-b3-bfcache");

    expect((await page.controller.start()).mode).toBe("inert");
    native.state = { ...native.state, status: { kind: "on" }, revision: makeRevision(2) };
    page.win.dispatch("pageshow", { persisted: true });
    await page.controller.refresh();
    expect(page.controller.getState().mode).toBe("active");
    expect(page.metrics.activeObservers).toBe(1);

    page.win.dispatch("pagehide");
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B6: background termination and replacement preserves identical authoritative refresh outcomes", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 41, "sess-b6-restart");

    expect((await page.controller.start()).mode).toBe("active");
    env.replaceBackground();
    const afterRestartSameState = await page.controller.refresh();
    expect(afterRestartSameState.mode).toBe("active");
    expect(
      afterRestartSameState.mode === "active"
        ? afterRestartSameState.effectiveRevision.preferencesRevision
        : -1,
    ).toBe(1);

    env.replaceBackground();
    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    const afterRestartOff = await page.controller.refresh();
    expect(afterRestartOff.mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B7: authorized site with zero active filters stays inert after handshake with zero observers, classification requests, or controls", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 0,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 51, "sess-b7-zero-filters");

    expect((await page.controller.start()).mode).toBe("inert");
    expect(page.metrics.runtimeHandshakesSent).toBe(1);
    expect(page.metrics.domReads).toBe(0);
    expect(page.metrics.observersCreated).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    expect(page.metrics.processFeedItems(25)).toBe(0);
    expect(page.metrics.classificationRequests).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE @REQ-EFFICIENCY A1: synthetic feed processing and lifecycle bursts stay within bounded SITE-01/PERF-06 native messages with zero per-item status queries", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 3,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 61, "sess-a1-bounded");

    expect((await page.controller.start()).mode).toBe("active");
    const statusCountAfterLoad = native.getSiteStatusCount;
    expect(statusCountAfterLoad).toBe(1);

    expect(page.metrics.processFeedItems(60)).toBe(60);
    expect(native.getSiteStatusCount).toBe(statusCountAfterLoad);

    expect(await env.bridge.refreshTrackedTabs("focus", { windowId: -1 })).toBe(0);
    expect(await env.bridge.refreshTrackedTabs("tabActivated", { tabId: 999 })).toBe(0);
    expect(native.getSiteStatusCount).toBe(statusCountAfterLoad);

    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    await Promise.all([
      env.bridge.refreshTrackedTabs("focus", { windowId: 1 }),
      env.bridge.refreshTrackedTabs("tabActivated", { tabId: 61 }),
    ]);
    expect(native.getSiteStatusCount).toBe(statusCountAfterLoad + 1);
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-EFFICIENCY A2 A3: content activation registers only qualified lifecycle listeners with zero scroll listeners and zero content DOM reads", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "off" },
      activeQuestions: 1,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 65, "sess-a2-a3");

    expect((await page.controller.start()).mode).toBe("inert");
    expect(page.doc.registeredEvents).toEqual(["visibilitychange"]);
    expect(page.win.registeredEvents).toEqual(["focus", "blur", "pageshow", "pagehide"]);
    expect(page.doc.registeredEvents).not.toContain("scroll");
    expect(page.win.registeredEvents).not.toContain("scroll");
    expect(page.metrics.domReads).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE Debug /page-activation-canary probe verifies B4 focus teardown and B5 cached-background new-tab inertness", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const tabListeners = new Map<number, Set<RuntimeMessageListener>>();
    const focusListeners = new Set<(windowId: number) => void>();
    const bgRuntimeListeners: RuntimeMessageListener[] = [];

    const bgApi: SafariExtensionApi = {
      runtime: {
        id: "unpolar-ext-test",
        onMessage: {
          addListener: (l) => {
            bgRuntimeListeners.push(l);
          },
        },
      },
      tabs: {
        sendMessage: (tabId, message) => {
          for (const listener of tabListeners.get(tabId) ?? []) {
            void listener(message, { id: "unpolar-ext-test" });
          }
          return Promise.resolve(undefined);
        },
        onActivated: { addListener: () => undefined },
        onRemoved: { addListener: () => undefined },
      },
      windows: {
        onFocusChanged: {
          addListener: (l) => {
            focusListeners.add(l);
          },
        },
      },
    };

    initializeFixtureLifecycleBackground(bgApi, { invokeNative: native.invokeNative });
    const bgDispatch = bgRuntimeListeners[0];
    expect(bgDispatch).toBeDefined();

    const makeProbePage = (tabId: number, query: string) => {
      const elements = new Map<
        string,
        {
          textContent?: string | null;
          setAttribute(name: string, value: string): void;
          appendChild(node: unknown): unknown;
          remove: () => void;
        }
      >();
      const listeners = new Set<RuntimeMessageListener>();
      tabListeners.set(tabId, listeners);
      const docListeners = new Map<string, Set<() => void>>();
      const doc = {
        visibilityState: "visible",
        body: {
          setAttribute: () => undefined,
          appendChild: () => undefined,
        },
        documentElement: null,
        getElementById: (id: string) => elements.get(id) ?? null,
        querySelectorAll: () => ({ length: 2 }),
        createElement: () => {
          let currentId = "";
          const el = {
            textContent: "" as string | null,
            setAttribute: (name: string, value: string) => {
              if (name === "id") {
                currentId = value;
                elements.set(value, el);
              }
            },
            appendChild: (node: unknown) => {
              el.textContent = String(node);
            },
            remove: () => {
              if (currentId) elements.delete(currentId);
            },
          };
          return el;
        },
        createTextNode: (data: string) => data,
        addEventListener: (type: string, fn: () => void) => {
          const set = docListeners.get(type) ?? new Set();
          set.add(fn);
          docListeners.set(type, set);
        },
      };
      const sender: ExtensionMessageSender = {
        id: "unpolar-ext-test",
        url: `${FIXTURE_ORIGIN}/page-activation-canary${query}`,
        origin: FIXTURE_ORIGIN,
        tab: { id: tabId, url: `${FIXTURE_ORIGIN}/page-activation-canary${query}` },
      };
      const pageApi: SafariExtensionApi = {
        runtime: {
          sendMessage: (msg) => Promise.resolve(bgDispatch?.(msg, sender)),
          onMessage: {
            addListener: (l) => {
              listeners.add(l);
            },
            removeListener: (l) => {
              listeners.delete(l);
            },
          },
        },
      };
      return {
        elements,
        start: () =>
          runFixtureBridgeProbeIfApplicable(
            {
              protocol: "http:",
              hostname: "127.0.0.1",
              port: "41973",
              pathname: "/page-activation-canary",
              origin: FIXTURE_ORIGIN,
              search: query,
            },
            doc,
            pageApi,
          ),
      };
    };

    const tab1 = makeProbePage(71, "?scenario=b4&run=u1");
    const t1Initial = await tab1.start();
    expect(t1Initial).toMatch(/^unpolar-042-state:active:rev=1:reads=1:obs=1:ctrl=1:post=0:bg=bg-/);
    const bg1 = /bg=([^:]+)$/.exec(t1Initial ?? "")?.[1];
    expect(bg1).toBeTruthy();

    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    for (const listener of focusListeners) {
      listener(1);
    }
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(tab1.elements.get(ACTIVATION_MARKER_ID)?.textContent).toBe(
      `unpolar-042-state:inert:rev=2:reads=1:obs=0:ctrl=0:post=0:bg=${bg1 ?? ""}`,
    );
    expect(tab1.elements.get("u042-ctrl")).toBeUndefined();

    const tab2 = makeProbePage(72, "?scenario=b5&run=u1");
    const t2Initial = await tab2.start();
    expect(t2Initial).toBe(
      `unpolar-042-state:inert:rev=2:reads=0:obs=0:ctrl=0:post=0:bg=${bg1 ?? ""}`,
    );
  });

  it("@task-042 @REQ-SITE-CHOICE B1 regression: SiteStateChanged(on) while inert never starts observation before a fresh GetPageState handshake", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "off" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const pendingReplies: Array<() => void> = [];
    let sentSessionIds: string[] = [];
    const baseHandle = env.bridge.handleContentMessage.bind(env.bridge);
    const delayedApi: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg: unknown) => {
          const rec = msg as { readonly pageSessionId?: string };
          if (typeof rec.pageSessionId === "string")
            sentSessionIds = [...sentSessionIds, rec.pageSessionId];
          return new Promise<unknown>((resolve) => {
            pendingReplies.push(() => {
              void baseHandle(msg, {
                id: "unpolar-ext-test",
                url: `${FIXTURE_ORIGIN}/feed`,
                origin: FIXTURE_ORIGIN,
                tab: { id: 81, url: `${FIXTURE_ORIGIN}/feed` },
              }).then(resolve);
            });
          });
        },
        onMessage: { addListener: () => undefined, removeListener: () => undefined },
      },
    };
    let observations = 0;
    const ctrl = createPageActivationController({
      siteId: FIXTURE_SITE_ID,
      origin: FIXTURE_ORIGIN,
      pageSessionId: "sess-f1-init",
      api: delayedApi,
      host: {
        startObservation: () => {
          observations += 1;
          return { stopAndTeardown: () => undefined };
        },
      },
    });
    const startPromise = ctrl.start();
    pendingReplies.shift()?.();
    expect((await startPromise).mode).toBe("inert");
    expect(observations).toBe(0);

    // Site turns on and background broadcasts SiteStateChanged while page is inert.
    native.state = { ...native.state, status: { kind: "on" }, revision: makeRevision(2) };
    ctrl.handleRuntimeMessage({
      schemaVersion: SCHEMA_VERSION,
      requiredCapabilities: [],
      requestId: "req-f1-bcast",
      type: "SiteStateChanged",
      siteId: FIXTURE_SITE_ID,
      status: { kind: "on" },
      activeQuestions: 2,
      effectiveRevision: makeRevision(2),
      waitSettings: DEFAULT_WAIT,
      transition: "reClassify",
      reSubmitVisibleItems: true,
    });
    // Must remain strictly inert with zero DOM observation until the fresh GetPageState handshake answers.
    expect(ctrl.getState().mode).toBe("inert");
    expect(observations).toBe(0);
    expect(pendingReplies.length).toBe(1);
    expect(sentSessionIds[1]).not.toBe("sess-f1-init");

    pendingReplies.shift()?.();
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(ctrl.getState().mode).toBe("active");
    expect(observations).toBe(1);
    ctrl.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B1 regression: SiteStateChanged(on) arriving during an in-flight GetPageState supersedes it with a fresh handshake", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "off" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const pendingReplies: Array<() => void> = [];
    const sentSessionIds: string[] = [];
    const baseHandle = env.bridge.handleContentMessage.bind(env.bridge);
    const delayedApi: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg: unknown) => {
          const rec = msg as { readonly pageSessionId?: string };
          if (typeof rec.pageSessionId === "string") sentSessionIds.push(rec.pageSessionId);
          const snap = { ...native.state };
          return new Promise<unknown>((resolve) => {
            pendingReplies.push(() => {
              const saved = native.state;
              native.state = snap;
              void baseHandle(msg, {
                id: "unpolar-ext-test",
                url: `${FIXTURE_ORIGIN}/feed`,
                origin: FIXTURE_ORIGIN,
                tab: { id: 83, url: `${FIXTURE_ORIGIN}/feed` },
              }).then((r) => {
                native.state = saved;
                resolve(r);
              });
            });
          });
        },
        onMessage: { addListener: () => undefined, removeListener: () => undefined },
      },
    };
    let observations = 0;
    const ctrl = createPageActivationController({
      siteId: FIXTURE_SITE_ID,
      origin: FIXTURE_ORIGIN,
      pageSessionId: "sess-f1-race",
      api: delayedApi,
      host: {
        startObservation: () => {
          observations += 1;
          return { stopAndTeardown: () => undefined };
        },
      },
    });

    const p1 = ctrl.start();
    // Broadcast arrives BEFORE initial GetPageState settles; site is now enabled at rev=2.
    native.state = { ...native.state, status: { kind: "on" }, revision: makeRevision(2) };
    ctrl.handleRuntimeMessage({
      schemaVersion: SCHEMA_VERSION,
      requiredCapabilities: [],
      requestId: "req-f1-race-bcast",
      type: "SiteStateChanged",
      siteId: FIXTURE_SITE_ID,
      status: { kind: "on" },
      activeQuestions: 2,
      effectiveRevision: makeRevision(2),
      waitSettings: DEFAULT_WAIT,
      transition: "reClassify",
      reSubmitVisibleItems: true,
    });
    expect(ctrl.getState().mode).toBe("inert");
    expect(observations).toBe(0);
    expect(pendingReplies.length).toBe(2);
    expect(sentSessionIds[1]).not.toBe("sess-f1-race");

    // Stale initial "off" reply resolves first and must be ignored; fresh rev=2 reply activates.
    pendingReplies.shift()?.();
    await p1;
    expect(ctrl.getState().mode).toBe("inert");
    pendingReplies.shift()?.();
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(ctrl.getState().mode).toBe("active");
    expect(observations).toBe(1);
    ctrl.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B3 regression: pagehide invalidates in-flight GetPageState so bfcache pageshow issues a fresh check", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const pending: Array<() => void> = [];
    const baseHandle = env.bridge.handleContentMessage.bind(env.bridge);
    const winListeners = new Map<string, Set<(e?: { readonly persisted?: boolean }) => void>>();
    const win: PageLifecycleWindow & {
      dispatch(type: string, e?: { readonly persisted?: boolean }): void;
    } = {
      addEventListener: (t, l) => {
        const s = winListeners.get(t) ?? new Set();
        s.add(l);
        winListeners.set(t, s);
      },
      removeEventListener: (t, l) => {
        winListeners.get(t)?.delete(l);
      },
      dispatch: (t, e) => {
        for (const l of winListeners.get(t) ?? []) l(e);
      },
    };
    const delayedApi: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg: unknown) =>
          new Promise<unknown>((resolve) => {
            const snapshot = { ...native.state };
            pending.push(() => {
              const saved = native.state;
              native.state = snapshot;
              void baseHandle(msg, {
                id: "unpolar-ext-test",
                url: `${FIXTURE_ORIGIN}/feed`,
                origin: FIXTURE_ORIGIN,
                tab: { id: 82, url: `${FIXTURE_ORIGIN}/feed` },
              }).then((r) => {
                native.state = saved;
                resolve(r);
              });
            });
          }),
        onMessage: { addListener: () => undefined, removeListener: () => undefined },
      },
    };
    let observations = 0;
    const ctrl = createPageActivationController({
      siteId: FIXTURE_SITE_ID,
      origin: FIXTURE_ORIGIN,
      pageSessionId: "sess-f2-bfcache",
      api: delayedApi,
      win,
      host: {
        startObservation: () => {
          observations += 1;
          return { stopAndTeardown: () => undefined };
        },
      },
    });

    const p1 = ctrl.start();
    // Freeze into bfcache before pre-freeze GetPageState resolves; site turns off while frozen.
    win.dispatch("pagehide");
    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    win.dispatch("pageshow", { persisted: true });

    // Must have sent a brand-new post-bfcache GetPageState instead of reusing p1.
    expect(pending.length).toBe(2);
    // Even if the stale pre-bfcache "on" reply settles first, controller stays inert.
    pending.shift()?.();
    await p1;
    expect(ctrl.getState().mode).toBe("inert");
    expect(observations).toBe(0);

    // Post-bfcache "off" reply settles -> still inert with zero reads.
    pending.shift()?.();
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(ctrl.getState().mode).toBe("inert");
    expect(observations).toBe(0);
    ctrl.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE @REQ-EFFICIENCY A1 regression: hung sibling tab never delays GetPageState and focus refresh sends at most 1 GetSiteStatus across multiple sites", async () => {
    let statusCalls = 0;
    let lastSiteCount = 0;
    const invokeNative = (_app: string, raw: unknown): Promise<unknown> => {
      const dec = decodeNativeRequestObject(raw);
      if (!dec.ok || dec.value.type !== "GetSiteStatus") {
        return Promise.reject(new Error("unexpected native request"));
      }
      statusCalls += 1;
      lastSiteCount = dec.value.safariAccess.length;
      const resp: NativeResponseMessage = {
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: dec.value.requestId,
        type: "GetSiteStatusResponse",
        consentStatus: "current",
        globalFilteringEnabled: true,
        modelReadiness: { kind: "ready" },
        effectiveRevision: makeRevision(statusCalls),
        waitSettings: DEFAULT_WAIT,
        sites: [
          {
            siteId: FIXTURE_SITE_ID,
            status: { kind: "on" },
            activeQuestions: 1,
            isNew: false,
          },
          {
            siteId: "alpha",
            status: { kind: "on" },
            activeQuestions: 1,
            isNew: false,
          },
        ],
        importedSites: [],
      };
      return Promise.resolve(encodeContractMessageObject(resp));
    };

    const api: SafariExtensionApi = {
      runtime: { id: "unpolar-ext-test" },
      tabs: {
        // Hung tab 91 never resolves tabs.sendMessage.
        sendMessage: (tabId) =>
          tabId === 91 ? new Promise<unknown>(() => undefined) : Promise.resolve(undefined),
      },
    };
    const bridge = createBackgroundBridgeAdapter({
      transport: createSafariNativeTransport(api, { invokeNative }),
      instanceId: "bg-f3-f4",
      expectedExtensionId: "unpolar-ext-test",
      api,
    });

    const mkReq = (requestId: string, siteId: string, origin: string) => ({
      schemaVersion: SCHEMA_VERSION,
      requiredCapabilities: [],
      requestId,
      type: "GetPageState",
      siteId,
      origin,
      pageSessionId: `sess-${requestId}`,
    });

    // Track tab 91 on fixture-loopback, then tab 92 on https://alpha (while tab 91 hangs on broadcast).
    const r1 = await bridge.handleContentMessage(
      mkReq("req-f3-1", FIXTURE_SITE_ID, FIXTURE_ORIGIN),
      {
        id: "unpolar-ext-test",
        origin: FIXTURE_ORIGIN,
        tab: { id: 91, url: `${FIXTURE_ORIGIN}/` },
      },
    );
    expect((r1 as { readonly type?: string }).type).toBe("PageStateResponse");

    // Must resolve immediately even though tab 91's broadcast promise never settles.
    const r2 = await bridge.handleContentMessage(
      mkReq("req-f3-2", "alpha", "https://alpha.example"),
      {
        id: "unpolar-ext-test",
        origin: "https://alpha.example",
        tab: { id: 92, url: "https://alpha.example/" },
      },
    );
    expect((r2 as { readonly type?: string }).type).toBe("PageStateResponse");

    // Focus refresh across 2 tracked sites must send exactly ONE native GetSiteStatus covering both sites.
    const beforeFocus = statusCalls;
    void bridge.refreshTrackedTabs("focus", { windowId: 1 });
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(statusCalls).toBe(beforeFocus + 1);
    expect(lastSiteCount).toBe(2);
  });

  it("@task-042 @REQ-SITE-CHOICE regression: preserves Safari WebKit this-receiver on runtime.sendMessage and tabs.query", async () => {
    const rev1 = makeRevision(1);
    const strictRuntime = {
      id: "unpolar-ext-test",
      sendMessage(this: unknown, msg: unknown): Promise<unknown> {
        if (this !== strictRuntime) {
          throw new TypeError("Can only call Runtime.sendMessage on instances of Runtime");
        }
        const m = msg as { readonly requestId?: string; readonly pageSessionId?: string };
        return Promise.resolve({
          schemaVersion: SCHEMA_VERSION,
          requiredCapabilities: [],
          requestId: m.requestId ?? "req-1",
          type: "PageStateResponse",
          siteId: FIXTURE_SITE_ID,
          pageSessionId: m.pageSessionId ?? "sess-1",
          status: { kind: "on" },
          activeQuestions: 1,
          effectiveRevision: rev1,
          waitSettings: DEFAULT_WAIT,
          activationToken: null,
        });
      },
      onMessage: {
        addListener: () => undefined,
        removeListener: () => undefined,
      },
    };
    let active = 0;
    const ctrl = createPageActivationController({
      siteId: FIXTURE_SITE_ID,
      origin: FIXTURE_ORIGIN,
      pageSessionId: "sess-strict-this",
      api: { runtime: strictRuntime },
      host: {
        startObservation: () => {
          active += 1;
          return {
            stopAndTeardown: () => {
              active -= 1;
            },
          };
        },
      },
    });
    const started = await ctrl.start();
    expect(started.mode).toBe("active");
    expect(active).toBe(1);
    ctrl.dispose();
    expect(active).toBe(0);

    const authority = new SyntheticNativeAuthority();
    const strictTabs = {
      query(
        this: unknown,
      ): Promise<
        readonly { readonly id: number; readonly url: string; readonly active: boolean }[]
      > {
        if (this !== strictTabs) {
          throw new TypeError("Can only call Tabs.query on instances of Tabs");
        }
        return Promise.resolve([{ id: 77, url: "https://fixture.example/feed", active: true }]);
      },
    };
    const popupApi: SafariExtensionApi = {
      runtime: { id: "unpolar-ext-test" },
      tabs: strictTabs,
    };
    const popup = createPopupBackgroundController({
      transport: createSafariNativeTransport(popupApi, { invokeNative: authority.invokeNative }),
      instanceId: "bg-strict-tabs",
      expectedExtensionId: "unpolar-ext-test",
      api: popupApi,
      catalog: FIXTURE_CATALOG,
      getTabPluginHealth: () => ({ kind: "ok" }),
      hasTabPluginReport: () => false,
    });
    const reply = (await popup.handlePopupMessage(
      { type: "PopupGetState", requestId: "req-popup-strict-tabs" },
      { id: "unpolar-ext-test", url: "safari-web-extension://unpolar-ext-test/popup.html" },
    )) as { readonly type?: string; readonly state?: { readonly currentSiteId?: string | null } };
    expect(reply.type).toBe("PopupStateReply");
    expect(reply.state?.currentSiteId).toBe(FIXTURE_SITE_ID);
  });
});
