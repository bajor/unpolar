/**
 * Background-side typed `NativeRequest` relay adapter (Task 021, B2-B5, A1, A3).
 * Separated from `bridgeAdapter.ts` so the inert `background.js` entry point only bundles
 * the active handshake decoders under `PERF-04`.
 */

import {
  type NativeRequestMessage,
  type NativeResponseMessage,
  decodeNativeRequestObject,
} from "@unpolar/shared-contracts";

import {
  type BridgeOutcome,
  createBoundedRequestRing,
  createBridgeError,
  failedOutcome,
  mapContractDecodeError,
} from "../bridgeTypes.js";
import type { ExtensionMessageSender } from "../browserApi.js";
import {
  type BackgroundBridgeOptions,
  type BridgeCallOptions,
  createNativeRequestRunner,
  extractTrustedSenderOrigin,
} from "./bridgeAdapter.js";

function hostMatchesDomain(host: string, domain: string): boolean {
  return host === domain || host.endsWith(`.${domain}`);
}

export interface BackgroundNativeRelayOptions extends BackgroundBridgeOptions {
  readonly isAllowedItemBatchDomain?:
    ((senderUrl: string, siteId: string, domain: string) => boolean) | undefined;
}

export interface BackgroundNativeRelay {
  readonly instanceId: string;
  relayNativeRequest(
    rawRequest: unknown,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>>;
  shutdownForRestart(): void;
}

/** Create a background relay for direct typed `NativeRequestMessage` operations (ItemBatch, SetFiltering, etc.). */
export function createBackgroundNativeRelay(
  config: BackgroundNativeRelayOptions,
): BackgroundNativeRelay {
  const nowMs = config.nowMs ?? (() => Date.now());
  const requestRing = createBoundedRequestRing();
  const runner = createNativeRequestRunner(config);

  async function relayNativeRequest(
    rawRequest: unknown,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>> {
    if (runner.isShutdown()) {
      return failedOutcome(
        "restarted",
        createBridgeError("background_restarted", null, null, true),
        0,
      );
    }
    const senderRes = extractTrustedSenderOrigin(sender, config.expectedExtensionId);
    if (!senderRes.ok) return failedOutcome("rejected", senderRes.error, 0);
    const decoded = decodeNativeRequestObject(rawRequest);
    if (!decoded.ok) return failedOutcome("rejected", mapContractDecodeError(decoded.error), 0);
    const req: NativeRequestMessage = decoded.value;
    const senderUrl = sender?.url ?? sender?.tab?.url ?? senderRes.origin;
    const domainAllowed =
      req.type !== "ItemBatch" ||
      hostMatchesDomain(senderRes.host, req.domain) ||
      config.isAllowedItemBatchDomain?.(senderUrl, req.siteId, req.domain) === true;
    if (!domainAllowed) {
      return failedOutcome(
        "rejected",
        createBridgeError("origin_mismatch", "domain", req.requestId),
        0,
      );
    }
    if (req.type === "ItemBatch" && req.items.some((item) => item.remainingMs <= 0)) {
      return failedOutcome(
        "rejected",
        createBridgeError("deadline_expired", "remainingMs", req.requestId),
        0,
      );
    }
    if (options?.deadlineEpochMs !== undefined && nowMs() >= options.deadlineEpochMs) {
      return failedOutcome(
        "rejected",
        createBridgeError("deadline_expired", "deadline", req.requestId),
        0,
      );
    }
    if (!requestRing.recordIfNew(req.requestId)) {
      return failedOutcome(
        "rejected",
        createBridgeError("duplicate_request", "requestId", req.requestId),
        0,
      );
    }
    return runner.sendWithRetry(req, options);
  }

  return {
    instanceId: config.instanceId,
    relayNativeRequest,
    shutdownForRestart: () => {
      runner.shutdownForRestart();
    },
  };
}
