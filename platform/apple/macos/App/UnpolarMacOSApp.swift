import AppKit
import SwiftUI

private struct MacOSSettingsAgreementRedirectView: View {
    @Environment(\.openWindow) private var openWindow
    @ObservedObject var settingsController: AppSiteSettingsController

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("agreement.macos_settings.redirect")
                .unpolarFont(.text)
                .accessibilityIdentifier("unpolar.macos.settings.agreementRedirect")
            Button("agreement.macos_settings.show_main") {
                openWindow(id: UnpolarMacOSApp.mainWindowSceneID)
                NSApp.activate(ignoringOtherApps: true)
            }
            .buttonStyle(.borderedProminent)
            .unpolarFont(.text)
            .accessibilityIdentifier("unpolar.macos.settings.showAgreementWindow")

            Divider()
                .padding(.vertical, 4)

            Text("local_reset.section_title")
                .unpolarFont(.text)
                .fontWeight(.semibold)
            UnpolarLocalResetControlView(settingsController: settingsController)
        }
        .padding(24)
    }
}

@main
struct UnpolarMacOSApp: App {
    static let mainWindowSceneID = "main"

    private let modelCoordinator: UnpolarAppComposition.ModelCoordinator
    private let isFixtureLaunch: Bool
    @StateObject private var agreementController: AppAgreementController
    @StateObject private var settingsController: AppSiteSettingsController
    @StateObject private var modelPrepController: AppModelPreparationController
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
        self.modelCoordinator = UnpolarAppComposition.makeContainingAppCoordinator(arguments: arguments)
        let agreement = UnpolarAppComposition.makeAgreementController(arguments: arguments)
        let settings = UnpolarAppComposition.makeSiteSettingsController(arguments: arguments)
        let modelPrep = UnpolarAppComposition.makeModelPreparationController(arguments: arguments)
        agreement.setOnStateChanged { [weak settings, weak modelPrep] in
            settings?.refresh(syncDraftInputs: false)
            modelPrep?.refresh()
        }
        _agreementController = StateObject(wrappedValue: agreement)
        _settingsController = StateObject(wrappedValue: settings)
        _modelPrepController = StateObject(wrappedValue: modelPrep)
    }

    var body: some Scene {
        Window("unpolar", id: Self.mainWindowSceneID) {
            VStack {
                switch agreementController.stage {
                case .agreement:
                    UnpolarAgreementView(
                        controller: agreementController,
                        settingsController: settingsController
                    )
                case .onboardingSites:
                    UnpolarOnboardingSitesView(controller: agreementController)
                case .complete:
                    UnpolarAppShellView(
                        agreementController: agreementController,
                        settingsController: settingsController,
                        modelPrepController: modelPrepController
                    )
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
            .frame(minWidth: 520, minHeight: 540)
            .task(id: agreementController.isAuthorized) {
                guard !isFixtureLaunch, agreementController.isAuthorized else { return }
                _ = await modelCoordinator.prepareIfNeeded()
                settingsController.refresh(syncDraftInputs: false)
                modelPrepController.refresh()
            }
            .onChange(of: scenePhase) { _, newPhase in
                if newPhase == .background {
                    Task {
                        await modelCoordinator.handleSceneDidEnterBackground()
                    }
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
                    MacOSSettingsAgreementRedirectView(settingsController: settingsController)
                }
            }
            .frame(minWidth: 520, minHeight: 540)
        }
    }
}
