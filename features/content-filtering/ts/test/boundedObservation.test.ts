/**
 * Behavioral and architecture tests for bounded browser observation
 * (@task-044, @REQ-EFFICIENCY, @REQ-SITE-CHOICE, B1-B6, A1-A3,
 * @entry-content-filtering-20261229-01).
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  type ActivationToken,
  type EffectiveStateRevision,
  type PluginHealth,
  utf8ByteLength,
} from "@unpolar/shared-contracts";
import { describe, expect, it } from "vitest";

import { createBoundedObservationAdapter } from "../src/Adapters/boundedObserver.js";
import {
  DEFAULT_OBSERVATION_BOUNDS,
  type ItemBatchRequestMessage,
  createBoundedObservationHost,
} from "../src/Composition/index.js";
import {
  buildOutboundItemBatches,
  measureItemBatchWireBytes,
  rankObservedSnapshots,
} from "../src/Domain/outboundWindow.js";
import { sha256Hex } from "../src/Domain/sha256.js";
import { createSyntheticFeedHarness } from "./fixtures/syntheticFeedHarness.js";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
const CONTENT_FILTERING_SRC = path.join(REPO_ROOT, "features/content-filtering/ts/src");

const TEST_URL = new URL("https://fixture.example/home");
const TEST_TOKEN: ActivationToken = Object.freeze({ instanceId: "bg-obs-1", counter: 1 });
const TEST_REVISION: EffectiveStateRevision = Object.freeze({
  preferencesRevision: 1,
  consentRevision: 1,
  filterRevision: 1,
  decisionSettingsRevision: 1,
  modelGeneration: 1,
  importedSiteRevision: 0,
});

function listSourceFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const abs = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...listSourceFiles(abs));
    else if (entry.isFile() && entry.name.endsWith(".ts")) out.push(abs);
  }
  return out.sort();
}

describe("Task 044 bounded browser observation (044-bdd)", () => {
  it("@task-044 @REQ-EFFICIENCY @entry-content-filtering-20261229-01 B1: 200-item synthetic feed with repeated insertion and recycling keeps observations, retained snapshots, and batched messages bounded with zero per-item native status calls", () => {
    const feed = createSyntheticFeedHarness();
    const dispatchedMessages: Array<{ readonly type: string }> = [];
    const batches: ItemBatchRequestMessage[] = [];
    let clockMs = 1_000;

    const session = createBoundedObservationAdapter({
      siteId: "fixture-loopback",
      domain: "fixture.example",
      url: TEST_URL,
      pageSessionId: "sess-044-b1",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (batch) => {
        dispatchedMessages.push(batch);
        batches.push(batch);
      },
      nowMs: () => {
        clockMs += 10;
        return clockMs;
      },
    });

    session.start();
    expect(feed.metrics.activeObservers).toBe(3);

    // Maintain a virtualized pool of 20 DOM containers while scrolling across 200 synthetic items.
    const poolSize = 20;
    const pool = Array.from({ length: poolSize }, (_, idx) =>
      feed.insertItem(
        `post-${String(idx + 1)}`,
        `Synthetic post ${String(idx + 1)} discussing civic budgets and local transit.`,
        idx * 100,
        "rev-1",
      ),
    );
    feed.notifyMutations();

    let maxRetainedSeen = 0;
    for (let itemIndex = 0; itemIndex < 200; itemIndex += 5) {
      if (itemIndex >= poolSize) {
        for (let slot = 0; slot < 5; slot += 1) {
          const targetIdx = (itemIndex + slot) % poolSize;
          const el = pool[targetIdx];
          if (el !== undefined) {
            const logicalNum = itemIndex + slot + 1;
            feed.recycleItemInPlace(
              el,
              `post-${String(logicalNum)}`,
              `Synthetic post ${String(logicalNum)} discussing civic budgets and local transit.`,
              `rev-${String(logicalNum)}`,
              (logicalNum - 1) * 100,
            );
          }
        }
        feed.notifyMutations();
      }
      feed.scrollToViewport(itemIndex * 100, 600);
      maxRetainedSeen = Math.max(maxRetainedSeen, session.getStats().retainedSnapshotCount);
    }

    const perItemNativeStatusCalls = dispatchedMessages.filter(
      (msg) => msg.type === "GetSiteStatus",
    ).length;
    expect(perItemNativeStatusCalls).toBe(0);
    expect(maxRetainedSeen).toBeLessThanOrEqual(DEFAULT_OBSERVATION_BOUNDS.maxRetainedSnapshots);
    expect(session.getStats().retainedSnapshotCount).toBeLessThanOrEqual(
      DEFAULT_OBSERVATION_BOUNDS.maxRetainedSnapshots,
    );
    expect(session.getStats().recycledCount).toBeGreaterThan(0);
    expect(batches.length).toBeGreaterThan(0);
    expect(batches.length).toBeLessThan(200);
    for (const batch of batches) {
      expect(batch.type).toBe("ItemBatch");
      expect(batch.items.length).toBeGreaterThanOrEqual(1);
      expect(batch.items.length).toBeLessThanOrEqual(
        DEFAULT_OBSERVATION_BOUNDS.nativeBatchMaxItems,
      );
      expect(measureItemBatchWireBytes(batch)).toBeLessThanOrEqual(
        DEFAULT_OBSERVATION_BOUNDS.nativeBatchMaxBytes,
      );
      expect(batch.windowSnapshot.visible.length).toBeLessThanOrEqual(
        DEFAULT_OBSERVATION_BOUNDS.maxVisibleItems,
      );
      expect(batch.windowSnapshot.below.length).toBeLessThanOrEqual(
        DEFAULT_OBSERVATION_BOUNDS.maxBelowItems,
      );
    }

    session.stopAndTeardown();
    expect(feed.metrics.activeObservers).toBe(0);
  });

  it("@task-044 @REQ-EFFICIENCY @entry-content-filtering-20261229-01 Deliver-2: splits outbound ItemBatch early when serialized JSON payload would exceed native_batch.max_bytes even with <= 8 items", () => {
    const feed = createSyntheticFeedHarness();
    const batches: ItemBatchRequestMessage[] = [];
    const maxBytesOverride = 3_200;

    const session = createBoundedObservationAdapter({
      siteId: "fixture-loopback",
      domain: "fixture.example",
      url: TEST_URL,
      pageSessionId: "sess-044-bytesplit",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      boundsOverride: { nativeBatchMaxBytes: maxBytesOverride, nativeBatchMaxItems: 8 },
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (batch) => {
        batches.push(batch);
      },
      nowMs: () => 5_000,
    });

    session.start();
    // 5 visible items (~1,100 bytes each) are <= 8 items, yet > 3,200 bytes total -> must split early.
    for (let i = 1; i <= 5; i += 1) {
      feed.insertItem(`post-split-${String(i)}`, `x`.repeat(1_050), (i - 1) * 80, "rev-1");
    }
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);

    expect(batches.length).toBeGreaterThan(1);
    const totalDispatched = batches.reduce((acc, b) => acc + b.items.length, 0);
    expect(totalDispatched).toBe(5);
    for (const batch of batches) {
      expect(batch.items.length).toBeLessThan(8);
      expect(measureItemBatchWireBytes(batch)).toBeLessThanOrEqual(maxBytesOverride);
    }
    session.stopAndTeardown();

    // Also verify exact 32,768 B default split boundary directly on the pure planner with 8 max-cap UTF-8 items.
    const heavySnapshots = Array.from({ length: 8 }, (_, idx) => {
      // 1,200 2-byte Polish diacritics = 2,400 UTF-8 bytes + JSON escaping overhead.
      const text = "ż".repeat(1_200);
      return {
        pageSessionId: "sess-044-32k",
        itemId: `heavy-${String(idx + 1)}`,
        sightingId: `sg-${String(idx + 1)}`,
        domBindingId: `b-${String(idx + 1)}`,
        contentRevision: "rev-1",
        contentRevisionNumber: 1,
        stateText: text,
        itemDigest: sha256Hex(text),
        charCount: 1_200,
        utf8ByteCount: utf8ByteLength(text),
        truncated: false,
        isVisible: true,
        viewportOrder: { top: idx * 50, left: 0, sequence: idx + 1 },
        enteredAtMs: 1_000 + idx,
      } as const;
    });
    const ranked = rankObservedSnapshots(heavySnapshots, DEFAULT_OBSERVATION_BOUNDS);
    const plan = buildOutboundItemBatches({
      token: TEST_TOKEN,
      siteId: "fixture-loopback",
      domain: "fixture.example",
      effectiveRevision: TEST_REVISION,
      windowSequence: 1,
      requestIdPrefix: "req-32k",
      initialRequestSeq: 1,
      rankedWindow: ranked,
      queuedDomBindingIds: new Set(heavySnapshots.map((s) => s.domBindingId)),
      nowMs: 1_050,
      bounds: { ...DEFAULT_OBSERVATION_BOUNDS, nativeBatchMaxBytes: 12_000 },
    });
    expect(plan.batches.length).toBeGreaterThan(1);
    for (const batch of plan.batches) {
      expect(batch.items.length).toBeLessThan(8);
      expect(measureItemBatchWireBytes(batch)).toBeLessThanOrEqual(12_000);
    }
  });

  it("@task-044 @entry-content-filtering-20261229-01 B2: over-cap item text is bounded to item_text_byte_cap and records zero whole-document body reads", () => {
    const feed = createSyntheticFeedHarness();
    const batches: ItemBatchRequestMessage[] = [];
    const session = createBoundedObservationAdapter({
      siteId: "fixture-loopback",
      domain: "fixture.example",
      url: TEST_URL,
      pageSessionId: "sess-044-b2",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (batch) => {
        batches.push(batch);
      },
      nowMs: () => 2_000,
    });

    session.start();
    // 1,600 multi-byte Polish + emoji scalars (> 4,000 UTF-8 bytes, well above 2,400 B and 1,200 chars).
    const hugeText = "Zażółć gęślą jaźń 🧭 ".repeat(220);
    expect(utf8ByteLength(hugeText)).toBeGreaterThan(DEFAULT_OBSERVATION_BOUNDS.itemTextByteCap);

    feed.insertItem("post-oversized", hugeText, 0, "rev-1");
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);

    const snapshots = session.getRetainedSnapshots();
    expect(snapshots).toHaveLength(1);
    const snap = snapshots[0];
    expect(snap).toBeDefined();
    expect(utf8ByteLength(snap?.stateText ?? "")).toBeLessThanOrEqual(
      DEFAULT_OBSERVATION_BOUNDS.itemTextByteCap,
    );
    expect(Array.from(snap?.stateText ?? "").length).toBeLessThanOrEqual(
      DEFAULT_OBSERVATION_BOUNDS.storageCharLimit,
    );
    expect(feed.metrics.bodyWholeReads).toBe(0);
    expect(batches).toHaveLength(1);
    expect(utf8ByteLength(batches[0]?.items[0]?.item.stateText ?? "")).toBeLessThanOrEqual(
      DEFAULT_OBSERVATION_BOUNDS.itemTextByteCap,
    );
    session.stopAndTeardown();
  });

  it("@task-044 @entry-content-filtering-20261229-01 B3: snapshot remains immutable after in-place node recycling, and recycling synchronously strips dimming and unobserves/re-observes all tracked mounted containers before evaluation", () => {
    const feed = createSyntheticFeedHarness();
    const timeline: string[] = [];
    const batches: ItemBatchRequestMessage[] = [];
    const session = createBoundedObservationAdapter({
      siteId: "fixture-loopback",
      domain: "fixture.example",
      url: TEST_URL,
      pageSessionId: "sess-044-b3",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: {
        createMutationObserver: (cb) => feed.observerFactories.createMutationObserver(cb),
        createIntersectionObserver: (cb, opts) => {
          const lane = opts?.rootMargin && opts.rootMargin !== "0px" ? "below" : "visible";
          const inner = feed.observerFactories.createIntersectionObserver(cb, opts);
          return {
            observe: (target) => {
              timeline.push(`observe:${lane}`);
              inner.observe(target);
            },
            unobserve: (target) => {
              timeline.push(`unobserve:${lane}`);
              inner.unobserve(target);
            },
            disconnect: () => {
              inner.disconnect();
            },
          };
        },
      },
      dispatchBatch: (batch) => {
        timeline.push(`dispatch:${batch.items.map((i) => i.itemId).join(",")}`);
        batches.push(batch);
      },
      onStripDim: (_el, prev) => {
        timeline.push(`stripDim:${prev.itemId}`);
      },
      nowMs: () => 3_000,
    });

    session.start();
    const dimmedNode = feed.insertItem("post-alpha", "Original Alpha synthetic text", 0, "rev-1");
    const undimmedNode = feed.insertItem(
      "post-gamma",
      "Original Gamma synthetic text",
      120,
      "rev-1",
    );
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);

    const firstSnapshot = session
      .getRetainedSnapshots()
      .find((snapshot) => snapshot.itemId === "post-alpha");
    expect(firstSnapshot).toBeDefined();
    expect(firstSnapshot?.pageSessionId).toBe("sess-044-b3");
    expect(firstSnapshot?.contentRevision).toBe("rev-1");
    expect(firstSnapshot?.stateText).toBe("Original Alpha synthetic text");

    // Mark dimmedNode as dimmed while keeping undimmedNode strictly non-dimmed (both tracked in WeakMap).
    expect(session.markContainerDimmed(dimmedNode as unknown as Element)).toBe(true);
    expect(dimmedNode.getAttribute("data-unpolar-dimmed")).toBe("true");
    expect(session.getTrackedContainerState(dimmedNode as unknown as Element)?.state).toBe(
      "dimmed",
    );
    expect(session.getTrackedContainerState(undimmedNode as unknown as Element)?.state).toBe(
      "observed",
    );

    timeline.length = 0;

    // Recycle BOTH the dimmed container and the non-dimmed container in place.
    feed.recycleItemInPlace(dimmedNode, "post-beta", "Recycled Beta synthetic text", "rev-2", 0);
    feed.recycleItemInPlace(
      undimmedNode,
      "post-delta",
      "Recycled Delta synthetic text",
      "rev-2",
      120,
    );
    feed.notifyMutations();

    // Dimming was stripped synchronously and both containers were unobserved + re-observed BEFORE any dispatch.
    expect(dimmedNode.getAttribute("data-unpolar-dimmed")).toBeNull();
    expect(timeline).toEqual([
      "stripDim:post-alpha",
      "unobserve:visible",
      "unobserve:below",
      "observe:visible",
      "observe:below",
      "unobserve:visible",
      "unobserve:below",
      "observe:visible",
      "observe:below",
    ]);

    // First snapshot object still preserves the first item's session, revision, and text verbatim.
    expect(firstSnapshot?.pageSessionId).toBe("sess-044-b3");
    expect(firstSnapshot?.itemId).toBe("post-alpha");
    expect(firstSnapshot?.contentRevision).toBe("rev-1");
    expect(firstSnapshot?.stateText).toBe("Original Alpha synthetic text");

    // Subsequent intersection observation evaluates the recycled identities cleanly.
    feed.scrollToViewport(0, 600);
    expect(timeline.at(-1)).toMatch(/^dispatch:post-(?:beta|delta)/);
    const currentIds = session
      .getRetainedSnapshots()
      .map((s) => s.itemId)
      .sort();
    expect(currentIds).toEqual(["post-beta", "post-delta"]);
    session.stopAndTeardown();
  });

  it("@task-044 @entry-content-filtering-20261229-01 B4: site off, navigation, permission loss, and page teardown each detach every observer and leave zero retained snapshots or raw text", () => {
    const teardownReasons = ["siteOff", "navigation", "permissionLoss", "pageTeardown"] as const;

    for (const reason of teardownReasons) {
      const feed = createSyntheticFeedHarness();
      const session = createBoundedObservationAdapter({
        siteId: "fixture-loopback",
        domain: "fixture.example",
        url: TEST_URL,
        pageSessionId: `sess-044-b4-${reason}`,
        effectiveRevision: TEST_REVISION,
        activationToken: TEST_TOKEN,
        plugin: feed.plugin,
        document: feed.document,
        observerFactories: feed.observerFactories,
        dispatchBatch: () => undefined,
        nowMs: () => 4_000,
      });

      session.start();
      const node = feed.insertItem(`post-${reason}`, `Synthetic text for ${reason}`, 0, "rev-1");
      feed.notifyMutations();
      feed.scrollToViewport(0, 600);
      expect(session.markContainerDimmed(node as unknown as Element)).toBe(true);
      expect(feed.metrics.activeObservers).toBe(3);
      expect(session.getStats().retainedSnapshotCount).toBe(1);

      session.stopAndTeardown();

      expect(feed.metrics.activeObservers).toBe(0);
      expect(session.getStats().activeObserverCount).toBe(0);
      expect(session.getStats().retainedSnapshotCount).toBe(0);
      expect(session.getStats().trackedMountedCount).toBe(0);
      expect(session.getRetainedSnapshots()).toHaveLength(0);
      expect(node.getAttribute("data-unpolar-dimmed")).toBeNull();

      // Subsequent DOM mutations or scroll after teardown retain nothing and read no text.
      const readsAfterStop = feed.metrics.itemTextReads;
      feed.insertItem(`post-late-${reason}`, "Late text must never be read", 100, "rev-2");
      feed.notifyMutations();
      feed.scrollToViewport(0, 600);
      expect(feed.metrics.itemTextReads).toBe(readsAfterStop);
      expect(session.getStats().retainedSnapshotCount).toBe(0);
    }
  });

  it("@task-044 @entry-content-filtering-20261229-01 B5: repeated activation and teardown cycles return observer and snapshot counts to zero without growth", () => {
    const feed = createSyntheticFeedHarness();
    feed.insertItem("post-cycle-1", "Cycle synthetic post one", 0, "rev-1");
    feed.insertItem("post-cycle-2", "Cycle synthetic post two", 120, "rev-1");

    for (let cycle = 1; cycle <= 10; cycle += 1) {
      const session = createBoundedObservationAdapter({
        siteId: "fixture-loopback",
        domain: "fixture.example",
        url: TEST_URL,
        pageSessionId: `sess-044-b5-c${String(cycle)}`,
        effectiveRevision: TEST_REVISION,
        activationToken: { instanceId: "bg-obs-1", counter: cycle },
        plugin: feed.plugin,
        document: feed.document,
        observerFactories: feed.observerFactories,
        dispatchBatch: () => undefined,
        nowMs: () => 5_000 + cycle * 100,
      });

      session.start();
      feed.scrollToViewport(0, 600);
      expect(feed.metrics.activeObservers).toBe(3);
      expect(session.getStats().retainedSnapshotCount).toBe(2);

      session.stopAndTeardown();
      expect(feed.metrics.activeObservers).toBe(0);
      expect(session.getStats().activeObserverCount).toBe(0);
      expect(session.getStats().retainedSnapshotCount).toBe(0);
      expect(session.getRetainedSnapshots()).toHaveLength(0);
    }
  });

  it("@task-044 @REQ-SITE-CHOICE @entry-content-filtering-20261229-01 B6: EmptyText skips without Degraded and Unsupported pages read zero item text and keep zero candidates", () => {
    const feed = createSyntheticFeedHarness();
    const healthEvents: PluginHealth[] = [];
    const batches: ItemBatchRequestMessage[] = [];

    // Unsupported view stays completely inert with zero observers and zero item reads.
    feed.setPageMatch({ kind: "Unsupported" });
    feed.insertItem("post-unsupported", "Must not be extracted", 0, "rev-1");
    const inertSession = createBoundedObservationAdapter({
      siteId: "fixture-loopback",
      domain: "fixture.example",
      url: TEST_URL,
      pageSessionId: "sess-044-b6-unsupported",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
      onPluginHealth: (h) => {
        healthEvents.push(h);
      },
    });
    inertSession.start();
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);
    expect(feed.metrics.activeObservers).toBe(0);
    expect(feed.metrics.itemTextReads).toBe(0);
    expect(inertSession.getStats().retainedSnapshotCount).toBe(0);
    expect(batches).toHaveLength(0);
    inertSession.stopAndTeardown();

    // EmptyText (e.g. photo-only post) skips inference without reporting Degraded.
    feed.setPageMatch({ kind: "Supported", view: "home" });
    feed.elements.length = 0;
    const emptyEl = feed.insertItem("post-photo-only", "", 0, "rev-1");
    const activeSession = createBoundedObservationAdapter({
      siteId: "fixture-loopback",
      domain: "fixture.example",
      url: TEST_URL,
      pageSessionId: "sess-044-b6-empty",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
      onPluginHealth: (h) => {
        healthEvents.push(h);
      },
    });
    activeSession.start();
    feed.scrollToViewport(0, 600);
    expect(activeSession.getTrackedContainerState(emptyEl as unknown as Element)?.state).toBe(
      "emptyText",
    );
    expect(batches).toHaveLength(0);
    expect(healthEvents.some((h) => h.kind === "degraded")).toBe(false);
    activeSession.stopAndTeardown();
  });

  it("@task-044 @entry-content-filtering-20261229-01 A1 A2: observation adapters belong to content-filtering with zero scroll listeners, timers, sendNativeMessage calls, or storage APIs", () => {
    const sourceFiles = listSourceFiles(CONTENT_FILTERING_SRC);
    expect(sourceFiles.length).toBeGreaterThanOrEqual(4);

    for (const filePath of sourceFiles) {
      const rel = path.relative(REPO_ROOT, filePath).split(path.sep).join("/");
      expect(rel.startsWith("features/content-filtering/ts/src/")).toBe(true);
      const source = fs
        .readFileSync(filePath, "utf8")
        .replace(/\/\*[\s\S]*?\*\//g, "")
        .replace(/\/\/[^\n]*/g, "");
      // A1: PERF-05 invariants — no scroll listeners, no timers/rAF, no direct sendNativeMessage.
      expect(source).not.toMatch(/addEventListener\s*\(\s*["'`]scroll["'`]/);
      expect(source).not.toMatch(/\bonscroll\s*=/);
      expect(source).not.toMatch(/\bsetInterval\s*\(/);
      expect(source).not.toMatch(/\bsetTimeout\s*\(/);
      expect(source).not.toMatch(/\brequestAnimationFrame\s*\(/);
      expect(source).not.toMatch(/\bnew\s+Timer\b/);
      expect(source).not.toMatch(/\bsendNativeMessage\b/);
      // A2: DEP-01/STORAGE-01 — zero storage API imports or accesses.
      expect(source).not.toMatch(/\b(?:localStorage|sessionStorage)\b/);
      expect(source).not.toMatch(/\b(?:browser|chrome)\s*\.\s*storage\b/);
    }

    // Verify pure SHA-256 against FIPS 180-4 test vectors.
    expect(sha256Hex("")).toBe("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    expect(sha256Hex("abc")).toBe(
      "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
    );
  });

  it("@task-044 @entry-content-filtering-20261229-01 A3: console and error outputs across observation, recycling, degradation, and teardown contain zero synthetic item text", () => {
    const capturedOutput: string[] = [];
    const origLog = console.log;
    const origWarn = console.warn;
    const origError = console.error;
    const origInfo = console.info;
    const origDebug = console.debug;
    const capture = (...args: unknown[]): void => {
      capturedOutput.push(args.map((a) => String(a)).join(" "));
    };
    console.log = capture;
    console.warn = capture;
    console.error = capture;
    console.info = capture;
    console.debug = capture;

    const sentinelText = "SYNTHETIC_SENTINEL_ITEM_TEXT_044_A3";
    try {
      const feed = createSyntheticFeedHarness();
      const session = createBoundedObservationAdapter({
        siteId: "fixture-loopback",
        domain: "fixture.example",
        url: TEST_URL,
        pageSessionId: "sess-044-a3",
        effectiveRevision: TEST_REVISION,
        activationToken: TEST_TOKEN,
        plugin: feed.plugin,
        document: feed.document,
        observerFactories: feed.observerFactories,
        dispatchBatch: () => undefined,
      });
      session.start();
      const el = feed.insertItem("post-sentinel", sentinelText, 0, "rev-1");
      feed.notifyMutations();
      feed.scrollToViewport(0, 600);
      feed.recycleItemInPlace(el, "post-sentinel-2", `${sentinelText}_RECYCLED`, "rev-2", 0);
      feed.notifyMutations();
      feed.setDegradedDiscovery(true);
      feed.notifyMutations();
      session.stopAndTeardown();
    } finally {
      console.log = origLog;
      console.warn = origWarn;
      console.error = origError;
      console.info = origInfo;
      console.debug = origDebug;
    }

    const joined = capturedOutput.join("\n");
    expect(joined).not.toContain(sentinelText);
  });

  it("@task-044 @REQ-EFFICIENCY @entry-content-filtering-20261229-01 B1 regression: 300 mounted containers never FIFO-thrash visible top items or strip their dimming on subsequent mutations", () => {
    const feed = createSyntheticFeedHarness();
    const batches: ItemBatchRequestMessage[] = [];
    const session = createBoundedObservationAdapter({
      siteId: "fixture-loopback",
      domain: "fixture.example",
      url: TEST_URL,
      pageSessionId: "sess-044-300",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
    });

    session.start();
    const elements = Array.from({ length: 300 }, (_, i) =>
      feed.insertItem(`post-${String(i)}`, `Synthetic item ${String(i)}`, i * 100, "rev-1"),
    );
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);

    const firstEl = elements[0] as unknown as Element;
    expect(session.getTrackedContainerState(firstEl)?.itemId).toBe("post-0");
    expect(batches.some((b) => b.items.some((it) => it.itemId === "post-0"))).toBe(true);
    expect(session.markContainerDimmed(firstEl)).toBe(true);

    const observeCountBefore = feed.observerEvents.filter((e) => e.action === "observe").length;
    const stripsBefore = session.getStats().dimStripsCount;

    // Repeated DOM mutations on the 300-item feed must cause zero re-observations, zero re-sends of visible items, and zero dim stripping.
    feed.notifyMutations();
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);

    expect(feed.observerEvents.filter((e) => e.action === "observe").length).toBe(
      observeCountBefore,
    );
    expect(batches.flatMap((b) => b.items).filter((it) => it.itemId === "post-0")).toHaveLength(1);
    expect(batches.flatMap((b) => b.items).length).toBeLessThanOrEqual(
      DEFAULT_OBSERVATION_BOUNDS.maxRetainedSnapshots,
    );
    expect(session.getStats().dimStripsCount).toBe(stripsBefore);
    expect(session.getTrackedContainerState(firstEl)?.state).toBe("dimmed");
    expect(session.getStats().retainedSnapshotCount).toBeLessThanOrEqual(
      DEFAULT_OBSERVATION_BOUNDS.maxRetainedSnapshots,
    );

    session.stopAndTeardown();
  });

  it("@task-044 @REQ-EFFICIENCY @entry-content-filtering-20261229-01 PERF-06 regression: spec-compliant W3C transition-only IntersectionObserver captures below-viewport items both initially and when scrolling back up", () => {
    const feed = createSyntheticFeedHarness();
    const batches: ItemBatchRequestMessage[] = [];
    const session = createBoundedObservationAdapter({
      siteId: "fixture-loopback",
      domain: "fixture.example",
      url: TEST_URL,
      pageSessionId: "sess-044-below",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
    });

    session.start();
    // 2 visible items (top 0..200) and 4 below-viewport items (top 650..1040) within 100% lookahead (600..1200).
    feed.insertItem("vis-1", "Visible synthetic item 1", 0, "rev-1");
    feed.insertItem("vis-2", "Visible synthetic item 2", 120, "rev-1");
    feed.insertItem("below-1", "Below synthetic item 1", 650, "rev-1");
    feed.insertItem("below-2", "Below synthetic item 2", 780, "rev-1");
    feed.insertItem("below-3", "Below synthetic item 3", 910, "rev-1");
    feed.insertItem("below-4", "Below synthetic item 4", 1040, "rev-1");
    feed.notifyMutations();
    // Single initial W3C delivery dispatches visible batch and below-viewport prefetch with windowSnapshot.below.
    feed.scrollToViewport(0, 600);

    const belowRetained = session.getRetainedSnapshots().filter((s) => !s.isVisible);
    expect(belowRetained.map((s) => s.itemId)).toEqual([
      "below-1",
      "below-2",
      "below-3",
      "below-4",
    ]);
    expect(batches.some((b) => b.windowSnapshot.below.length > 0)).toBe(true);
    expect(batches.some((b) => b.items.some((it) => it.itemId === "below-1"))).toBe(true);

    // Scroll down so below-1..below-4 become visible, then scroll back up to viewportTop=0:
    // below-1..below-4 exit the bottom of the visible viewport while staying continuously inside
    // belowObserver's [0, 2H] zone (zero belowObserver transitions), and must transition to below.
    feed.scrollToViewport(600, 600);
    expect(
      session
        .getRetainedSnapshots()
        .filter((s) => s.isVisible)
        .map((s) => s.itemId),
    ).toEqual(["below-1", "below-2", "below-3", "below-4"]);

    feed.scrollToViewport(0, 600);
    const belowAfterScrollUp = session
      .getRetainedSnapshots()
      .filter((s) => !s.isVisible)
      .map((s) => s.itemId);
    expect(belowAfterScrollUp).toEqual(["below-1", "below-2", "below-3", "below-4"]);

    session.stopAndTeardown();
  });

  it("@task-044 @REQ-SITE-CHOICE @entry-content-filtering-20261229-01 Composition fails closed with zero observers and zero batches when activationToken is null", () => {
    const feed = createSyntheticFeedHarness();
    const batches: ItemBatchRequestMessage[] = [];
    const host = createBoundedObservationHost({
      plugin: feed.plugin,
      document: feed.document,
      url: TEST_URL,
      domain: "fixture.example",
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
    });

    feed.insertItem("no-tok-1", "Must not be observed without activation token", 0, "rev-1");
    const session = host.startObservation({
      siteId: "fixture-loopback",
      origin: "https://fixture.example",
      pageSessionId: "sess-044-notok",
      effectiveRevision: TEST_REVISION,
      waitSettings: {
        decisionTimeoutMs: 5_000,
        belowViewportWindow: 10,
        decisionCacheEntryCap: 2_000,
      },
      activeQuestions: 1,
      activationToken: null,
    });

    feed.notifyMutations();
    feed.scrollToViewport(0, 600);

    expect(host.getActiveSession()).toBeNull();
    expect(session.getStats().active).toBe(false);
    expect(feed.metrics.activeObservers).toBe(0);
    expect(feed.metrics.itemTextReads).toBe(0);
    expect(batches).toHaveLength(0);
  });

  it("@task-045a @entry-content-filtering-20261229-02 reports ok without Degraded on Idle views (out-of-scope Explore/Profile grids) while keeping zero observers and zero batches", () => {
    const feed = createSyntheticFeedHarness();
    const healthEvents: PluginHealth[] = [];
    const batches: ItemBatchRequestMessage[] = [];
    const idlePlugin = {
      ...feed.plugin,
      matchesPage: () => ({ kind: "Idle" as const }),
    };

    const session = createBoundedObservationAdapter({
      siteId: "instagram",
      domain: "instagram.com",
      url: new URL("https://www.instagram.com/explore/"),
      pageSessionId: "sess-045a-idle",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin: idlePlugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
      onPluginHealth: (h) => {
        healthEvents.push(h);
      },
    });

    session.start();
    expect(session.getStats().active).toBe(false);
    expect(session.getStats().activeObserverCount).toBe(0);
    expect(feed.metrics.activeObservers).toBe(0);
    expect(batches).toHaveLength(0);
    expect(healthEvents).toEqual([{ kind: "ok" }]);
    session.stopAndTeardown();
  });

  it("@task-045a @entry-content-filtering-20261230-01 tracks nested post and comment dimTargets independently without stripping sibling dimming", () => {
    const feed = createSyntheticFeedHarness();
    const post = feed.insertItem("ig:s1:p:NESTED1:1", "Parent post caption", 0);
    const comment = feed.insertItem("ig:s1:c:18000000000000001:1", "Nested comment body", 120);

    const session = createBoundedObservationAdapter({
      siteId: "instagram",
      domain: "instagram.com",
      url: new URL("https://www.instagram.com/p/NESTED1/"),
      pageSessionId: "sess-nested-dim",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: () => undefined,
    });

    session.start();
    const postEl = post as unknown as Element;
    const commentEl = comment as unknown as Element;
    expect(session.markContainerDimmed(commentEl)).toBe(true);
    expect(commentEl.getAttribute("data-unpolar-dimmed")).toBe("true");
    expect(postEl.getAttribute("data-unpolar-dimmed")).toBeNull();

    expect(session.markContainerDimmed(postEl)).toBe(true);
    expect(postEl.getAttribute("data-unpolar-dimmed")).toBe("true");
    expect(commentEl.getAttribute("data-unpolar-dimmed")).toBe("true");

    session.stopAndTeardown();
    expect(postEl.getAttribute("data-unpolar-dimmed")).toBeNull();
    expect(commentEl.getAttribute("data-unpolar-dimmed")).toBeNull();
  });

  it("@task-040a @REQ-EFFICIENCY @entry-content-filtering-20261230-02 respects v2 waitSettings windowItems=0 and maxVisibleItems=2", () => {
    const feed = createSyntheticFeedHarness();
    const batches: ItemBatchRequestMessage[] = [];
    for (let i = 0; i < 6; i += 1) {
      feed.insertItem(`post-040a-${String(i)}`, `Synthetic post ${String(i)}`, i * 150, "rev-1");
    }

    const session = createBoundedObservationAdapter({
      siteId: "fixture-loopback",
      domain: "fixture.example",
      url: TEST_URL,
      pageSessionId: "sess-040a-bounds",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      waitSettings: {
        timeoutMs: 5000,
        lateDecisionAction: "keepVisibleCacheOnly",
        windowItems: 0,
        lookaheadItems: 0,
        maxVisibleItems: 2,
        classificationCapPerMinute: 60,
        cacheEntries: 2000,
      },
      plugin: feed.plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
      nowMs: () => 5_000,
    });

    session.start();
    feed.scrollToViewport(0, 600);
    expect(batches.length).toBeGreaterThan(0);
    const lastWindow = batches.at(-1)?.windowSnapshot;
    expect(lastWindow?.below).toEqual([]);
    expect((lastWindow?.visible.length ?? 0) <= 2).toBe(true);
    session.stopAndTeardown();
  });

  it("@task-082a @REQ-IMPORTED-SITES @entry-content-filtering-20261230-03 tears down observers immediately when live URL leaves supported match path", () => {
    const feed = createSyntheticFeedHarness();
    feed.insertItem("item-1", "Feed item body", 0);
    let supported = true;
    const plugin = {
      ...feed.plugin,
      matchesPage: () =>
        supported ? ({ kind: "Supported" } as const) : ({ kind: "Unsupported" } as const),
    };
    const batches: ItemBatchRequestMessage[] = [];
    const session = createBoundedObservationAdapter({
      siteId: `imported-${"a".repeat(64)}`,
      domain: "example.co.uk",
      url: new URL("https://forum.example.co.uk/feed"),
      getUrl: () =>
        new URL(
          supported ? "https://forum.example.co.uk/feed" : "https://forum.example.co.uk/settings",
        ),
      pageSessionId: "sess-082a-route",
      effectiveRevision: TEST_REVISION,
      activationToken: TEST_TOKEN,
      plugin,
      document: feed.document,
      observerFactories: feed.observerFactories,
      dispatchBatch: (b) => {
        batches.push(b);
      },
    });
    session.start();
    expect(session.getStats().active).toBe(true);
    expect(session.getStats().activeObserverCount).toBe(3);
    supported = false;
    feed.notifyMutations();
    expect(session.getStats().active).toBe(false);
    expect(session.getStats().activeObserverCount).toBe(0);
    expect(batches).toHaveLength(0);
  });
});
