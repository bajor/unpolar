/**
 * Behavioral and architecture tests for Task 050 shared `content-filtering` lifecycle
 * hardening and site-scoped isolation (@task-050, @REQ-SITE-CHOICE, B1, B2, B6, A2, A3,
 * @entry-content-filtering-20270101-01).
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import type {
  ActivationToken,
  EffectiveStateRevision,
  PluginHealth,
} from "@unpolar/shared-contracts";
import { describe, expect, it } from "vitest";

import { createBoundedObservationAdapter } from "../src/Adapters/boundedObserver.js";
import type { ItemBatchRequestMessage } from "../src/Composition/index.js";
import { createSyntheticFeedHarness } from "./fixtures/syntheticFeedHarness.js";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
const CONTENT_FILTERING_SRC = path.join(REPO_ROOT, "features/content-filtering/ts/src");

const REV_1: EffectiveStateRevision = Object.freeze({
  preferencesRevision: 1,
  consentRevision: 1,
  filterRevision: 1,
  decisionSettingsRevision: 1,
  modelGeneration: 1,
  importedSiteRevision: 0,
});

function listTsFiles(dir: string): string[] {
  return fs
    .readdirSync(dir, { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile() && entry.name.endsWith(".ts"))
    .map((entry) => path.join(entry.parentPath, entry.name))
    .sort();
}

describe("Task 050 content-filtering lifecycle hardening (050-bdd)", () => {
  it("@task-050 @REQ-SITE-CHOICE @entry-content-filtering-20270101-01 B1: SPA URL change, text edit, and virtualized top-order recycling drop stale snapshots and strip dimming", () => {
    const feed = createSyntheticFeedHarness();
    const batches: ItemBatchRequestMessage[] = [];
    const urlChanges: string[] = [];
    let liveHref = "https://x.com/home";

    const session = createBoundedObservationAdapter({
      siteId: "x",
      domain: "x.com",
      url: new URL(liveHref),
      getUrl: () => new URL(liveHref),
      pageSessionId: "sess-050-b1",
      effectiveRevision: REV_1,
      activationToken: { instanceId: "bg-050", counter: 1 },
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
      onUrlChanged: (nextUrl) => {
        urlChanges.push(nextUrl.href);
      },
      nowMs: () => 1_000,
    });

    session.start();
    // Insert DOM nodes out of visual order (second DOM node sits visually ABOVE first DOM node).
    const lowerVisualNode = feed.insertItem("x:s1:status:200:1", "Visually lower post", 320, "r1");
    const upperVisualNode = feed.insertItem("x:s1:status:100:1", "Visually upper post", 40, "r1");
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);

    // Visual boundingClientRect.top ordering wins over DOM insertion order.
    expect(batches).toHaveLength(1);
    expect(batches[0]?.items.map((i) => i.itemId)).toEqual([
      "x:s1:status:100:1",
      "x:s1:status:200:1",
    ]);

    // Dim the upper node, then edit its text in place (revision r1 -> r2): dimming strips synchronously
    // and stale r1 snapshot never overwrites r2.
    expect(session.markContainerDimmed(upperVisualNode as unknown as Element)).toBe(true);
    const snapBeforeEdit = session
      .getRetainedSnapshots()
      .find((s) => s.itemId === "x:s1:status:100:1");
    feed.recycleItemInPlace(
      upperVisualNode,
      "x:s1:status:100:1",
      "Edited synthetic upper post text",
      "r2",
      40,
    );
    feed.notifyMutations();
    expect(upperVisualNode.getAttribute("data-unpolar-dimmed")).toBeNull();
    feed.scrollToViewport(0, 600);
    const snapAfterEdit = session
      .getRetainedSnapshots()
      .find((s) => s.itemId === "x:s1:status:100:1");
    expect(snapBeforeEdit?.contentRevision).toBe("r1");
    expect(snapAfterEdit?.contentRevision).toBe("r2");
    expect(snapAfterEdit?.stateText).toBe("Edited synthetic upper post text");

    // SPA navigation to another supported route drops stale snapshots, strips dims, and notifies host.
    expect(session.markContainerDimmed(lowerVisualNode as unknown as Element)).toBe(true);
    liveHref = "https://x.com/synthetic/status/200";
    feed.notifyMutations();
    expect(urlChanges).toEqual(["https://x.com/synthetic/status/200"]);
    expect(session.getStats().disposed).toBe(true);
    expect(session.getStats().retainedSnapshotCount).toBe(0);
    expect(lowerVisualNode.getAttribute("data-unpolar-dimmed")).toBeNull();

    // Multi-batch plan stops immediately when batch 1 triggers synchronous fail-open teardown.
    const multiFeed = createSyntheticFeedHarness();
    const multiBatches: ItemBatchRequestMessage[] = [];
    const multiSession = createBoundedObservationAdapter({
      siteId: "x",
      domain: "x.com",
      url: new URL("https://x.com/home"),
      pageSessionId: "sess-050-multibatch",
      effectiveRevision: REV_1,
      activationToken: { instanceId: "bg-050", counter: 2 },
      plugin: multiFeed.plugin,
      document: multiFeed.document,
      observerFactories: multiFeed.observerFactories,
      dispatchBatch: (b) => {
        multiBatches.push(b);
        multiSession.stopAndTeardown();
      },
      nowMs: () => 1_500,
    });
    multiSession.start();
    for (let i = 1; i <= 12; i += 1) {
      multiFeed.insertItem(`x:s1:status:${String(300 + i)}:1`, `Batch post ${String(i)}`, i * 40);
    }
    multiFeed.notifyMutations();
    multiFeed.scrollToViewport(0, 800);
    expect(multiBatches).toHaveLength(1);
    expect(multiSession.getStats().disposed).toBe(true);

    // Synchronous teardown inside health report during container scan halts loop immediately.
    const healthFeed = createSyntheticFeedHarness();
    let identifyCalls = 0;
    const basePlugin = healthFeed.plugin;
    const failingPlugin = {
      ...basePlugin,
      identifyItem: (item: Element, doc: Document) => {
        identifyCalls += 1;
        if (identifyCalls === 1) {
          return { kind: "Degraded" as const, reason: "missing_item_id" };
        }
        return basePlugin.identifyItem(item, doc);
      },
    };
    const healthEvents: PluginHealth[] = [];
    const healthSession = createBoundedObservationAdapter({
      siteId: "x",
      domain: "x.com",
      url: new URL("https://x.com/home"),
      pageSessionId: "sess-050-sync-health-stop",
      effectiveRevision: REV_1,
      activationToken: { instanceId: "bg-050", counter: 3 },
      plugin: failingPlugin,
      document: healthFeed.document,
      observerFactories: healthFeed.observerFactories,
      dispatchBatch: () => undefined,
      onPluginHealth: (h) => {
        healthEvents.push(h);
        if (h.kind === "degraded") healthSession.stopAndTeardown();
      },
      nowMs: () => 1_800,
    });
    healthFeed.insertItem("x:s1:status:401:1", "First broken item", 10, "r1");
    healthFeed.insertItem("x:s1:status:402:1", "Second item must never be scanned", 120, "r1");
    healthSession.start();
    // Never emits a false transient "ok" before reporting the container identification failure.
    expect(healthEvents).toEqual([{ kind: "degraded", reason: "extractionBroken" }]);
    expect(identifyCalls).toBe(1);
    expect(healthSession.getStats().disposed).toBe(true);
    expect(healthSession.getStats().trackedMountedCount).toBe(0);

    // Synchronous teardown inside reportHealth("ok") during scan retains zero snapshots or tracked containers.
    const capFeed = createSyntheticFeedHarness();
    const capSession = createBoundedObservationAdapter({
      siteId: "x",
      domain: "x.com",
      url: new URL("https://x.com/home"),
      pageSessionId: "sess-050-cap-ok-stop",
      effectiveRevision: REV_1,
      activationToken: { instanceId: "bg-050", counter: 4 },
      plugin: capFeed.plugin,
      document: capFeed.document,
      observerFactories: capFeed.observerFactories,
      dispatchBatch: () => undefined,
      onPluginHealth: (h) => {
        if (h.kind === "ok") capSession.stopAndTeardown();
      },
      nowMs: () => 1_900,
    });
    capFeed.insertItem("x:s1:status:409:1", "Must not be retained after sync teardown", 10, "r1");
    capSession.start();
    capFeed.scrollToViewport(0, 600);
    expect(capSession.getStats().disposed).toBe(true);
    expect(capSession.getStats().trackedMountedCount).toBe(0);
    expect(capSession.getStats().retainedSnapshotCount).toBe(0);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-content-filtering-20270101-01 B2: inactive or hidden session submits zero ItemBatches until foregrounded with fresh activationToken", () => {
    const feed = createSyntheticFeedHarness();
    const batches: ItemBatchRequestMessage[] = [];
    const docWithVis = feed.document as unknown as { visibilityState: string };
    docWithVis.visibilityState = "hidden";

    const initialToken: ActivationToken = { instanceId: "bg-050", counter: 1 };
    const refreshedToken: ActivationToken = { instanceId: "bg-050", counter: 2 };

    const session = createBoundedObservationAdapter({
      siteId: "x",
      domain: "x.com",
      url: new URL("https://x.com/home"),
      pageSessionId: "sess-050-b2",
      effectiveRevision: REV_1,
      activationToken: initialToken,
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
      nowMs: () => 2_000,
    });

    session.start();
    feed.insertItem("x:s1:status:301:1", "Synthetic post in background tab", 20, "r1");
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);
    // Hidden tab must submit zero ItemBatches.
    expect(batches).toHaveLength(0);

    // Explicitly blur/deactivate while visible -> still zero batches.
    docWithVis.visibilityState = "visible";
    session.setForeground(false);
    feed.insertItem("x:s1:status:302:1", "Synthetic post in blurred window", 120, "r1");
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);
    expect(batches).toHaveLength(0);

    // Activate tab with fresh activationToken -> queued visible items dispatch under fresh token only.
    session.updateActivationToken(refreshedToken);
    session.setForeground(true);
    expect(batches).toHaveLength(1);
    expect(batches[0]?.token).toEqual(refreshedToken);
    expect(batches[0]?.items.map((i) => i.itemId)).toEqual([
      "x:s1:status:301:1",
      "x:s1:status:302:1",
    ]);
    session.stopAndTeardown();

    // Same-document route change while hidden discards queued old-route snapshots on foreground flush.
    const routeFeed = createSyntheticFeedHarness();
    const routeDoc = routeFeed.document as unknown as { visibilityState: string };
    routeDoc.visibilityState = "hidden";
    let routeHref = "https://x.com/home";
    const routeBatches: ItemBatchRequestMessage[] = [];
    const routeUrlChanges: string[] = [];
    const routeSession = createBoundedObservationAdapter({
      siteId: "x",
      domain: "x.com",
      url: new URL(routeHref),
      getUrl: () => new URL(routeHref),
      pageSessionId: "sess-050-b2-route-flush",
      effectiveRevision: REV_1,
      activationToken: initialToken,
      plugin: routeFeed.plugin,
      document: routeFeed.document,
      observerFactories: routeFeed.observerFactories,
      dispatchBatch: (b) => {
        routeBatches.push(b);
      },
      onUrlChanged: (nextUrl) => {
        routeUrlChanges.push(nextUrl.href);
      },
      nowMs: () => 2_500,
    });
    routeSession.start();
    routeFeed.insertItem("x:s1:status:399:1", "Old route queued post", 20, "r1");
    routeFeed.notifyMutations();
    routeFeed.scrollToViewport(0, 600);
    expect(routeBatches).toHaveLength(0);
    // Route changes without any DOM mutation or intersection callback before tab returns to foreground.
    routeHref = "https://x.com/synthetic/status/399";
    routeDoc.visibilityState = "visible";
    routeSession.updateActivationToken(refreshedToken);
    routeSession.setForeground(true);
    expect(routeBatches).toHaveLength(0);
    expect(routeUrlChanges).toEqual(["https://x.com/synthetic/status/399"]);
    expect(routeSession.getStats().disposed).toBe(true);
    expect(routeSession.getStats().retainedSnapshotCount).toBe(0);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-content-filtering-20270101-01 B6 A2 A3: snapshots bind siteId without leaking raw post text or depending on DecisionKit/filters", () => {
    const feedX = createSyntheticFeedHarness();
    const feedIg = createSyntheticFeedHarness();
    const healthEvents: PluginHealth[] = [];
    const xBatches: ItemBatchRequestMessage[] = [];
    const igBatches: ItemBatchRequestMessage[] = [];

    const xSession = createBoundedObservationAdapter({
      siteId: "x",
      domain: "x.com",
      url: new URL("https://x.com/home"),
      pageSessionId: "sess-050-x",
      effectiveRevision: REV_1,
      activationToken: { instanceId: "bg-050", counter: 1 },
      plugin: feedX.plugin,
      document: feedX.document,
      observerFactories: feedX.observerFactories,
      dispatchBatch: (b) => {
        xBatches.push(b);
      },
      onPluginHealth: (h) => {
        healthEvents.push(h);
      },
    });
    const igSession = createBoundedObservationAdapter({
      siteId: "instagram",
      domain: "instagram.com",
      url: new URL("https://www.instagram.com/"),
      pageSessionId: "sess-050-ig",
      effectiveRevision: REV_1,
      activationToken: { instanceId: "bg-050", counter: 2 },
      plugin: feedIg.plugin,
      document: feedIg.document,
      observerFactories: feedIg.observerFactories,
      dispatchBatch: (b) => {
        igBatches.push(b);
      },
      onPluginHealth: (h) => {
        healthEvents.push(h);
      },
    });

    xSession.start();
    igSession.start();
    feedX.insertItem("x:s1:status:999001:1", "SYNTHETIC_X_PRIVATE_TEXT_050", 10, "r1");
    feedIg.insertItem("ig:s1:p:999001:1", "SYNTHETIC_IG_PRIVATE_TEXT_050", 10, "r1");
    feedX.notifyMutations();
    feedIg.notifyMutations();
    feedX.scrollToViewport(0, 600);
    feedIg.scrollToViewport(0, 600);

    const xSnap = xSession.getRetainedSnapshots()[0];
    const igSnap = igSession.getRetainedSnapshots()[0];
    expect(xSnap?.siteId).toBe("x");
    expect(igSnap?.siteId).toBe("instagram");
    expect(xSnap?.itemId).not.toBe(igSnap?.itemId);
    expect(xBatches[0]?.siteId).toBe("x");
    expect(igBatches[0]?.siteId).toBe("instagram");
    expect(JSON.stringify(healthEvents)).not.toContain("SYNTHETIC_X_PRIVATE_TEXT_050");
    expect(JSON.stringify(healthEvents)).not.toContain("SYNTHETIC_IG_PRIVATE_TEXT_050");

    xSession.stopAndTeardown();
    igSession.stopAndTeardown();

    // A3: Pre-inference content-filtering & web-extension TS sources depend on zero DecisionKit, FilterGate, or dim/reveal policy.
    const webExtSrc = path.join(REPO_ROOT, "platform/web-extension/src");
    for (const filePath of [...listTsFiles(CONTENT_FILTERING_SRC), ...listTsFiles(webExtSrc)]) {
      const source = fs.readFileSync(filePath, "utf8");
      expect(source).not.toMatch(/\bDecisionKit\b/);
      expect(source).not.toMatch(/\bFilterGate\b/);
      expect(source).not.toMatch(/\bFilterRevision\b/);
      expect(source).not.toMatch(/\bEvaluatePresentation\b/);
    }
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-content-filtering-20270101-01 B5: mutation scan after degraded snapshot never flaps health back to ok", () => {
    const feed = createSyntheticFeedHarness();
    const healthEvents: PluginHealth[] = [];
    const degradedSnapshotPlugin = {
      ...feed.plugin,
      snapshotItem: () => ({ kind: "Degraded" as const, reason: "extractionBroken" as const }),
    };

    const session = createBoundedObservationAdapter({
      siteId: "x",
      domain: "x.com",
      url: new URL("https://x.com/home"),
      pageSessionId: "sess-050-snap-deg",
      effectiveRevision: REV_1,
      activationToken: { instanceId: "bg-050", counter: 1 },
      plugin: degradedSnapshotPlugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: () => undefined,
      onPluginHealth: (h) => {
        healthEvents.push(h);
      },
    });

    session.start();
    feed.insertItem("x:s1:status:888001:1", "Broken markup text", 10, "r1");
    feed.notifyMutations();
    healthEvents.length = 0;

    // Intersection triggers snapshotItem -> Degraded; observer immediately stops and subsequent DOM mutations never flap health back to ok.
    feed.scrollToViewport(0, 600);
    expect(healthEvents).toEqual([{ kind: "degraded", reason: "extractionBroken" }]);
    expect(session.getStats().disposed).toBe(true);
    feed.notifyMutations();
    feed.notifyMutations();
    expect(healthEvents).toEqual([{ kind: "degraded", reason: "extractionBroken" }]);

    session.stopAndTeardown();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-content-filtering-20270101-01 B5: mixed broken and readable items stop observation on that route immediately with zero ItemBatches without needing popup or focus", () => {
    const feed = createSyntheticFeedHarness();
    const batches: ItemBatchRequestMessage[] = [];
    const healthEvents: PluginHealth[] = [];
    const brokenEl = feed.insertItem("x:s1:status:601:1", "Broken item text", 10, "r1");
    feed.insertItem(
      "x:s1:status:602:1",
      "Readable item must not dispatch on broken route",
      120,
      "r1",
    );
    const mixedPlugin = {
      ...feed.plugin,
      identifyItem: (item: Element, doc: Document) =>
        item === brokenEl
          ? { kind: "Degraded" as const, reason: "missing_item_id" }
          : feed.plugin.identifyItem(item, doc),
    };
    const session = createBoundedObservationAdapter({
      siteId: "x",
      domain: "x.com",
      url: new URL("https://x.com/home"),
      pageSessionId: "sess-050-mixed-degraded",
      effectiveRevision: REV_1,
      activationToken: { instanceId: "bg-050", counter: 9 },
      plugin: mixedPlugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
      onPluginHealth: (h) => {
        healthEvents.push(h);
      },
      nowMs: () => 2_200,
    });
    session.start();
    expect(healthEvents).toEqual([{ kind: "degraded", reason: "extractionBroken" }]);
    expect(session.getStats().disposed).toBe(true);
    expect(session.getStats().trackedMountedCount).toBe(0);
    feed.scrollToViewport(0, 600);
    feed.notifyMutations();
    expect(batches).toHaveLength(0);
  });
});
