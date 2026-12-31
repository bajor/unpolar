import SwiftUI
import Tokens

#if os(macOS)
    import SafariServices
#endif

private enum OnboardingFocusTarget: Hashable {
    case site(String)
    case continueButton
}

/// Post-agreement site-choice and Safari access onboarding screen (`041` Deliver #3, `041-bdd` B6, B8).
/// Shows every supported site initially on, persists toggles immediately to `Sensitive/` preferences,
/// and names only the sites left on in its Safari access guidance.
public struct UnpolarOnboardingSitesView: View {
    #if os(macOS)
        private static let macOSSafariExtensionBundleId = "app.unpolar.macos.safari"
    #endif
    @ObservedObject private var controller: AppAgreementController
    #if os(macOS)
        @State private var safariPreferencesOpenFailed = false
    #endif
    @AccessibilityFocusState private var accessibilityFocus: OnboardingFocusTarget?
    @FocusState private var keyboardFocus: OnboardingFocusTarget?

    public init(controller: AppAgreementController) {
        self.controller = controller
    }

    public var body: some View {
        Form {
            sitesSection
            safariGuidanceSection
            continueSection
        }
        .formStyle(.grouped)
        .navigationTitle(Text("agreement.onboarding.title"))
        .accessibilityIdentifier("unpolar.onboarding.root")
    }

    private var sitesSection: some View {
        Section {
            if let error = controller.agreementError {
                Text(onboardingErrorKey(for: error))
                    .unpolarFont(.note)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.onboarding.errorBanner")
                Button("agreement.onboarding.retry_button") {
                    controller.loadOnAppear()
                }
                .unpolarFont(.note)
                .accessibilityIdentifier("unpolar.onboarding.retryButton")
            }
            ForEach(controller.onboardingSites) { site in
                VStack(alignment: .leading, spacing: 4) {
                    Toggle(
                        isOn: Binding(
                            get: { site.enabled },
                            set: { desired in
                                controller.setOnboardingSiteEnabled(siteId: site.siteId, enabled: desired)
                                accessibilityFocus = .site(site.id)
                                keyboardFocus = .site(site.id)
                            }
                        )
                    ) {
                        Text(site.name)
                            .unpolarFont(.text)
                            .fontWeight(.semibold)
                    }
                    .accessibilityLabel(
                        UnpolarSettingsLocalization.siteSwitchAccessibilityLabel(siteName: site.name)
                    )
                    .accessibilityIdentifier("unpolar.onboarding.site.toggle.\(site.id)")
                    .accessibilityFocused($accessibilityFocus, equals: .site(site.id))
                    .focused($keyboardFocus, equals: .site(site.id))

                    Text(UnpolarSettingsLocalization.readsLine(site.reads))
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("unpolar.onboarding.site.reads.\(site.id)")
                }
                .padding(.vertical, 2)
            }
        } header: {
            Text("agreement.onboarding.sites_section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        } footer: {
            Text("agreement.onboarding.sites_footer")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.onboarding.sitesFooter")
        }
    }

    private var safariGuidanceSection: some View {
        Section {
            Text("agreement.onboarding.safari_warning_explanation")
                .unpolarFont(.note)
                .accessibilityIdentifier("unpolar.onboarding.safariGuidance")

            Text(
                UnpolarAgreementLocalization.onboardingSafariEnabledSitesLine(
                    controller.enabledOnboardingSiteNames
                )
            )
            .unpolarFont(.text)
            .fontWeight(.semibold)
            .accessibilityIdentifier("unpolar.onboarding.safariGuidance.enabledSites")

            Text("settings.safari_access.guidance")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.onboarding.safariGuidance.steps")

            if controller.hasEnabledImportedOnboardingSites {
                Text("agreement.onboarding.safari_imported_guidance")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.onboarding.safariGuidance.importedSites")
            }

            #if os(macOS)
                Button("settings.safari_access.open_macos") {
                    SFSafariApplication.showPreferencesForExtension(
                        withIdentifier: Self.macOSSafariExtensionBundleId
                    ) { error in
                        Task { @MainActor in
                            safariPreferencesOpenFailed = (error != nil)
                        }
                    }
                }
                .unpolarFont(.note)
                .accessibilityIdentifier("unpolar.onboarding.safariGuidance.openSafari")
                if safariPreferencesOpenFailed {
                    Text("settings.safari_access.open_macos_failed")
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("unpolar.onboarding.safariGuidance.openSafariError")
                }
            #endif
        } header: {
            Text("agreement.onboarding.safari_section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }

    private var continueSection: some View {
        Section {
            Button("agreement.onboarding.continue_button") {
                controller.finishOnboarding()
                accessibilityFocus = .continueButton
                keyboardFocus = .continueButton
            }
            .buttonStyle(.borderedProminent)
            .disabled(!controller.canFinishOnboarding)
            .unpolarFont(.text)
            .accessibilityIdentifier("unpolar.onboarding.continueButton")
            .accessibilityFocused($accessibilityFocus, equals: .continueButton)
            .focused($keyboardFocus, equals: .continueButton)
        }
    }

    private func onboardingErrorKey(for error: AppAgreementErrorKind) -> LocalizedStringKey {
        switch error {
        case .legalBundleUnavailable:
            return "agreement.error.bundle_unavailable"
        case .sitePreferenceConflict:
            return "agreement.error.site_conflict"
        case .storageError:
            return "agreement.error.storage"
        }
    }
}
