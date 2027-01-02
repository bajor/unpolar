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

async function assertNoForbiddenR1Controls(screen: Screen): Promise<void> {
  const tree = await screen.tree();
  const controlLines = extractInteractiveControlLines(tree);
  const hits = findForbiddenTokens(controlLines, FORBIDDEN_R1_SCOPE_TOKENS);
  expect(hits).toEqual([]);
}

async function selectMacosSegmentedOption(
  screen: Screen,
  pickerTestId: string,
  label: string,
): Promise<void> {
  const picker = screen.getByTestId(pickerTestId);
  for (const role of ["radio", "tab", "button"] as const) {
    const candidate = picker.getByRole(role, label).first();
    if (await candidate.isVisible()) {
      await candidate.tap();
      return;
    }
  }
  await picker.getByRole("button", label).first().tap();
}

async function expectMacosSegmentedOptionSelected(screen: Screen, label: string): Promise<void> {
  const tree = await screen.tree();
  const escaped = label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(
    `\\b(?:radio|tab|button)\\s+"${escaped}"[^\\n]*\\[[^\\]]*(?:selected|checked)[^\\]]*\\]`,
    "i",
  );
  expect(tree).toMatch(pattern);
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

describe("UnpolarMacOS Group E behavioral journeys (@task-041c)", { platforms: ["macos"] }, () => {
  test("agreement EN/PL, onboarding Safari setup, Sites & Advanced DecisionSettings across relaunch, Legal & About, withdrawal, and confirmed local reset", async ({
    app,
    desktop,
    screen,
  }) => {
    expect(desktop.platform).toBe("macos");
    await app.open();

    // 1. Fresh install Agreement gate (EN & PL): decline refuses use; accept enters onboarding.
    await screen.getByTestId("unpolar.agreement.root").waitFor({ timeout: 20_000 });
    await assertNoForbiddenR1Controls(screen);

    await revealTarget(screen, "unpolar.agreement.acceptButton", "down");
    await expect(screen.getByTestId("unpolar.agreement.acceptButton")).toBeDisabled();

    await screen.getByTestId("unpolar.agreement.declineButton").tap();
    await revealTarget(screen, "unpolar.agreement.declinedBanner", "up");
    await expect(screen.getByTestId("unpolar.agreement.declinedBanner")).toBeVisible();
    await expect(screen.getByTestId("unpolar.shell.filters.root")).toBeHidden();

    // Verify EN copy, switch to PL, verify PL copy, then switch back to EN.
    await revealTarget(screen, "unpolar.agreement.doc.summary.body", "down");
    await expect(screen.getByTestId("unpolar.agreement.doc.summary.body")).toContainText(
      /Plain-Language Summary/i,
    );
    await revealTarget(screen, "unpolar.agreement.languagePicker", "up");
    await selectMacosSegmentedOption(screen, "unpolar.agreement.languagePicker", "Polski");
    await revealTarget(screen, "unpolar.agreement.doc.summary.body", "down");
    await expect(screen.getByTestId("unpolar.agreement.doc.summary.body")).toContainText(
      /Podsumowanie w prostym języku/i,
    );
    await revealTarget(screen, "unpolar.agreement.languagePicker", "up");
    await selectMacosSegmentedOption(screen, "unpolar.agreement.languagePicker", "English");
    await revealTarget(screen, "unpolar.agreement.doc.summary.body", "down");
    await expect(screen.getByTestId("unpolar.agreement.doc.summary.body")).toContainText(
      /Plain-Language Summary/i,
    );

    await revealTarget(screen, "unpolar.agreement.acceptToggle", "down");
    await screen.getByTestId("unpolar.agreement.acceptToggle").tap();
    await revealTarget(screen, "unpolar.agreement.acceptButton", "down");
    await screen.getByTestId("unpolar.agreement.acceptButton").tap();

    // 2. macOS Safari extension setup during onboarding & Filters empty-state handoff.
    await screen.getByTestId("unpolar.onboarding.root").waitFor({ timeout: 20_000 });
    await assertNoForbiddenR1Controls(screen);
    await revealTarget(screen, "unpolar.onboarding.safariSetup.macosState", "down");
    await expect(screen.getByTestId("unpolar.onboarding.safariSetup.macosState")).toBeVisible();
    await revealTarget(screen, "unpolar.onboarding.safariSetup.openSafariButton", "down");
    await expect(
      screen.getByTestId("unpolar.onboarding.safariSetup.openSafariButton"),
    ).toBeVisible();
    await expect(screen.getByTestId("unpolar.onboarding.safariSetup.refreshButton")).toBeVisible();

    await revealTarget(screen, "unpolar.onboarding.continueButton", "down");
    await screen.getByTestId("unpolar.onboarding.continueButton").tap();

    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await expect(screen.getByTestId("unpolar.shell.filters.emptyState")).toContainText(
      /No filters yet/i,
    );
    await revealTarget(screen, "unpolar.shell.safariSetup.macosState", "down");
    await expect(screen.getByTestId("unpolar.shell.safariSetup.macosState")).toBeVisible();
    await expect(screen.getByTestId("unpolar.shell.safariSetup.openSafariButton")).toBeVisible();
    await assertNoForbiddenR1Controls(screen);

    // 3. Sites & Advanced DecisionSettings: toggle Alpha off, inspect 7 controls + info sheet, save Custom.
    await openMacosTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });
    await assertNoForbiddenR1Controls(screen);
    await expect(screen.getByTestId("unpolar.settings.globalFiltering.toggle")).toBeVisible();

    await revealTarget(screen, "unpolar.sites.toggle.alpha", "down");
    await screen.getByTestId("unpolar.sites.toggle.alpha").tap();
    await expect(screen.getByTestId("unpolar.sites.status.alpha")).toContainText(/Off/i);

    await revealTarget(screen, "unpolar.settings.advanced.link", "down");
    await expect(screen.getByTestId("unpolar.settings.advanced.link")).toHaveValue("Default");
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
      await revealTarget(screen, controlTestId, "down");
      await expect(screen.getByTestId(controlTestId)).toBeVisible();
    }

    // Open and close info sheet via keyboard/accessibility action.
    await revealTarget(screen, "unpolar.settings.decisionWait.timeout.info", "up");
    await screen.getByTestId("unpolar.settings.decisionWait.timeout.info").tap();
    await expect(screen.getByTestId("unpolar.settings.info.body")).toContainText(/1 to 60/i);
    await screen.getByTestId("unpolar.settings.info.done").last().tap();

    // Edit lateDecisionAction to "Dim when ready" and save Custom (rev 1).
    await revealTarget(screen, "unpolar.settings.decisionWait.lateAction.picker", "down");
    await selectMacosSegmentedOption(
      screen,
      "unpolar.settings.decisionWait.lateAction.picker",
      "Dim when ready",
    );
    await revealTarget(screen, "unpolar.settings.decisionWait.save", "down");
    await screen.getByTestId("unpolar.settings.decisionWait.save").tap();
    await expect(screen.getByTestId("unpolar.settings.decisionWait.revision")).toContainText(
      /revision 1/i,
    );

    await revealTarget(screen, "unpolar.settings.tuningStats.empty", "down");
    await expect(screen.getByTestId("unpolar.settings.tuningStats.empty")).toContainText(
      /No on-device classifications recorded yet/i,
    );

    // 4. Relaunch UnpolarMacOS and verify site toggle + Custom DecisionSettings persisted, then test Reset confirmation.
    await desktop.closeApp();
    await app.open();
    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await openMacosTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });

    await revealTarget(screen, "unpolar.sites.status.alpha", "down");
    await expect(screen.getByTestId("unpolar.sites.status.alpha")).toContainText(/Off/i);

    await revealTarget(screen, "unpolar.settings.advanced.link", "down");
    await expect(screen.getByTestId("unpolar.settings.advanced.link")).toHaveValue("Custom");
    await screen.getByTestId("unpolar.settings.advanced.link").tap();
    await screen.getByTestId("unpolar.settings.advanced.root").waitFor({ timeout: 20_000 });
    await revealTarget(screen, "unpolar.settings.decisionWait.lateAction.picker", "down");
    await expectMacosSegmentedOptionSelected(screen, "Dim when ready");
    await revealTarget(screen, "unpolar.settings.decisionWait.revision", "down");
    await expect(screen.getByTestId("unpolar.settings.decisionWait.revision")).toContainText(
      /revision 1/i,
    );

    // Cancel Reset to defaults preserves custom values.
    await revealTarget(screen, "unpolar.settings.decisionWait.reset", "down");
    await screen.getByTestId("unpolar.settings.decisionWait.reset").tap();
    await screen.getByTestId("unpolar.settings.decisionWait.reset.cancel").first().tap();
    await expect(screen.getByTestId("unpolar.settings.decisionWait.revision")).toContainText(
      /revision 1/i,
    );
    await revealTarget(screen, "unpolar.settings.decisionWait.lateAction.picker", "up");
    await expectMacosSegmentedOptionSelected(screen, "Dim when ready");

    // Confirm Reset to defaults restores defaults (rev 2) and keeps Tuning Stats empty.
    await revealTarget(screen, "unpolar.settings.decisionWait.reset", "down");
    await screen.getByTestId("unpolar.settings.decisionWait.reset").tap();
    await screen.getByTestId("unpolar.settings.decisionWait.reset.confirm").first().tap();
    await expect(screen.getByTestId("unpolar.settings.decisionWait.revision")).toContainText(
      /revision 2/i,
    );
    await revealTarget(screen, "unpolar.settings.decisionWait.lateAction.picker", "up");
    await expectMacosSegmentedOptionSelected(screen, "Keep visible (cache only)");
    await revealTarget(screen, "unpolar.settings.tuningStats.empty", "down");
    await expect(screen.getByTestId("unpolar.settings.tuningStats.empty")).toBeVisible();

    // Pop back from Advanced to Sites & Settings root so the Settings tab is at its root for withdrawal.
    await screen.getByRole("button", "Back").first().tap();
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });

    // 5. Legal & About: agreement + version, consent summary, AI Notice, Acknowledgements, and review screen.
    await openMacosTab(screen, "Legal & About", "Informacje prawne");
    await screen.getByTestId("unpolar.legalAbout.root").waitFor({ timeout: 20_000 });
    await assertNoForbiddenR1Controls(screen);

    await expect(screen.getByTestId("unpolar.legalAbout.agreementVersion")).toBeVisible();
    await revealTarget(screen, "unpolar.legalAbout.consentRecord.status", "down");
    await expect(screen.getByTestId("unpolar.legalAbout.consentRecord.status")).toBeVisible();
    await revealTarget(screen, "unpolar.legalAbout.aiNotice.body", "down");
    await expect(screen.getByTestId("unpolar.legalAbout.aiNotice.body")).toContainText(
      /Maciej Bajor/i,
    );
    await revealTarget(screen, "unpolar.legalAbout.acknowledgements.preview", "down");
    await expect(screen.getByTestId("unpolar.legalAbout.acknowledgements.preview")).toContainText(
      /unpolar/i,
    );

    await revealTarget(screen, "unpolar.legalAbout.reviewAgreementLink", "up");
    await screen.getByTestId("unpolar.legalAbout.reviewAgreementLink").tap();
    await expect(screen.getByTestId("unpolar.agreement.review.root")).toBeVisible();
    await expect(screen.getByTestId("unpolar.agreement.review.doc.summary")).toContainText(
      /Maciej Bajor/i,
    );

    // 6. Withdraw agreement -> returns to locked Agreement screen while keeping local reset reachable.
    await openMacosTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });
    await revealTarget(screen, "unpolar.settings.agreement.withdrawButton", "down");
    await screen.getByTestId("unpolar.settings.agreement.withdrawButton").tap();
    await screen.getByTestId("unpolar.settings.agreement.withdrawConfirm").first().tap();

    await screen.getByTestId("unpolar.agreement.root").waitFor({ timeout: 20_000 });
    await expect(screen.getByTestId("unpolar.shell.filters.root")).toBeHidden();

    // Confirmed local reset restores clean defaults without re-accepting agreement.
    await revealTarget(screen, "unpolar.localReset.button", "down");
    await screen.getByTestId("unpolar.localReset.button").tap();
    await screen.getByTestId("unpolar.localReset.confirm").first().tap();
    await screen.getByTestId("unpolar.localReset.statusBanner").waitFor({ timeout: 10_000 });
    await expect(screen.getByTestId("unpolar.localReset.statusBanner")).toContainText(
      /restored to defaults/i,
    );

    // 7. Relaunch, re-accept agreement, and confirm Alpha restored On with monotonic Revision 2.
    await desktop.closeApp();
    await app.open();
    await screen.getByTestId("unpolar.agreement.root").waitFor({ timeout: 20_000 });
    await revealTarget(screen, "unpolar.agreement.acceptToggle", "down");
    await screen.getByTestId("unpolar.agreement.acceptToggle").tap();
    await revealTarget(screen, "unpolar.agreement.acceptButton", "down");
    await screen.getByTestId("unpolar.agreement.acceptButton").tap();

    await screen.getByTestId("unpolar.onboarding.root").waitFor({ timeout: 20_000 });
    await revealTarget(screen, "unpolar.onboarding.continueButton", "down");
    await screen.getByTestId("unpolar.onboarding.continueButton").tap();

    await screen.getByTestId("unpolar.shell.filters.root").waitFor({ timeout: 20_000 });
    await openMacosTab(screen, "Sites & Settings", "Strony i ustawienia");
    await screen.getByTestId("unpolar.settings.root").waitFor({ timeout: 20_000 });

    await revealTarget(screen, "unpolar.sites.status.alpha", "down");
    await expect(screen.getByTestId("unpolar.sites.status.alpha")).toContainText(/On/i);
    await revealTarget(screen, "unpolar.settings.preferencesRevision", "down");
    await expect(screen.getByTestId("unpolar.settings.preferencesRevision")).toContainText(
      /Revision 2/i,
    );
  });
});
