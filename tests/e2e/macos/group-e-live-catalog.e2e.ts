import { expect, type Screen } from "e2e";
import { describe, test } from "@e2e-dev/desktop";
import {
  extractInteractiveControlLines,
  findForbiddenTokens,
  FORBIDDEN_R1_SCOPE_TOKENS,
} from "../helpers/iosLaunch";

async function revealTarget(
  screen: Screen,
  testId: string,
  direction: "down" | "up" = "down",
): Promise<void> {
  const target = screen.getByTestId(testId);
  if (await target.isVisible()) {
    return;
  }
  await screen.scrollUntilVisible(target, { direction, momentum: "slow", timeout: 25_000 });
}

async function openMacosTab(screen: Screen, labelEn: string, labelPl: string): Promise<void> {
  for (const label of [labelEn, labelPl]) {
    for (const role of ["tab", "radio", "button"] as const) {
      const candidate = screen.getByRole(role, label).first();
      if (await candidate.isVisible()) {
        await candidate.tap();
        return;
      }
    }
  }
  await screen.getByRole("tab", labelEn).first().tap();
}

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

    const tree = await screen.tree();
    const controlLines = extractInteractiveControlLines(tree);
    expect(findForbiddenTokens(controlLines, FORBIDDEN_R1_SCOPE_TOKENS)).toEqual([]);

    await expect(screen.getByTestId("unpolar.settings.globalFiltering.toggle")).toBeVisible();
    await revealTarget(screen, "unpolar.sites.status.x", "down");
    await expect(screen.getByTestId("unpolar.sites.status.x")).toContainText(/On/i);
    await revealTarget(screen, "unpolar.sites.status.instagram", "down");
    await expect(screen.getByTestId("unpolar.sites.status.instagram")).toContainText(/On/i);
  });
});
