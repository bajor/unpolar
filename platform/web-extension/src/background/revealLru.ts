/**
 * Dedicated trusted-background reveal-LRU session adapter (Task 019, B5).
 * Sole module permitted to access `browser.storage.session`.
 */

import { getSafariExtensionApi, type ExtensionSessionStorageArea } from "../browserApi.js";

export const REVEAL_LRU_STORAGE_KEY = "unpolar.reveal_lru.v1";
export const DEFAULT_REVEAL_LRU_CAPACITY = 256;

export interface RevealLruState {
  readonly capacity: number;
  readonly entries: readonly string[];
}

/** Create an empty, bounded reveal-LRU state. */
export function createRevealLruState(capacity = DEFAULT_REVEAL_LRU_CAPACITY): RevealLruState {
  if (!Number.isSafeInteger(capacity) || capacity < 1) {
    throw new RangeError("RevealLruState capacity must be a positive safe integer.");
  }
  return Object.freeze({
    capacity,
    entries: Object.freeze([]),
  });
}

/** Record an item ID as most-recently revealed while enforcing bounded LRU eviction. */
export function recordRevealedItem(state: RevealLruState, itemId: string): RevealLruState {
  if (itemId.length === 0) {
    return state;
  }
  const withoutExisting = state.entries.filter((entry) => entry !== itemId);
  const appended = [...withoutExisting, itemId];
  const bounded =
    appended.length > state.capacity ? appended.slice(appended.length - state.capacity) : appended;
  return Object.freeze({
    capacity: state.capacity,
    entries: Object.freeze(bounded),
  });
}

function defaultSessionArea(): ExtensionSessionStorageArea | undefined {
  return getSafariExtensionApi()?.storage?.session;
}

/** Load bounded reveal-LRU state from trusted background `browser.storage.session`. */
export async function loadRevealLruFromSession(
  capacity = DEFAULT_REVEAL_LRU_CAPACITY,
  storageArea: ExtensionSessionStorageArea | undefined = defaultSessionArea(),
): Promise<RevealLruState> {
  const empty = createRevealLruState(capacity);
  if (storageArea === undefined) {
    return empty;
  }
  const raw = await storageArea.get(REVEAL_LRU_STORAGE_KEY);
  const stored = raw[REVEAL_LRU_STORAGE_KEY];
  if (!Array.isArray(stored)) {
    return empty;
  }
  return stored.reduce<RevealLruState>(
    (acc, item) => (typeof item === "string" ? recordRevealedItem(acc, item) : acc),
    empty,
  );
}

/** Persist bounded reveal-LRU state to trusted background `browser.storage.session`. */
export async function saveRevealLruToSession(
  state: RevealLruState,
  storageArea: ExtensionSessionStorageArea | undefined = defaultSessionArea(),
): Promise<void> {
  if (storageArea === undefined) {
    return;
  }
  await storageArea.set({ [REVEAL_LRU_STORAGE_KEY]: [...state.entries] });
}
