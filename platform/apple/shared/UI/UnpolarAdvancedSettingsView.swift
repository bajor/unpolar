import FilterSettingsComposition
import SharedContracts
import SwiftUI
import Tokens

private enum AdvancedFocusTarget: Hashable {
    case timeoutInfo
    case timeoutStepper
    case lateActionInfo
    case windowInfo
    case windowStepper
    case lookaheadInfo
    case lookaheadStepper
    case maxVisibleInfo
    case maxVisibleStepper
    case capInfo
    case capStepper
    case cacheInfo
    case cacheStepper
    case saveDecisionSettings
    case resetDefaults
    case refreshStats
    case resetStats
}

private struct AdvancedNumericRowSpec {
    let titleKey: LocalizedStringKey
    let rangeKey: LocalizedStringKey
    let infoTopic: DecisionSettingInfoTopic
    let infoHelpKey: LocalizedStringKey
    let focusTarget: AdvancedFocusTarget
    let stepperFocusTarget: AdvancedFocusTarget
    let fieldLabelKey: LocalizedStringKey
    let stepperLabelKey: LocalizedStringKey
    let prefix: String
    let onIncrement: () -> Void
    let onDecrement: () -> Void
}

/// Settings -> Advanced view hosting all seven device-local `DecisionSettings` controls,
/// confirmation-gated Reset to defaults, and strictly local Tuning Stats (`040a`, `ADR-0097`, `STYLE-01`).
/// ux-screen: decision-wait-settings
public struct UnpolarAdvancedSettingsView: View {
    @ObservedObject private var controller: AppSiteSettingsController
    @State private var activeInfoTopic: DecisionSettingInfoTopic?
    @State private var lastInfoTopic: DecisionSettingInfoTopic?
    @State private var showingResetDefaultsConfirmation = false
    @AccessibilityFocusState private var accessibilityFocus: AdvancedFocusTarget?
    @FocusState private var keyboardFocus: AdvancedFocusTarget?

    public init(controller: AppSiteSettingsController) {
        self.controller = controller
    }

    public var body: some View {
        Form {
            controlsSection
            tuningStatsSection
        }
        .formStyle(.grouped)
        .navigationTitle(Text("settings.advanced.title"))
        .accessibilityIdentifier("unpolar.settings.advanced.root")
        .onAppear {
            controller.loadAdvancedOnAppear()
        }
        .sheet(item: $activeInfoTopic, onDismiss: restoreFocusAfterInfoDismiss) { topic in
            DecisionSettingInfoSheet(topic: topic) {
                activeInfoTopic = nil
            }
        }
        .alert(
            Text("settings.decision_wait.reset.confirm_title"),
            isPresented: $showingResetDefaultsConfirmation
        ) {
            Button("settings.decision_wait.reset.confirm_action", role: .destructive) {
                controller.confirmResetDecisionSettingsToDefaults()
                accessibilityFocus = .resetDefaults
                keyboardFocus = .resetDefaults
            }
            .accessibilityIdentifier("unpolar.settings.decisionWait.reset.confirm")

            Button("settings.decision_wait.reset.cancel", role: .cancel) {
                accessibilityFocus = .resetDefaults
                keyboardFocus = .resetDefaults
            }
            .accessibilityIdentifier("unpolar.settings.decisionWait.reset.cancel")
        } message: {
            Text("settings.decision_wait.reset.confirm_message")
        }
    }

