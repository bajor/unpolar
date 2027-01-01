import SwiftUI
import Tokens

private enum AgreementFocusTarget: Hashable {
    case acceptToggle
    case acceptButton
    case declineButton
}

/// Mandatory R1 local-inference agreement screen shown whenever consent is missing or outdated
/// (`041`, `041-bdd` B1–B4, B6, B9–B10, A1–A3, `STYLE-01`, `ios-app-ux`, `macos-app-ux`).
/// ux-screen: agreement
public struct UnpolarAgreementView: View {
    @ObservedObject private var controller: AppAgreementController
    private let settingsController: AppSiteSettingsController?
    @State private var expandedDocuments: [R1LegalDocumentKind: Bool] = [:]
    @AccessibilityFocusState private var accessibilityFocus: AgreementFocusTarget?
    @FocusState private var keyboardFocus: AgreementFocusTarget?

    public init(
        controller: AppAgreementController,
        settingsController: AppSiteSettingsController? = nil
    ) {
        self.controller = controller
        self.settingsController = settingsController
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                headerBlock
                statusBanners
                languagePickerRow
                provenanceBlock
                documentsSection
                acceptanceSection
                if let settingsController {
                    Divider()
                        .padding(.vertical, 4)
                    VStack(alignment: .leading, spacing: 6) {
                        Text("local_reset.section_title")
                            .unpolarFont(.text)
                            .fontWeight(.semibold)
                            .accessibilityIdentifier("unpolar.agreement.localResetSection")
                        UnpolarLocalResetControlView(settingsController: settingsController)
                    }
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 20)
            .padding(.vertical, 12)
        }
        .navigationTitle(Text("agreement.title"))
        #if os(iOS)
            .navigationBarTitleDisplayMode(.inline)
        #endif
        .accessibilityIdentifier("unpolar.agreement.root")
        .onAppear {
            controller.loadOnAppear()
        }
    }

    private var headerBlock: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("app.title")
                .unpolarFont(.title)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.inert.title")
            Text("agreement.header.status")
                .unpolarFont(.text)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.inert.status.body")
            Text("app.skeleton.privacy")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.inert.privacy")
            Text(controller.isOutdated ? "agreement.status.outdated" : "app.skeleton.consent")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.inert.consent")
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("unpolar.inert.status")
    }

    @ViewBuilder
    private var statusBanners: some View {
        if controller.isOutdated {
            Text("agreement.outdated.banner")
                .unpolarFont(.note)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.agreement.outdatedBanner")
        }
        if let error = controller.agreementError {
            Text(UnpolarAgreementLocalization.errorKey(for: error))
                .unpolarFont(.note)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.agreement.errorBanner")
        }
    }

    private var languagePickerRow: some View {
        Picker(
            selection: $controller.selectedLanguage,
            label: Text("agreement.language.label").unpolarFont(.text)
        ) {
            Text("agreement.language.en")
                .unpolarFont(.text)
                .tag(R1LegalLanguage.english)
            Text("agreement.language.pl")
                .unpolarFont(.text)
                .tag(R1LegalLanguage.polish)
        }
        .pickerStyle(.segmented)
        .accessibilityLabel(Text("agreement.language.label"))
        .accessibilityIdentifier("unpolar.agreement.languagePicker")
    }

    private var provenanceBlock: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(
                UnpolarAgreementLocalization.versionLine(controller.activeAgreementVersion)
            )
            .unpolarFont(.note)
            .foregroundStyle(.secondary)
            .accessibilityIdentifier("unpolar.agreement.version")
            Text(
                UnpolarAgreementLocalization.digestLine(controller.activeCompositeDigestHex)
            )
            .unpolarFont(.note)
            .foregroundStyle(.secondary)
            .accessibilityIdentifier("unpolar.agreement.digest")
        }
    }

    private var documentsSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            ForEach(controller.currentLanguageDocuments) { doc in
                if doc.descriptor.kind == .summary {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(UnpolarAgreementLocalization.documentTitle(for: doc.descriptor.kind))
                            .unpolarFont(.text)
                            .fontWeight(.semibold)
                            .accessibilityIdentifier(
                                "unpolar.agreement.doc.\(doc.descriptor.kind.rawValue).title")
                        Text(doc.bodyMarkdown)
                            .unpolarFont(.note)
                            .accessibilityIdentifier(
                                "unpolar.agreement.doc.\(doc.descriptor.kind.rawValue).body")
                    }
                    .padding(.vertical, 4)
                } else {
                    let isExpanded = expandedDocuments[doc.descriptor.kind, default: false]
                    VStack(alignment: .leading, spacing: 6) {
                        Button {
                            expandedDocuments[doc.descriptor.kind] = !isExpanded
                        } label: {
                            HStack {
                                Text(UnpolarAgreementLocalization.documentTitle(for: doc.descriptor.kind))
                                    .unpolarFont(.text)
                                    .fontWeight(.semibold)
                                Spacer()
                                Image(systemName: isExpanded ? "chevron.up" : "chevron.down")
                                    .accessibilityHidden(true)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityIdentifier(
                            "unpolar.agreement.doc.\(doc.descriptor.kind.rawValue).title"
                        )

                        if isExpanded {
                            Text(doc.bodyMarkdown)
                                .unpolarFont(.note)
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .padding(.top, 4)
                                .accessibilityIdentifier(
                                    "unpolar.agreement.doc.\(doc.descriptor.kind.rawValue).body")
                        }
                    }
                    .padding(.vertical, 2)
                }
            }
        }
    }

    private var acceptanceSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            if controller.declinedNoticeVisible {
                Text("agreement.declined.banner")
                    .unpolarFont(.note)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.agreement.declinedBanner")
            }

            Toggle(
                isOn: Binding(
                    get: { controller.hasTickedAcceptance },
                    set: { newValue in
                        controller.hasTickedAcceptance = newValue
                        accessibilityFocus = .acceptToggle
                        keyboardFocus = .acceptToggle
                    }
                )
            ) {
                Text("agreement.accept.checkbox_label")
                    .unpolarFont(.text)
            }
            .accessibilityLabel(Text("agreement.accept.checkbox_label"))
            .accessibilityIdentifier("unpolar.agreement.acceptToggle")
            .accessibilityFocused($accessibilityFocus, equals: .acceptToggle)
            .focused($keyboardFocus, equals: .acceptToggle)

            HStack(spacing: 12) {
                Button("agreement.decline.button") {
                    controller.declineAgreement()
                    accessibilityFocus = .declineButton
                    keyboardFocus = .declineButton
                }
                .buttonStyle(.bordered)
                .unpolarFont(.text)
                .accessibilityIdentifier("unpolar.agreement.declineButton")
                .accessibilityFocused($accessibilityFocus, equals: .declineButton)
                .focused($keyboardFocus, equals: .declineButton)

                Button("agreement.accept.button") {
                    controller.acceptAgreement()
                    accessibilityFocus = .acceptButton
                    keyboardFocus = .acceptButton
                }
                .buttonStyle(.borderedProminent)
                .disabled(!controller.canAccept)
                .unpolarFont(.text)
                .accessibilityIdentifier("unpolar.agreement.acceptButton")
                .accessibilityFocused($accessibilityFocus, equals: .acceptButton)
                .focused($keyboardFocus, equals: .acceptButton)
            }
        }
        .padding(.top, 8)
    }
}

