import { expect, type Screen } from "e2e";
import {
  extractInteractiveControlLines,
  findForbiddenTokens,
  FORBIDDEN_R1_SCOPE_TOKENS,
} from "../helpers/iosLaunch";

export async function revealTarget(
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

export async function assertNoForbiddenR1Controls(screen: Screen): Promise<void> {
  const tree = await screen.tree();
  const controlLines = extractInteractiveControlLines(tree);
  expect(findForbiddenTokens(controlLines, FORBIDDEN_R1_SCOPE_TOKENS)).toEqual([]);
}

async function tapAllowingToolbarRebuild(
  action: () => Promise<void>,
  screen: Screen,
  expectedRootTestId: string,
): Promise<void> {
  try {
    await action();
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : String(error);
    if (!message.includes("the input may have reached the app")) {
      throw error;
    }
  }
  await screen.getByTestId(expectedRootTestId).waitFor({ timeout: 20_000 });
}

export async function openMacosTab(
  screen: Screen,
  labelEn: string,
  labelPl: string,
  expectedRootTestId: string,
): Promise<void> {
  for (const label of [labelEn, labelPl]) {
    for (const role of ["tab", "radio", "button"] as const) {
      const candidate = screen.getByRole(role, label).first();
      if (await candidate.isVisible()) {
        await tapAllowingToolbarRebuild(() => candidate.tap(), screen, expectedRootTestId);
        return;
      }
    }
  }
  await tapAllowingToolbarRebuild(
    () => screen.getByRole("tab", labelEn).first().tap(),
    screen,
    expectedRootTestId,
  );
}
