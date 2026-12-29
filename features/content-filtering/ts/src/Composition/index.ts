/**
 * Public `Composition` entry point for `content-filtering` bounded browser observation (Task 044).
 * External callers (such as `platform-web-extension`) enter strictly through this layer (`DEP-01`).
 */

import type {
  ActivationToken,
  DecisionWaitSettingsDTO,
  EffectiveStateRevision,
} from "@unpolar/shared-contracts";

import {
  type BoundedObservationOptions,
  type BoundedObservationSession,
  type ObservationSessionStats,
  createBoundedObservationAdapter,
} from "../Adapters/boundedObserver.js";
import {
  type ObservationBatchSink,
  type ObservationDimStripper,
  type ObservationHealthSink,
  type ObservationIntersectionEntryLike,
  type ObservationIntersectionObserverLike,
  type ObservationMutationObserverLike,
  type ObservationMutationRecordLike,
  type ObservationObserverFactories,
  type ObservationRectLike,
  type ObservationSitePlugin,
  createBrowserObserverFactories,
} from "../Adapters/domTypes.js";
import {
  DEFAULT_OBSERVATION_BOUNDS,
  type ObservationBounds,
  resolveObservationBounds,
} from "../Domain/observationBounds.js";
import {
  type BuildOutboundBatchesInput,
  type ItemBatchRequestMessage,
  type OutboundBatchPlan,
  type RankedObservationWindow,
  buildOutboundItemBatches,
  measureItemBatchWireBytes,
  rankObservedSnapshots,
} from "../Domain/outboundWindow.js";
import { sha256Hex } from "../Domain/sha256.js";
import {
  type BoundedSnapshotText,
  type ContainerTrackingState,
  type CreateSnapshotInput,
  type ObservedItemSnapshot,
  type TrackedContainerRecord,
  type ViewportRectOrder,
  boundSnapshotText,
  createObservedItemSnapshot,
  hasContainerIdentityChanged,
  parseContentRevisionNumber,
} from "../Domain/snapshot.js";

export interface ActiveObservationContext {
  readonly siteId: string;
  readonly origin: string;
  readonly pageSessionId: string;
  readonly effectiveRevision: EffectiveStateRevision;
  readonly waitSettings: DecisionWaitSettingsDTO;
  readonly activeQuestions: number;
  readonly activationToken: ActivationToken | null;
}

export interface BoundedObservationHostOptions {
  readonly plugin: ObservationSitePlugin;
  readonly document: Document;
  readonly url: URL;
  readonly domain: string;
  readonly rootNode?: ParentNode | undefined;
  readonly observerFactories?: ObservationObserverFactories | undefined;
  readonly boundsOverride?: Partial<ObservationBounds> | undefined;
  readonly dispatchBatch: ObservationBatchSink;
  readonly onPluginHealth?: ObservationHealthSink | undefined;
  readonly onStripDim?: ObservationDimStripper | undefined;
  readonly nowMs?: (() => number) | undefined;
  readonly fallbackActivationToken?: ActivationToken | undefined;
}

export interface BoundedObservationHost {
  startObservation(context: ActiveObservationContext): BoundedObservationSession;
  getActiveSession(): BoundedObservationSession | null;
}

const FALLBACK_PAGE_TOKEN: ActivationToken = Object.freeze({
  instanceId: "page-local",
  counter: 1,
});

/** Create a lifecycle-safe observation host wired to `PageActivationController` (`042` -> `044`). */
export function createBoundedObservationHost(
  hostOptions: BoundedObservationHostOptions,
): BoundedObservationHost {
  let activeSession: BoundedObservationSession | null = null;

  return {
    startObservation(context: ActiveObservationContext): BoundedObservationSession {
      if (activeSession !== null) {
        activeSession.stopAndTeardown();
        activeSession = null;
      }
      const session = createBoundedObservationAdapter({
        siteId: context.siteId,
        domain: hostOptions.domain,
        url: hostOptions.url,
        pageSessionId: context.pageSessionId,
        effectiveRevision: context.effectiveRevision,
        activationToken:
          context.activationToken ?? hostOptions.fallbackActivationToken ?? FALLBACK_PAGE_TOKEN,
        waitSettings: context.waitSettings,
        boundsOverride: hostOptions.boundsOverride,
        plugin: hostOptions.plugin,
        document: hostOptions.document,
        rootNode: hostOptions.rootNode,
        observerFactories: hostOptions.observerFactories,
        dispatchBatch: hostOptions.dispatchBatch,
        onPluginHealth: hostOptions.onPluginHealth,
        onStripDim: hostOptions.onStripDim,
        nowMs: hostOptions.nowMs,
      });
      activeSession = session;
      session.start();
      return {
        ...session,
        stopAndTeardown: () => {
          session.stopAndTeardown();
          if (activeSession === session) {
            activeSession = null;
          }
        },
      };
    },
    getActiveSession: () => activeSession,
  };
}

export {
  DEFAULT_OBSERVATION_BOUNDS,
  boundSnapshotText,
  buildOutboundItemBatches,
  createBoundedObservationAdapter,
  createBrowserObserverFactories,
  createObservedItemSnapshot,
  hasContainerIdentityChanged,
  measureItemBatchWireBytes,
  parseContentRevisionNumber,
  rankObservedSnapshots,
  resolveObservationBounds,
  sha256Hex,
  type BoundedObservationOptions,
  type BoundedObservationSession,
  type BoundedSnapshotText,
  type BuildOutboundBatchesInput,
  type ContainerTrackingState,
  type CreateSnapshotInput,
  type ItemBatchRequestMessage,
  type ObservationBatchSink,
  type ObservationBounds,
  type ObservationDimStripper,
  type ObservationHealthSink,
  type ObservationIntersectionEntryLike,
  type ObservationIntersectionObserverLike,
  type ObservationMutationObserverLike,
  type ObservationMutationRecordLike,
  type ObservationObserverFactories,
  type ObservationRectLike,
  type ObservationSessionStats,
  type ObservationSitePlugin,
  type ObservedItemSnapshot,
  type OutboundBatchPlan,
  type RankedObservationWindow,
  type TrackedContainerRecord,
  type ViewportRectOrder,
};
