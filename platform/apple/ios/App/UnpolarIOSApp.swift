import SwiftUI

@main
struct UnpolarIOSApp: App {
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
        WindowGroup {
            VStack {
                switch agreementController.stage {
                case .agreement:
                    NavigationStack {
                        UnpolarAgreementView(controller: agreementController)
                    }
                case .onboardingSites:
                    NavigationStack {
                        UnpolarOnboardingSitesView(controller: agreementController)
                    }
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
    }
}
