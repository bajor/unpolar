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
    private let modelCoordinator: UnpolarAppComposition.ModelCoordinator
    private let isFixtureLaunch: Bool
    @StateObject private var agreementController: AppAgreementController
    @StateObject private var settingsController: AppSiteSettingsController
    @State private var showingSettings = false
    @Environment(\.scenePhase) private var scenePhase

    init() {
        #if DEBUG
            PreInferenceFixtureBridgeStub.applyLaunchArguments()
        #endif
        let arguments = ProcessInfo.processInfo.arguments
        #if DEBUG
            self.isFixtureLaunch = arguments.contains("--unpolar-fixture-mode")
        #else
            self.isFixtureLaunch = false
        #endif
        self.snapshot = UnpolarAppComposition.makeInertSnapshot(arguments: arguments)
        self.modelCoordinator = UnpolarAppComposition.makeContainingAppCoordinator(arguments: arguments)
        let agreement = UnpolarAppComposition.makeAgreementController(arguments: arguments)
        let settings = UnpolarAppComposition.makeSiteSettingsController(arguments: arguments)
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
            .task(id: agreementController.isAuthorized) {
                guard !isFixtureLaunch, agreementController.isAuthorized else { return }
                _ = await modelCoordinator.prepareIfNeeded()
                settingsController.refresh(syncDraftInputs: false)
            }
            .onChange(of: scenePhase) { _, newPhase in
                if newPhase == .background {
                    Task {
                        await modelCoordinator.handleSceneDidEnterBackground()
                    }
                }
            }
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
