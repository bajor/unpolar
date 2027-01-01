import SwiftUI
import Tokens

/// Top-level R1 navigation destinations uniting Filters, Sites & Settings, and Legal & About (`041a`).
public enum UnpolarShellTab: String, CaseIterable, Hashable, Sendable {
    case filters
    case settings
    case legalAbout
}

private enum FiltersShellFocusTarget: Hashable {
    case prepareButton
    case retryButton
    case openSettings
}

/// Top-level cross-platform R1 app shell uniting Filters (ready empty state until task `074`),
/// Sites & Settings (tasks `040`, `040a`, `041`, `081`, and `041a` reset), and **Legal & About**
/// (`041a` Deliver #1–#4, `B1`–`B4`, `ios-app-ux`, `macos-app-ux`).
public struct UnpolarAppShellView: View {
    @ObservedObject private var agreementController: AppAgreementController
    @ObservedObject private var settingsController: AppSiteSettingsController
    @ObservedObject private var modelPrepController: AppModelPreparationController
    @State private var selectedTab: UnpolarShellTab = .filters

    public init(
        agreementController: AppAgreementController,
        settingsController: AppSiteSettingsController,
        modelPrepController: AppModelPreparationController
    ) {
        self.agreementController = agreementController
        self.settingsController = settingsController
        self.modelPrepController = modelPrepController
    }

    public var body: some View {
        TabView(selection: $selectedTab) {
            NavigationStack {
                UnpolarFiltersShellView(
                    agreementController: agreementController,
                    settingsController: settingsController,
                    modelPrepController: modelPrepController,
                    onOpenSettings: { selectedTab = .settings }
                )
            }
            .tabItem {
                Label("shell.tab.filters", systemImage: "line.3.horizontal.decrease.circle")
            }
            .tag(UnpolarShellTab.filters)
            .accessibilityIdentifier("unpolar.shell.tab.filters")

            NavigationStack {
                UnpolarSettingsView(
                    controller: settingsController,
                    agreementController: agreementController,
                    onAgreementWithdrawn: { selectedTab = .filters }
                )
            }
            .tabItem {
                Label("shell.tab.settings", systemImage: "gearshape")
            }
            .tag(UnpolarShellTab.settings)
            .accessibilityIdentifier("unpolar.shell.tab.settings")

            NavigationStack {
                UnpolarLegalAboutView(
                    agreementController: agreementController,
                    modelPrepController: modelPrepController
                )
            }
            .tabItem {
                Label("shell.tab.legal_about", systemImage: "doc.text")
            }
            .tag(UnpolarShellTab.legalAbout)
            .accessibilityIdentifier("unpolar.shell.tab.legalAbout")
        }
        .accessibilityIdentifier("unpolar.shell.root")
        .onChange(of: selectedTab) { oldValue, newValue in
            #if DEBUG
                if oldValue == .settings && newValue != .settings {
                    UnpolarAppComposition.cleanupFixtureSandboxIfRequested()
                }
            #endif
        }
    }
}

/// Filters landing tab combining first-launch `ModelPreparation` UX, Safari setup guide,
/// and the clear R1 empty-filter handoff (`041a` Deliver #1–#3, `B1`).
public struct UnpolarFiltersShellView: View {
    @ObservedObject private var agreementController: AppAgreementController
    @ObservedObject private var settingsController: AppSiteSettingsController
    @ObservedObject private var modelPrepController: AppModelPreparationController
    private let onOpenSettings: () -> Void
    @AccessibilityFocusState private var accessibilityFocus: FiltersShellFocusTarget?
    @FocusState private var keyboardFocus: FiltersShellFocusTarget?

    public init(
        agreementController: AppAgreementController,
        settingsController: AppSiteSettingsController,
        modelPrepController: AppModelPreparationController,
        onOpenSettings: @escaping () -> Void
    ) {
        self.agreementController = agreementController
        self.settingsController = settingsController
        self.modelPrepController = modelPrepController
        self.onOpenSettings = onOpenSettings
    }

    public var body: some View {
        Form {
            modelPreparationSection
            filtersEmptyStateSection
            safariSetupSection
        }
        .formStyle(.grouped)
        .navigationTitle(Text("shell.tab.filters"))
        .accessibilityIdentifier("unpolar.shell.filters.root")
        .onAppear {
            modelPrepController.loadOnAppear()
        }
    }

