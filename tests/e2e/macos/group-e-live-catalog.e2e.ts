import { expect } from "e2e";
import { describe, test } from "@e2e-dev/desktop";
import { assertNoForbiddenR1Controls, openMacosTab, revealTarget } from "./macosNav";

describe("UnpolarMacOS live bundled catalog (@task-041c)", { platforms: ["macos"] }, () => {
  test("live bundled catalog renders X and Instagram on by default with global switch and zero forbidden R1 controls", async ({
    app,
    desktop,
    screen,
  }) => {
    expect(desktop.platform).toBe("macos");
    await app.open();

    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await openMacosTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });
    await assertNoForbiddenR1Controls(screen);

    await expect(screen.getByTestId("unpolar.settings.globalFiltering.toggle")).toBeVisible();
    await revealTarget(screen, "unpolar.sites.status.x", "down");
    await expect(screen.getByTestId("unpolar.sites.status.x")).toContainText(/On/i);
    await revealTarget(screen, "unpolar.sites.status.instagram", "down");
    await expect(screen.getByTestId("unpolar.sites.status.instagram")).toContainText(/On/i);
  });
});