    private var controlsSection: some View {
        Section {
            numericRow(timeoutSpec, text: $controller.timeoutSecondsInput)
            lateDecisionActionRow
            numericRow(windowSpec, text: $controller.windowItemsInput)
            numericRow(lookaheadSpec, text: $controller.lookaheadItemsInput)
            numericRow(maxVisibleSpec, text: $controller.maxVisibleItemsInput)
            numericRow(capSpec, text: $controller.classificationCapInput)
            numericRow(cacheSpec, text: $controller.cacheEntriesInput)

            if let error = controller.decisionSettingsError {
                Text(UnpolarSettingsLocalization.decisionErrorMessage(for: error))
                    .unpolarFont(.note)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.settings.decisionWait.error")
            }

            HStack {
                Text(
                    UnpolarSettingsLocalization.decisionRevisionLine(
                        controller.snapshot.effectiveRevision.decisionSettingsRevision
                    )
                )
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.settings.decisionWait.revision")
                Spacer()
                Button("settings.decision_wait.save") {
                    controller.saveDraftDecisionSettings()
                    accessibilityFocus = .saveDecisionSettings
                    keyboardFocus = .saveDecisionSettings
                }
                .unpolarFont(.text)
                .accessibilityIdentifier("unpolar.settings.decisionWait.save")
                .accessibilityFocused($accessibilityFocus, equals: .saveDecisionSettings)
                .focused($keyboardFocus, equals: .saveDecisionSettings)
            }

            Button("settings.decision_wait.reset.button", role: .destructive) {
                showingResetDefaultsConfirmation = true
            }
            .unpolarFont(.text)
            .accessibilityIdentifier("unpolar.settings.decisionWait.reset")
            .accessibilityFocused($accessibilityFocus, equals: .resetDefaults)
            .focused($keyboardFocus, equals: .resetDefaults)
        } header: {
            Text("settings.decision_wait.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.settings.decisionWait")
        } footer: {
            Text("settings.decision_wait.device_only_footer")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.settings.decisionWait.deviceOnly")
        }
    }

    private var lateDecisionActionRow: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text("settings.decision_wait.late_action.label")
                    .unpolarFont(.text)
                    .fontWeight(.semibold)
                Spacer()
                infoButton(
                    topic: .lateDecisionAction,
                    helpKey: "settings.decision_wait.late_action.info_help",
                    prefix: "lateAction",
                    focusTarget: .lateActionInfo
                )
            }

            Text("settings.decision_wait.late_action.range")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)

            Picker(
                selection: $controller.lateDecisionActionInput,
                label: Text("settings.decision_wait.late_action.label").unpolarFont(.text)
            ) {
                ForEach(LateDecisionAction.allCases, id: \.self) { action in
                    Text(UnpolarSettingsLocalization.lateDecisionActionLabel(for: action))
                        .unpolarFont(.text)
                        .tag(action)
                }
            }
            .pickerStyle(.segmented)
            .accessibilityIdentifier("unpolar.settings.decisionWait.lateAction.picker")
        }
        .padding(.vertical, 2)
    }

    private var tuningStatsSection: some View {
        Section {
            TuningStatsMetricsContent(summary: controller.tuningSummary)

            Button("settings.tuning_stats.refresh") {
                controller.refreshTuningStats()
                accessibilityFocus = .refreshStats
                keyboardFocus = .refreshStats
            }
            .unpolarFont(.text)
            .accessibilityIdentifier("unpolar.settings.tuningStats.refresh")
            .accessibilityFocused($accessibilityFocus, equals: .refreshStats)
            .focused($keyboardFocus, equals: .refreshStats)

            Button("settings.tuning_stats.reset", role: .destructive) {
                controller.resetTuningStats()
                accessibilityFocus = .resetStats
                keyboardFocus = .resetStats
            }
            .unpolarFont(.text)
            .accessibilityIdentifier("unpolar.settings.tuningStats.reset")
            .accessibilityFocused($accessibilityFocus, equals: .resetStats)
            .focused($keyboardFocus, equals: .resetStats)
        } header: {
            Text("settings.tuning_stats.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.settings.tuningStats")
        } footer: {
            Text("settings.tuning_stats.footer")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.settings.tuningStats.footer")
        }
    }
}

private struct TuningStatsMetricsContent: View {
    let summary: FilterSettingsStoreComposition.TuningSummary

