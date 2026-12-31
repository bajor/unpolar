import SwiftUI

@main
struct UnpolarMacOSApp: App {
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
                    UnpolarAgreementView(controller: agreementController)
                case .onboardingSites:
                    UnpolarOnboardingSitesView(controller: agreementController)
                case .complete:
                    UnpolarInertStatusView(snapshot: snapshot) {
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
                if agreementController.isAuthorized {
                    UnpolarSettingsView(
                        controller: settingsController,
                        agreementController: agreementController
                    )
                } else {
                    UnpolarAgreementView(controller: agreementController)
                }
            }
            .frame(minWidth: 520, minHeight: 540)
        }
    }
}
