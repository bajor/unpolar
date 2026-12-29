/**
 * End-to-end behavioral tests for Task 045a: Bundle X and Instagram
 * (@task-045a, @REQ-SITE-CHOICE, B1-B6, EmptyText vs Degraded, Instagram Explore/Profile Idle,
 * and seeded deviations for B1, B3, B5, B6;
 * @entry-platform-web-extension-20261229-03 @entry-content-filtering-20261229-02).
 *
 * Drives the real bundled `@unpolar/sites/plugins/x` and `@unpolar/sites/plugins/instagram`
 * plugins through `bootstrapBundledSiteContentScript`, `createContentObservationHost`,
 * `createPageActivationController`, `createBackgroundBridgeAdapter`, `createPopupBackgroundController`,
 * and `initializeExtensionPopup` with real generated `BUNDLED_SITE_CATALOG`.
 */

import type {
  ItemBatchRequestMessage,
  ObservationIntersectionEntryLike,
  ObservationObserverFactories,
} from "@unpolar/content-filtering/Composition";
import {
  type NativeRequestMessage,
  type NativeResponseMessage,
  type PluginHealth,
  type SafariAccessState,
  type SiteCatalog,
  type SiteStatus,
  decodeContractMessage,
  decodeControlNativeResponseObject,
  encodeContractMessageObject,
  encodeStrictUtf8,
} from "@unpolar/shared-contracts";
import * as instagramSiteModule from "@unpolar/sites/plugins/instagram";
import * as xSiteModule from "@unpolar/sites/plugins/x";
import { describe, expect, it } from "vitest";

import { createSafariNativeTransportWithDecoder } from "../src/background/batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { BUNDLED_SITE_CATALOG } from "../src/background/bundledCatalog.js";
import { createPopupBackgroundController } from "../src/background/popupController.js";
import type { ExtensionMessageSender, SafariExtensionApi } from "../src/browserApi.js";
import {
  bootstrapBundledSiteContentScript,
  resolveCanonicalDomainForPlugin,
} from "../src/content/siteEntry.js";
import { initializeExtensionPopup } from "../src/popup/index.js";
import { isPopupRequest } from "../src/popupProtocol.js";
import { TestDocument, loadLocaleI18n } from "./fixtures/popupTestHarness.js";

const DEFAULT_WAIT = {
  timeoutMs: 5000,
  windowItems: 10,
  lookaheadItems: 3,
  cacheEntries: 2000,
} as const;

interface MinimalNode {
  readonly nodeType: number;
  readonly nodeValue?: string;
  readonly tagName?: string;
  readonly childNodes: MinimalNode[];
  parentElement: MinimalElement | null;
}

class MinimalText implements MinimalNode {
  readonly nodeType = 3;
  readonly childNodes: MinimalNode[] = [];
  parentElement: MinimalElement | null = null;
  private readonly onRead: () => void;
  private readonly rawValue: string;

  constructor(value: string, onRead: () => void) {
    this.rawValue = value;
    this.onRead = onRead;
  }

  get nodeValue(): string {
    this.onRead();
    return this.rawValue;
  }

  get textContent(): string {
    this.onRead();
    return this.rawValue;
  }
}

class MinimalElement implements MinimalNode {
  readonly nodeType = 1;
  readonly tagName: string;
  readonly childNodes: MinimalNode[] = [];
  readonly attributes = new Map<string, string>();
  parentElement: MinimalElement | null = null;
  isConnected = true;

  constructor(tagName: string, attrs: Readonly<Record<string, string>> = {}) {
    this.tagName = tagName.toUpperCase();
    for (const [k, v] of Object.entries(attrs)) {
      this.attributes.set(k.toLowerCase(), v);
    }
  }

  append(...nodes: MinimalNode[]): this {
    for (const n of nodes) {
      n.parentElement = this;
      this.childNodes.push(n);
    }
    return this;
  }

  getAttribute(name: string): string | null {
    return this.attributes.get(name.toLowerCase()) ?? null;
  }

  setAttribute(name: string, value: string): void {
    this.attributes.set(name.toLowerCase(), value);
  }

