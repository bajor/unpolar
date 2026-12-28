import SwiftUI
import Tokens

#if os(macOS)
    import SafariServices
#endif

private enum SettingsFocusTarget: Hashable {
    case globalFiltering
    case site(String)
    case refreshButton
    case timeoutInfo
    case timeoutStepper
    case windowInfo
    case windowStepper
    case cacheInfo
    case cacheStepper
    case saveDecisionSettings
}

private struct DecisionRowSpec {
    let titleKey: LocalizedStringKey
    let rangeKey: LocalizedStringKey
    let infoTopic: DecisionSettingInfoTopic
    let infoHelpKey: LocalizedStringKey
    let focusTarget: SettingsFocusTarget
    let stepperFocusTarget: SettingsFocusTarget
    let fieldLabelKey: LocalizedStringKey
    let stepperLabelKey: LocalizedStringKey
    let prefix: String
    let onIncrement: () -> Void
    let onDecrement: () -> Void
}

/// Native R1 Settings view composing `filter-settings` site switches and device-local `DecisionSettings`
/// (`040`, `040-bdd` B1–B6, `STYLE-01`, `ios-app-ux`, `macos-app-ux`).
/// ux-screen: site-switches
/// ux-screen: decision-wait-settings
public struct UnpolarSettingsView: View {
    #if os(macOS)
        private static let macOSSafariExtensionBundleId = "app.unpolar.macos.safari"
    #endif
    @ObservedObject private var controller: AppSiteSettingsController
    @State private var activeInfoTopic: DecisionSettingInfoTopic?
    @State private var lastInfoTopic: DecisionSettingInfoTopic?
    #if os(macOS)
        @State private var safariPreferencesOpenFailed = false
    #endif
    @AccessibilityFocusState private var accessibilityFocus: SettingsFocusTarget?
    @FocusState private var keyboardFocus: SettingsFocusTarget?

    public init(controller: AppSiteSettingsController) {
        self.controller = controller
    }

