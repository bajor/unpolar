/**
 * Behavioral & architecture tests for task 021: Native bridge adapters (@task-021, B1-B5, A1, A3).
 */

import { describe, expect, it } from "vitest";

import {
  type NativeRequestMessage,
  type NativeResponseMessage,
  decodeContractMessage,
  encodeContractMessage,
  encodeContractMessageObject,
  encodeStrictUtf8,
} from "@unpolar/shared-contracts";

import {
  createSafariNativeTransport,
  type NativeTransport,
} from "../src/background/batching/nativeTransport.js";
import {
  createBackgroundBridgeAdapter,
  extractTrustedSenderOrigin,
} from "../src/background/bridgeAdapter.js";
import { createBackgroundNativeRelay } from "../src/background/nativeRelay.js";
import {
  createBridgeError,
  formatBridgeError,
  parseBridgeRejectionWire,
} from "../src/bridgeTypes.js";
import type { ExtensionMessageSender } from "../src/browserApi.js";
import { createContentBridgeClient } from "../src/content/bridgeClient.js";
import {
  BRIDGE_PROBE_MARKER_ID,
  runFixtureBridgeProbeIfApplicable,
} from "../src/content/fixtureBridgeProbe.js";

const ZERO_REVISION = {
  preferencesRevision: 0,
  consentRevision: 0,
  filterRevision: 0,
  decisionSettingsRevision: 0,
  modelGeneration: 0,
  importedSiteRevision: 0,
} as const;

const DEFAULT_WAIT = {
  timeoutMs: 5000,
  lateDecisionAction: "keepVisibleCacheOnly",
  windowItems: 10,
  lookaheadItems: 3,
  maxVisibleItems: 16,
  classificationCapPerMinute: 60,
  cacheEntries: 2000,
} as const;

const LOOPBACK_ORIGIN = ["http:", "", "127.0.0.1:41973"].join("/");
const X_ORIGIN = ["https:", "", "x.com"].join("/");
const SYNTHETIC_SECRET_TEXT = "SYNTHETIC_SENSITIVE_POST_MARKER_987654";

function makeSiteStatusResponse(
  requestId: string,
  siteId = "fixture-loopback",
): NativeResponseMessage {
  return {
    schemaVersion: "1.0.0",
    requiredCapabilities: [],
    requestId,
    type: "GetSiteStatusResponse",
    effectiveRevision: ZERO_REVISION,
    consentStatus: "missing",
    globalFilteringEnabled: false,
    modelReadiness: { kind: "needsPreparation" },
    waitSettings: DEFAULT_WAIT,
    sites: [
      {
        siteId,
        status: { kind: "paused", reason: "agreementMissing" },
        activeQuestions: 0,
        isNew: false,
      },
    ],
    importedSites: [],
  };
}

function makeSyntheticItemBatch(
  requestId: string,
  remainingMs = 4000,
  stateText = "Synthetic item text",
) {
  return {
    schemaVersion: "1.0.0",
    requiredCapabilities: ["r1.inference.core", "r1.window.piggyback"],
    requestId,
    type: "ItemBatch",
    token: { instanceId: "bg-1", counter: 1 },
    siteId: "x",
    domain: "x.com",
    expectedEffectiveRevision: ZERO_REVISION,
    window: {
      token: { instanceId: "bg-1", counter: 1 },
      sequence: 1,
      visible: ["sight-1"],
      below: [],
    },
    items: [
      {
        itemId: "post-1",
        sightingId: "sight-1",
        contentRevision: 1,
        domBindingId: "dom-1",
        remainingMs,
        isVisible: true,
        item: {
          stateText,
          itemDigest: "a".repeat(64),
          contextRevision: 1,
          normalizationRevision: 1,
        },
      },
    ],
  };
}

function makeSetFilteringRequest(requestId: string) {
  return {
    schemaVersion: "1.0.0",
    requiredCapabilities: ["r1.control.bypass"],
    requestId,
    type: "SetFiltering",
    enabled: false,
    expectedRevision: 0,
  };
}

function makeTrustedSender(
  origin: string,
  path = "/feed",
  id = "ext-unpolar",
): ExtensionMessageSender {
  return {
    id,
    origin,
    url: `${origin}${path}`,
    tab: { id: 1, url: `${origin}${path}`, incognito: false },
  };
}

