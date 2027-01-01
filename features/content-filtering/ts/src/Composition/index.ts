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
  type SitePlugin,
} from "../Adapters/domTypes.js";
import {
  type ImportedSitePluginResult,
  type SiteDocumentPublicSuffixResolver,
  createSiteDocumentPluginFromJson,
  createValidatedHostPublicSuffixResolver,
  matchSiteDocumentUrl,
} from "../Adapters/siteDocumentHost.js";
import { DEFAULT_OBSERVATION_BOUNDS, type ObservationBounds } from "../Domain/observationBounds.js";
import type { ItemBatchRequestMessage } from "../Domain/outboundWindow.js";
import type {
  ContainerTrackingState,
  ObservedItemSnapshot,
  TrackedContainerRecord,
  ViewportRectOrder,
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
  readonly plugin: SitePlugin;
  readonly document: Document;
  readonly url: URL;
  readonly getUrl?: (() => URL) | undefined;
  readonly domain: string;
  readonly rootNode?: ParentNode | undefined;
  readonly observerFactories?: ObservationObserverFactories | undefined;
  readonly boundsOverride?: Partial<ObservationBounds> | undefined;
  readonly dispatchBatch: ObservationBatchSink;
  readonly onPluginHealth?: ObservationHealthSink | undefined;
  readonly onStripDim?: ObservationDimStripper | undefined;
  readonly onUrlChanged?: ((nextUrl: URL) => void) | undefined;
  readonly isForeground?: (() => boolean) | undefined;
  readonly nowMs?: (() => number) | undefined;
}

export interface BoundedObservationHost {
  startObservation(context: ActiveObservationContext): BoundedObservationSession;
  getActiveSession(): BoundedObservationSession | null;
}

const INERT_STATS: ObservationSessionStats = Object.freeze({
  active: false,
  disposed: true,
  activeObserverCount: 0,
  retainedSnapshotCount: 0,
  trackedMountedCount: 0,
  batchesDispatched: 0,
  recycledCount: 0,
  dimStripsCount: 0,
});

function createInertObservationSession(): BoundedObservationSession {
  return {
    start: () => undefined,
    stopAndTeardown: () => undefined,
    setForeground: () => undefined,
    updateActivationToken: () => undefined,
    markContainerDimmed: () => false,
    getSnapshot: () => undefined,
    getRetainedSnapshots: () => Object.freeze([]),
    getTrackedContainerState: () => undefined,
    getStats: () => INERT_STATS,
  };
}

/** Create a lifecycle-safe observation host wired to `PageActivationController` (`042` -> `044`). */
export function createBoundedObservationHost(
  hostOptions: BoundedObservationHostOptions,
): BoundedObservationHost {
  let activeSession: BoundedObservationSession | null = null;
  const requestSeqBox = { next: 1 };

  return {
    startObservation(context: ActiveObservationContext): BoundedObservationSession {
      if (activeSession !== null) {
        activeSession.stopAndTeardown();
        activeSession = null;
      }
      // Fail closed when activation did not supply a trusted activation token (AGENTS.md).
      if (context.activationToken === null) {
        return createInertObservationSession();
      }
      const session = createBoundedObservationAdapter({
        siteId: context.siteId,
        domain: hostOptions.domain,
        url: hostOptions.getUrl !== undefined ? hostOptions.getUrl() : hostOptions.url,
        getUrl: hostOptions.getUrl,
        pageSessionId: context.pageSessionId,
        effectiveRevision: context.effectiveRevision,
        activationToken: context.activationToken,
        waitSettings: context.waitSettings,
        boundsOverride: hostOptions.boundsOverride,
        plugin: hostOptions.plugin,
        document: hostOptions.document,
        rootNode: hostOptions.rootNode,
        observerFactories: hostOptions.observerFactories,
        dispatchBatch: hostOptions.dispatchBatch,
        onPluginHealth: hostOptions.onPluginHealth,
        onStripDim: hostOptions.onStripDim,
        onUrlChanged: hostOptions.onUrlChanged,
        isForeground: hostOptions.isForeground,
        requestSeqBox,
        nowMs: hostOptions.nowMs,
      });
      const managedSession: BoundedObservationSession = {
        ...session,
        stopAndTeardown: () => {
          session.stopAndTeardown();
          if (activeSession === managedSession) {
            activeSession = null;
          }
        },
      };
      activeSession = managedSession;
      session.start();
      return managedSession;
    },
    getActiveSession: () => activeSession,
  };
}

export {
  DEFAULT_OBSERVATION_BOUNDS,
  createSiteDocumentPluginFromJson,
  createValidatedHostPublicSuffixResolver,
  matchSiteDocumentUrl,
  type BoundedObservationSession,
  type ContainerTrackingState,
  type ImportedSitePluginResult,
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
  type ObservedItemSnapshot,
  type SiteDocumentPublicSuffixResolver,
  type SitePlugin,
  type TrackedContainerRecord,
  type ViewportRectOrder,
};
