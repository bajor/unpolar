import SwiftUI
import Tokens

#if os(macOS)
    import SafariServices
#endif

private enum SettingsFocusTarget: Hashable {
    case globalFiltering
    case site(String)
    case refreshButton
    case advancedLink
    case withdrawAgreement
}

/// Native R1 Settings view composing `filter-settings` site switches, `Advanced`,
/// and `consent` agreement review/withdrawal (`040`, `040a`, `041`, `STYLE-01`, `ios-app-ux`, `macos-app-ux`).
/// ux-screen: site-switches
public struct UnpolarSettingsView: View {
    #if os(macOS)
        private static let macOSSafariExtensionBundleId = "app.unpolar.macos.safari"
    #endif
    @ObservedObject private var controller: AppSiteSettingsController
    @ObservedObject private var agreementController: AppAgreementController
    private let onAgreementWithdrawn: (() -> Void)?
    #if os(macOS)
        @State private var safariPreferencesOpenFailed = false
    #endif
    @State private var showingWithdrawConfirmation = false
    @AccessibilityFocusState private var accessibilityFocus: SettingsFocusTarget?
    @FocusState private var keyboardFocus: SettingsFocusTarget?

    public init(
        controller: AppSiteSettingsController,
        agreementController: AppAgreementController,
        onAgreementWithdrawn: (() -> Void)? = nil
    ) {
        self.controller = controller
        self.agreementController = agreementController
        self.onAgreementWithdrawn = onAgreementWithdrawn
    }

    public var body: some View {
        Form {
            sitesSection
            UnpolarSiteImportSectionView(controller: controller)
            advancedSection
            agreementSection
            localResetSection
        }
        .formStyle(.grouped)
        .navigationTitle(Text("settings.title"))
        .accessibilityIdentifier("unpolar.settings.root")
        .onAppear {
            controller.loadOnAppear()
            agreementController.loadOnAppear()
        }
        .modifier(UnpolarSiteManagementAlertsModifier(controller: controller))
        .alert(
            Text("agreement.withdraw.confirm_title"),
            isPresented: $showingWithdrawConfirmation
        ) {
            Button("agreement.withdraw.confirm_action", role: .destructive) {
                let withdrawn = agreementController.withdrawAgreement()
                if !withdrawn {
                    controller.refresh(syncDraftInputs: false)
                }
                accessibilityFocus = .withdrawAgreement
                keyboardFocus = .withdrawAgreement
                if withdrawn {
                    onAgreementWithdrawn?()
                }
            }
            .accessibilityIdentifier("unpolar.settings.agreement.withdrawConfirm")

            Button("settings.import.preview.cancel", role: .cancel) {
                accessibilityFocus = .withdrawAgreement
                keyboardFocus = .withdrawAgreement
            }
            .accessibilityIdentifier("unpolar.settings.agreement.withdrawCancel")
        } message: {
            Text("agreement.withdraw.confirm_message")
        }
    }

    private var sitesSection: some View {
        Section {
            if let alert = controller.preferencesAlert {
                Text(UnpolarSettingsLocalization.conflictMessage(for: alert))
                    .unpolarFont(.note)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.settings.conflict.banner")
            }

            if controller.snapshot.catalogEmpty {
                Text("settings.sites.empty")
                    .unpolarFont(.text)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.settings.sites.empty")
            } else {
                globalFilteringToggle
                if controller.snapshot.sites.isEmpty {
                    Text("settings.sites.all_removed")
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("unpolar.settings.sites.allRemoved")
                } else {
                    ForEach(controller.snapshot.sites) { site in
                        siteRow(site)
                    }
                }
                if controller.snapshot.hasUnknownSafariAccess {
                    safariGuidanceView(identifier: "unpolar.settings.safariGuidance")
                }
                if controller.snapshot.canRestoreDefaults {
                    Button("settings.sites.restore_defaults.button") {
                        controller.prepareRestoreDefaults()
                    }
                    .unpolarFont(.text)
                    .accessibilityIdentifier("unpolar.sites.restoreDefaults")
                }
            }

            HStack {
                Text(
                    UnpolarSettingsLocalization.revisionLine(
                        controller.snapshot.effectiveRevision.preferencesRevision
                    )
                )
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.settings.preferencesRevision")
                Spacer()
                Button("settings.refresh") {
                    controller.refresh(syncDraftInputs: true)
                    accessibilityFocus = .refreshButton
                    keyboardFocus = .refreshButton
                }
                .unpolarFont(.note)
                .accessibilityIdentifier("unpolar.settings.refresh")
                .accessibilityFocused($accessibilityFocus, equals: .refreshButton)
                .focused($keyboardFocus, equals: .refreshButton)
            }
        } header: {
            Text("settings.sites.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.sites.list")
        } footer: {
            Text("settings.sites.activation_note")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.settings.activationNote")
        }
    }

