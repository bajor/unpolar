import AppKit
import SwiftUI

private struct MacOSSettingsAgreementRedirectView: View {
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        VStack(spacing: 12) {
            Text("agreement.macos_settings.redirect")
                .unpolarFont(.text)
                .multilineTextAlignment(.center)
                .accessibilityIdentifier("unpolar.macos.settings.agreementRedirect")
            Button("agreement.macos_settings.show_main") {
                openWindow(id: UnpolarMacOSApp.mainWindowSceneID)
                NSApp.activate(ignoringOtherApps: true)
            }
            .buttonStyle(.borderedProminent)
            .unpolarFont(.text)
            .accessibilityIdentifier("unpolar.macos.settings.showAgreementWindow")
        }
        .padding(24)
    }
}

@main
struct UnpolarMacOSApp: App {
    static let mainWindowSceneID = "main"

    private let snapshot: UnpolarAppSnapshot
    @StateObject private var agreementController: AppAgreementController
    @StateObject private var settingsController: AppSiteSettingsController
    @State private var showingSettings = false

    init() {
        #if DEBUG
            PreInferenceFixtureBridgeStub.applyLaunchArguments()
        #endif
        self.snapshot = UnpolarAppComposition.makeInertSnapshot()
        let agreement = UnpolarAppComposition.makeAgreementController()
        let settings = UnpolarAppComposition.makeSiteSettingsController()
        agreement.setOnStateChanged { [weak settings] in
            settings?.refresh(syncDraftInputs: false)
        }
        _agreementController = StateObject(wrappedValue: agreement)
        _settingsController = StateObject(wrappedValue: settings)
    }

    var body: some Scene {
        Window("unpolar", id: Self.mainWindowSceneID) {
            VStack {
                switch agreementController.stage {
                case .agreement:
                    UnpolarAgreementView(controller: agreementController)
                case .onboardingSites:
                    UnpolarOnboardingSitesView(controller: agreementController)
                case .complete:
                    UnpolarInertStatusView(
                        snapshot: UnpolarAppSnapshot(
                            appGroupStatus: snapshot.appGroupStatus,
                            consentStatus: agreementController.authorization.wireConsentStatus
                        )
                    ) {
                        showingSettings = true
                    }
                }
                #if DEBUG
                    if LifecycleCanaryDebugPanel.isEnabledByLaunchArguments {
                        LifecycleCanaryDebugPanel()
                    }
                    if StoreQualificationDebugPanel.isEnabledByLaunchArguments {
                        StoreQualificationDebugPanel()
                    }
                #endif
            }
            .frame(minWidth: 360, minHeight: 260)
            .sheet(isPresented: $showingSettings) {
                UnpolarSettingsSheetContainer(
                    controller: settingsController,
                    agreementController: agreementController
                ) {
                    showingSettings = false
                }
            }
        }

        Settings {
            NavigationStack {
                if agreementController.isAuthorized || agreementController.withdrawalFailedPendingRetry {
                    UnpolarSettingsView(
                        controller: settingsController,
                        agreementController: agreementController
                    )
                } else {
                    MacOSSettingsAgreementRedirectView()
                }
            }
            .frame(minWidth: 520, minHeight: 540)
        }
    }
}
