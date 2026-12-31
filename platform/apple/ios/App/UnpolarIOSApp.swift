import SwiftUI

@main
struct UnpolarIOSApp: App {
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
