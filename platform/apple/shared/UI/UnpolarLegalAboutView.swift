import SwiftUI
import Tokens

/// Dedicated **Legal & About** top-level screen rendering all four required legal elements
/// (active agreement + version, local consent record summary, local-inference AI Notice, generated
/// Acknowledgements) plus the read-only active model provenance row populated in task `074`
/// (`041a` Deliver #1, `B4`, `31.5`, `31.6`, `LIC-01`).
public struct UnpolarLegalAboutView: View {
    @ObservedObject private var agreementController: AppAgreementController
    @ObservedObject private var modelPrepController: AppModelPreparationController
    private let acknowledgementsText: String?

    public init(
        agreementController: AppAgreementController,
        modelPrepController: AppModelPreparationController,
        bundle: Bundle = .main
    ) {
        self.agreementController = agreementController
        self.modelPrepController = modelPrepController
        self.acknowledgementsText = R1LegalBundle.loadAcknowledgementsText(bundle: bundle)
    }

    public var body: some View {
        Form {
            agreementSection
            consentRecordSection
            aiNoticeSection
            acknowledgementsSection
            modelProvenanceSection
        }
        .formStyle(.grouped)
        .navigationTitle(Text("shell.tab.legal_about"))
        .accessibilityIdentifier("unpolar.legalAbout.root")
        .onAppear {
            agreementController.loadOnAppear()
            modelPrepController.loadOnAppear()
        }
    }

    private var agreementSection: some View {
        Section {
            Picker(
                selection: $agreementController.selectedLanguage,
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
            .accessibilityIdentifier("unpolar.legalAbout.languagePicker")

            Text(UnpolarAgreementLocalization.versionLine(agreementController.activeAgreementVersion))
                .unpolarFont(.note)
                .accessibilityIdentifier("unpolar.legalAbout.agreementVersion")

            Text(UnpolarAgreementLocalization.digestLine(agreementController.activeCompositeDigestHex))
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.legalAbout.agreementDigest")

            NavigationLink {
                UnpolarAgreementReviewView(controller: agreementController)
            } label: {
                Text("agreement.settings.review_link")
                    .unpolarFont(.text)
            }
            .accessibilityIdentifier("unpolar.legalAbout.reviewAgreementLink")
        } header: {
            Text("legal_about.section.agreement")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }

    private var consentRecordSection: some View {
        Section {
            if let record = agreementController.recordSummary {
                Text(
                    record.isAccepted
                        ? "legal_about.consent.state_accepted"
                        : "legal_about.consent.state_withdrawn"
                )
                .unpolarFont(.text)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.legalAbout.consentRecord.status")

                Text(UnpolarAgreementLocalization.versionLine(record.documentVersion))
                    .unpolarFont(.note)
                    .accessibilityIdentifier("unpolar.legalAbout.consentRecord.version")

                Text(
                    UnpolarAgreementLocalization.recordedAtLine(
                        recordedAtUtc: record.recordedAtUtc,
                        appVersion: record.appVersion
                    )
                )
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.legalAbout.consentRecord.recordedAt")
            } else {
                Text("legal_about.consent.state_absent")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.legalAbout.consentRecord.status")
            }
        } header: {
            Text("agreement.record.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }

    private var aiNoticeSection: some View {
        Section {
            if let aiDoc = agreementController.legalBundle?.document(
                language: agreementController.selectedLanguage,
                kind: .aiNotice
            ) {
                Text(aiDoc.bodyMarkdown)
                    .unpolarFont(.note)
                    .accessibilityIdentifier("unpolar.legalAbout.aiNotice.body")
            } else {
                Text("agreement.error.bundle_unavailable")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.legalAbout.aiNotice.body")
            }
        } header: {
            Text("agreement.doc.ai_notice.title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }

    private var acknowledgementsSection: some View {
        Section {
            if let acknowledgementsText {
                let preview =
                    String(acknowledgementsText.prefix(240))
                    + (acknowledgementsText.count > 240 ? "…" : "")
                Text(preview)
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.legalAbout.acknowledgements.preview")
            } else {
                Text("agreement.acknowledgements.unavailable")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("unpolar.legalAbout.acknowledgements.preview")
            }

            NavigationLink {
                UnpolarAcknowledgementsView()
            } label: {
                Text("agreement.settings.acknowledgements_link")
                    .unpolarFont(.text)
            }
            .accessibilityIdentifier("unpolar.legalAbout.acknowledgements.link")
        } header: {
            Text("agreement.acknowledgements.title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }

    private var modelProvenanceSection: some View {
        Section {
            Text(provenanceLine)
                .unpolarFont(.note)
                .accessibilityIdentifier("unpolar.legalAbout.modelProvenance")
            Text("legal_about.model_provenance.note")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.legalAbout.modelProvenance.note")
        } header: {
            Text("legal_about.section.model_provenance")
                .unpolarFont(.text)
                .fontWeight(.semibold)
        }
    }

    private var provenanceLine: String {
        let summary = modelPrepController.provenance
        if let modelId = summary.modelId, let profile = summary.profile {
            let digestSuffix = summary.tupleDigestPrefix.map { " (\($0))" } ?? ""
            return String(
                format: String(localized: "legal_about.model_provenance.bundled_format", bundle: .main),
                modelId, profile, digestSuffix
            )
        }
        return String(localized: "legal_about.model_provenance.pending", bundle: .main)
    }
}
