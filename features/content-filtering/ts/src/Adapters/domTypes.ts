/**
 * Minimal structural DOM and observer port types compatible with Safari DOM APIs
 * and deterministic synthetic feeds without jsdom or storage/scroll APIs (Task 044, A1, A2).
 */

import type { PluginHealth } from "@unpolar/shared-contracts";
import type { SitePlugin } from "@unpolar/sites";

import type { ItemBatchRequestMessage } from "../Domain/outboundWindow.js";
import type { TrackedContainerRecord } from "../Domain/snapshot.js";

export interface ObservationRectLike {
  readonly top: number;
  readonly left: number;
  readonly bottom?: number;
}

export interface ObservationMutationRecordLike {
  readonly type?: string;
  readonly target?: unknown;
}

export interface ObservationMutationObserverLike {
  observe(target: Node, options?: MutationObserverInit): void;
  disconnect(): void;
}

export interface ObservationIntersectionEntryLike {
  readonly target: Element;
  readonly isIntersecting: boolean;
  readonly boundingClientRect: ObservationRectLike;
  readonly rootBounds?: ObservationRectLike | null;
}

export interface ObservationIntersectionObserverLike {
  observe(target: Element): void;
  unobserve(target: Element): void;
  disconnect(): void;
}

export interface ObservationObserverFactories {
  createMutationObserver(
    callback: (records: readonly ObservationMutationRecordLike[]) => void,
  ): ObservationMutationObserverLike;
  createIntersectionObserver(
    callback: (entries: readonly ObservationIntersectionEntryLike[]) => void,
    options?: { readonly rootMargin?: string; readonly threshold?: number | readonly number[] },
  ): ObservationIntersectionObserverLike;
}

export type ObservationBatchSink = (batch: ItemBatchRequestMessage) => void | Promise<void>;
export type ObservationHealthSink = (health: PluginHealth) => void;
export type ObservationDimStripper = (element: Element, previous: TrackedContainerRecord) => void;

export type ObservationSitePlugin = SitePlugin;

/** Return default browser observer factories backed by native `MutationObserver` and `IntersectionObserver`. */
export function createBrowserObserverFactories(): ObservationObserverFactories {
  return {
    createMutationObserver(callback) {
      return new MutationObserver((records) => {
        callback(records);
      });
    },
    createIntersectionObserver(callback, options) {
      return new IntersectionObserver(
        (entries) => {
          callback(entries);
        },
        options === undefined
          ? undefined
          : {
              ...(options.rootMargin !== undefined ? { rootMargin: options.rootMargin } : {}),
              ...(options.threshold !== undefined
                ? {
                    threshold:
                      typeof options.threshold === "number"
                        ? options.threshold
                        : Array.from(options.threshold),
                  }
                : {}),
            },
      );
    },
  };
}