  removeAttribute(name: string): void {
    this.attributes.delete(name.toLowerCase());
  }

  hasAttribute(name: string): boolean {
    return this.attributes.has(name.toLowerCase());
  }

  get textContent(): string {
    return this.childNodes
      .map((child) =>
        child instanceof MinimalText || child instanceof MinimalElement ? child.textContent : "",
      )
      .join("");
  }

  matches(selectorList: string): boolean {
    return selectorList
      .split(",")
      .map((part) => part.trim())
      .filter((part) => part.length > 0)
      .some((sel) => this.matchesCompound(sel));
  }

  private matchesCompound(selector: string): boolean {
    const parts = selector.split(/\s+/).filter(Boolean);
    const last = parts[parts.length - 1];
    if (last === undefined || !this.matchesSimple(last)) return false;
    if (parts.length === 1) return true;
    let cursor = this.parentElement;
    let idx = parts.length - 2;
    while (cursor !== null && idx >= 0) {
      const targetPart = parts[idx];
      if (targetPart !== undefined && cursor.matchesSimple(targetPart)) {
        idx -= 1;
      }
      cursor = cursor.parentElement;
    }
    return idx < 0;
  }

  private matchesSimple(simple: string): boolean {
    let rest = simple;
    const tagMatch = /^[a-z][a-z0-9]*/i.exec(rest);
    if (tagMatch !== null) {
      if (this.tagName !== tagMatch[0].toUpperCase()) return false;
      rest = rest.slice(tagMatch[0].length);
    }
    const attrRe = /\[([a-zA-Z0-9_-]+)(?:(\*?=)"([^"]*)")?\]/g;
    let attrMatch: RegExpExecArray | null;
    while ((attrMatch = attrRe.exec(rest)) !== null) {
      const attrName = attrMatch[1];
      const op = attrMatch[2];
      const expected = attrMatch[3];
      if (attrName === undefined) continue;
      const actual = this.getAttribute(attrName);
      if (actual === null) return false;
      if (op === "=" && actual !== expected) return false;
      if (op === "*=" && (expected === undefined || !actual.includes(expected))) return false;
    }
    return true;
  }

  closest(selector: string): MinimalElement | null {
    if (this.matches(selector)) return this;
    let cur: MinimalElement | null = this.parentElement;
    while (cur !== null) {
      if (cur.matches(selector)) return cur;
      cur = cur.parentElement;
    }
    return null;
  }

  contains(other: MinimalNode | null): boolean {
    if (other === null) return false;
    if (other === this) return true;
    for (const child of this.childNodes) {
      if (child === other) return true;
      if (child instanceof MinimalElement && child.contains(other)) return true;
    }
    return false;
  }

  querySelectorAll(selector: string): MinimalElement[] {
    const out: MinimalElement[] = [];
    const visit = (node: MinimalElement): void => {
      for (const child of node.childNodes) {
        if (child instanceof MinimalElement) {
          if (child.matches(selector)) out.push(child);
          visit(child);
        }
      }
    };
    visit(this);
    return out;
  }

  querySelector(selector: string): MinimalElement | null {
    return this.querySelectorAll(selector)[0] ?? null;
  }
}

interface FixtureDom {
  readonly document: Document;
  readonly observerFactories: ObservationObserverFactories;
  readonly triggerVisible: () => void;
  readonly metrics: {
    readonly textReads: number;
    readonly activeObservers: number;
    readonly addedControls: number;
  };
}