    var body: some View {
        if summary.isEmpty {
            Text("settings.tuning_stats.empty")
                .unpolarFont(.text)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.settings.tuningStats.empty")
        } else {
            statsRow(
                titleKey: "settings.tuning_stats.speed.label",
                value: UnpolarSettingsLocalization.speedLine(summary),
                identifier: "unpolar.settings.tuningStats.speed"
            )
            statsRow(
                titleKey: "settings.tuning_stats.timeliness.label",
                value: UnpolarSettingsLocalization.timelinessLine(summary),
                identifier: "unpolar.settings.tuningStats.timeliness"
            )
            statsRow(
                titleKey: "settings.tuning_stats.cache.label",
                value: UnpolarSettingsLocalization.cacheLine(summary),
                identifier: "unpolar.settings.tuningStats.cache"
            )
            statsRow(
                titleKey: "settings.tuning_stats.prefetch.label",
                value: UnpolarSettingsLocalization.prefetchLine(summary),
                identifier: "unpolar.settings.tuningStats.prefetch"
            )
            statsRow(
                titleKey: "settings.tuning_stats.throttles.label",
                value: UnpolarSettingsLocalization.throttlesLine(summary),
                identifier: "unpolar.settings.tuningStats.throttles"
            )
            if !summary.hints.isEmpty {
                VStack(alignment: .leading, spacing: 6) {
                    Text("settings.tuning_stats.hints.label")
                        .unpolarFont(.text)
                        .fontWeight(.semibold)
                        .accessibilityIdentifier("unpolar.settings.tuningStats.hints")
                    ForEach(Array(summary.hints.enumerated()), id: \.offset) { idx, hint in
                        Text(UnpolarSettingsLocalization.tuningHintMessage(for: hint))
                            .unpolarFont(.note)
                            .accessibilityIdentifier("unpolar.settings.tuningStats.hint.\(idx)")
                    }
                }
                .padding(.vertical, 2)
            }
        }
    }

    private func statsRow(
        titleKey: LocalizedStringKey,
        value: String,
        identifier: String
    ) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(titleKey)
                .unpolarFont(.text)
                .fontWeight(.semibold)
            Text(value)
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier(identifier)
        }
        .padding(.vertical, 2)
    }
}

extension UnpolarAdvancedSettingsView {

    private func numericRow(_ spec: AdvancedNumericRowSpec, text: Binding<String>) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(spec.titleKey)
                    .unpolarFont(.text)
                    .fontWeight(.semibold)
                Spacer()
                infoButton(
                    topic: spec.infoTopic,
                    helpKey: spec.infoHelpKey,
                    prefix: spec.prefix,
                    focusTarget: spec.focusTarget
                )
            }

            Text(spec.rangeKey)
                .unpolarFont(.note)
                .foregroundStyle(.secondary)

            HStack(spacing: 12) {
                TextField(spec.fieldLabelKey, text: text)
                    .unpolarFont(.text)
                    .textFieldStyle(.roundedBorder)
                    #if os(iOS)
                        .keyboardType(.numbersAndPunctuation)
                    #endif
                    .accessibilityLabel(spec.fieldLabelKey)
                    .accessibilityIdentifier("unpolar.settings.decisionWait.\(spec.prefix).field")
                    .onSubmit {
                        controller.saveDraftDecisionSettings()
                        accessibilityFocus = .saveDecisionSettings
                    }
                Stepper(onIncrement: spec.onIncrement, onDecrement: spec.onDecrement) {
                    Text(spec.stepperLabelKey)
                        .unpolarFont(.note)
                }
                .labelsHidden()
                .accessibilityLabel(spec.stepperLabelKey)
                .accessibilityIdentifier("unpolar.settings.decisionWait.\(spec.prefix).stepper")
                .accessibilityFocused($accessibilityFocus, equals: spec.stepperFocusTarget)
                .focused($keyboardFocus, equals: spec.stepperFocusTarget)
            }
        }
        .padding(.vertical, 2)
    }

    private func infoButton(
        topic: DecisionSettingInfoTopic,
        helpKey: LocalizedStringKey,
        prefix: String,
        focusTarget: AdvancedFocusTarget
    ) -> some View {
        Button {
            lastInfoTopic = topic
            activeInfoTopic = topic
        } label: {
            Label(
                UnpolarSettingsLocalization.infoTitle(for: topic),
                systemImage: "info.circle"
            )
            .labelStyle(.iconOnly)
            .unpolarFont(.text)
        }
        .buttonStyle(.borderless)
        .accessibilityLabel(UnpolarSettingsLocalization.infoTitle(for: topic))
        .accessibilityHint(helpKey)
        .accessibilityIdentifier("unpolar.settings.decisionWait.\(prefix).info")
        .accessibilityFocused($accessibilityFocus, equals: focusTarget)
        .focused($keyboardFocus, equals: focusTarget)
    }

    private func restoreFocusAfterInfoDismiss() {
        let target: AdvancedFocusTarget =
            switch lastInfoTopic {
            case .timeout: .timeoutInfo
            case .lateDecisionAction: .lateActionInfo
            case .window: .windowInfo
            case .lookahead: .lookaheadInfo
            case .maxVisible: .maxVisibleInfo
            case .classificationCap: .capInfo
            case .cache: .cacheInfo
            case nil: .saveDecisionSettings
            }
        accessibilityFocus = target
        keyboardFocus = target
    }
}

