import { describe, expect, it } from "vitest";
import { TWO_SITE_FIXTURE_CATALOG } from "./iosLaunch";
import {
  buildMacosLaunchArguments,
  buildMacosLaunchArgumentsFromEnv,
  MACOS_BUNDLE_ID,
  parseMacosCatalogMode,
} from "./macosLaunch";

describe("macosLaunch helpers (@task-041c @entry-e2e-20270102-01)", () => {
  it("builds deterministic macOS launch arguments for fixture and live catalog modes (@task-041c @entry-e2e-20270102-01 @REQ-INFORMED-CONSENT @REQ-AGENCY @REQ-SITE-CHOICE @REQ-CONFIG-SYNC)", () => {
    expect(MACOS_BUNDLE_ID).toBe("app.unpolar.macos");
    expect(parseMacosCatalogMode(undefined)).toBe("fixture");
    expect(parseMacosCatalogMode("live")).toBe("live");
    expect(parseMacosCatalogMode("LIVE")).toBe("live");
    expect(parseMacosCatalogMode("other")).toBe("fixture");

    const fixtureArgs = buildMacosLaunchArgumentsFromEnv(
      {
        UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR: "unpolar-e2e-macos-fixture-1",
        UNPOLAR_E2E_MACOS_CATALOG_MODE: "fixture",
        UNPOLAR_E2E_MACOS_LANGUAGE: "pl",
      },
      "unused-fallback",
    );
    expect(fixtureArgs).toContain("-AppleLanguages");
    expect(fixtureArgs).toContain("(pl)");
    expect(fixtureArgs).toContain("--unpolar-fixture-mode");
    expect(fixtureArgs).toContain("--unpolar-app-group-sandbox-subdir=unpolar-e2e-macos-fixture-1");
    expect(fixtureArgs).not.toContain("--unpolar-fixture-accept-consent");
    const catalogArg = fixtureArgs.find((arg) =>
      arg.startsWith("--unpolar-fixture-catalog-base64="),
    );
    expect(catalogArg).toBeDefined();
    const decodedCatalog: unknown = JSON.parse(
      Buffer.from((catalogArg ?? "").split("=")[1] ?? "", "base64").toString("utf8"),
    );
    expect(decodedCatalog).toEqual(TWO_SITE_FIXTURE_CATALOG);
    expect(fixtureArgs).toContain("--unpolar-fixture-safari-access=alpha:granted,beta:granted");

    const liveArgs = buildMacosLaunchArgumentsFromEnv({
      UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR: "unpolar-e2e-macos-live-2",
      UNPOLAR_E2E_MACOS_CATALOG_MODE: "live",
      UNPOLAR_E2E_MACOS_ACCEPT_CONSENT: "1",
      UNPOLAR_E2E_MACOS_CLEANUP_ON_DONE: "1",
    });
    expect(liveArgs).toContain("-AppleLanguages");
    expect(liveArgs).toContain("(en)");
    expect(liveArgs.some((arg) => arg.startsWith("--unpolar-fixture-catalog-base64="))).toBe(false);
    expect(liveArgs).toContain("--unpolar-fixture-safari-access=x:granted,instagram:granted");
    expect(liveArgs).toContain("--unpolar-fixture-accept-consent");
    expect(liveArgs).toContain("--unpolar-fixture-cleanup-on-done");

    const directArgs = buildMacosLaunchArguments({
      sandboxSubdir: "unpolar-e2e-macos-direct",
      language: "en",
      acceptConsent: false,
      useTwoSiteFixtureCatalog: false,
    });
    expect(directArgs).toContain("--unpolar-app-group-sandbox-subdir=unpolar-e2e-macos-direct");
    expect(directArgs).toContain("--unpolar-fixture-model-readiness=ready");
  });
});