    private var modelPreparationSection: some View {
        Section {
            switch modelPrepController.state {
            case .needsPreparation:
                Text("model_prep.needs_preparation.banner")
                    .unpolarFont(.text)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.modelPrep.needsPreparationBanner")
                Text("model_prep.needs_preparation.detail")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.modelPrep.needsPreparationDetail")
                Button("model_prep.prepare_button") {
                    modelPrepController.startPreparation()
                    accessibilityFocus = .prepareButton
                    keyboardFocus = .prepareButton
                }
                .buttonStyle(.borderedProminent)
                .unpolarFont(.text)
                .accessibilityIdentifier("unpolar.modelPrep.prepareButton")
                .accessibilityFocused($accessibilityFocus, equals: .prepareButton)
                .focused($keyboardFocus, equals: .prepareButton)

            case .preparing(let fraction, let step):
                VStack(alignment: .leading, spacing: 6) {
                    if let fraction {
                        ProgressView(value: fraction, total: 1.0)
                            .accessibilityIdentifier("unpolar.modelPrep.progressView")
                    } else {
                        ProgressView()
                            .accessibilityIdentifier("unpolar.modelPrep.progressView")
                    }
                    Text(stepKey(for: step))
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("unpolar.modelPrep.progressStep")
                }

            case .ready:
                Text("model_prep.ready.status")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.modelPrep.readyStatus")

            case .failed(let kind):
                Text(errorKey(for: kind))
                    .unpolarFont(.note)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.modelPrep.errorBanner")
                Button("model_prep.retry_button") {
                    modelPrepController.startPreparation()
                    accessibilityFocus = .retryButton
                    keyboardFocus = .retryButton
                }
                .buttonStyle(.borderedProminent)
                .unpolarFont(.text)
                .accessibilityIdentifier("unpolar.modelPrep.retryButton")
                .accessibilityFocused($accessibilityFocus, equals: .retryButton)
                .focused($keyboardFocus, equals: .retryButton)
            }
        } header: {
            Text("model_prep.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }

    private var filtersEmptyStateSection: some View {
        Section {
            Text("shell.filters.empty_state")
                .unpolarFont(.text)
                .accessibilityIdentifier("unpolar.shell.filters.emptyState")

            Text("shell.filters.empty_detail")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.shell.filters.emptyDetail")

            Text(
                agreementController.isAuthorized
                    ? "agreement.status.accepted"
                    : "app.skeleton.consent"
            )
            .unpolarFont(.note)
            .foregroundStyle(.secondary)
            .accessibilityIdentifier("unpolar.inert.consent")

            Button("shell.filters.manage_sites_button") {
                onOpenSettings()
                accessibilityFocus = .openSettings
                keyboardFocus = .openSettings
            }
            .buttonStyle(.bordered)
            .unpolarFont(.text)
            .accessibilityIdentifier("unpolar.settings.open")
            .accessibilityFocused($accessibilityFocus, equals: .openSettings)
            .focused($keyboardFocus, equals: .openSettings)
        } header: {
            Text("shell.filters.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }

    private var safariSetupSection: some View {
        let hasEnabledImported = settingsController.snapshot.sites.contains {
            $0.isImported && $0.switchPresentation.isChecked
        }
        return Section {
            UnpolarSafariSetupGuideView(
                idPrefix: "unpolar.shell.safariSetup",
                enabledBuiltInDomains: settingsController.enabledBuiltInDomains,
                hasEnabledImportedSites: hasEnabledImported
            )
        } header: {
            Text("safari_setup.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }

    private func stepKey(for step: ModelPreparationStep) -> LocalizedStringKey {
        switch step {
        case .verifyingBundle:
            return "model_prep.step.verifying"
        case .runningSelfCheck:
            return "model_prep.step.self_check"
        case .savingStamp:
            return "model_prep.step.saving_stamp"
        }
    }

    private func errorKey(for kind: ModelPreparationFailureKind) -> LocalizedStringKey {
        switch kind {
        case .enginePendingWiring:
            return "model_prep.error.pending_wiring"
        case .stampStorageError:
            return "model_prep.error.storage"
        case .verificationFailed:
            return "model_prep.error.verification_failed"
        }
    }
}