extension UnpolarAdvancedSettingsView {
    private var timeoutSpec: AdvancedNumericRowSpec {
        AdvancedNumericRowSpec(
            titleKey: "settings.decision_wait.timeout.label",
            rangeKey: "settings.decision_wait.timeout.range",
            infoTopic: .timeout,
            infoHelpKey: "settings.decision_wait.timeout.info_help",
            focusTarget: .timeoutInfo,
            stepperFocusTarget: .timeoutStepper,
            fieldLabelKey: "settings.decision_wait.timeout.field_label",
            stepperLabelKey: "settings.decision_wait.timeout.stepper_label",
            prefix: "timeout",
            onIncrement: {
                controller.stepTimeoutSeconds(by: controller.bounds.timeoutSecondsStep)
                accessibilityFocus = .timeoutStepper
            },
            onDecrement: {
                controller.stepTimeoutSeconds(by: -controller.bounds.timeoutSecondsStep)
                accessibilityFocus = .timeoutStepper
            }
        )
    }

    private var windowSpec: AdvancedNumericRowSpec {
        AdvancedNumericRowSpec(
            titleKey: "settings.decision_wait.window.label",
            rangeKey: "settings.decision_wait.window.range",
            infoTopic: .window,
            infoHelpKey: "settings.decision_wait.window.info_help",
            focusTarget: .windowInfo,
            stepperFocusTarget: .windowStepper,
            fieldLabelKey: "settings.decision_wait.window.field_label",
            stepperLabelKey: "settings.decision_wait.window.stepper_label",
            prefix: "window",
            onIncrement: {
                controller.stepWindowItems(by: 1)
                accessibilityFocus = .windowStepper
            },
            onDecrement: {
                controller.stepWindowItems(by: -1)
                accessibilityFocus = .windowStepper
            }
        )
    }

    private var lookaheadSpec: AdvancedNumericRowSpec {
        AdvancedNumericRowSpec(
            titleKey: "settings.decision_wait.lookahead.label",
            rangeKey: "settings.decision_wait.lookahead.range",
            infoTopic: .lookahead,
            infoHelpKey: "settings.decision_wait.lookahead.info_help",
            focusTarget: .lookaheadInfo,
            stepperFocusTarget: .lookaheadStepper,
            fieldLabelKey: "settings.decision_wait.lookahead.field_label",
            stepperLabelKey: "settings.decision_wait.lookahead.stepper_label",
            prefix: "lookahead",
            onIncrement: {
                controller.stepLookaheadItems(by: 1)
                accessibilityFocus = .lookaheadStepper
            },
            onDecrement: {
                controller.stepLookaheadItems(by: -1)
                accessibilityFocus = .lookaheadStepper
            }
        )
    }