function buildFixtureDom(
  rootBuilder: (
    el: (
      tag: string,
      attrs?: Readonly<Record<string, string>>,
      ...children: MinimalNode[]
    ) => MinimalElement,
    txt: (value: string) => MinimalText,
  ) => MinimalElement,
): FixtureDom {
  let textReads = 0;
  let addedControls = 0;
  const mutObservers = new Set<() => void>();
  const intObservers = new Set<{
    readonly lane: "visible" | "below";
    readonly cb: (entries: readonly ObservationIntersectionEntryLike[]) => void;
    readonly targets: Set<MinimalElement>;
  }>();

  const el = (
    tag: string,
    attrs: Readonly<Record<string, string>> = {},
    ...children: MinimalNode[]
  ): MinimalElement => new MinimalElement(tag, attrs).append(...children);
  const txt = (value: string): MinimalText =>
    new MinimalText(value, () => {
      textReads += 1;
    });

  const body = rootBuilder(el, txt);
  const html = el("html", {}, body);
  const doc = {
    body,
    documentElement: html,
    visibilityState: "visible",
    defaultView: { innerHeight: 800 },
    querySelector: (sel: string) => html.querySelector(sel),
    querySelectorAll: (sel: string) => html.querySelectorAll(sel),
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    createElement: (tag: string) => {
      addedControls += 1;
      return new MinimalElement(tag);
    },
  } as unknown as Document;

  const observerFactories: ObservationObserverFactories = {
    createMutationObserver(cb) {
      const fn = () => {
        cb([{ type: "childList" }]);
      };
      return {
        observe: () => {
          mutObservers.add(fn);
        },
        disconnect: () => {
          mutObservers.delete(fn);
        },
      };
    },
    createIntersectionObserver(cb, opts) {
      const entry = {
        lane:
          opts?.rootMargin && opts.rootMargin !== "0px" ? ("below" as const) : ("visible" as const),
        cb,
        targets: new Set<MinimalElement>(),
      };
      intObservers.add(entry);
      return {
        observe: (t) => {
          entry.targets.add(t as unknown as MinimalElement);
        },
        unobserve: (t) => {
          entry.targets.delete(t as unknown as MinimalElement);
        },
        disconnect: () => {
          entry.targets.clear();
          intObservers.delete(entry);
        },
      };
    },
  };

  return {
    document: doc,
    observerFactories,
    triggerVisible() {
      for (const obs of [...intObservers]) {
        if (obs.lane !== "visible") continue;
        let idx = 0;
        const entries: ObservationIntersectionEntryLike[] = [...obs.targets].map((target) => {
          const top = idx * 120;
          idx += 1;
          return {
            target: target as unknown as Element,
            isIntersecting: true,
            boundingClientRect: { top, left: 0, bottom: top + 100 },
            rootBounds: { top: 0, left: 0, bottom: 800 },
          };
        });
        if (entries.length > 0) obs.cb(entries);
      }
    },
    metrics: {
      get textReads() {
        return textReads;
      },
      get activeObservers() {
        return mutObservers.size + intObservers.size;
      },
      get addedControls() {
        return addedControls;
      },
    },
  };
}

function buildSupportedXDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el(
      "body",
      {},
      el(
        "main",
        { "data-testid": "primaryColumn" },
        el(
          "article",
          { "data-testid": "tweet" },
          el(
            "a",
            { href: "/synthetic/status/100001" },
            el("time", { datetime: "2026-12-29T10:00:00Z" }),
          ),
          el(
            "div",
            { "data-testid": "tweetText" },
            txt("Synthetic civic budget transit update on X."),
          ),
        ),
      ),
    ),
  );
}

function buildBrokenXDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el(
      "body",
      {},
      el("main", { "data-testid": "primaryColumn" }, el("div", {}, txt("Unrecognized markup"))),
    ),
  );
}

function buildSupportedInstagramDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el(
      "body",
      {},
      el(
        "main",
        {},
        el(
          "article",
          {},
          el("header", {}, el("a", { href: "/synthetic_author/" }, txt("synthetic_author"))),
          el("a", { href: "/p/SYNTH101/" }, el("time", { datetime: "2026-12-29T10:00:00Z" })),
          el("img", { alt: "Synthetic photo" }),
          el("div", { dir: "auto" }, txt("Synthetic neighborhood park cleanup caption.")),
        ),
      ),
    ),
  );
}

function buildEmptyCaptionInstagramDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el(
      "body",
      {},
      el(
        "main",
        {},
        el(
          "article",
          {},
          el("header", {}, el("a", { href: "/photo_only/" }, txt("photo_only"))),
          el("a", { href: "/p/SYNTHPHOTO1/" }, el("time", { datetime: "2026-12-29T10:00:00Z" })),
          el("img", { alt: "Photo only without caption" }),
        ),
      ),
    ),
  );
}

