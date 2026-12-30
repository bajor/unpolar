import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import * as fc from "fast-check";
import { describe, expect, it } from "vitest";

import {
  CONSENT_STATUSES,
  FIXTURE_CONTRACT_LIMITS,
  FORBIDDEN_R2_FIELDS,
  GENERIC_ENVELOPE_FIELDS,
  R1_MESSAGE_FIELD_REGISTRY,
  type ContractLimitSpec,
  type NativeRequestMessage,
  createDecisionWaitSettingsDTO,
  createEffectiveStateRevision,
  decodeContractMessage,
  decodeControlNativeResponseObject,
  decodeExtensionMessageObject,
  decodeInboundExtensionMessageObject,
  decodeModelTuple,
  decodeNativeRequestObject,
  decodeNativeResponseObject,
  decodePageStateResponseObject,
  decodePreviewQuestionDTO,
  decodeSiteStateChangedObject,
  encodeCanonicalJsonString,
  encodeContractMessage,
  encodeContractMessageObject,
  encodeModelTuple,
  encodePreviewQuestionDTO,
  encodeStrictUtf8,
  isOlderRevision,
  nativeRequestBypassesSerialExecutor,
  nextEffectiveStateRevisionAfterReset,
  parseStrictJsonUtf8,
  resolveContractLimits,
  revisionsEqual,
  siteStatusPrecedenceRank,
  validateOrigin,
  validateThreshold,
} from "../src/index.js";

interface ValidFixtureEntry {
  readonly name: string;
  readonly path: string;
  readonly kind: string;
}

interface InvalidFixtureEntry {
  readonly name: string;
  readonly path: string;
  readonly expectedError: string;
}

interface FixtureManifest {
  readonly valid: readonly ValidFixtureEntry[];
  readonly invalid: readonly InvalidFixtureEntry[];
}

function propertyNumRuns(): number {
  return process.env["PROP_BUDGET"] === "nightly" ? 1000 : 100;
}

const TEST_DIR = dirname(fileURLToPath(import.meta.url));
const FIXTURES_DIR = resolve(TEST_DIR, "../../fixtures");

function loadManifest(): FixtureManifest {
  const raw = readFileSync(resolve(FIXTURES_DIR, "manifest.json"), "utf8");
  return JSON.parse(raw) as FixtureManifest;
}

function readFixtureBytes(relPath: string): Uint8Array {
  return new Uint8Array(readFileSync(resolve(FIXTURES_DIR, relPath)));
}