    private var maxVisibleSpec: AdvancedNumericRowSpec {
        AdvancedNumericRowSpec(
            titleKey: "settings.decision_wait.max_visible.label",
            rangeKey: "settings.decision_wait.max_visible.range",
            infoTopic: .maxVisible,
            infoHelpKey: "settings.decision_wait.max_visible.info_help",
            focusTarget: .maxVisibleInfo,
            stepperFocusTarget: .maxVisibleStepper,
            fieldLabelKey: "settings.decision_wait.max_visible.field_label",
            stepperLabelKey: "settings.decision_wait.max_visible.stepper_label",
            prefix: "maxVisible",
            onIncrement: {
                controller.stepMaxVisibleItems(by: 1)
                accessibilityFocus = .maxVisibleStepper
            },
            onDecrement: {
                controller.stepMaxVisibleItems(by: -1)
                accessibilityFocus = .maxVisibleStepper
            }
        )
    }

    private var capSpec: AdvancedNumericRowSpec {
        AdvancedNumericRowSpec(
            titleKey: "settings.decision_wait.cap.label",
            rangeKey: "settings.decision_wait.cap.range",
            infoTopic: .classificationCap,
            infoHelpKey: "settings.decision_wait.cap.info_help",
            focusTarget: .capInfo,
            stepperFocusTarget: .capStepper,
            fieldLabelKey: "settings.decision_wait.cap.field_label",
            stepperLabelKey: "settings.decision_wait.cap.stepper_label",
            prefix: "cap",
            onIncrement: {
                controller.stepClassificationCap(by: controller.bounds.classificationCapPerMinuteStep)
                accessibilityFocus = .capStepper
            },
            onDecrement: {
                controller.stepClassificationCap(by: -controller.bounds.classificationCapPerMinuteStep)
                accessibilityFocus = .capStepper
            }
        )
    }

    private var cacheSpec: AdvancedNumericRowSpec {
        AdvancedNumericRowSpec(
            titleKey: "settings.decision_wait.cache.label",
            rangeKey: "settings.decision_wait.cache.range",
            infoTopic: .cache,
            infoHelpKey: "settings.decision_wait.cache.info_help",
            focusTarget: .cacheInfo,
            stepperFocusTarget: .cacheStepper,
            fieldLabelKey: "settings.decision_wait.cache.field_label",
            stepperLabelKey: "settings.decision_wait.cache.stepper_label",
            prefix: "cache",
            onIncrement: {
                controller.stepCacheEntries(by: controller.bounds.cacheEntriesStepperStep)
                accessibilityFocus = .cacheStepper
            },
            onDecrement: {
                controller.stepCacheEntries(by: -controller.bounds.cacheEntriesStepperStep)
                accessibilityFocus = .cacheStepper
            }
        )
    }
}

private struct DecisionSettingInfoSheet: View {
    let topic: DecisionSettingInfoTopic
    let onDismiss: () -> Void

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    Text(UnpolarSettingsLocalization.infoTitle(for: topic))
                        .unpolarFont(.title)
                        .fontWeight(.semibold)
                        .accessibilityIdentifier("unpolar.settings.info.title")
                    Text(UnpolarSettingsLocalization.infoBody(for: topic))
                        .unpolarFont(.text)
                        .accessibilityIdentifier("unpolar.settings.info.body")
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20)
            }
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("settings.info.done", action: onDismiss)
                        .unpolarFont(.text)
                        .accessibilityIdentifier("unpolar.settings.info.done")
                }
            }
        }
        .accessibilityIdentifier("unpolar.settings.info.sheet")
        #if os(macOS)
            .frame(minWidth: 380, minHeight: 240)
        #endif
    }
}
