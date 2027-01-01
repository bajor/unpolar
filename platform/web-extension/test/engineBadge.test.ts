import { describe, expect, it } from "vitest";
import type { NativeResponseMessage } from "@unpolar/shared-contracts";
import { computeToolbarBadgeText } from "../src/background/statusPresentation.js";

type SiteStatusReply = Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>;

function makeReply(
  overrides: Partial<SiteStatusReply> & Pick<SiteStatusReply, "sites">,
): SiteStatusReply {
  return {
    schemaVersion: "1.0.0",
    requiredCapabilities: [],
    requestId: "req-072a-badge",
    type: "GetSiteStatusResponse",
    effectiveRevision: {
      preferencesRevision: 0,
      consentRevision: 1,
      filterRevision: 0,
      decisionSettingsRevision: 0,
      modelGeneration: 0,
      importedSiteRevision: 0,
    },
    consentStatus: "current",
    globalFilteringEnabled: true,
    modelReadiness: { kind: "ready" },
    waitSettings: {
      timeoutMs: 5000,
      lateDecisionAction: "keepVisibleCacheOnly",
      windowItems: 10,
      lookaheadItems: 3,
      maxVisibleItems: 8,
      classificationCapPerMinute: 30,
      cacheEntries: 500,
    },
    importedSites: [],
    ...overrides,
  };
}

describe("Task 072a toolbar badge presentation (@task-072a @REQ-LOCAL-INFERENCE @entry-platform-web-extension-20270101-01)", () => {
  it("B3 sets '!' for agreementMissing and needsPreparation, clears on current+ready, and suppresses '!' on Paused(locked) @task-072a @REQ-LOCAL-INFERENCE @entry-platform-web-extension-20270101-01", () => {
    const agreementMissing = makeReply({
      consentStatus: "missing",
      modelReadiness: { kind: "ready" },
      sites: [
        {
          siteId: "x",
          status: { kind: "paused", reason: "agreementMissing" },
          activeQuestions: 0,
          isNew: false,
        },
      ],
    });
    expect(computeToolbarBadgeText(agreementMissing)).toBe("!");

    const needsPrep = makeReply({
      consentStatus: "current",
      modelReadiness: { kind: "needsPreparation" },
      sites: [
        {
          siteId: "x",
          status: { kind: "paused", reason: "needsPreparation" },
          activeQuestions: 0,
          isNew: false,
        },
      ],
    });
    expect(computeToolbarBadgeText(needsPrep)).toBe("!");

    const ready = makeReply({
      consentStatus: "current",
      modelReadiness: { kind: "ready" },
      sites: [{ siteId: "x", status: { kind: "on" }, activeQuestions: 1, isNew: false }],
    });
    expect(computeToolbarBadgeText(ready)).toBe("");

    // Locked screen (NSFileReadNoPermissionError 257) yields Paused(locked) fail-open with ZERO '!' badge
    // even when consentStatus or modelReadiness could not be read while locked.
    const locked = makeReply({
      consentStatus: "missing",
      modelReadiness: { kind: "needsPreparation" },
      sites: [
        {
          siteId: "x",
          status: { kind: "paused", reason: "locked" },
          activeQuestions: 0,
          isNew: false,
        },
      ],
    });
    expect(computeToolbarBadgeText(locked)).toBe("");
  });
});
