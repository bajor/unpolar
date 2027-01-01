import SwiftUI

@main
struct UnpolarIOSApp: App {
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
        WindowGroup {
            VStack {
                switch agreementController.stage {
                case .agreement:
                    NavigationStack {
                        UnpolarAgreementView(
                            controller: agreementController,
                            settingsController: settingsController
                        )
                    }
                case .onboardingSites:
                    NavigationStack {
                        UnpolarOnboardingSitesView(controller: agreementController)
                    }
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
    }
}