function buildBrokenInstagramDom(): FixtureDom {
  return buildFixtureDom((el, txt) =>
    el("body", {}, el("main", {}, el("section", {}, txt("Broken feed markup with no articles")))),
  );
}

interface NativeFixtureConfig {
  readonly storedChoices?: Readonly<Record<string, boolean>> | undefined;
  readonly safariAccessBySite?: Readonly<Record<string, SafariAccessState>> | undefined;
  readonly catalog?: SiteCatalog | undefined;
  readonly defaultSiteOn?: boolean | undefined;
  readonly ignoreDegradedHealth?: boolean | undefined;
  readonly forceOffWhenAccessDenied?: boolean | undefined;
  readonly overrideStoredOffOnCatalogUpdate?: boolean | undefined;
}

function createSiteRuntimeHarness(config: NativeFixtureConfig = {}) {
  const catalog = config.catalog ?? BUNDLED_SITE_CATALOG;
  const storedChoices = new Map<string, boolean>(Object.entries(config.storedChoices ?? {}));
  const defaultSiteOn = config.defaultSiteOn ?? true;
  let prefRev = storedChoices.size > 0 ? 1 : 0;

  const evaluateSiteStatus = (
    siteId: string,
    access: SafariAccessState,
    health: PluginHealth,
  ): SiteStatus => {
    const enabled =
      config.overrideStoredOffOnCatalogUpdate === true
        ? true
        : (storedChoices.get(siteId) ?? defaultSiteOn);
    if (!enabled) return { kind: "off" };
    if (access === "notGranted") {
      return config.forceOffWhenAccessDenied === true
        ? { kind: "off" }
        : { kind: "needsSafariAccess" };
    }
    if (health.kind === "degraded" && config.ignoreDegradedHealth !== true) {
      return { kind: "degraded", reason: health.reason };
    }
    return { kind: "on" };
  };

  const transport = createSafariNativeTransportWithDecoder(
    decodeControlNativeResponseObject,
    undefined,
    {
      invokeNative: (_app, rawMsg) => {
        const decoded = decodeContractMessage(encodeStrictUtf8(JSON.stringify(rawMsg)));
        if (!decoded.ok)
          return Promise.reject(new Error(`Invalid CON-01 request: ${decoded.error.code}`));
        const req = decoded.value as NativeRequestMessage;

        if (req.type === "GetSiteStatus") {
          const healthById = new Map(req.pluginHealth.map((h) => [h.siteId, h.health] as const));
          const accessById = new Map(req.safariAccess.map((a) => [a.siteId, a.access] as const));
          const sites = catalog.sites.map((site) => {
            const access =
              accessById.get(site.siteId) ?? config.safariAccessBySite?.[site.siteId] ?? "granted";
            const health = healthById.get(site.siteId) ?? { kind: "ok" as const };
            return {
              siteId: site.siteId,
              status: evaluateSiteStatus(site.siteId, access, health),
              activeQuestions: 1,
              isNew: false,
            };
          });
          const resp: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "GetSiteStatusResponse",
            consentStatus: "current",
            globalFilteringEnabled: true,
            modelReadiness: { kind: "ready" },
            effectiveRevision: {
              preferencesRevision: prefRev,
              consentRevision: 1,
              filterRevision: 1,
              decisionSettingsRevision: 1,
              modelGeneration: 1,
            },
            waitSettings: DEFAULT_WAIT,
            sites,
          };
          return Promise.resolve(encodeContractMessageObject(resp));
        }
        if (req.type === "MarkSeen") {
          const resp: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "MarkSeenAck",
            markedSiteIds: req.siteIds,
          };
          return Promise.resolve(encodeContractMessageObject(resp));
        }
        if (req.type === "SetSiteFiltering") {
          storedChoices.set(req.siteId, req.enabled);
          prefRev += 1;
          const resp: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "SetFilteringResponse",
            committed: true,
            effectiveRevision: {
              preferencesRevision: prefRev,
              consentRevision: 1,
              filterRevision: 1,
              decisionSettingsRevision: 1,
              modelGeneration: 1,
            },
            conflictReason: null,
          };
          return Promise.resolve(encodeContractMessageObject(resp));
        }
        return Promise.reject(new Error(`Unexpected request type: ${req.type}`));
      },
    },
  );

  const bgApi: SafariExtensionApi = {
    runtime: { id: "unpolar-ext-045a" },
    i18n: loadLocaleI18n("en"),
    permissions: {
      contains: ({ origins }) => {
        const list = origins ?? [];
        const matchedSite = catalog.sites.find((s) =>
          s.matches.some((m) => list.includes(m.pattern)),
        );
        const access =
          matchedSite !== undefined
            ? (config.safariAccessBySite?.[matchedSite.siteId] ?? "granted")
            : "granted";
        return Promise.resolve(access === "granted");
      },
    },
  };
  const bridge = createBackgroundBridgeAdapter({
    transport,
    instanceId: "bg-045a-test",
    expectedExtensionId: "unpolar-ext-045a",
    catalog,
    api: bgApi,
  });
  const popupController = createPopupBackgroundController({
    transport,
    instanceId: "bg-045a-test",
    expectedExtensionId: "unpolar-ext-045a",
    catalog,
    api: bgApi,
    runner: bridge.runner,
    getTabPluginHealth: (tabId, siteId) => bridge.getTabPluginHealth(tabId, siteId),
    hasTabPluginReport: (tabId, siteId) => bridge.hasTabPluginReport(tabId, siteId),
    resolveSafariAccess: (site) =>
      Promise.resolve(config.safariAccessBySite?.[site.siteId] ?? "granted"),
  });

  const makePageApi = (tabId: number, pageUrl: string): SafariExtensionApi => {
    const sender: ExtensionMessageSender = {
      id: "unpolar-ext-045a",
      url: pageUrl,
      origin: new URL(pageUrl).origin,
      tab: { id: tabId, url: pageUrl },
    };
    return {
      runtime: {
        sendMessage: (msg: unknown) =>
          isPopupRequest(msg)
            ? popupController.handlePopupMessage(msg, { id: "unpolar-ext-045a" })
            : bridge.handleContentMessage(msg, sender),
        onMessage: { addListener: () => undefined, removeListener: () => undefined },
      },
    };
  };

  const openPopup = async (tabId: number, tabUrl: string) => {
    const doc = new TestDocument();
    const ctrl = await initializeExtensionPopup(doc as unknown as Document, bgApi, {
      tabId,
      tabUrl,
      sendMessage: (req) => popupController.handlePopupMessage(req, { id: "unpolar-ext-045a" }),
    });
    return { doc, state: ctrl.getCurrentState(), ctrl };
  };

  return { bridge, popupController, makePageApi, openPopup, storedChoices };
}