    public var body: some View {
        Form {
            sitesSection
            DecisionSettingsSectionView(
                controller: controller,
                activeInfoTopic: Binding(
                    get: { activeInfoTopic },
                    set: { next in
                        if let next { lastInfoTopic = next }
                        activeInfoTopic = next
                    }
                ),
                accessibilityFocus: $accessibilityFocus,
                keyboardFocus: $keyboardFocus
            )
        }
        .formStyle(.grouped)
        .navigationTitle(Text("settings.title"))
        .accessibilityIdentifier("unpolar.settings.root")
        .onAppear {
            controller.loadOnAppear()
        }
        .sheet(item: $activeInfoTopic, onDismiss: restoreFocusAfterInfoDismiss) { topic in
            DecisionSettingInfoSheet(topic: topic) {
                activeInfoTopic = nil
            }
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
                ForEach(controller.snapshot.sites) { site in
                    siteRow(site)
                }
                if controller.snapshot.hasUnknownSafariAccess {
                    safariGuidanceView(identifier: "unpolar.settings.safariGuidance")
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

            Text(UnpolarSettingsLocalization.statusLine(for: site.switchPresentation.wording))
                .unpolarFont(.note)
                .accessibilityIdentifier("unpolar.sites.status.\(site.id)")

            if site.switchPresentation.needsSafariGuidance {
                safariGuidanceView(identifier: "unpolar.sites.guidance.\(site.id)")
            }
        }
        .padding(.vertical, 2)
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
                    SFSafariApplication.showPreferencesForExtension(
                        withIdentifier: Self.macOSSafariExtensionBundleId
                    ) { error in
                        Task { @MainActor in
                            safariPreferencesOpenFailed = (error != nil)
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

    private func restoreFocusAfterInfoDismiss() {
        let target: SettingsFocusTarget =
            switch lastInfoTopic {
            case .timeout: .timeoutInfo
            case .window: .windowInfo
            case .cache: .cacheInfo
            case nil: .saveDecisionSettings
            }
        accessibilityFocus = target
        keyboardFocus = target
    }
}

private struct DecisionSettingsSectionView: View {
    @ObservedObject var controller: AppSiteSettingsController
    @Binding var activeInfoTopic: DecisionSettingInfoTopic?
    var accessibilityFocus: AccessibilityFocusState<SettingsFocusTarget?>.Binding
    var keyboardFocus: FocusState<SettingsFocusTarget?>.Binding

    var body: some View {
        Section {
            decisionRow(timeoutSpec, text: $controller.timeoutSecondsInput)
            decisionRow(windowSpec, text: $controller.windowItemsInput)
            decisionRow(cacheSpec, text: $controller.cacheEntriesInput)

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
                    accessibilityFocus.wrappedValue = .saveDecisionSettings
                    keyboardFocus.wrappedValue = .saveDecisionSettings
                }
                .unpolarFont(.text)
                .accessibilityIdentifier("unpolar.settings.decisionWait.save")
                .accessibilityFocused(accessibilityFocus, equals: .saveDecisionSettings)
                .focused(keyboardFocus, equals: .saveDecisionSettings)
            }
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

    private var timeoutSpec: DecisionRowSpec {
        DecisionRowSpec(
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
                accessibilityFocus.wrappedValue = .timeoutStepper
            },
            onDecrement: {
                controller.stepTimeoutSeconds(by: -controller.bounds.timeoutSecondsStep)
                accessibilityFocus.wrappedValue = .timeoutStepper
            }
        )
    }

    private var windowSpec: DecisionRowSpec {
        DecisionRowSpec(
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
                accessibilityFocus.wrappedValue = .windowStepper
            },
            onDecrement: {
                controller.stepWindowItems(by: -1)
                accessibilityFocus.wrappedValue = .windowStepper
            }
        )
    }

    private var cacheSpec: DecisionRowSpec {
        DecisionRowSpec(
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
                controller.stepCacheEntries(by: 100)
                accessibilityFocus.wrappedValue = .cacheStepper
            },
            onDecrement: {
                controller.stepCacheEntries(by: -100)
                accessibilityFocus.wrappedValue = .cacheStepper
            }
        )
    }

    private func decisionRow(_ spec: DecisionRowSpec, text: Binding<String>) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(spec.titleKey)
                    .unpolarFont(.text)
                    .fontWeight(.semibold)
                Spacer()
                decisionInfoButton(spec)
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
                        accessibilityFocus.wrappedValue = .saveDecisionSettings
                    }
                Stepper(onIncrement: spec.onIncrement, onDecrement: spec.onDecrement) {
                    Text(spec.stepperLabelKey)
                        .unpolarFont(.note)
                }
                .labelsHidden()
                .accessibilityLabel(spec.stepperLabelKey)
                .accessibilityIdentifier("unpolar.settings.decisionWait.\(spec.prefix).stepper")
                .accessibilityFocused(accessibilityFocus, equals: spec.stepperFocusTarget)
                .focused(keyboardFocus, equals: spec.stepperFocusTarget)
            }
        }
        .padding(.vertical, 2)
    }

    private func decisionInfoButton(_ spec: DecisionRowSpec) -> some View {
        Button {
            activeInfoTopic = spec.infoTopic
        } label: {
            Label(
                UnpolarSettingsLocalization.infoTitle(for: spec.infoTopic),
                systemImage: "info.circle"
            )
            .labelStyle(.iconOnly)
            .unpolarFont(.text)
        }
        .buttonStyle(.borderless)
        .accessibilityLabel(UnpolarSettingsLocalization.infoTitle(for: spec.infoTopic))
        .accessibilityHint(spec.infoHelpKey)
        .accessibilityIdentifier("unpolar.settings.decisionWait.\(spec.prefix).info")
        .accessibilityFocused(accessibilityFocus, equals: spec.focusTarget)
        .focused(keyboardFocus, equals: spec.focusTarget)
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

/// Shared modal container wrapping `UnpolarSettingsView` with a native Done action for iOS/iPadOS and macOS.
public struct UnpolarSettingsSheetContainer: View {
    private let controller: AppSiteSettingsController
    private let onDismiss: () -> Void

    public init(controller: AppSiteSettingsController, onDismiss: @escaping () -> Void) {
        self.controller = controller
        self.onDismiss = onDismiss
    }

    public var body: some View {
        NavigationStack {
            UnpolarSettingsView(controller: controller)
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