    private var advancedSection: some View {
        Section {
            NavigationLink {
                UnpolarAdvancedSettingsView(controller: controller)
            } label: {
                HStack {
                    Text("settings.advanced.row_title")
                        .unpolarFont(.text)
                    Spacer()
                    Text(
                        controller.snapshot.isWaitSettingsDefault
                            ? "settings.advanced.badge.default"
                            : "settings.advanced.badge.custom"
                    )
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.settings.advanced.badge")
                }
            }
            .accessibilityIdentifier("unpolar.settings.advanced.link")
            .accessibilityValue(
                Text(
                    controller.snapshot.isWaitSettingsDefault
                        ? "settings.advanced.badge.default"
                        : "settings.advanced.badge.custom"
                )
            )
            .accessibilityFocused($accessibilityFocus, equals: .advancedLink)
            .focused($keyboardFocus, equals: .advancedLink)
        } header: {
            Text("settings.advanced.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }
}

extension UnpolarSettingsView {
    private var agreementSection: some View {
        Section {
            if let error = agreementController.agreementError {
                Text(UnpolarAgreementLocalization.errorKey(for: error))
                    .unpolarFont(.note)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.settings.agreement.errorBanner")
            }

            Text(UnpolarAgreementLocalization.versionLine(agreementController.activeAgreementVersion))
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.settings.agreement.version")

            Text(UnpolarAgreementLocalization.digestLine(agreementController.activeCompositeDigestHex))
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.settings.agreement.digest")

            NavigationLink {
                UnpolarAgreementReviewView(controller: agreementController)
            } label: {
                Text("agreement.settings.review_link")
                    .unpolarFont(.text)
            }
            .accessibilityIdentifier("unpolar.settings.agreement.reviewLink")

            NavigationLink {
                UnpolarAcknowledgementsView()
            } label: {
                Text("agreement.settings.acknowledgements_link")
                    .unpolarFont(.text)
            }
            .accessibilityIdentifier("unpolar.settings.agreement.acknowledgementsLink")

            if agreementController.isAuthorized || agreementController.withdrawalFailedPendingRetry {
                Button("agreement.withdraw.button", role: .destructive) {
                    showingWithdrawConfirmation = true
                }
                .unpolarFont(.text)
                .accessibilityIdentifier("unpolar.settings.agreement.withdrawButton")
                .accessibilityFocused($accessibilityFocus, equals: .withdrawAgreement)
                .focused($keyboardFocus, equals: .withdrawAgreement)
            }
        } header: {
            Text("agreement.settings.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.settings.agreement.section")
        } footer: {
            Text("agreement.settings.footer")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.settings.agreement.footer")
        }
    }

    private var localResetSection: some View {
        Section {
            UnpolarLocalResetControlView(settingsController: controller)
        } header: {
            Text("local_reset.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.settings.localReset.section")
        }
    }

    private var globalFilteringToggle: some View {
        Toggle(
            isOn: Binding(
                get: { controller.snapshot.globalFilteringEnabled },
                set: { desired in
                    controller.setGlobalFiltering(enabled: desired)
                    accessibilityFocus = .globalFiltering
                    keyboardFocus = .globalFiltering
                }
            )
        ) {
            Text("settings.all_filtering.label")
                .unpolarFont(.text)
        }
        .disabled(controller.snapshot.isGlobalFilteringDisabled)
        .accessibilityIdentifier("unpolar.settings.globalFiltering.toggle")
        .accessibilityFocused($accessibilityFocus, equals: .globalFiltering)
        .focused($keyboardFocus, equals: .globalFiltering)
    }

    private func siteRow(_ site: AppSiteRowViewState) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Toggle(
                isOn: Binding(
                    get: { site.switchPresentation.isChecked },
                    set: { desired in
                        controller.setSiteFiltering(siteId: site.siteId, enabled: desired)
                        accessibilityFocus = .site(site.id)
                        keyboardFocus = .site(site.id)
                    }
                )
            ) {
                HStack(spacing: 6) {
                    Text(site.name)
                        .unpolarFont(.text)
                        .fontWeight(.semibold)
                    if site.isNew {
                        Text("settings.site.new_badge")
                            .unpolarFont(.note)
                            .foregroundStyle(.secondary)
                            .accessibilityIdentifier("unpolar.sites.new.\(site.id)")
                    }
                }
            }
            .disabled(site.switchPresentation.isDisabled)
            .accessibilityLabel(
                UnpolarSettingsLocalization.siteSwitchAccessibilityLabel(siteName: site.name)
            )
            .accessibilityIdentifier("unpolar.sites.toggle.\(site.id)")
            .accessibilityFocused($accessibilityFocus, equals: .site(site.id))
            .focused($keyboardFocus, equals: .site(site.id))

            Text(UnpolarSettingsLocalization.readsLine(site.reads))
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.sites.reads.\(site.id)")

            siteRowFooter(site)
        }
        .padding(.vertical, 2)
    }

    @ViewBuilder
    private func siteRowFooter(_ site: AppSiteRowViewState) -> some View {
        Text(UnpolarSettingsLocalization.statusLine(for: site.switchPresentation.wording))
            .unpolarFont(.note)
            .accessibilityIdentifier("unpolar.sites.status.\(site.id)")

        HStack {
            if let digestPrefix = site.digestPrefix {
                Text(digestPrefix)
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.sites.digest.\(site.id)")
            }
            Spacer()
            Button("settings.site.remove_button", role: .destructive) {
                controller.requestRemoveSite(site)
            }
            .unpolarFont(.note)
            .accessibilityIdentifier("unpolar.sites.remove.\(site.id)")
        }

        if site.switchPresentation.needsSafariGuidance {
            safariGuidanceView(identifier: "unpolar.sites.guidance.\(site.id)")
        }
    }

    @ViewBuilder
    private func safariGuidanceView(identifier: String) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("settings.safari_access.guidance")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier(identifier)
            #if os(macOS)
                Button("settings.safari_access.open_macos") {
                    let bundleId = Self.macOSSafariExtensionBundleId
                    Task { @MainActor in
                        do {
                            try await SFSafariApplication.showPreferencesForExtension(
                                withIdentifier: bundleId
                            )
                            safariPreferencesOpenFailed = false
                        } catch {
                            safariPreferencesOpenFailed = true
                        }
                    }
                }
                .unpolarFont(.note)
                .accessibilityIdentifier("\(identifier).openSafari")
                if safariPreferencesOpenFailed {
                    Text("settings.safari_access.open_macos_failed")
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("\(identifier).openSafariError")
                }
            #endif
        }
    }
}