/// Read-only view reachable from Settings showing the active agreement, consent record summary,
/// and all four packaged EN/PL legal texts (`31.5` item 7, `041`).
public struct UnpolarAgreementReviewView: View {
    @ObservedObject private var controller: AppAgreementController

    public init(controller: AppAgreementController) {
        self.controller = controller
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                if let record = controller.recordSummary {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("agreement.record.section_title")
                            .unpolarFont(.text)
                            .fontWeight(.semibold)
                        Text(UnpolarAgreementLocalization.versionLine(record.documentVersion))
                            .unpolarFont(.note)
                            .accessibilityIdentifier("unpolar.agreement.review.version")
                        Text(UnpolarAgreementLocalization.digestLine(record.documentDigestHex))
                            .unpolarFont(.note)
                            .accessibilityIdentifier("unpolar.agreement.review.digest")
                        Text(
                            UnpolarAgreementLocalization.recordedAtLine(
                                recordedAtUtc: record.recordedAtUtc,
                                appVersion: record.appVersion
                            )
                        )
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("unpolar.agreement.review.recordedAt")
                    }
                }

                Picker(
                    selection: $controller.selectedLanguage,
                    label: Text("agreement.language.label").unpolarFont(.text)
                ) {
                    Text("agreement.language.en")
                        .unpolarFont(.text)
                        .tag(R1LegalLanguage.english)
                    Text("agreement.language.pl")
                        .unpolarFont(.text)
                        .tag(R1LegalLanguage.polish)
                }
                .pickerStyle(.segmented)
                .accessibilityIdentifier("unpolar.agreement.review.languagePicker")

