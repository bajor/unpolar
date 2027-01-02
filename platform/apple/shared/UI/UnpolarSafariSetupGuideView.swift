import SwiftUI
import Tokens

#if os(macOS)
    import SafariServices
#endif

/// Live Safari extension enablement state queried via `SFSafariExtensionManager` on macOS (`041a` Deliver #2).
public enum SafariExtensionSetupState: Equatable, Sendable {
    case checking
    case enabled
    case disabled
    case unavailable
}

private enum SafariSetupFocusTarget: Hashable {
    case refreshStatus
    case openSafariPreferences
}

/// Truthful cross-platform Safari extension setup guide (`041a` Deliver #2, `B1`, `A1`).
///
/// - On macOS: queries `SFSafariExtensionManager.getStateOfSafariExtension` and offers
///   `SFSafariApplication.showPreferencesForExtension` to open Safari extension settings.
/// - On iOS and iPadOS: renders concise inline step-by-step instructions for enabling unpolar
///   and allowing the enabled built-in sites from `SiteCatalog` in Safari Settings (zero private URL schemes).
public struct UnpolarSafariSetupGuideView: View {
    #if os(macOS)
        public static let macOSSafariExtensionBundleId = "app.unpolar.macos.safari"
        @State private var extensionState: SafariExtensionSetupState = .checking
        @State private var queryCount = 0
        @State private var openPreferencesFailed = false
    #endif
    private let idPrefix: String
    private let enabledBuiltInDomains: [String]
    private let hasEnabledImportedSites: Bool
    @AccessibilityFocusState private var accessibilityFocus: SafariSetupFocusTarget?
    @FocusState private var keyboardFocus: SafariSetupFocusTarget?

    public init(
        idPrefix: String = "unpolar.safariSetup",
        enabledBuiltInDomains: [String] = [],
        hasEnabledImportedSites: Bool = false
    ) {
        self.idPrefix = idPrefix
        self.enabledBuiltInDomains = enabledBuiltInDomains
        self.hasEnabledImportedSites = hasEnabledImportedSites
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            #if os(macOS)
                macOSContent
            #else
                iOSContent
            #endif
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("\(idPrefix).root")
        #if os(macOS)
            .onAppear {
                queryMacOSSafariExtensionState()
            }
        #endif
    }

    #if os(macOS)
        private var macOSContent: some View {
            VStack(alignment: .leading, spacing: 8) {
                Text(macOSStatusKey)
                    .unpolarFont(.text)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("\(idPrefix).macosState")

                Text(macOSStepsText)
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .accessibilityIdentifier("\(idPrefix).macosSteps")

                if hasEnabledImportedSites {
                    Text("safari_setup.imported_popup_note")
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("\(idPrefix).importedPopupNote")
                }

                HStack(spacing: 12) {
                    Button("settings.safari_access.open_macos") {
                        openMacOSSafariPreferences()
                        accessibilityFocus = .openSafariPreferences
                        keyboardFocus = .openSafariPreferences
                    }
                    .buttonStyle(.borderedProminent)
                    .unpolarFont(.text)
                    .accessibilityIdentifier("\(idPrefix).openSafariButton")
                    .accessibilityFocused($accessibilityFocus, equals: .openSafariPreferences)
                    .focused($keyboardFocus, equals: .openSafariPreferences)

                    Button("safari_setup.macos.refresh_button") {
                        queryMacOSSafariExtensionState()
                        accessibilityFocus = .refreshStatus
                        keyboardFocus = .refreshStatus
                    }
                    .buttonStyle(.bordered)
                    .unpolarFont(.text)
                    .accessibilityIdentifier("\(idPrefix).refreshButton")
                    .accessibilityFocused($accessibilityFocus, equals: .refreshStatus)
                    .focused($keyboardFocus, equals: .refreshStatus)
                }

                if openPreferencesFailed {
                    Text("settings.safari_access.open_macos_failed")
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("\(idPrefix).openSafariError")
                }
            }
        }

