import FilterSettingsComposition
import SwiftUI
import Tokens

#if os(iOS)
    import UIKit
#elseif os(macOS)
    import AppKit
#endif

/// Import Site (JSON) section + accessible `(i)` AI authoring sheet (`081`, `081-bdd` B1–B5, B11).
/// Strictly zero rename, update-from-source, index, rating, or recommendation controls (`B5`),
/// and zero network calls (`A2`, `SEC-01`).
struct UnpolarSiteImportSectionView: View {
    @ObservedObject var controller: AppSiteSettingsController
    @State private var showingAIInstructionsSheet = false

    var body: some View {
        Section {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text("settings.import.paste_prompt")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                Spacer()
                Button {
                    controller.resetAIInstructionsCopiedFeedback()
                    showingAIInstructionsSheet = true
                } label: {
                    Label(
                        String(localized: "settings.import.ai_info.button_label", bundle: .main),
                        systemImage: "info.circle"
                    )
                    .labelStyle(.iconOnly)
                    .unpolarFont(.text)
                }
                .buttonStyle(.borderless)
                .accessibilityLabel(Text("settings.import.ai_info.button_label"))
                .accessibilityHint(Text("settings.import.ai_info.button_hint"))
                .accessibilityIdentifier("unpolar.import.aiInfo.button")
            }

            TextEditor(text: $controller.pastedDocumentInput)
                .unpolarFont(.text)
                .frame(minHeight: 110)
                .accessibilityLabel(Text("settings.import.paste_field.label"))
                .accessibilityIdentifier("unpolar.import.pasteBox")

            HStack {
                Text("settings.import.one_per_domain_note")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                Spacer()
                Button("settings.import.check_button") {
                    controller.validatePastedDocument()
                }
                .unpolarFont(.text)
                .disabled(
                    controller.pastedDocumentInput
                        .trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                )
                .accessibilityIdentifier("unpolar.import.checkButton")
            }

            if let refusal = controller.importRefusal {
                Text(UnpolarSettingsLocalization.importErrorMessage(for: refusal))
                    .unpolarFont(.note)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.import.refusal")
            }

            if let pending = controller.pendingImport {
                importPreviewCard(pending)
            }
        } header: {
            Text("settings.import.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.import.section")
        } footer: {
            Text("settings.agreement.imported_sites_summary")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.import.agreementSummary")
        }
        .sheet(isPresented: $showingAIInstructionsSheet) {
            SiteImportAIInstructionsSheet(controller: controller) {
                showingAIInstructionsSheet = false
            }
        }
    }

    private func importPreviewCard(
        _ imported: FilterSettingsStoreComposition.ImportedSiteDraft
    ) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("settings.import.preview.title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.import.preview.title")

            Text(imported.document.name)
                .unpolarFont(.text)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.import.preview.name")

            importPreviewPatternsAndSelectors(imported)
            importPreviewDisclosuresAndActions(imported)
        }
        .padding(.vertical, 4)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("unpolar.import.preview")
    }

    @ViewBuilder
    private func importPreviewPatternsAndSelectors(
        _ imported: FilterSettingsStoreComposition.ImportedSiteDraft
    ) -> some View {
        Text("settings.import.preview.matches_label")
            .unpolarFont(.note)
            .fontWeight(.semibold)
        ForEach(Array(imported.document.matches.enumerated()), id: \.offset) { idx, pattern in
            Text(pattern)
                .unpolarFont(.note)
                .accessibilityIdentifier("unpolar.import.preview.match.\(idx)")
        }

        Text("settings.import.preview.selectors_label")
            .unpolarFont(.note)
            .fontWeight(.semibold)
        ForEach(Array(imported.document.items.enumerated()), id: \.offset) { idx, rule in
            VStack(alignment: .leading, spacing: 2) {
                Text(rule.container)
                    .unpolarFont(.note)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.import.preview.container.\(idx)")
                ForEach(Array(rule.text.enumerated()), id: \.offset) { textIdx, selector in
                    Text(selector)
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("unpolar.import.preview.text.\(idx).\(textIdx)")
                }
            }
        }
    }

    @ViewBuilder
    private func importPreviewDisclosuresAndActions(
        _ imported: FilterSettingsStoreComposition.ImportedSiteDraft
    ) -> some View {
        Text(imported.digest.rawValue)
            .unpolarFont(.note)
            .foregroundStyle(.secondary)
            .accessibilityIdentifier("unpolar.import.preview.digest")

        Text("settings.import.preview.format_only_notice")
            .unpolarFont(.note)
            .accessibilityIdentifier("unpolar.import.preview.formatOnlyNotice")

        Text("settings.import.preview.selector_text_notice")
            .unpolarFont(.note)
            .accessibilityIdentifier("unpolar.import.preview.selectorTextNotice")

        HStack(spacing: 12) {
            Button("settings.import.preview.cancel") {
                controller.cancelPendingImport()
            }
            .unpolarFont(.text)
            .accessibilityIdentifier("unpolar.import.preview.cancel")

            Spacer()

            Button("settings.import.preview.confirm") {
                controller.confirmPendingImport()
            }
            .unpolarFont(.text)
            .fontWeight(.semibold)
            .accessibilityIdentifier("unpolar.import.preview.confirm")
        }
    }
}