                ForEach(controller.currentLanguageDocuments) { doc in
                    VStack(alignment: .leading, spacing: 6) {
                        Text(UnpolarAgreementLocalization.documentTitle(for: doc.descriptor.kind))
                            .unpolarFont(.text)
                            .fontWeight(.semibold)
                        Text(doc.bodyMarkdown)
                            .unpolarFont(.note)
                            .accessibilityIdentifier(
                                "unpolar.agreement.review.doc.\(doc.descriptor.kind.rawValue)")
                    }
                    .padding(.vertical, 4)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(20)
        }
        .navigationTitle(Text("agreement.review.title"))
        .accessibilityIdentifier("unpolar.agreement.review.root")
    }
}

/// Read-only view displaying the packaged `ACKNOWLEDGEMENTS.md` notices (`31.5` item 7, `31.6`, `LIC-01`).
public struct UnpolarAcknowledgementsView: View {
    private let acknowledgementsText: String?

    public init(bundle: Bundle = .main) {
        self.acknowledgementsText = R1LegalBundle.loadAcknowledgementsText(bundle: bundle)
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                if let acknowledgementsText {
                    Text(acknowledgementsText)
                        .unpolarFont(.note)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .accessibilityIdentifier("unpolar.acknowledgements.body")
                } else {
                    Text("agreement.acknowledgements.unavailable")
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("unpolar.acknowledgements.unavailable")
                }
            }
            .padding(20)
        }
        .navigationTitle(Text("agreement.acknowledgements.title"))
        .accessibilityIdentifier("unpolar.acknowledgements.root")
    }
}

/// Localized formatters for agreement, onboarding, and withdrawal screens (`041`, EN/PL parity).
public enum UnpolarAgreementLocalization: Sendable {
    private static func localized(_ key: String.LocalizationValue) -> String {
        String(localized: key, bundle: .main)
    }

    public static func documentTitle(for kind: R1LegalDocumentKind) -> String {
        switch kind {
        case .summary: return localized("agreement.doc.summary.title")
        case .termsOfUse: return localized("agreement.doc.terms.title")
        case .privacyPolicy: return localized("agreement.doc.privacy.title")
        case .aiNotice: return localized("agreement.doc.ai_notice.title")
        }
    }

    public static func versionLine(_ version: String) -> String {
        String(format: localized("agreement.version_format"), version)
    }

    public static func digestLine(_ digestHex: String) -> String {
        String(format: localized("agreement.digest_format"), digestHex)
    }

    public static func recordedAtLine(recordedAtUtc: String, appVersion: String) -> String {
        String(format: localized("agreement.recorded_at_format"), recordedAtUtc, appVersion)
    }

    public static func errorKey(for error: AppAgreementErrorKind) -> LocalizedStringKey {
        switch error {
        case .legalBundleUnavailable:
            return "agreement.error.bundle_unavailable"
        case .consentStorageError:
            return "agreement.error.storage"
        case .withdrawFailed:
            return "agreement.error.withdraw_failed"
        case .sitePreferencesUnreadable:
            return "agreement.error.site_preferences_unreadable"
        case .sitePreferenceConflict:
            return "agreement.error.site_conflict"
        }
    }

    public static func onboardingSafariEnabledSitesLine(_ siteNames: [String]) -> String {
        if siteNames.isEmpty {
            return localized("agreement.onboarding.safari_sites_none")
        }
        return String(
            format: localized("agreement.onboarding.safari_sites_format"),
            siteNames.joined(separator: ", ")
        )
    }
}
