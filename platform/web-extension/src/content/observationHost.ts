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
import { isContextInvalidatedError } from "./bridgeClient.js";
import type { ActivePageContext, PageWorkHost, PageWorkSession } from "./pageActivation.js";

const SCHEMA_VERSION = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);

export interface ContentObservationHostOptions extends Omit<
  BoundedObservationHostOptions,
  "dispatchBatch" | "onPluginHealth"
> {
  readonly api?: SafariExtensionApi | undefined;
  readonly sendItemBatch?: ((batch: ItemBatchRequestMessage) => void | Promise<void>) | undefined;
  readonly sendRuntimeMessage?: ((message: unknown) => Promise<unknown>) | undefined;
  readonly onChannelDisconnected?: ((permanent: boolean) => void) | undefined;
  readonly onHealthReported?: ((health: PluginHealth) => void) | undefined;
}

export interface ContentObservationHost extends PageWorkHost {
  readonly innerHost: BoundedObservationHost;
  readonly reportDegraded?: ((context: ActivePageContext) => void) | undefined;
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
  let sessionGen = 0;
  let activeContext: ActivePageContext | null = null;

  const failOpenOnDisconnect = (err: unknown): void => {
    const permanent = isContextInvalidatedError(err);
    sessionGen += 1;
    innerHost.getActiveSession()?.stopAndTeardown();
    activeContext = null;
    options.onChannelDisconnected?.(permanent);
  };

  const sendWithFailOpen = (invoke: () => unknown): void => {
    const myGen = sessionGen;
    const onError = (err: unknown): void => {
      if (!isContextInvalidatedError(err) && myGen !== sessionGen) return;
      failOpenOnDisconnect(err);
    };
    try {
      void Promise.resolve(invoke()).then(undefined, onError);
    } catch (err) {
      onError(err);
    }
  };

  const dispatchBatch = (batch: ItemBatchRequestMessage): void => {
    if (options.sendItemBatch !== undefined) {
      sendWithFailOpen(() => options.sendItemBatch?.(batch));
      return;
    }
    if (sendRuntime !== undefined) {
      sendWithFailOpen(() => sendRuntime(encodeContractMessageObject(batch)));
    }
  };

  const sendHealth = (ctx: ActivePageContext | null, health: PluginHealth): void => {
    options.onHealthReported?.(health);
    if (!sendRuntime || !ctx) return;
    healthSeq += 1;
    sendWithFailOpen(() =>
      sendRuntime(
        encodeContractMessageObject({
          schemaVersion: SCHEMA_VERSION,
          requiredCapabilities: [],
          requestId: `req-health-${ctx.pageSessionId.slice(0, 64)}-${String(healthSeq)}`,
          type: "ReportPluginHealth",
          siteId: ctx.siteId,
          pageSessionId: ctx.pageSessionId,
          health,
        }),
      ),
    );
  };

  const innerHost = createBoundedObservationHost({
    ...options,
    dispatchBatch,
    onPluginHealth: (h) => {
      sendHealth(activeContext, h);
    },
  });

  return {
    innerHost,
    reportDegraded: (context: ActivePageContext) => {
      sendHealth(context, { kind: "degraded", reason: "extractionBroken" });
    },
    startObservation(context: ActivePageContext): PageWorkSession {
      sessionGen += 1;
      const myGen = sessionGen;
      activeContext = context;
      const session = innerHost.startObservation(context);
      return {
        stopAndTeardown: () => {
          if (myGen === sessionGen) sessionGen += 1;
          session.stopAndTeardown();
          if (activeContext?.pageSessionId === context.pageSessionId) {
            activeContext = null;
          }
        },
        setForeground: session.setForeground,
        updateActivationToken: session.updateActivationToken,
      };
    },
  };
}
