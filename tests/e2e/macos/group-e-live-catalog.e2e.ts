import { readFileSync } from "node:fs";
import path from "node:path";
import { expect } from "e2e";
import { describe, test } from "@e2e-dev/desktop";
import { assertNoForbiddenR1Controls, openMacosTab, revealTarget } from "./macosNav";

interface GeneratedSiteCatalog {
  readonly sites: readonly { readonly siteId: string }[];
}

function loadGeneratedCatalogSiteIds(): readonly string[] {
  const catalogPath = path.resolve(process.cwd(), "shared/contracts/sites/catalog.json");
  const parsed = JSON.parse(readFileSync(catalogPath, "utf8")) as GeneratedSiteCatalog;
  return parsed.sites.map((site) => site.siteId);
}

describe("UnpolarMacOS live bundled catalog (@task-041c)", { platforms: ["macos"] }, () => {
  test("live bundled catalog renders exact generated catalog site rows on by default with global switch and zero forbidden R1 controls", async ({
    app,
    desktop,
    screen,
  }) => {
    expect(desktop.platform).toBe("macos");
    const expectedSiteIds = loadGeneratedCatalogSiteIds();
    await app.open();

    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    // Live SFSafariExtensionManager query (no fixture override): must resolve out of Checking... cleanly.
    await revealTarget(screen, "unpolar.shell.safariSetup.macosState", "down");
    await expect(screen.getByTestId("unpolar.shell.safariSetup.macosState")).toContainText(
      /unpolar Safari extension is (?:enabled|not enabled yet)\.|Could not read Safari extension status\./i,
    );
    await openMacosTab(screen, "Sites & Settings", "Strony i ustawienia", "unpolar.settings.root");
    await assertNoForbiddenR1Controls(screen);

    if (expectedSiteIds.length === 0) {
      await expect(screen.getByTestId("unpolar.settings.sites.empty")).toBeVisible();
      expect(await screen.getByTestId(/^unpolar\.sites\.status\./).count()).toBe(0);
      return;
    }

    await expect(screen.getByTestId("unpolar.settings.globalFiltering.toggle")).toBeVisible();
    expect(await screen.getByTestId(/^unpolar\.sites\.status\./).count()).toBe(
      expectedSiteIds.length,
    );
    expect(await screen.getByTestId(/^unpolar\.sites\.toggle\./).count()).toBe(
      expectedSiteIds.length,
    );
    for (const siteId of expectedSiteIds) {
      await revealTarget(screen, `unpolar.sites.status.${siteId}`, "down");
      await expect(screen.getByTestId(`unpolar.sites.toggle.${siteId}`)).toBeChecked();
      await expect(screen.getByTestId(`unpolar.sites.status.${siteId}`)).toContainText(
        /^On\. No active filters for this site/i,
      );
    }
  });
});
