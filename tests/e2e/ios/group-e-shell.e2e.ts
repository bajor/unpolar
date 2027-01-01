import { expect, type Screen } from "e2e";
import { beforeAll, describe, test, type Device } from "@e2e-dev/mobile";
import {
  buildIosLaunchArguments,
  extractInteractiveControlLines,
  findForbiddenTokens,
  FORBIDDEN_PRIVATE_URL_SCHEMES,
  FORBIDDEN_R1_SCOPE_TOKENS,
  IOS_BUNDLE_ID,
  makeSandboxSubdir,
} from "../helpers/iosLaunch";

async function scrollToTarget(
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

async function assertNoForbiddenR1Controls(screen: Screen): Promise<void> {
  const tree = await screen.tree();
  const controlLines = extractInteractiveControlLines(tree);
  const hits = findForbiddenTokens(controlLines, FORBIDDEN_R1_SCOPE_TOKENS);
  expect(hits).toEqual([]);
}

async function tapLocatorOrBoundsCenter(
  screen: Screen,
  locator: ReturnType<Screen["getByRole"]>,
): Promise<void> {
  const box = await locator.boundingBox();
  if (box !== null && box.width > 0 && box.height > 0) {
    await screen.tapAt({
      x: Math.round(box.x + box.width / 2),
      y: Math.round(box.y + box.height / 2),
    });
    return;
  }
  await locator.tap();
}

async function tapBorderedListButton(
  screen: Screen,
  locator: ReturnType<Screen["getByTestId"]>,
): Promise<void> {
  const box = await locator.boundingBox();
  if (box !== null && box.width > 0 && box.height > 0) {
    // SwiftUI Form/List rows can expose full-row bounds around a left-aligned bordered pill button.
    const xOffset = box.width > 220 ? 48 : box.width / 2;
    await screen.tapAt({
      x: Math.round(box.x + xOffset),
      y: Math.round(box.y + box.height / 2),
    });
    return;
  }
  await locator.tap();
}

async function selectSegmentedOption(
  screen: Screen,
  pickerTestId: string,
  label: string,
): Promise<void> {
  const picker = screen.getByTestId(pickerTestId);
  const tabOption = picker.getByRole("tab", label).first();
  if (await tabOption.isVisible()) {
    await tapLocatorOrBoundsCenter(screen, tabOption);
    return;
  }
  await tapLocatorOrBoundsCenter(screen, picker.getByRole("button", label).first());
}

async function expectSegmentedOptionSelected(screen: Screen, label: string): Promise<void> {
  const tree = await screen.tree();
  const escaped = label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(
    `\\b(?:tab|button)\\s+"${escaped}"[^\\n]*\\[[^\\]]*selected[^\\]]*\\]`,
    "i",
  );
  expect(tree).toMatch(pattern);
}

async function openTab(screen: Screen, labelEn: string, labelPl: string): Promise<void> {
  const candidates = [
    screen.getByRole("tab", labelEn).first(),
    screen.getByRole("button", labelEn).first(),
    screen.getByRole("tab", labelPl).first(),
    screen.getByRole("button", labelPl).first(),
  ];
  for (const candidate of candidates) {
    if (await candidate.isVisible()) {
      await tapLocatorOrBoundsCenter(screen, candidate);
      return;
    }
  }
  await tapLocatorOrBoundsCenter(screen, screen.getByRole("button", labelEn).first());
}

async function launchFresh(
  device: Device,
  options: Parameters<typeof buildIosLaunchArguments>[0],
): Promise<void> {
  await device.openApp(IOS_BUNDLE_ID, {
    relaunch: true,
    launchArguments: [...buildIosLaunchArguments(options)],
  });
}

describe("UnpolarIOS Group E behavioral journeys (@task-041b)", () => {
  beforeAll(async ({ device }) => {
    // Install/update the built app without uninstalling pre-existing app data; journeys use isolated sandboxes.
    await device.installApp();
  });
  test("agreement gate in EN and PL blocks decline and enters shell on accept", async ({
    device,
    screen,
  }) => {
    const sandboxSubdir = makeSandboxSubdir("agreement-en-pl");
    await launchFresh(device, {
      sandboxSubdir,
      language: "en",
      acceptConsent: false,
      useTwoSiteFixtureCatalog: true,
    });

    await screen.getByTestId("unpolar.agreement.root").waitFor({ timeout: 20_000 });
    await assertNoForbiddenR1Controls(screen);

    await scrollToTarget(screen, "unpolar.agreement.acceptButton", "down");
    await expect(screen.getByTestId("unpolar.agreement.acceptButton")).toBeDisabled();

    await screen.getByTestId("unpolar.agreement.declineButton").tap();
    await scrollToTarget(screen, "unpolar.agreement.declinedBanner", "up");
    await expect(screen.getByTestId("unpolar.agreement.declinedBanner")).toBeVisible();
    await expect(screen.getByTestId("unpolar.shell.filters.root")).toBeHidden();

    // Verify English summary copy before switching, then confirm Polish legal copy renders on switch.
    await scrollToTarget(screen, "unpolar.agreement.doc.summary.body", "down");
    await expect(screen.getByTestId("unpolar.agreement.doc.summary.body")).toContainText(
      /Plain-Language Summary/i,
    );
    await scrollToTarget(screen, "unpolar.agreement.languagePicker", "up");
    await selectSegmentedOption(screen, "unpolar.agreement.languagePicker", "Polski");
    await scrollToTarget(screen, "unpolar.agreement.doc.summary.body", "down");
    await expect(screen.getByTestId("unpolar.agreement.doc.summary.body")).toContainText(
      /Podsumowanie w prostym języku/i,
    );

    // Switch back to English, verify English copy returns, tick acceptance, and enter onboarding.
    await scrollToTarget(screen, "unpolar.agreement.languagePicker", "up");
    await selectSegmentedOption(screen, "unpolar.agreement.languagePicker", "English");
    await scrollToTarget(screen, "unpolar.agreement.doc.summary.body", "down");
    await expect(screen.getByTestId("unpolar.agreement.doc.summary.body")).toContainText(
      /Plain-Language Summary/i,
    );
    await scrollToTarget(screen, "unpolar.agreement.acceptToggle", "down");
    await screen.getByTestId("unpolar.agreement.acceptToggle").tap();
    await screen.getByTestId("unpolar.agreement.acceptButton").tap();

    await screen.getByTestId("unpolar.onboarding.root").waitFor({ timeout: 20_000 });
    await scrollToTarget(screen, "unpolar.onboarding.safariSetup.iosHeading", "down");
    for (const stepTestId of [
      "unpolar.onboarding.safariSetup.iosStep1",
      "unpolar.onboarding.safariSetup.iosStep2",
      "unpolar.onboarding.safariSetup.iosStep3",
    ]) {
      await scrollToTarget(screen, stepTestId, "down");
      await expect(screen.getByTestId(stepTestId)).toBeVisible();
    }
    const onboardingTree = await screen.tree();
    expect(findForbiddenTokens(onboardingTree.split("\n"), FORBIDDEN_PRIVATE_URL_SCHEMES)).toEqual(
      [],
    );
    await assertNoForbiddenR1Controls(screen);

    await scrollToTarget(screen, "unpolar.onboarding.continueButton", "down");
    await tapBorderedListButton(screen, screen.getByTestId("unpolar.onboarding.continueButton"));

    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await expect(screen.getByTestId("unpolar.shell.filters.emptyState")).toContainText(
      /No filters yet/i,
    );
    await scrollToTarget(screen, "unpolar.shell.safariSetup.iosHeading", "down");
    const filtersTree = await screen.tree();
    expect(findForbiddenTokens(filtersTree.split("\n"), FORBIDDEN_PRIVATE_URL_SCHEMES)).toEqual([]);
    await assertNoForbiddenR1Controls(screen);
  });

  test("live bundled catalog renders X and Instagram on by default with global switch", async ({
    device,
    screen,
  }) => {
    const sandboxSubdir = makeSandboxSubdir("live-catalog");
    await launchFresh(device, {
      sandboxSubdir,
      language: "en",
      acceptConsent: true,
      useTwoSiteFixtureCatalog: false,
      safariAccess: "x:granted,instagram:granted",
      cleanupOnDone: true,
    });

    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await openTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });
    await assertNoForbiddenR1Controls(screen);

    await expect(screen.getByTestId("unpolar.settings.globalFiltering.toggle")).toBeVisible();
    await scrollToTarget(screen, "unpolar.sites.status.x", "down");
    await expect(screen.getByTestId("unpolar.sites.status.x")).toContainText(/On/i);
    await scrollToTarget(screen, "unpolar.sites.status.instagram", "down");
    await expect(screen.getByTestId("unpolar.sites.status.instagram")).toContainText(/On/i);
  });

  test("fixture site toggle, Advanced DecisionSettings, reset confirmation, and Tuning Stats persist across relaunch", async ({
    device,
    screen,
  }) => {
    const sandboxSubdir = makeSandboxSubdir("sites-and-advanced");
    const baseOptions = {
      sandboxSubdir,
      language: "en" as const,
      acceptConsent: true,
      useTwoSiteFixtureCatalog: true,
    };

    await launchFresh(device, baseOptions);
    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await openTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });

    // Toggle Alpha off and verify immediate status change.
    await scrollToTarget(screen, "unpolar.sites.toggle.alpha", "down");
    await screen.getByTestId("unpolar.sites.toggle.alpha").tap();
    await expect(screen.getByTestId("unpolar.sites.status.alpha")).toContainText(/Off/i);

    // Navigate to Settings -> Advanced (Default badge), inspect all 7 controls + (i) info sheet, and save Custom values.
    await scrollToTarget(screen, "unpolar.settings.advanced.link", "down");
    await expect(screen.getByTestId("unpolar.settings.advanced.badge")).toContainText(/Default/i);
    await screen.getByTestId("unpolar.settings.advanced.link").tap();
    await screen.getByTestId("unpolar.settings.advanced.root").waitFor({ timeout: 20_000 });
    await assertNoForbiddenR1Controls(screen);

    for (const controlTestId of [
      "unpolar.settings.decisionWait.timeout.field",
      "unpolar.settings.decisionWait.lateAction.picker",
      "unpolar.settings.decisionWait.window.field",
      "unpolar.settings.decisionWait.lookahead.field",
      "unpolar.settings.decisionWait.maxVisible.field",
      "unpolar.settings.decisionWait.cap.field",
      "unpolar.settings.decisionWait.cache.field",
    ]) {
      await scrollToTarget(screen, controlTestId, "down");
      await expect(screen.getByTestId(controlTestId)).toBeVisible();
    }

    // Tap info button and verify sheet opens and closes cleanly.
    await scrollToTarget(screen, "unpolar.settings.decisionWait.timeout.info", "up");
    await screen.getByTestId("unpolar.settings.decisionWait.timeout.info").tap();
    await expect(screen.getByTestId("unpolar.settings.info.body")).toContainText(/1 to 60/i);
    await screen.getByTestId("unpolar.settings.info.done").last().tap();

    // Edit lateDecisionAction to "Dim when ready" and save custom settings (rev 1).
    await scrollToTarget(screen, "unpolar.settings.decisionWait.lateAction.picker", "down");
    await selectSegmentedOption(
      screen,
      "unpolar.settings.decisionWait.lateAction.picker",
      "Dim when ready",
    );
    await scrollToTarget(screen, "unpolar.settings.decisionWait.save", "down");
    await screen.getByTestId("unpolar.settings.decisionWait.save").tap();
    await expect(screen.getByTestId("unpolar.settings.decisionWait.revision")).toContainText(
      /revision 1/i,
    );

    // Confirm Tuning Stats starts empty.
    await scrollToTarget(screen, "unpolar.settings.tuningStats.empty", "down");
    await expect(screen.getByTestId("unpolar.settings.tuningStats.empty")).toContainText(
      /No on-device classifications recorded yet/i,
    );

    // Relaunch with same sandbox and confirm site toggle + Custom badge + persisted settings + Reset confirmation.
    await device.closeApp();
    await launchFresh(device, { ...baseOptions, cleanupOnDone: true });
    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await openTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });

    await scrollToTarget(screen, "unpolar.sites.status.alpha", "down");
    await expect(screen.getByTestId("unpolar.sites.status.alpha")).toContainText(/Off/i);

    await scrollToTarget(screen, "unpolar.settings.advanced.link", "down");
    await expect(screen.getByTestId("unpolar.settings.advanced.badge")).toContainText(/Custom/i);
    await screen.getByTestId("unpolar.settings.advanced.link").tap();
    await screen.getByTestId("unpolar.settings.advanced.root").waitFor({ timeout: 20_000 });
    await scrollToTarget(screen, "unpolar.settings.decisionWait.lateAction.picker", "down");
    await expectSegmentedOptionSelected(screen, "Dim when ready");
    await scrollToTarget(screen, "unpolar.settings.decisionWait.revision", "down");
    await expect(screen.getByTestId("unpolar.settings.decisionWait.revision")).toContainText(
      /revision 1/i,
    );

    // Cancel Reset to defaults preserves custom values and selected lateDecisionAction.
    await scrollToTarget(screen, "unpolar.settings.decisionWait.reset", "down");
    await screen.getByTestId("unpolar.settings.decisionWait.reset").tap();
    await screen.getByRole("button", "Cancel").first().tap();
    await expect(screen.getByTestId("unpolar.settings.decisionWait.revision")).toContainText(
      /revision 1/i,
    );
    await scrollToTarget(screen, "unpolar.settings.decisionWait.lateAction.picker", "up");
    await expectSegmentedOptionSelected(screen, "Dim when ready");

    // Confirm Reset to defaults restores default lateDecisionAction (rev 2) and keeps Tuning Stats empty.
    await scrollToTarget(screen, "unpolar.settings.decisionWait.reset", "down");
    await screen.getByTestId("unpolar.settings.decisionWait.reset").tap();
    await screen.getByRole("button", "Restore Defaults").first().tap();
    await expect(screen.getByTestId("unpolar.settings.decisionWait.revision")).toContainText(
      /revision 2/i,
    );
    await scrollToTarget(screen, "unpolar.settings.decisionWait.lateAction.picker", "up");
    await expectSegmentedOptionSelected(screen, "Keep visible (cache only)");
    await scrollToTarget(screen, "unpolar.settings.tuningStats.empty", "down");
    await expect(screen.getByTestId("unpolar.settings.tuningStats.empty")).toBeVisible();
  });

  test("Legal & About renders active agreement, consent summary, AI Notice, and Acknowledgements", async ({
    device,
    screen,
  }) => {
    const sandboxSubdir = makeSandboxSubdir("legal-about");
    await launchFresh(device, {
      sandboxSubdir,
      language: "en",
      acceptConsent: true,
      useTwoSiteFixtureCatalog: true,
      cleanupOnDone: true,
    });

    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await openTab(screen, "Legal & About", "Informacje prawne");
    await screen.getByTestId("unpolar.legalAbout.root").waitFor({ timeout: 20_000 });
    await assertNoForbiddenR1Controls(screen);

    await expect(screen.getByTestId("unpolar.legalAbout.agreementVersion")).toBeVisible();
    await scrollToTarget(screen, "unpolar.legalAbout.consentRecord.status", "down");
    await expect(screen.getByTestId("unpolar.legalAbout.consentRecord.status")).toBeVisible();

    await scrollToTarget(screen, "unpolar.legalAbout.aiNotice.body", "down");
    await expect(screen.getByTestId("unpolar.legalAbout.aiNotice.body")).toContainText(
      /Maciej Bajor/i,
    );

    await scrollToTarget(screen, "unpolar.legalAbout.acknowledgements.preview", "down");
    await expect(screen.getByTestId("unpolar.legalAbout.acknowledgements.preview")).toContainText(
      /unpolar/i,
    );

    await scrollToTarget(screen, "unpolar.legalAbout.agreementVersion", "up");
    await screen.getByTestId("unpolar.legalAbout.reviewAgreementLink").tap();
    await expect(screen.getByTestId("unpolar.agreement.review.root")).toBeVisible();
    await expect(screen.getByTestId("unpolar.agreement.review.doc.summary")).toContainText(
      /Maciej Bajor/i,
    );
  });

  test("agreement withdrawal keeps confirmed local reset reachable and restores clean defaults across relaunch", async ({
    device,
    screen,
  }) => {
    const sandboxSubdir = makeSandboxSubdir("withdraw-local-reset");
    const baseOptions = {
      sandboxSubdir,
      language: "en" as const,
      acceptConsent: true,
      useTwoSiteFixtureCatalog: true,
    };

    await launchFresh(device, baseOptions);
    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await openTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });

    // Mutate site state before withdrawal so local reset must visibly restore it.
    await scrollToTarget(screen, "unpolar.sites.toggle.alpha", "down");
    await screen.getByTestId("unpolar.sites.toggle.alpha").tap();
    await expect(screen.getByTestId("unpolar.sites.status.alpha")).toContainText(/Off/i);

    // Withdraw agreement -> returns immediately to locked Agreement screen.
    await scrollToTarget(screen, "unpolar.settings.agreement.withdrawButton", "down");
    await screen.getByTestId("unpolar.settings.agreement.withdrawButton").tap();
    await screen.getByTestId("unpolar.settings.agreement.withdrawConfirm").first().tap();

    await screen.getByTestId("unpolar.agreement.root").waitFor({ timeout: 20_000 });
    await expect(screen.getByTestId("unpolar.shell.filters.root")).toBeHidden();

    // Confirmed local reset stays reachable without re-accepting agreement.
    await scrollToTarget(screen, "unpolar.localReset.button", "down");
    await screen.getByTestId("unpolar.localReset.button").tap();
    await screen.getByTestId("unpolar.localReset.confirm").first().tap();
    await screen.getByTestId("unpolar.localReset.statusBanner").waitFor({ timeout: 10_000 });
    await expect(screen.getByTestId("unpolar.localReset.statusBanner")).toContainText(
      /restored to defaults/i,
    );

    // Relaunch with accepted consent and confirm Alpha is back On with monotonic Revision 2.
    await device.closeApp();
    await launchFresh(device, { ...baseOptions, cleanupOnDone: true });
    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await openTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });

    await scrollToTarget(screen, "unpolar.sites.status.alpha", "down");
    await expect(screen.getByTestId("unpolar.sites.status.alpha")).toContainText(/On/i);
    await scrollToTarget(screen, "unpolar.settings.preferencesRevision", "down");
    await expect(screen.getByTestId("unpolar.settings.preferencesRevision")).toContainText(
      /Revision 2/i,
    );
  });
});
