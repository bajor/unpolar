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
  config: BackgroundBridgeOptions,
): BackgroundNativeRelay {
  const nowMs = config.nowMs ?? (() => Date.now());
  const requestRing = createBoundedRequestRing(config.dedupCapacity ?? 64);
  const runner = createNativeRequestRunner(config);

  async function relayNativeRequest(
    rawRequest: unknown,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>> {
    if (runner.isShutdown()) {
      return {
        kind: "restarted",
        error: createBridgeError("background_restarted", null, null, true),
        attempts: 0,
        saved: false,
      };
    }
    const senderRes = extractTrustedSenderOrigin(sender, config.expectedExtensionId);
    if (!senderRes.ok) {
      return { kind: "rejected", error: senderRes.error, attempts: 0, saved: false };
    }
    const decoded = decodeNativeRequestObject(rawRequest);
    if (!decoded.ok) {
      return {
        kind: "rejected",
        error: mapContractDecodeError(decoded.error),
        attempts: 0,
        saved: false,
      };
    }
    const req: NativeRequestMessage = decoded.value;
    if (req.type === "ItemBatch" && !hostMatchesDomain(senderRes.host, req.domain)) {
      return {
        kind: "rejected",
        error: createBridgeError("origin_mismatch", "domain", req.requestId, false),
        attempts: 0,
        saved: false,
      };
    }
    if (req.type === "ItemBatch" && req.items.some((item) => item.remainingMs <= 0)) {
      return {
        kind: "rejected",
        error: createBridgeError("deadline_expired", "remainingMs", req.requestId, false),
        attempts: 0,
        saved: false,
      };
    }
    if (options?.deadlineEpochMs !== undefined && nowMs() >= options.deadlineEpochMs) {
      return {
        kind: "rejected",
        error: createBridgeError("deadline_expired", "deadline", req.requestId, false),
        attempts: 0,
        saved: false,
      };
    }
    if (!requestRing.recordIfNew(req.requestId)) {
      return {
        kind: "rejected",
        error: createBridgeError("duplicate_request", "requestId", req.requestId, false),
        attempts: 0,
        saved: false,
      };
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