describe("021 Native bridge adapters @task-021", () => {
  it("B1 A3 round-trips typed GetPageState -> GetSiteStatus -> PageStateResponse with matching correlation and CON-01 parity @task-021 @REQ-SITE-CHOICE", async () => {
    const observedNativeWire: Readonly<Record<string, unknown>>[] = [];
    const transport = createSafariNativeTransport(undefined, {
      invokeNative: (_app, rawMsg) => {
        const rec = rawMsg as Readonly<Record<string, unknown>>;
        observedNativeWire.push(rec);
        const conDecoded = decodeContractMessage(encodeStrictUtf8(JSON.stringify(rec)));
        expect(conDecoded.ok).toBe(true);
        const safariAccess = rec["safariAccess"] as readonly { readonly access: string }[];
        expect(safariAccess[0]?.access).toBe("unknown");
        const reqId = String(rec["requestId"]);
        return Promise.resolve(encodeContractMessageObject(makeSiteStatusResponse(reqId)));
      },
    });

    const bg = createBackgroundBridgeAdapter({
      transport,
      instanceId: "bg-test-1",
      expectedExtensionId: "ext-unpolar",
    });

    const observedContentWire: Readonly<Record<string, unknown>>[] = [];
    const client = createContentBridgeClient({
      sendRuntimeMessage: (wire) => {
        const rec = wire as Readonly<Record<string, unknown>>;
        observedContentWire.push(rec);
        const conDecoded = decodeContractMessage(encodeStrictUtf8(JSON.stringify(rec)));
        expect(conDecoded.ok).toBe(true);
        return bg.handleContentMessage(wire, makeTrustedSender(LOOPBACK_ORIGIN, "/bridge-probe"));
      },
    });

    const outcome = await client.requestPageState({
      requestId: "req-b1-corr-1",
      siteId: "fixture-loopback",
      origin: LOOPBACK_ORIGIN,
      pageSessionId: "sess-b1-1",
    });

    expect(outcome.kind).toBe("ok");
    if (outcome.kind !== "ok" || "kind" in outcome.value) return;
    expect(outcome.value.requestId).toBe("req-b1-corr-1");
    expect(outcome.value.pageSessionId).toBe("sess-b1-1");
    expect(outcome.value.status).toEqual({ kind: "paused", reason: "agreementMissing" });
    expect(outcome.value.activeQuestions).toBe(0);
    expect(observedContentWire).toHaveLength(1);
    expect(observedNativeWire).toHaveLength(1);

    // A3: Verify CON-01 canonical round-trip on the emitted PageStateResponse wire message.
    const wireBytes = encodeContractMessage(outcome.value);
    const reDecoded = decodeContractMessage(wireBytes);
    expect(reDecoded.ok).toBe(true);
    if (reDecoded.ok) {
      expect(encodeContractMessage(reDecoded.value)).toEqual(wireBytes);
    }
  });

  it("B2 rejects messages whose self-declared origin differs from trusted sender or when trusted origin is absent @task-021 @REQ-SITE-CHOICE", async () => {
    let nativeCalls = 0;
    const countingTransport: NativeTransport = {
      send: (req) => {
        nativeCalls += 1;
        return Promise.resolve({
          kind: "ok",
          value: makeSiteStatusResponse(req.requestId),
          attempts: 1,
        });
      },
    };

    const bg = createBackgroundBridgeAdapter({
      transport: countingTransport,
      instanceId: "bg-b2",
      expectedExtensionId: "ext-unpolar",
    });

    const spoofedReply = await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-b2-spoof",
        type: "GetPageState",
        siteId: "fixture-loopback",
        origin: X_ORIGIN,
        pageSessionId: "sess-b2",
      },
      makeTrustedSender(LOOPBACK_ORIGIN, "/bridge-origin-mismatch"),
    );
    const spoofedErr = parseBridgeRejectionWire(spoofedReply);
    expect(spoofedErr?.code).toBe("origin_mismatch");
    expect(spoofedErr?.field).toBe("origin");
    expect(nativeCalls).toBe(0);

    // Mismatched siteId for trusted sender host fails closed before native (M1).
    const badSiteReply = await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-b2-bad-site",
        type: "GetPageState",
        siteId: "instagram",
        origin: X_ORIGIN,
        pageSessionId: "sess-b2",
      },
      makeTrustedSender(X_ORIGIN, "/home"),
    );
    const badSiteErr = parseBridgeRejectionWire(badSiteReply);
    expect(badSiteErr?.code).toBe("origin_mismatch");
    expect(badSiteErr?.field).toBe("siteId");
    expect(nativeCalls).toBe(0);

    // Missing trusted origin fails closed (never treated as pass).
    expect(extractTrustedSenderOrigin({}, "ext-unpolar")).toEqual({
      ok: false,
      error: createBridgeError("origin_unavailable", "origin"),
    });

    // Wrong extension sender ID fails closed.
    expect(
      extractTrustedSenderOrigin(makeTrustedSender(X_ORIGIN, "/home", "ext-other"), "ext-unpolar"),
    ).toEqual({
      ok: false,
      error: createBridgeError("untrusted_sender", "sender.id"),
    });

    // ItemBatch domain mismatch against trusted sender origin is also rejected before native.
    const relay = createBackgroundNativeRelay({
      transport: countingTransport,
      instanceId: "bg-b2-relay",
      expectedExtensionId: "ext-unpolar",
    });
    const batchOutcome = await relay.relayNativeRequest(
      makeSyntheticItemBatch("req-b2-batch"),
      makeTrustedSender(LOOPBACK_ORIGIN, "/feed"),
    );
    expect(batchOutcome.kind).toBe("rejected");
    if (batchOutcome.kind === "rejected") {
      expect(batchOutcome.error.code).toBe("origin_mismatch");
      expect(batchOutcome.saved).toBe(false);
    }
    expect(nativeCalls).toBe(0);
  });

  it("B3 A1 rejects malformed, over-bound, past-deadline, unknown-op, generic-envelope, and duplicate messages without double native effect @task-021 @REQ-INFORMED-CONSENT", async () => {
    let nativeEffects = 0;
    const countingTransport: NativeTransport = {
      send: (req: NativeRequestMessage) => {
        nativeEffects += 1;
        return Promise.resolve({
          kind: "ok",
          value: makeSiteStatusResponse(req.requestId, "x"),
          attempts: 1,
        });
      },
    };
    const sender = makeTrustedSender(X_ORIGIN, "/home");
    const bg = createBackgroundBridgeAdapter({
      transport: countingTransport,
      instanceId: "bg-b3",
      expectedExtensionId: "ext-unpolar",
      nowMs: () => 10_000,
    });
    const relay = createBackgroundNativeRelay({
      transport: countingTransport,
      instanceId: "bg-b3-relay",
      expectedExtensionId: "ext-unpolar",
      nowMs: () => 10_000,
    });

    // A1: Unknown operation outside typed R1 set.
    const unknownOp = parseBridgeRejectionWire(
      await bg.handleContentMessage(
        {
          schemaVersion: "1.0.0",
          requiredCapabilities: [],
          requestId: "req-a1",
          type: "ExecShell",
        },
        sender,
      ),
    );
    expect(unknownOp?.code).toBe("unsupported_operation");

    // A1: Generic command envelope rejected.
    const genericEnv = parseBridgeRejectionWire(
      await bg.handleContentMessage({ op: "invokeNative", args: ["rm"] }, sender),
    );
    expect(genericEnv?.code).toBe("forbidden_envelope");

    // B3: Malformed payload rejected.
    const malformed = parseBridgeRejectionWire(
      await bg.handleContentMessage("not-an-object", sender),
    );
    expect(malformed?.code).toBe("malformed_payload");

    // B3: Over-bound item text rejected.
    const overBound = await relay.relayNativeRequest(
      makeSyntheticItemBatch("req-b3-bound", 4000, "x".repeat(2500)),
      sender,
    );
    expect(overBound.kind).toBe("rejected");
    if (overBound.kind === "rejected") expect(overBound.error.code).toBe("bound_exceeded");

    // B3: Past-deadline rejected (both remainingMs == 0 and deadlineEpochMs <= nowMs).
    const zeroRem = await relay.relayNativeRequest(
      makeSyntheticItemBatch("req-b3-rem0", 0),
      sender,
    );
    expect(zeroRem.kind).toBe("rejected");
    if (zeroRem.kind === "rejected") expect(zeroRem.error.code).toBe("deadline_expired");

    const pastDeadline = parseBridgeRejectionWire(
      await bg.handleContentMessage(
        {
          schemaVersion: "1.0.0",
          requiredCapabilities: [],
          requestId: "req-b3-past",
          type: "GetPageState",
          siteId: "x",
          origin: X_ORIGIN,
          pageSessionId: "sess-1",
        },
        sender,
        { deadlineEpochMs: 9_999 },
      ),
    );
    expect(pastDeadline?.code).toBe("deadline_expired");
    expect(nativeEffects).toBe(0);

    // B3: Duplicate delivery executes native effect at most once.
    const validMsg = {
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId: "req-b3-dup",
      type: "GetPageState",
      siteId: "x",
      origin: X_ORIGIN,
      pageSessionId: "sess-1",
    };
    const first = await bg.handleContentMessage(validMsg, sender);
    expect(parseBridgeRejectionWire(first)).toBeNull();
    const second = parseBridgeRejectionWire(await bg.handleContentMessage(validMsg, sender));
    expect(second?.code).toBe("duplicate_request");
    expect(nativeEffects).toBe(1);
  });

  it("B4 handles timeout, cancellation, late reply, background restart, bounded retry ownership, and never turns no-reply into saved receipt @task-021 @REQ-EFFICIENCY", async () => {
    const lateReplies: string[] = [];
    let releaseSlowNative: ((val: unknown) => void) | undefined;

    const slowTransport = createSafariNativeTransport(undefined, {
      invokeNative: () =>
        new Promise<unknown>((resolve) => {
          releaseSlowNative = resolve;
        }),
    });
    const sender = makeTrustedSender(X_ORIGIN, "/home");
    const relay = createBackgroundNativeRelay({
      transport: slowTransport,
      instanceId: "bg-b4-timeout",
      expectedExtensionId: "ext-unpolar",
      onLateReply: (id) => {
        lateReplies.push(id);
      },
    });

    // Timeout + late reply on mutating SetFiltering: saved MUST be false, retries == 0.
    const timedOut = await relay.relayNativeRequest(makeSetFilteringRequest("req-b4-to"), sender, {
      timeoutMs: 20,
    });
    expect(timedOut.kind).toBe("timed_out");
    if (timedOut.kind === "timed_out") {
      expect(timedOut.error.code).toBe("timeout");
      expect(timedOut.saved).toBe(false);
      expect(timedOut.attempts).toBe(1);
    }

    // Deliver late reply after timeout: must be recorded as late and ignored.
    releaseSlowNative?.(
      encodeContractMessageObject({
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-b4-to",
        type: "SetFilteringResponse",
        committed: true,
        effectiveRevision: ZERO_REVISION,
        conflictReason: null,
      }),
    );
    await Promise.resolve();
    expect(lateReplies).toEqual(["req-b4-to"]);

    // Cancellation via AbortController.
    const abortCtrl = new AbortController();
    const cancelPromise = relay.relayNativeRequest(
      makeSetFilteringRequest("req-b4-cancel"),
      sender,
      {
        timeoutMs: 5000,
        signal: abortCtrl.signal,
      },
    );
    abortCtrl.abort();
    const cancelled = await cancelPromise;
    expect(cancelled.kind).toBe("cancelled");
    if (cancelled.kind === "cancelled") {
      expect(cancelled.error.code).toBe("cancelled");
      expect(cancelled.saved).toBe(false);
    }

    // Missing / null native reply must never become a saved receipt.
    const nullTransport = createSafariNativeTransport(undefined, {
      invokeNative: () => Promise.resolve(undefined),
    });
    const nullRelay = createBackgroundNativeRelay({
      transport: nullTransport,
      instanceId: "bg-b4-null",
      expectedExtensionId: "ext-unpolar",
    });
    const noReply = await nullRelay.relayNativeRequest(
      makeSetFilteringRequest("req-b4-null"),
      sender,
    );
    expect(noReply.kind).toBe("rejected");
    if (noReply.kind === "rejected") {
      expect(noReply.saved).toBe(false);
      expect(noReply.attempts).toBe(1);
    }

    // Background restart aborts in-flight call; content client retries within its bound (1 retry).
    const restartBg = createBackgroundBridgeAdapter({
      transport: slowTransport,
      instanceId: "bg-b4-restart-1",
      expectedExtensionId: "ext-unpolar",
    });
    const freshBg = createBackgroundBridgeAdapter({
      transport: {
        send: (req) =>
          Promise.resolve({
            kind: "ok",
            value: makeSiteStatusResponse(req.requestId, "x"),
            attempts: 1,
          }),
      },
      instanceId: "bg-b4-restart-2",
      expectedExtensionId: "ext-unpolar",
    });

    let callNum = 0;
    const contentClient = createContentBridgeClient({
      maxRestartRetries: 1,
      sendRuntimeMessage: (msg) => {
        callNum += 1;
        if (callNum === 1) {
          const p = restartBg.handleContentMessage(msg, sender, { timeoutMs: 5000 });
          restartBg.shutdownForRestart();
          return p;
        }
        return freshBg.handleContentMessage(msg, sender);
      },
    });
    const recovered = await contentClient.requestPageState({
      requestId: "req-b4-restart",
      siteId: "x",
      origin: X_ORIGIN,
      pageSessionId: "sess-restart",
    });
    expect(recovered.kind).toBe("ok");
    expect(recovered.attempts).toBe(2);

    // Removed or suppressed site omitted from native GetSiteStatusResponse.sites returns explicit
    // `{ kind: "inert", reason: "siteNotActive", effectiveRevision }` (ADR-0098, 082a).
    const emptySitesBg = createBackgroundBridgeAdapter({
      transport: {
        send: (req) =>
          Promise.resolve({
            kind: "ok",
            value: { ...makeSiteStatusResponse(req.requestId), sites: [] } as NativeResponseMessage,
            attempts: 1,
          }),
      },
      instanceId: "bg-l4",
      expectedExtensionId: "ext-unpolar",
    });
    const missingSiteReply = (await emptySitesBg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-l4-empty",
        type: "GetPageState",
        siteId: "x",
        origin: X_ORIGIN,
        pageSessionId: "sess-l4",
      },
      sender,
    )) as Readonly<Record<string, unknown>>;
    expect(missingSiteReply["kind"]).toBe("inert");
    expect(missingSiteReply["reason"]).toBe("siteNotActive");
    expect(missingSiteReply["siteId"]).toBe("x");

    // Retryable GetSiteStatus attempt 2 uses a fresh attempt requestId to avoid false dedup (L3).
    const retryIds: string[] = [];
    const retryBg = createBackgroundBridgeAdapter({
      transport: {
        send: (req) => {
          retryIds.push(req.requestId);
          if (retryIds.length === 1) {
            return Promise.resolve({
              kind: "rejected",
              error: createBridgeError("transport_unavailable", null, req.requestId, true),
              attempts: 1,
              saved: false,
            });
          }
          return Promise.resolve({
            kind: "ok",
            value: makeSiteStatusResponse(req.requestId, "x"),
            attempts: 1,
          });
        },
      },
      instanceId: "bg-l3",
      expectedExtensionId: "ext-unpolar",
    });
    const retriedReply = (await retryBg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-l3-retry",
        type: "GetPageState",
        siteId: "x",
        origin: X_ORIGIN,
        pageSessionId: "sess-l3",
      },
      sender,
    )) as Readonly<Record<string, unknown>>;
    expect(retryIds).toEqual(["req-l3-retry", "req-l3-retry-r1"]);
    expect(retriedReply["type"]).toBe("PageStateResponse");
    expect(retriedReply["requestId"]).toBe("req-l3-retry");

    // Exhausted retry budget stops at maxRestartRetries + 1 = 2 attempts with saved: false.
    let failCalls = 0;
    const boundedClient = createContentBridgeClient({
      maxRestartRetries: 1,
      sendRuntimeMessage: () => {
        failCalls += 1;
        return Promise.reject(new Error("background unloaded"));
      },
    });
    const exhausted = await boundedClient.requestPageState({
      requestId: "req-b4-exhaust",
      siteId: "x",
      origin: X_ORIGIN,
      pageSessionId: "sess-exhaust",
    });
    expect(exhausted.kind).toBe("restarted");
    if (exhausted.kind === "restarted") expect(exhausted.saved).toBe(false);
    expect(exhausted.attempts).toBe(2);
    expect(failCalls).toBe(2);
  });

  it("B5 emits privacy-safe errors containing zero text from synthetic messages @task-021 @REQ-NO-COLLECTION", async () => {
    const sender = makeTrustedSender(X_ORIGIN, "/home");
    const transport: NativeTransport = {
      send: (req) =>
        Promise.resolve({ kind: "ok", value: makeSiteStatusResponse(req.requestId), attempts: 1 }),
    };
    const relay = createBackgroundNativeRelay({
      transport,
      instanceId: "bg-b5",
      expectedExtensionId: "ext-unpolar",
    });

    const overBound = await relay.relayNativeRequest(
      makeSyntheticItemBatch("req-b5-1", 4000, `${SYNTHETIC_SECRET_TEXT}${"z".repeat(2500)}`),
      sender,
    );
    expect(overBound.kind).toBe("rejected");
    if (overBound.kind === "rejected") {
      const serialized = JSON.stringify(overBound.error) + formatBridgeError(overBound.error);
      expect(serialized).not.toContain(SYNTHETIC_SECRET_TEXT);
      expect(serialized).not.toContain("zzzz");
    }

    const bg = createBackgroundBridgeAdapter({
      transport,
      instanceId: "bg-b5-bg",
      expectedExtensionId: "ext-unpolar",
    });
    const badOpReply = await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-b5-op",
        type: SYNTHETIC_SECRET_TEXT,
      },
      sender,
    );
    const err = parseBridgeRejectionWire(badOpReply);
    expect(err).not.toBeNull();
    const out = JSON.stringify(badOpReply) + (err !== null ? formatBridgeError(err) : "");
    expect(out).not.toContain(SYNTHETIC_SECRET_TEXT);

    // Unknown JSON key containing synthetic message text must never leak via error.field (H1/B5).
    const unknownKeyReply = await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-b5-key",
        type: "GetPageState",
        siteId: "x",
        origin: X_ORIGIN,
        pageSessionId: "sess-b5",
        [SYNTHETIC_SECRET_TEXT]: "x",
      },
      sender,
    );
    const unknownKeyErr = parseBridgeRejectionWire(unknownKeyReply);
    expect(unknownKeyErr?.code).toBe("malformed_payload");
    expect(unknownKeyErr?.field).toBe("root");
    const unknownKeyOut =
      JSON.stringify(unknownKeyReply) +
      (unknownKeyErr !== null ? formatBridgeError(unknownKeyErr) : "");
    expect(unknownKeyOut).not.toContain(SYNTHETIC_SECRET_TEXT);
  });

  it("runs isolated Debug fixture bridge probe only on loopback probe routes without reading page DOM @task-021 @REQ-SITE-CHOICE", async () => {
    const appended: { id?: string; text?: string }[] = [];
    const doc = {
      body: {
        setAttribute: () => undefined,
        appendChild: (node: unknown) => {
          appended.push(node as { id?: string; text?: string });
          return node;
        },
      },
      documentElement: null,
      createElement: () => {
        const rec: { id?: string; text?: string } = {};
        return {
          setAttribute: (k: string, v: string) => {
            if (k === "id") rec.id = v;
          },
          appendChild: (child: unknown) => {
            rec.text = (child as { text: string }).text;
            return child;
          },
          get id() {
            return rec.id;
          },
          get text() {
            return rec.text;
          },
        };
      },
      createTextNode: (data: string) => ({ text: data }),
    };

    const transport = createSafariNativeTransport(undefined, {
      invokeNative: (_app, raw) =>
        Promise.resolve(
          encodeContractMessageObject(
            makeSiteStatusResponse(String((raw as Record<string, unknown>)["requestId"])),
          ),
        ),
    });
    const bg = createBackgroundBridgeAdapter({ transport, instanceId: "bg-probe" });

    const okMarker = await runFixtureBridgeProbeIfApplicable(
      {
        protocol: "http:",
        hostname: "127.0.0.1",
        port: "41973",
        pathname: "/bridge-probe",
        origin: LOOPBACK_ORIGIN,
      },
      doc,
      {
        runtime: {
          sendMessage: (m) =>
            bg.handleContentMessage(m, makeTrustedSender(LOOPBACK_ORIGIN, "/bridge-probe")),
        },
      },
    );
    expect(okMarker).toBe("unpolar-bridge-ok:req-safari-b1-1:paused.agreementMissing");
    expect(appended[0]?.id).toBe(BRIDGE_PROBE_MARKER_ID);

    const mismatchMarker = await runFixtureBridgeProbeIfApplicable(
      {
        protocol: "http:",
        hostname: "127.0.0.1",
        port: "41973",
        pathname: "/bridge-origin-mismatch",
        origin: LOOPBACK_ORIGIN,
      },
      doc,
      {
        runtime: {
          sendMessage: (m) =>
            bg.handleContentMessage(
              m,
              makeTrustedSender(LOOPBACK_ORIGIN, "/bridge-origin-mismatch"),
            ),
        },
      },
    );
    expect(mismatchMarker).toBe("unpolar-bridge-rejected:req-safari-b2-1:origin_mismatch");
  });
});
