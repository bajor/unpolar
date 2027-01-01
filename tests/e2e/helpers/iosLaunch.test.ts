import { describe, expect, it } from "vitest";
import {
  buildIosLaunchArguments,
  extractInteractiveControlLines,
  findForbiddenTokens,
  FORBIDDEN_PRIVATE_URL_SCHEMES,
  FORBIDDEN_R1_SCOPE_TOKENS,
  IOS_BUNDLE_ID,
  makeSandboxSubdir,
  TWO_SITE_FIXTURE_CATALOG,
} from "./iosLaunch";

describe("iosLaunch helpers (@task-041b @entry-e2e-20270101-01)", () => {
  it("builds deterministic EN and PL launch arguments for live-catalog and fixture-catalog modes (@task-041b @entry-e2e-20270101-01 @REQ-INFORMED-CONSENT @REQ-AGENCY @REQ-SITE-CHOICE @REQ-CONFIG-SYNC)", () => {
    const liveArgs = buildIosLaunchArguments({
      sandboxSubdir: "unpolar-e2e-live-1",
      language: "pl",
      acceptConsent: false,
      useTwoSiteFixtureCatalog: false,
    });

    expect(IOS_BUNDLE_ID).toBe("app.unpolar.ios");
    expect(liveArgs).toContain("-AppleLanguages");
    expect(liveArgs).toContain("(pl)");
    expect(liveArgs).toContain("--unpolar-fixture-mode");
    expect(liveArgs).toContain("--unpolar-app-group-sandbox-subdir=unpolar-e2e-live-1");
    expect(liveArgs.some((arg) => arg.startsWith("--unpolar-fixture-catalog-base64="))).toBe(false);
    expect(liveArgs).not.toContain("--unpolar-fixture-accept-consent");

    const fixtureArgs = buildIosLaunchArguments({
      sandboxSubdir: "unpolar-e2e-fixture-2",
      language: "en",
      acceptConsent: true,
      useTwoSiteFixtureCatalog: true,
      cleanupOnDone: true,
    });

    const catalogArg = fixtureArgs.find((arg) =>
      arg.startsWith("--unpolar-fixture-catalog-base64="),
    );
    expect(catalogArg).toBeDefined();
    const decodedCatalog: unknown = JSON.parse(
      Buffer.from((catalogArg ?? "").split("=")[1] ?? "", "base64").toString("utf8"),
    );
    expect(decodedCatalog).toEqual(TWO_SITE_FIXTURE_CATALOG);
    expect(fixtureArgs).toContain("--unpolar-fixture-safari-access=alpha:granted,beta:granted");
    expect(fixtureArgs).toContain("--unpolar-fixture-accept-consent");
    expect(fixtureArgs).toContain("--unpolar-fixture-cleanup-on-done");
  });

  it("detects forbidden R1 scope tokens and private iOS Settings URL schemes (@task-041b @entry-e2e-20270101-01 @REQ-FREE @REQ-SENSITIVE-BY-DEFAULT)", () => {
    expect(
      findForbiddenTokens(
        [
          "Filters",
          "Sites & Settings",
          "Legal & About",
          "Delete all local filters and reset settings",
        ],
        FORBIDDEN_R1_SCOPE_TOKENS,
      ),
    ).toEqual([]);

    expect(
      findForbiddenTokens(
        ["Upgrade to Premium subscription", "Sync with iCloud", "Import model file"],
        FORBIDDEN_R1_SCOPE_TOKENS,
      ).length,
    ).toBeGreaterThanOrEqual(3);

    expect(
      findForbiddenTokens(
        ["Open Settings -> Safari -> Extensions -> unpolar"],
        FORBIDDEN_PRIVATE_URL_SCHEMES,
      ),
    ).toEqual([]);

    const appPrefsSample = `${["App", "-Prefs:"].join("")}SAFARI&path=WEB_EXTENSIONS`;
    expect(
      findForbiddenTokens([appPrefsSample], FORBIDDEN_PRIVATE_URL_SCHEMES).length,
    ).toBeGreaterThanOrEqual(1);
    const prefsSample = `${["pre", "fs:"].join("")}root=SAFARI`;
    expect(findForbiddenTokens([prefsSample], FORBIDDEN_PRIVATE_URL_SCHEMES)).toHaveLength(1);

    const treeSample = [
      '#n10 text "unpolar has no iCloud sync, no subscription, and no data collection."',
      '#n11 button "Accept" testid="unpolar.agreement.acceptButton"',
      '#n12 switch "Sync with iCloud" testid="bad.sync"',
    ].join("\n");
    const controlLines = extractInteractiveControlLines(treeSample);
    expect(controlLines).toHaveLength(2);
    expect(findForbiddenTokens(controlLines, FORBIDDEN_R1_SCOPE_TOKENS)).toHaveLength(1);
  });

  it("creates sanitized unique per-journey sandbox subdirectory names (@task-041b @entry-e2e-20270101-01 @REQ-SENSITIVE-BY-DEFAULT)", () => {
    const first = makeSandboxSubdir("group e / reset");
    const second = makeSandboxSubdir("group e / reset");

    expect(first).toMatch(/^unpolar-e2e-group-e---reset-[0-9a-f]{8}$/);
    expect(first).not.toBe(second);
  });
});
