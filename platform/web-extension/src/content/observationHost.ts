/**
 * Thin platform composition bridge connecting `PageActivationController` (Task 042)
 * with `content-filtering`'s bounded DOM/viewport observation adapter (Task 044).
 * Relays outbound `ItemBatch` and `ReportPluginHealth` messages through runtime messaging;
 * contains zero domain decisions, zero storage access, and zero direct `sendNativeMessage`.
 */

import {
  type BoundedObservationHost,
  type BoundedObservationHostOptions,
  type ItemBatchRequestMessage,
  createBoundedObservationHost,
} from "@unpolar/content-filtering/Composition";
import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type PluginHealth,
  encodeContractMessageObject,
  formatContractSchemaVersion,
} from "@unpolar/shared-contracts";

import { type SafariExtensionApi, getSafariExtensionApi } from "../browserApi.js";
import type { ActivePageContext, PageWorkHost, PageWorkSession } from "./pageActivation.js";

const SCHEMA_VERSION = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);

export interface ContentObservationHostOptions extends Omit<
  BoundedObservationHostOptions,
  "dispatchBatch" | "onPluginHealth"
> {
  readonly api?: SafariExtensionApi | undefined;
  readonly sendItemBatch?: ((batch: ItemBatchRequestMessage) => void | Promise<void>) | undefined;
  readonly sendRuntimeMessage?: ((message: unknown) => Promise<unknown>) | undefined;
}

export interface ContentObservationHost extends PageWorkHost {
  readonly innerHost: BoundedObservationHost;
}

/** Create a `PageWorkHost` backed by `content-filtering`'s bounded observation adapter. */
export function createContentObservationHost(
  options: ContentObservationHostOptions,
): ContentObservationHost {
  const api = options.api ?? getSafariExtensionApi();
  const rt = api?.runtime;
  const sendRuntime =
    options.sendRuntimeMessage ??
    (rt?.sendMessage !== undefined
      ? (msg: unknown) => rt.sendMessage?.(msg) ?? Promise.resolve(undefined)
      : undefined);

  let healthSeq = 0;
  let activeContext: ActivePageContext | null = null;

  const dispatchBatch = (batch: ItemBatchRequestMessage): void => {
    if (options.sendItemBatch !== undefined) {
      void options.sendItemBatch(batch);
      return;
    }
    if (sendRuntime !== undefined) {
      void sendRuntime(encodeContractMessageObject(batch));
    }
  };

  const onPluginHealth = (health: PluginHealth): void => {
    if (sendRuntime === undefined || activeContext === null) return;
    healthSeq += 1;
    void sendRuntime(
      encodeContractMessageObject({
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: `req-health-${activeContext.pageSessionId.slice(0, 64)}-${String(healthSeq)}`,
        type: "ReportPluginHealth",
        siteId: activeContext.siteId,
        pageSessionId: activeContext.pageSessionId,
        health,
      }),
    );
  };

  const innerHost = createBoundedObservationHost({
    plugin: options.plugin,
    document: options.document,
    url: options.url,
    domain: options.domain,
    rootNode: options.rootNode,
    observerFactories: options.observerFactories,
    boundsOverride: options.boundsOverride,
    onStripDim: options.onStripDim,
    nowMs: options.nowMs,
    fallbackActivationToken: options.fallbackActivationToken,
    dispatchBatch,
    onPluginHealth,
  });

  return {
    innerHost,
    startObservation(context: ActivePageContext): PageWorkSession {
      activeContext = context;
      const session = innerHost.startObservation(context);
      return {
        stopAndTeardown: () => {
          session.stopAndTeardown();
          if (activeContext?.pageSessionId === context.pageSessionId) {
            activeContext = null;
          }
        },
      };
    },
  };
}