/// Shared modal container wrapping `UnpolarSettingsView` with a native Done action for iOS/iPadOS and macOS.
public struct UnpolarSettingsSheetContainer: View {
    private let controller: AppSiteSettingsController
    private let agreementController: AppAgreementController
    private let onDismiss: () -> Void

    public init(
        controller: AppSiteSettingsController,
        agreementController: AppAgreementController,
        onDismiss: @escaping () -> Void
    ) {
        self.controller = controller
        self.agreementController = agreementController
        self.onDismiss = onDismiss
    }

    public var body: some View {
        NavigationStack {
            UnpolarSettingsView(
                controller: controller,
                agreementController: agreementController,
                onAgreementWithdrawn: onDismiss
            )
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("settings.info.done") {
                        UnpolarAppComposition.cleanupFixtureSandboxIfRequested()
                        onDismiss()
                    }
                    .unpolarFont(.text)
                    .accessibilityIdentifier("unpolar.settings.done")
                }
            }
        }
        #if os(macOS)
            .frame(minWidth: 540, minHeight: 680)
        #endif
    }
}

private struct UnpolarSiteManagementAlertsModifier: ViewModifier {
    @ObservedObject var controller: AppSiteSettingsController

    func body(content: Content) -> some View {
        content
            .alert(
                controller.pendingRemovalSite.map {
                    UnpolarSettingsLocalization.removeSiteConfirmationTitle(siteName: $0.name)
                } ?? "",
                isPresented: Binding(
                    get: { controller.pendingRemovalSite != nil },
                    set: { isPresented in
                        if !isPresented { controller.cancelRemoveSite() }
                    }
                ),
                presenting: controller.pendingRemovalSite
            ) { _ in
                Button("settings.site.remove_confirm.action", role: .destructive) {
                    controller.confirmRemoveSite()
                }
                Button("settings.import.preview.cancel", role: .cancel) {
                    controller.cancelRemoveSite()
                }
            } message: { site in
                Text(UnpolarSettingsLocalization.removeSiteConfirmationMessage(siteName: site.name))
            }
            .alert(
                Text("settings.sites.restore_defaults.title"),
                isPresented: Binding(
                    get: { controller.restoreDefaultsPreview != nil },
                    set: { isPresented in
                        if !isPresented { controller.cancelRestoreDefaults() }
                    }
                ),
                presenting: controller.restoreDefaultsPreview
            ) { _ in
                Button("settings.sites.restore_defaults.confirm_action") {
                    controller.confirmRestoreDefaults()
                }
                Button("settings.import.preview.cancel", role: .cancel) {
                    controller.cancelRestoreDefaults()
                }
            } message: { preview in
                Text(UnpolarSettingsLocalization.restoreDefaultsConfirmationMessage(preview: preview))
            }
    }
}
