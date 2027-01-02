import { describe, expect, it } from "vitest";
import {
  extractInteractiveControlLines,
  findForbiddenScopeControls,
  TWO_SITE_FIXTURE_CATALOG,
} from "./iosLaunch";
import {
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

    const fixtureArgs = buildMacosLaunchArgumentsFromEnv({
      UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR: "unpolar-e2e-macos-fixture-1",
      UNPOLAR_E2E_MACOS_CATALOG_MODE: "fixture",
      UNPOLAR_E2E_MACOS_SEED_TUNING_STATS: "1",
      UNPOLAR_E2E_MACOS_SAFARI_STATES: "disabled,enabled",
      UNPOLAR_E2E_MACOS_LANGUAGE: "pl",
    });
    expect(fixtureArgs).toContain("-AppleLanguages");
    expect(fixtureArgs).toContain("(pl)");
    expect(fixtureArgs).toContain("--unpolar-fixture-mode");
    expect(fixtureArgs).toContain("--unpolar-app-group-sandbox-subdir=unpolar-e2e-macos-fixture-1");
    expect(fixtureArgs).toContain("--unpolar-fixture-seed-tuning-stats");
    expect(fixtureArgs).toContain("--unpolar-fixture-macos-safari-states=disabled,enabled");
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
    expect(liveArgs).not.toContain("--unpolar-fixture-seed-tuning-stats");

    // Config loading in e2e runner + worker must be deterministic when env vars are unset.
    expect(buildMacosLaunchArgumentsFromEnv({})).toEqual(buildMacosLaunchArgumentsFromEnv({}));
    expect(buildMacosLaunchArgumentsFromEnv({})).toContain(
      "--unpolar-app-group-sandbox-subdir=unpolar-e2e-macos-fixture",
    );
  });

  it("flags representative forbidden R1 scope controls including label variations (@task-041c @entry-e2e-20270102-01 @REQ-FREE @REQ-SENSITIVE-BY-DEFAULT)", () => {
    const sampleTree = [
      '#1 button "Continue"',
      '#2 switch "Filter X"',
      '#3 button "Sync settings"',
      '#4 button "Export samples"',
      '#5 button "Fine-tune a model"',
      '#6 button "iCloud Sync"',
      '#7 button "Upgrade to Premium"',
      '#8 button "Import a model"',
      '#9 button "Undo"',
      '#10 button "Send feedback"',
      '#11 switch "Sync across devices"',
    ].join("\n");
    const controls = extractInteractiveControlLines(sampleTree);
    const hits = findForbiddenScopeControls(controls);
    expect(hits.some((hit) => hit.includes("icloud/sync") && hit.includes("Sync settings"))).toBe(
      true,
    );
    expect(
      hits.some((hit) => hit.includes("icloud/sync") && hit.includes("Sync across devices")),
    ).toBe(true);
    expect(
      hits.some((hit) => hit.includes("collection/export") && hit.includes("Export samples")),
    ).toBe(true);
    expect(
      hits.some((hit) => hit.includes("collection/export") && hit.includes("Send feedback")),
    ).toBe(true);
    expect(hits.some((hit) => hit.includes("training/fine-tune"))).toBe(true);
    expect(hits.some((hit) => hit.includes("paid/premium"))).toBe(true);
    expect(hits.some((hit) => hit.includes("model-import"))).toBe(true);
    expect(hits.some((hit) => hit.includes("minus/undo"))).toBe(true);
    expect(
      findForbiddenScopeControls([
        '#1 button "Continue"',
        '#2 switch "Filter X"',
        '#3 button "Add a site"',
        '#4 button "Reset stats"',
      ]),
    ).toEqual([]);
  });
});