describe("020 R1 message contracts CON-01 @task-020", () => {
  it("B1 every golden fixture decodes and re-encodes to exact canonical bytes @REQ-EFFICIENCY", () => {
    const manifest = loadManifest();
    expect(manifest.valid.length).toBeGreaterThan(0);

    for (const entry of manifest.valid) {
      const rawBytes = readFixtureBytes(entry.path);
      if (entry.kind === "message") {
        const decoded = decodeContractMessage(rawBytes);
        expect(decoded.ok, `Expected valid fixture '${entry.name}' to decode`).toBe(true);
        if (!decoded.ok) continue;
        expect(encodeContractMessage(decoded.value)).toEqual(rawBytes);
      } else if (entry.kind === "previewQuestion") {
        const decoded = decodePreviewQuestionDTO(rawBytes);
        expect(decoded.ok, `Expected valid DTO '${entry.name}' to decode`).toBe(true);
        if (!decoded.ok) continue;
        expect(encodePreviewQuestionDTO(decoded.value)).toEqual(rawBytes);
      } else if (entry.kind === "modelTuple") {
        const decoded = decodeModelTuple(rawBytes);
        expect(decoded.ok, `Expected valid DTO '${entry.name}' to decode`).toBe(true);
        if (!decoded.ok) continue;
        expect(encodeModelTuple(decoded.value)).toEqual(rawBytes);
      } else {
        throw new Error(`Unexpected fixture kind '${entry.kind}'`);
      }
    }
  });

  it("B2 renamed fixture field is rejected as incompatible @REQ-SITE-CHOICE", () => {
    const original = readFileSync(resolve(FIXTURES_DIR, "valid/set_filtering.json"), "utf8");
    const mutated = original.replace('"enabled":', '"enabledFlag":');
    expect(mutated).not.toBe(original);

    const decoded = decodeContractMessage(encodeStrictUtf8(mutated));
    expect(decoded.ok).toBe(false);
    if (!decoded.ok) {
      expect(["unknown_field", "missing_field"]).toContain(decoded.error.code);
    }
  });

  it("B3 B4 A1 A2 invalid fixtures fail with exact explicit rejection codes @REQ-INFORMED-CONSENT", () => {
    const manifest = loadManifest();
    expect(manifest.invalid.length).toBeGreaterThan(0);

    for (const entry of manifest.invalid) {
      const rawBytes = readFixtureBytes(entry.path);
      const decoded = decodeContractMessage(rawBytes);
      expect(decoded.ok, `Expected invalid fixture '${entry.name}' to fail`).toBe(false);
      if (!decoded.ok) {
        expect(decoded.error.code, `Mismatch for fixture '${entry.name}'`).toBe(
          entry.expectedError,
        );
      }
    }
  });

  it("B5 fixture-only limits fail release build resolution naming the limit @REQ-EFFICIENCY", () => {
    expect(resolveContractLimits("debug").ok).toBe(true);
    expect(resolveContractLimits("test").ok).toBe(true);

    const releaseRes = resolveContractLimits("release");
    expect(releaseRes.ok).toBe(false);
    if (!releaseRes.ok) {
      expect(releaseRes.error.code).toBe("fixture_only_limit_in_release");
      expect(releaseRes.error.field).toBe("ios_sync_warmup_cap_ms");
      expect(releaseRes.error.detail).toContain("ios_sync_warmup_cap_ms");
    }

    const measuredOverrides: Record<string, ContractLimitSpec> = {
      ios_sync_warmup_cap_ms: {
        name: "ios_sync_warmup_cap_ms",
        value: 3000,
        qualification: { kind: "measured", source: "test-override" },
      },
      max_native_control_payload_bytes: {
        name: "max_native_control_payload_bytes",
        value: 16384,
        qualification: { kind: "measured", source: "test-override" },
      },
      reveal_lru_max_entries: {
        name: "reveal_lru_max_entries",
        value: 512,
        qualification: { kind: "measured", source: "test-override" },
      },
    };
    const resolved = resolveContractLimits("release", measuredOverrides);
    expect(resolved.ok).toBe(true);
    if (resolved.ok) {
      expect(resolved.value.iosSyncWarmupCapMs).toBe(3000);
    }
  });

  it("A1 A3 single contract field registry excludes all R2 fields and covers all valid fixtures", () => {
    for (const [msgType, fields] of Object.entries(R1_MESSAGE_FIELD_REGISTRY)) {
      for (const field of fields) {
        expect(FORBIDDEN_R2_FIELDS.has(field), `${msgType}.${field} is forbidden`).toBe(false);
        expect(GENERIC_ENVELOPE_FIELDS.has(field), `${msgType}.${field} is generic`).toBe(false);
      }
    }

    const manifest = loadManifest();
    const covered = new Set<string>();
    for (const entry of manifest.valid) {
      if (entry.kind !== "message") continue;
      const parsed = parseStrictJsonUtf8(readFixtureBytes(entry.path));
      expect(parsed.ok).toBe(true);
      if (parsed.ok && parsed.value.kind === "object") {
        const typeVal = parsed.value.value["type"];
        if (typeVal?.kind === "string") {
          covered.add(typeVal.value);
        }
      }
    }
    expect(Array.from(covered).sort()).toEqual(Object.keys(R1_MESSAGE_FIELD_REGISTRY).sort());
  });

  it("R1 control bypass, SiteStatus ordering, and 5-field monotonic revision @REQ-REVEAL-PRECEDENCE @REQ-USER-FILTERS", async () => {
    expect(siteStatusPrecedenceRank({ kind: "off" })).toBeLessThan(
      siteStatusPrecedenceRank({ kind: "modelUnavailable", reason: "memory" }),
    );
    expect(siteStatusPrecedenceRank({ kind: "paused", reason: "locked" })).toBeLessThan(
      siteStatusPrecedenceRank({ kind: "off" }),
    );

    const controlFixtures = [
      "valid/supersede.json",
      "valid/get_site_status.json",
      "valid/set_site_filtering.json",
      "valid/set_filtering.json",
      "valid/mark_seen.json",
    ];
    for (const path of controlFixtures) {
      const decoded = decodeContractMessage(readFixtureBytes(path));
      expect(decoded.ok).toBe(true);
      if (decoded.ok) {
        expect(nativeRequestBypassesSerialExecutor(decoded.value as NativeRequestMessage)).toBe(
          true,
        );
      }
    }

    const warmupDecoded = decodeContractMessage(readFixtureBytes("valid/warmup_ios.json"));
    expect(warmupDecoded.ok).toBe(true);
    if (warmupDecoded.ok) {
      expect(nativeRequestBypassesSerialExecutor(warmupDecoded.value as NativeRequestMessage)).toBe(
        false,
      );
    }

    await fc.assert(
      fc.property(
        fc.integer({ min: 0, max: 1000 }),
        fc.integer({ min: 0, max: 1000 }),
        fc.integer({ min: 0, max: 1000 }),
        fc.integer({ min: 0, max: 1000 }),
        fc.integer({ min: 0, max: 1000 }),
        fc.integer({ min: 0, max: 1000 }),
        (
          preferencesRevision,
          consentRevision,
          filterRevision,
          decisionSettingsRevision,
          modelGeneration,
          importedSiteRevision,
        ) => {
          const rev = createEffectiveStateRevision({
            preferencesRevision,
            consentRevision,
            filterRevision,
            decisionSettingsRevision,
            modelGeneration,
            importedSiteRevision,
          });
          expect(rev.ok).toBe(true);
          if (!rev.ok) return;
          const next = nextEffectiveStateRevisionAfterReset(rev.value);
          expect(next.ok).toBe(true);
          if (!next.ok) return;
          expect(next.value.preferencesRevision).toBe(preferencesRevision + 1);
          expect(next.value.consentRevision).toBe(consentRevision + 1);
          expect(next.value.filterRevision).toBe(filterRevision + 1);
          expect(next.value.decisionSettingsRevision).toBe(decisionSettingsRevision + 1);
          expect(next.value.modelGeneration).toBe(modelGeneration + 1);
          expect(next.value.importedSiteRevision).toBe(importedSiteRevision + 1);
        },
      ),
      { numRuns: propertyNumRuns() },
    );

    await fc.assert(
      fc.property(fc.integer({ min: 1, max: 19 }), (twentieths) => {
        const res = validateThreshold(twentieths / 20);
        expect(res.ok).toBe(true);
        if (res.ok) {
          expect(Math.round(res.value * 20)).toBe(twentieths);
        }
      }),
      { numRuns: propertyNumRuns() },
    );
  });

  it("enforces canonical float parity, hostile flat JSON bounds, safe integers, and strict origins", () => {
    expect(encodeCanonicalJsonString({ kind: "double", value: 0.00001 })).toBe("0.00001");
    expect(encodeCanonicalJsonString({ kind: "double", value: 0.000001 })).toBe("0.000001");
    expect(encodeCanonicalJsonString({ kind: "double", value: 1e-7 })).toBe("1e-7");
    expect(encodeCanonicalJsonString({ kind: "double", value: 0.0000005 })).toBe("5e-7");
    expect(encodeCanonicalJsonString({ kind: "double", value: 1.0 })).toBe("1");
    expect(encodeCanonicalJsonString({ kind: "double", value: -0.0 })).toBe("0");
    expect(encodeCanonicalJsonString({ kind: "double", value: 9_007_199_254_740_992 })).toBe(
      "9007199254740992",
    );
    expect(encodeCanonicalJsonString({ kind: "double", value: Number.NaN })).toBe("null");

    const hostile = encodeStrictUtf8(`[${Array.from({ length: 8000 }, () => "0").join(",")}]`);
    const nestedRow = `[${Array.from({ length: 100 }, () => "0").join(",")}]`;
    const nestedHostile = encodeStrictUtf8(
      `[${Array.from({ length: 60 }, () => nestedRow).join(",")}]`,
    );
    for (const payload of [hostile, nestedHostile]) {
      const hostileRes = parseStrictJsonUtf8(payload);
      expect(hostileRes.ok).toBe(false);
      if (!hostileRes.ok) {
        expect(hostileRes.error.code).toBe("malformed_json");
      }
    }

    for (const badType of ["toString", "constructor", "__proto__"]) {
      const res = decodeContractMessage(
        encodeStrictUtf8(
          JSON.stringify({ schemaVersion: "1.0.0", requiredCapabilities: [], type: badType }),
        ),
      );
      expect(res.ok).toBe(false);
      if (!res.ok) {
        expect(res.error.code).toBe("invalid_enum");
      }
    }

    const digest = "a".repeat(64);
    const maxMacOSBatch = encodeStrictUtf8(
      JSON.stringify({
        schemaVersion: "1.0.0",
        requiredCapabilities: ["r1.inference.core"],
        type: "ItemBatchResponse",
        requestId: "req-max",
        token: { instanceId: "bg-1", counter: 1 },
        effectiveRevision: {
          preferencesRevision: 1,
          consentRevision: 1,
          filterRevision: 1,
          decisionSettingsRevision: 1,
          modelGeneration: 1,
          importedSiteRevision: 0,
        },
        results: Array.from({ length: 8 }, (_, idx) => ({
          itemId: `post-${String(idx + 1)}`,
          sightingId: `sight-${String(idx + 1)}`,
          contentRevision: 1,
          decision: {
            kind: "visible",
            observations: Array.from({ length: 9 }, () => ({
              kind: "answered",
              probabilities: [0.1, 0.2, 0.3, 0.2, 0.2],
              questionDigest: digest,
              modelTupleSha256: digest,
            })),
          },
        })),
        stateTransition: null,
      }),
    );
    const maxBatchDecoded = decodeContractMessage(maxMacOSBatch);
    expect(maxBatchDecoded.ok).toBe(true);

    const unsafeRev = createEffectiveStateRevision({
      preferencesRevision: 9_007_199_254_740_992,
      consentRevision: 0,
      filterRevision: 0,
      decisionSettingsRevision: 0,
      modelGeneration: 0,
      importedSiteRevision: 0,
    });
    expect(unsafeRev.ok).toBe(false);

    expect(validateOrigin("https://x.com").ok).toBe(true);
    expect(validateOrigin("https://x.com:8443").ok).toBe(true);
    expect(validateOrigin("http://127.0.0.1:4173").ok).toBe(true);
    for (const badOrigin of [
      "http://127.0.0.1.evil.example",
      "https://x.com/path",
      "https://x.com?q=1",
      "https://user@x.com",
      "https://x.com:0",
      "https://x.com:70000",
    ]) {
      expect(validateOrigin(badOrigin).ok).toBe(false);
    }
  });

  it("object codecs match CON-01 fixtures and FIXTURE_CONTRACT_LIMITS matches resolveContractLimits @task-021", () => {
    const resolvedTest = resolveContractLimits("test");
    expect(resolvedTest.ok).toBe(true);
    if (resolvedTest.ok) {
      expect(FIXTURE_CONTRACT_LIMITS).toEqual(resolvedTest.value);
    }

    const manifest = loadManifest();
    for (const entry of manifest.valid) {
      if (entry.kind !== "message") continue;
      const rawBytes = readFixtureBytes(entry.path);
      const byteDecoded = decodeContractMessage(rawBytes);
      expect(byteDecoded.ok).toBe(true);
      if (!byteDecoded.ok) continue;

      const wireObj = encodeContractMessageObject(byteDecoded.value);
      const extRes = decodeExtensionMessageObject(wireObj);
      const reqRes = decodeNativeRequestObject(wireObj);
      const respRes = decodeNativeResponseObject(wireObj);
      const matched = [extRes, reqRes, respRes].filter((r) => r.ok);
      expect(matched).toHaveLength(1);
      if (matched[0]?.ok) {
        expect(encodeContractMessage(matched[0].value)).toEqual(rawBytes);
      }
      if (byteDecoded.value.type === "PageStateResponse") {
        const psRes = decodePageStateResponseObject(wireObj);
        expect(psRes.ok).toBe(true);
        if (psRes.ok) {
          expect(encodeContractMessage(psRes.value)).toEqual(rawBytes);
        }
      }
    }
  });

  it("tree-shakable inbound extension and control response codecs match CON-01 fixtures @task-039", () => {
    const manifest = loadManifest();
    for (const entry of manifest.valid) {
      if (entry.kind !== "message") continue;
      const rawBytes = readFixtureBytes(entry.path);
      const byteDecoded = decodeContractMessage(rawBytes);
      expect(byteDecoded.ok).toBe(true);
      if (!byteDecoded.ok) continue;
      const wireObj = encodeContractMessageObject(byteDecoded.value);
      if (
        byteDecoded.value.type === "GetPageState" ||
        byteDecoded.value.type === "ReportPluginHealth" ||
        byteDecoded.value.type === "RevealItem" ||
        byteDecoded.value.type === "GetRevealedItems"
      ) {
        const inboundRes = decodeInboundExtensionMessageObject(wireObj);
        expect(inboundRes.ok).toBe(true);
        if (inboundRes.ok) {
          expect(encodeContractMessage(inboundRes.value)).toEqual(rawBytes);
        }
      }
      if (
        byteDecoded.value.type === "GetSiteStatusResponse" ||
        byteDecoded.value.type === "SetFilteringResponse" ||
        byteDecoded.value.type === "MarkSeenAck"
      ) {
        const ctrlRes = decodeControlNativeResponseObject(wireObj);
        expect(ctrlRes.ok).toBe(true);
        if (ctrlRes.ok) {
          expect(encodeContractMessage(ctrlRes.value)).toEqual(rawBytes);
        }
        const polluted = { ...(wireObj as Record<string, unknown>), unexpectedExtraKey: 1 };
        expect(decodeControlNativeResponseObject(polluted).ok).toBe(false);
      }
      if (byteDecoded.value.type === "SiteStateChanged") {
        const scRes = decodeSiteStateChangedObject(wireObj);
        expect(scRes.ok).toBe(true);
        if (scRes.ok) {
          expect(encodeContractMessage(scRes.value)).toEqual(rawBytes);
        }
        const polluted = { ...(wireObj as Record<string, unknown>), unexpectedExtraKey: 1 };
        expect(decodeSiteStateChangedObject(polluted).ok).toBe(false);
      }
      if (
        byteDecoded.value.type === "GetPageState" ||
        byteDecoded.value.type === "ReportPluginHealth" ||
        byteDecoded.value.type === "ItemBatch" ||
        byteDecoded.value.type === "CheckPageState"
      ) {
        const polluted = { ...(wireObj as Record<string, unknown>), unexpectedExtraKey: 1 };
        expect(decodeInboundExtensionMessageObject(polluted).ok).toBe(false);
      }
    }
  });

  it("CON-01 consent statuses missing, current, outdated agree across fixtures @task-032 @REQ-INFORMED-CONSENT", () => {
    expect([...CONSENT_STATUSES]).toEqual(["missing", "current", "outdated"]);
    const expected: ReadonlyArray<readonly [string, (typeof CONSENT_STATUSES)[number]]> = [
      ["valid/get_site_status_paused_variants.json", "missing"],
      ["valid/get_site_status_response.json", "current"],
      ["valid/get_site_status_consent_outdated.json", "outdated"],
    ];
    for (const [relPath, expectedStatus] of expected) {
      const rawBytes = readFixtureBytes(relPath);
      const decoded = decodeContractMessage(rawBytes);
      expect(decoded.ok).toBe(true);
      if (!decoded.ok) continue;
      expect(decoded.value.type).toBe("GetSiteStatusResponse");
      if (decoded.value.type === "GetSiteStatusResponse") {
        expect(decoded.value.consentStatus).toBe(expectedStatus);
      }
      expect(encodeContractMessage(decoded.value)).toEqual(rawBytes);
    }
  });

  // @entry-shared-contracts-20261229-01 @entry-shared-contracts-20261230-03
  it("CON-01 decodeSiteStateChangedObject enforces invariants and 5-field revision ordering @task-042 @REQ-SITE-CHOICE", () => {
    for (const fixturePath of [
      "valid/site_state_changed_stop.json",
      "valid/site_state_changed_reevaluate.json",
    ]) {
      const rawBytes = readFixtureBytes(fixturePath);
      const wire = JSON.parse(new TextDecoder().decode(rawBytes)) as Record<string, unknown>;
      const decoded = decodeSiteStateChangedObject(wire);
      expect(decoded.ok).toBe(true);
      if (decoded.ok) {
        expect(encodeContractMessage(decoded.value)).toEqual(rawBytes);
      }
      const polluted = { ...wire, unexpectedExtraKey: 1 };
      expect(decodeSiteStateChangedObject(polluted).ok).toBe(false);
    }

    const stopRaw = readFixtureBytes("valid/site_state_changed_stop.json");
    const stopWire = JSON.parse(new TextDecoder().decode(stopRaw)) as Record<string, unknown>;
    const badInvariant = { ...stopWire, reSubmitVisibleItems: true };
    expect(decodeSiteStateChangedObject(badInvariant).ok).toBe(false);

    // Multi-error parity: plain-object and byte-level decoders report identical first error code & field.
    const multiBadSite = { ...stopWire, siteId: "INVALID SITE!", status: { kind: "bogus" } };
    const plainSiteErr = decodeSiteStateChangedObject(multiBadSite);
    const byteSiteErr = decodeContractMessage(encodeStrictUtf8(JSON.stringify(multiBadSite)));
    expect(plainSiteErr.ok).toBe(false);
    expect(byteSiteErr.ok).toBe(false);
    if (!plainSiteErr.ok && !byteSiteErr.ok) {
      expect(plainSiteErr.error.code).toBe(byteSiteErr.error.code);
      expect(plainSiteErr.error.field).toBe(byteSiteErr.error.field);
    }
    const multiBadOrder = { ...stopWire, transition: "bogus", waitSettings: { bad: 1 } };
    const plainOrderErr = decodeSiteStateChangedObject(multiBadOrder);
    const byteOrderErr = decodeContractMessage(encodeStrictUtf8(JSON.stringify(multiBadOrder)));
    expect(plainOrderErr.ok).toBe(false);
    expect(byteOrderErr.ok).toBe(false);
    if (!plainOrderErr.ok && !byteOrderErr.ok) {
      expect(plainOrderErr.error.code).toBe(byteOrderErr.error.code);
      expect(plainOrderErr.error.field).toBe(byteOrderErr.error.field);
    }

    const rev1 = {
      preferencesRevision: 1,
      consentRevision: 1,
      filterRevision: 1,
      decisionSettingsRevision: 1,
      modelGeneration: 1,
      importedSiteRevision: 1,
    };
    const rev2 = { ...rev1, preferencesRevision: 2 };
    expect(revisionsEqual(rev1, { ...rev1 })).toBe(true);
    expect(revisionsEqual(rev1, rev2)).toBe(false);
    expect(isOlderRevision(rev1, rev2)).toBe(true);
    expect(isOlderRevision(rev2, rev1)).toBe(false);
  });

  // @entry-shared-contracts-20261230-02
  it("A2 040a v2 waitSettings bounds, below<=20, remainingMs<=60000, prefetch delta, and new UndecidedReason cases @task-040a @REQ-AGENCY @REQ-EFFICIENCY", () => {
    const validMin = createDecisionWaitSettingsDTO({
      timeoutMs: 1000,
      lateDecisionAction: "dimWhenReady",
      windowItems: 0,
      lookaheadItems: 0,
      maxVisibleItems: 1,
      classificationCapPerMinute: 10,
      cacheEntries: 0,
    });
    expect(validMin.ok).toBe(true);

    const validNonMultipleCache = createDecisionWaitSettingsDTO({
      timeoutMs: 60000,
      lateDecisionAction: "keepVisibleCacheOnly",
      windowItems: 20,
      lookaheadItems: 10,
      maxVisibleItems: 16,
      classificationCapPerMinute: 120,
      cacheEntries: 150,
    });
    expect(validNonMultipleCache.ok).toBe(true);

    const invalidCases: readonly Record<string, unknown>[] = [
      {
        timeoutMs: 0,
        lateDecisionAction: "keepVisibleCacheOnly",
        windowItems: 10,
        lookaheadItems: 3,
        maxVisibleItems: 16,
        classificationCapPerMinute: 60,
        cacheEntries: 2000,
      },
      {
        timeoutMs: 5500,
        lateDecisionAction: "keepVisibleCacheOnly",
        windowItems: 10,
        lookaheadItems: 3,
        maxVisibleItems: 16,
        classificationCapPerMinute: 60,
        cacheEntries: 2000,
      },
      {
        timeoutMs: 5000,
        lateDecisionAction: "keepVisibleCacheOnly",
        windowItems: 2,
        lookaheadItems: 3,
        maxVisibleItems: 16,
        classificationCapPerMinute: 60,
        cacheEntries: 2000,
      },
      {
        timeoutMs: 5000,
        lateDecisionAction: "keepVisibleCacheOnly",
        windowItems: 21,
        lookaheadItems: 3,
        maxVisibleItems: 16,
        classificationCapPerMinute: 60,
        cacheEntries: 2000,
      },
      {
        timeoutMs: 5000,
        lateDecisionAction: "keepVisibleCacheOnly",
        windowItems: 10,
        lookaheadItems: 3,
        maxVisibleItems: 0,
        classificationCapPerMinute: 60,
        cacheEntries: 2000,
      },
      {
        timeoutMs: 5000,
        lateDecisionAction: "keepVisibleCacheOnly",
        windowItems: 10,
        lookaheadItems: 3,
        maxVisibleItems: 16,
        classificationCapPerMinute: 62,
        cacheEntries: 2000,
      },
      {
        timeoutMs: 5000,
        lateDecisionAction: "keepVisibleCacheOnly",
        windowItems: 10,
        lookaheadItems: 3,
        maxVisibleItems: 16,
        classificationCapPerMinute: 60,
        cacheEntries: 10001,
      },
      {
        timeoutMs: 5000,
        lateDecisionAction: "bogusAction",
        windowItems: 10,
        lookaheadItems: 3,
        maxVisibleItems: 16,
        classificationCapPerMinute: 60,
        cacheEntries: 2000,
      },
    ];
    for (const candidate of invalidCases) {
      expect(
        createDecisionWaitSettingsDTO(
          candidate as unknown as Parameters<typeof createDecisionWaitSettingsDTO>[0],
        ).ok,
      ).toBe(false);
    }

    // Golden v2 fixtures decode and re-encode canonically
    for (const relPath of [
      "valid/get_site_status_response_v2_custom.json",
      "valid/item_batch_v2_bounds.json",
      "valid/item_batch_response_v2_reasons.json",
      "valid/window_update_prefetch_delta.json",
    ]) {
      const raw = readFixtureBytes(relPath);
      const decoded = decodeContractMessage(raw);
      expect(decoded.ok, `Expected ${relPath} to decode`).toBe(true);
      if (decoded.ok) {
        expect(encodeContractMessage(decoded.value)).toEqual(raw);
      }
    }

    // Negative prefetchedEnteredViewportDelta, below.length == 21, and remainingMs == 60001 fail closed
    const winRaw = JSON.parse(
      readFileSync(resolve(FIXTURES_DIR, "valid/window_update_prefetch_delta.json"), "utf8"),
    ) as Record<string, unknown>;
    expect(
      decodeContractMessage(
        encodeStrictUtf8(JSON.stringify({ ...winRaw, prefetchedEnteredViewportDelta: -1 })),
      ).ok,
    ).toBe(false);
    const batchRaw = JSON.parse(
      readFileSync(resolve(FIXTURES_DIR, "valid/item_batch_v2_bounds.json"), "utf8"),
    ) as Record<string, unknown>;
    const badBelow = Array.from({ length: 21 }, (_, i) => `below-${String(i + 1)}`);
    const winObj = batchRaw["window"] as Record<string, unknown>;
    expect(
      decodeContractMessage(
        encodeStrictUtf8(
          JSON.stringify({ ...batchRaw, ["window"]: { ...winObj, below: badBelow } }),
        ),
      ).ok,
    ).toBe(false);
    const itemsArr = batchRaw["items"] as readonly Record<string, unknown>[];
    expect(
      decodeContractMessage(
        encodeStrictUtf8(
          JSON.stringify({
            ...batchRaw,
            items: [{ ...itemsArr[0], remainingMs: 60001 }],
          }),
        ),
      ).ok,
    ).toBe(false);
  });
});