        private var macOSStepsText: String {
            if enabledBuiltInDomains.isEmpty {
                return String(localized: "safari_setup.macos.steps_none", bundle: .main)
            }
            return String(
                format: String(localized: "safari_setup.macos.steps_sites_format", bundle: .main),
                enabledBuiltInDomains.joined(separator: ", ")
            )
        }

        private var macOSStatusKey: LocalizedStringKey {
            switch extensionState {
            case .checking:
                return "safari_setup.macos.status.checking"
            case .enabled:
                return "safari_setup.macos.status.enabled"
            case .disabled:
                return "safari_setup.macos.status.disabled"
            case .unavailable:
                return "safari_setup.macos.status.unavailable"
            }
        }

        public static func fetchMacOSSafariExtensionState(
            bundleIdentifier: String = macOSSafariExtensionBundleId
        ) async -> SafariExtensionSetupState {
            do {
                let state = try await SFSafariExtensionManager.stateOfSafariExtension(
                    withIdentifier: bundleIdentifier
                )
                return state.isEnabled ? .enabled : .disabled
            } catch {
                return .unavailable
            }
        }

        private static func fixtureStateOverride(
            forQueryIndex index: Int,
            arguments: [String] = ProcessInfo.processInfo.arguments
        ) -> SafariExtensionSetupState? {
            #if DEBUG
                let prefix = "--unpolar-fixture-macos-safari-states="
                guard arguments.contains("--unpolar-fixture-mode"),
                    let raw = arguments.first(where: { $0.hasPrefix(prefix) })
                else {
                    return nil
                }
                let states: [SafariExtensionSetupState] =
                    raw
                    .dropFirst(prefix.count)
                    .split(separator: ",")
                    .compactMap { token in
                        switch token.trimmingCharacters(in: .whitespaces).lowercased() {
                        case "enabled": return .enabled
                        case "disabled": return .disabled
                        case "unavailable": return .unavailable
                        default: return nil
                        }
                    }
                guard !states.isEmpty else { return nil }
                return states[min(index, states.count - 1)]
            #else
                _ = index
                _ = arguments
                return nil
            #endif
        }

        private func queryMacOSSafariExtensionState() {
            let invocationIndex = queryCount
            queryCount += 1
            extensionState = .checking
            Task { @MainActor in
                let liveState = await Self.fetchMacOSSafariExtensionState()
                extensionState = Self.fixtureStateOverride(forQueryIndex: invocationIndex) ?? liveState
            }
        }

        private func openMacOSSafariPreferences() {
            Task { @MainActor in
                do {
                    try await SFSafariApplication.showPreferencesForExtension(
                        withIdentifier: Self.macOSSafariExtensionBundleId
                    )
                    openPreferencesFailed = false
                } catch {
                    openPreferencesFailed = true
                }
            }
        }
    #else
        private var iOSContent: some View {
            VStack(alignment: .leading, spacing: 6) {
                Text("safari_setup.ios.heading")
                    .unpolarFont(.text)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("\(idPrefix).iosHeading")

                Text("safari_setup.ios.step1")
                    .unpolarFont(.note)
                    .accessibilityIdentifier("\(idPrefix).iosStep1")

                Text("safari_setup.ios.step2")
                    .unpolarFont(.note)
                    .accessibilityIdentifier("\(idPrefix).iosStep2")

                Text(iOSStep3Text)
                    .unpolarFont(.note)
                    .accessibilityIdentifier("\(idPrefix).iosStep3")

                if hasEnabledImportedSites {
                    Text("safari_setup.imported_popup_note")
                        .unpolarFont(.note)
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("\(idPrefix).importedPopupNote")
                }
            }
        }

        private var iOSStep3Text: String {
            if enabledBuiltInDomains.isEmpty {
                return String(localized: "safari_setup.ios.step3_none", bundle: .main)
            }
            return String(
                format: String(localized: "safari_setup.ios.step3_sites_format", bundle: .main),
                enabledBuiltInDomains.joined(separator: ", ")
            )
        }
    #endif
}
