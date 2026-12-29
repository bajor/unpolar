import * as fc from "fast-check";
import { describe, expect, it } from "vitest";

import { initializeInertBackground } from "../src/background/index.js";
import {
  REVEAL_LRU_STORAGE_KEY,
  createRevealLruState,
  loadRevealLruFromSession,
  recordRevealedItem,
  saveRevealLruToSession,
} from "../src/background/revealLru.js";
import type { ExtensionSessionStorageArea } from "../src/browserApi.js";
import { INERT_CONTENT_STATE } from "../src/content/index.js";
import { buildNoSitePopupViewModel } from "../src/popup/index.js";

const NIGHTLY_RUNS = 1000;
const PR_RUNS = 100;

function propertyNumRuns(): number {
  const rawEnv = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process
    ?.env?.["PROP_BUDGET"];
  return rawEnv === "nightly" ? NIGHTLY_RUNS : PR_RUNS;
}

function createFakeSessionStorage(): ExtensionSessionStorageArea & {
  readonly snapshot: () => Record<string, unknown>;
} {
  const backing = new Map<string, unknown>();
  return {
    get(keys) {
      const keyList = typeof keys === "string" ? [keys] : keys;
      const out: Record<string, unknown> = {};
      for (const key of keyList) {
        if (backing.has(key)) {
          out[key] = backing.get(key);
        }
      }
      return Promise.resolve(out);
    },
    set(items) {
      for (const [key, value] of Object.entries(items)) {
        backing.set(key, value);
      }
      return Promise.resolve();
    },
    snapshot() {
      return Object.fromEntries(backing.entries());
    },
  };
}

describe("Web extension inert bootstrap adapters @task-019", () => {
  it("keeps background, popup, and content entry points explicit about the empty site catalog @task-019 @REQ-SITE-CHOICE", () => {
    let listenerRegistered = false;
    const bgStatus = initializeInertBackground(
      {
        runtime: {
          onInstalled: {
            addListener: () => {
              listenerRegistered = true;
            },
          },
        },
      },
      { schema: 1, sites: [] },
    );
    expect(listenerRegistered).toBe(true);
    expect(bgStatus.mode).toBe("inert");
    expect(bgStatus.siteCatalog.kind).toBe("empty");
    expect(bgStatus.siteCatalog.sites).toHaveLength(0);

    const configuredBg = initializeInertBackground({
      runtime: { onInstalled: { addListener: () => undefined } },
    });
    expect(configuredBg.mode).toBe("inert");
    expect(configuredBg.siteCatalog.kind).toBe("configured");
    expect(configuredBg.siteCatalog.sites).toEqual(["x", "instagram"]);

    const popupPl = buildNoSitePopupViewModel({
      i18n: {
        getMessage: (key) =>
          key === "popup_no_sites_status"
            ? "W tej kompilacji nie skonfigurowano żadnych stron."
            : "unpolar",
      },
    });
    expect(popupPl.heading).toBe("unpolar");
    expect(popupPl.statusMessage).toBe("W tej kompilacji nie skonfigurowano żadnych stron.");
    expect(popupPl.siteCatalog.kind).toBe("empty");

    expect(INERT_CONTENT_STATE.extracting).toBe(false);
    expect(INERT_CONTENT_STATE.siteCatalog.kind).toBe("empty");
  });

  it("enforces bounded LRU eviction and session round-trip in RevealLru @task-019", async () => {
    await fc.assert(
      fc.property(
        fc.integer({ min: 1, max: 16 }),
        fc.array(fc.string({ minLength: 1, maxLength: 12 }), { minLength: 1, maxLength: 64 }),
        (capacity, ids) => {
          const finalState = ids.reduce(
            (state, id) => recordRevealedItem(state, id),
            createRevealLruState(capacity),
          );
          expect(finalState.entries.length).toBeLessThanOrEqual(capacity);
          expect(new Set(finalState.entries).size).toBe(finalState.entries.length);
          const lastId = ids[ids.length - 1];
          if (lastId !== undefined) {
            expect(finalState.entries[finalState.entries.length - 1]).toBe(lastId);
          }
        },
      ),
      { numRuns: propertyNumRuns() },
    );

    const session = createFakeSessionStorage();
    let state = createRevealLruState(2);
    state = recordRevealedItem(state, "post-1");
    state = recordRevealedItem(state, "post-2");
    state = recordRevealedItem(state, "post-3");
    expect(state.entries).toEqual(["post-2", "post-3"]);

    await saveRevealLruToSession(state, session);
    expect(session.snapshot()[REVEAL_LRU_STORAGE_KEY]).toEqual(["post-2", "post-3"]);
    const loaded = await loadRevealLruFromSession(2, session);
    expect(loaded).toEqual(state);
  });
});