/// Accessible `(i)` sheet explaining how to ask an AI assistant for a `format: 1` site document
/// and how to paste, preview, confirm, and allow it in Safari (`081`, `081-bdd` B11, `URL-01`).
struct SiteImportAIInstructionsSheet: View {
    @ObservedObject var controller: AppSiteSettingsController
    let onDismiss: () -> Void

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    Text("settings.import.ai_info.title")
                        .unpolarFont(.title)
                        .fontWeight(.semibold)
                        .accessibilityIdentifier("unpolar.import.aiInfo.title")

                    Text("settings.import.ai_info.intro")
                        .unpolarFont(.text)
                        .accessibilityIdentifier("unpolar.import.aiInfo.intro")

                    Button {
                        copyPromptToPasteboard(controller.aiInstructionsPrompt())
                        controller.markAIInstructionsCopied()
                    } label: {
                        Label(
                            String(localized: "settings.import.ai_info.copy_button", bundle: .main),
                            systemImage: "doc.on.doc"
                        )
                        .unpolarFont(.text)
                    }
                    .accessibilityIdentifier("unpolar.import.aiInfo.copyButton")

                    if controller.copiedAIInstructionsFeedback {
                        Text("settings.import.ai_info.copied_feedback")
                            .unpolarFont(.note)
                            .fontWeight(.semibold)
                            .accessibilityIdentifier("unpolar.import.aiInfo.copiedFeedback")
                    }

                    Text("settings.import.ai_info.steps_title")
                        .unpolarFont(.text)
                        .fontWeight(.semibold)

                    Text("settings.import.ai_info.steps_body")
                        .unpolarFont(.text)
                        .accessibilityIdentifier("unpolar.import.aiInfo.steps")

                    Text("settings.import.ai_info.one_per_domain_body")
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("unpolar.import.aiInfo.onePerDomain")
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20)
            }
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("settings.info.done", action: onDismiss)
                        .unpolarFont(.text)
                        .accessibilityIdentifier("unpolar.import.aiInfo.done")
                }
            }
        }
        .accessibilityIdentifier("unpolar.import.aiInfo.sheet")
        #if os(macOS)
            .frame(minWidth: 420, minHeight: 340)
        #endif
    }

    private func copyPromptToPasteboard(_ prompt: String) {
        #if os(iOS)
            UIPasteboard.general.string = prompt
        #elseif os(macOS)
            let pasteboard = NSPasteboard.general
            pasteboard.clearContents()
            pasteboard.setString(prompt, forType: .string)
        #endif
    }
}