const SITE_CASES = [
  {
    siteId: "x",
    name: "X",
    module: xSiteModule as Readonly<Record<string, unknown>>,
    supportedUrl: "https://x.com/home",
    aliasUrl: "https://twitter.com/home",
    canonicalDomain: "x.com",
    buildSupported: buildSupportedXDom,
    buildBroken: buildBrokenXDom,
  },
  {
    siteId: "instagram",
    name: "Instagram",
    module: instagramSiteModule as Readonly<Record<string, unknown>>,
    supportedUrl: "https://www.instagram.com/",
    aliasUrl: "https://instagram.com/p/SYNTH101/",
    canonicalDomain: "instagram.com",
    buildSupported: buildSupportedInstagramDom,
    buildBroken: buildBrokenInstagramDom,
  },
] as const;

describe("Task 045a: Bundle X and Instagram (045a-bdd B1-B6)", () => {
  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 B1: fresh profile and existing profile with no stored choice list both X and Instagram with switches on (and defaulting either off fails B1)", async () => {
    expect(BUNDLED_SITE_CATALOG.sites.map((s) => s.siteId)).toEqual(["x", "instagram"]);

    for (const siteCase of SITE_CASES) {
      // Fresh profile (empty choices) and existing profile with choice stored only for another site.
      const otherSiteId = siteCase.siteId === "x" ? "instagram" : "x";
      for (const storedChoices of [{}, { [otherSiteId]: false }]) {
        const harness = createSiteRuntimeHarness({ storedChoices });
        const { doc, state } = await harness.openPopup(10, siteCase.supportedUrl);
        expect(state?.catalogEmpty).toBe(false);
        const siteEntry = state?.sites.find((s) => s.siteId === siteCase.siteId);
        expect(siteEntry?.status).toEqual({ kind: "on" });
        const switchEl = doc.getElementById(`switch-site-${siteCase.siteId}`);
        expect(switchEl?.checked).toBe(true);
      }

      // Seeded deviation #1: defaulting either site off despite no stored choice breaks B1.
      const deviated = createSiteRuntimeHarness({ storedChoices: {}, defaultSiteOn: false });
      const { doc: badDoc } = await deviated.openPopup(11, siteCase.supportedUrl);
      expect(badDoc.getElementById(`switch-site-${siteCase.siteId}`)?.checked).toBe(false);
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 B2: site off reads zero post text and adds zero DOM controls for both X and Instagram", async () => {
    for (const siteCase of SITE_CASES) {
      const harness = createSiteRuntimeHarness({ storedChoices: { [siteCase.siteId]: false } });
      const dom = siteCase.buildSupported();
      const batches: ItemBatchRequestMessage[] = [];
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(20, siteCase.supportedUrl),
        document: dom.document,
        url: new URL(siteCase.supportedUrl),
        observerFactories: dom.observerFactories,
        sendItemBatch: (b) => {
          batches.push(b);
        },
        autoStart: false,
      });
      expect(runtime).not.toBeNull();
      const state = await runtime?.controller.start();
      dom.triggerVisible();

      expect(state?.mode).toBe("inert");
      expect(dom.metrics.activeObservers).toBe(0);
      expect(dom.metrics.textReads).toBe(0);
      expect(dom.metrics.addedControls).toBe(0);
      expect(batches).toHaveLength(0);
      runtime?.controller.dispose();
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 @entry-content-filtering-20261229-02 B3: broken post markup reports Degraded in popup for that site without degrading the other (and reporting On fails B3)", async () => {
    for (const siteCase of SITE_CASES) {
      const otherSiteId = siteCase.siteId === "x" ? "instagram" : "x";
      const harness = createSiteRuntimeHarness();
      const dom = siteCase.buildBroken();
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(30, siteCase.supportedUrl),
        document: dom.document,
        url: new URL(siteCase.supportedUrl),
        observerFactories: dom.observerFactories,
        autoStart: false,
      });
      expect(runtime).not.toBeNull();
      expect((await runtime?.controller.start())?.mode).toBe("active");
      await new Promise((resolve) => setTimeout(resolve, 10));

      const { state } = await harness.openPopup(30, siteCase.supportedUrl);
      const thisSite = state?.sites.find((s) => s.siteId === siteCase.siteId);
      const otherSite = state?.sites.find((s) => s.siteId === otherSiteId);
      expect(thisSite?.status).toEqual({ kind: "degraded", reason: "extractionBroken" });
      expect(thisSite?.statusText).toContain("cannot read this page");
      expect(otherSite?.status).toEqual({ kind: "on" });
      runtime?.controller.dispose();

      // Seeded deviation #3: ignoring degraded health and reporting On breaks B3.
      const deviated = createSiteRuntimeHarness({ ignoreDegradedHealth: true });
      const badDom = siteCase.buildBroken();
      const badRuntime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: deviated.makePageApi(31, siteCase.supportedUrl),
        document: badDom.document,
        url: new URL(siteCase.supportedUrl),
        observerFactories: badDom.observerFactories,
        autoStart: false,
      });
      await badRuntime?.controller.start();
      await new Promise((resolve) => setTimeout(resolve, 10));
      const { state: badState } = await deviated.openPopup(31, siteCase.supportedUrl);
      expect(badState?.sites.find((s) => s.siteId === siteCase.siteId)?.status).toEqual({
        kind: "on",
      });
      badRuntime?.controller.dispose();
    }
  });

  it("@task-045a @entry-platform-web-extension-20261229-03 @entry-content-filtering-20261229-02 B4: supported X/Instagram fixtures (plus twitter.com alias, EmptyText photo posts, and Instagram Explore/Profile idle views) show On, not Degraded", async () => {
    for (const siteCase of SITE_CASES) {
      const harness = createSiteRuntimeHarness();
      const dom = siteCase.buildSupported();
      const batches: ItemBatchRequestMessage[] = [];
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(40, siteCase.aliasUrl),
        document: dom.document,
        url: new URL(siteCase.aliasUrl),
        observerFactories: dom.observerFactories,
        sendItemBatch: (b) => {
          batches.push(b);
        },
        autoStart: false,
      });
      expect(runtime).not.toBeNull();
      if (runtime === null) throw new Error("Expected bundled site runtime");
      expect(
        resolveCanonicalDomainForPlugin(runtime.plugin, new URL(siteCase.aliasUrl).hostname),
      ).toBe(siteCase.canonicalDomain);
      expect((await runtime.controller.start()).mode).toBe("active");
      dom.triggerVisible();
      await new Promise((resolve) => setTimeout(resolve, 10));

      expect(batches.length).toBeGreaterThanOrEqual(1);
      expect(batches[0]?.domain).toBe(siteCase.canonicalDomain);
      const { state } = await harness.openPopup(40, siteCase.aliasUrl);
      const entry = state?.sites.find((s) => s.siteId === siteCase.siteId);
      expect(entry?.status).toEqual({ kind: "on" });
      runtime.controller.dispose();
    }

    // ADR-0064 decision 13: Instagram EmptyText photo post skips inference without Degraded.
    const emptyHarness = createSiteRuntimeHarness();
    const emptyDom = buildEmptyCaptionInstagramDom();
    const emptyBatches: ItemBatchRequestMessage[] = [];
    const emptyRuntime = bootstrapBundledSiteContentScript(instagramSiteModule, {
      api: emptyHarness.makePageApi(41, "https://www.instagram.com/"),
      document: emptyDom.document,
      url: new URL("https://www.instagram.com/"),
      observerFactories: emptyDom.observerFactories,
      sendItemBatch: (b) => {
        emptyBatches.push(b);
      },
      autoStart: false,
    });
    await emptyRuntime?.controller.start();
    emptyDom.triggerVisible();
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(emptyBatches).toHaveLength(0);
    const { state: emptyState } = await emptyHarness.openPopup(41, "https://www.instagram.com/");
    expect(emptyState?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({ kind: "on" });
    emptyRuntime?.controller.dispose();

    // ADR-0064 decision 13: Out-of-scope Instagram Explore and Profile grids stay idle without Degraded.
    for (const idleUrl of [
      "https://www.instagram.com/explore/",
      "https://www.instagram.com/some_profile/",
    ]) {
      const idleHarness = createSiteRuntimeHarness();
      const idleDom = buildBrokenInstagramDom();
      const idleBatches: ItemBatchRequestMessage[] = [];
      const idleRuntime = bootstrapBundledSiteContentScript(instagramSiteModule, {
        api: idleHarness.makePageApi(42, idleUrl),
        document: idleDom.document,
        url: new URL(idleUrl),
        observerFactories: idleDom.observerFactories,
        sendItemBatch: (b) => {
          idleBatches.push(b);
        },
        autoStart: false,
      });
      await idleRuntime?.controller.start();
      await new Promise((resolve) => setTimeout(resolve, 10));
      expect(idleDom.metrics.activeObservers).toBe(0);
      expect(idleBatches).toHaveLength(0);
      const { state: idleState } = await idleHarness.openPopup(42, idleUrl);
      expect(idleState?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({
        kind: "on",
      });
      idleRuntime?.controller.dispose();
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 B5: denied Safari access shows NeedsSafariAccess with switch on and reads zero text without affecting the other site (and turning site off fails B5)", async () => {
    for (const siteCase of SITE_CASES) {
      const otherSiteId = siteCase.siteId === "x" ? "instagram" : "x";
      const harness = createSiteRuntimeHarness({
        safariAccessBySite: { [siteCase.siteId]: "notGranted", [otherSiteId]: "granted" },
      });
      const dom = siteCase.buildSupported();
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(50, siteCase.supportedUrl),
        document: dom.document,
        url: new URL(siteCase.supportedUrl),
        observerFactories: dom.observerFactories,
        autoStart: false,
      });
      const actState = await runtime?.controller.start();
      expect(actState?.mode).toBe("inert");
      expect(dom.metrics.textReads).toBe(0);
      expect(dom.metrics.activeObservers).toBe(0);

      const { doc, state } = await harness.openPopup(50, siteCase.supportedUrl);
      const deniedEntry = state?.sites.find((s) => s.siteId === siteCase.siteId);
      const otherEntry = state?.sites.find((s) => s.siteId === otherSiteId);
      expect(deniedEntry?.status).toEqual({ kind: "needsSafariAccess" });
      expect(doc.getElementById(`switch-site-${siteCase.siteId}`)?.checked).toBe(true);
      expect(otherEntry?.status).toEqual({ kind: "on" });
      runtime?.controller.dispose();

      // Seeded deviation #4: turning the site off when Safari denies its host breaks B5.
      const deviated = createSiteRuntimeHarness({
        safariAccessBySite: { [siteCase.siteId]: "notGranted", [otherSiteId]: "granted" },
        forceOffWhenAccessDenied: true,
      });
      const { doc: badDoc, state: badState } = await deviated.openPopup(51, siteCase.supportedUrl);
      expect(badState?.sites.find((s) => s.siteId === siteCase.siteId)?.status).toEqual({
        kind: "off",
      });
      expect(badDoc.getElementById(`switch-site-${siteCase.siteId}`)?.checked).toBe(false);
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 B6: stored off persists across a bumped @unpolar/sites catalog update and reads zero text (and replacing off with on fails B6)", async () => {
    const bumpedCatalog: SiteCatalog = {
      schema: 1,
      sites: [
        ...BUNDLED_SITE_CATALOG.sites,
        {
          siteId: "example-new",
          name: "Example New",
          matches: [
            {
              pattern: "https://example-new.invalid/*",
              registrableDomain: "example-new.invalid",
              canonicalDomain: "example-new.invalid",
            },
          ],
          reads: ["post text"],
        },
      ],
    };

    for (const siteCase of SITE_CASES) {
      const harness = createSiteRuntimeHarness({
        storedChoices: { [siteCase.siteId]: false },
        catalog: bumpedCatalog,
      });
      const { doc, state } = await harness.openPopup(60, siteCase.supportedUrl);
      expect(state?.sites.find((s) => s.siteId === siteCase.siteId)?.status).toEqual({
        kind: "off",
      });
      expect(doc.getElementById(`switch-site-${siteCase.siteId}`)?.checked).toBe(false);
      expect(state?.sites.find((s) => s.siteId === "example-new")?.status).toEqual({ kind: "on" });

      const dom = siteCase.buildSupported();
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(60, siteCase.supportedUrl),
        document: dom.document,
        url: new URL(siteCase.supportedUrl),
        observerFactories: dom.observerFactories,
        autoStart: false,
      });
      expect((await runtime?.controller.start())?.mode).toBe("inert");
      expect(dom.metrics.textReads).toBe(0);
      runtime?.controller.dispose();

      // Seeded deviation #2: replacing explicit off with on during catalog update breaks B6.
      const deviated = createSiteRuntimeHarness({
        storedChoices: { [siteCase.siteId]: false },
        catalog: bumpedCatalog,
        overrideStoredOffOnCatalogUpdate: true,
      });
      const { doc: badDoc } = await deviated.openPopup(61, siteCase.supportedUrl);
      expect(badDoc.getElementById(`switch-site-${siteCase.siteId}`)?.checked).toBe(true);
    }
  });
});
