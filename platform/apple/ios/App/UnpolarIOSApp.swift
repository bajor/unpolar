import SwiftUI

@main
struct UnpolarIOSApp: App {
    private let snapshot: UnpolarAppSnapshot
    @StateObject private var settingsController: AppSiteSettingsController
    @State private var showingSettings = false

    init() {
        #if DEBUG
            PreInferenceFixtureBridgeStub.applyLaunchArguments()
        #endif
        self.snapshot = UnpolarAppComposition.makeInertSnapshot()
        _settingsController = StateObject(wrappedValue: UnpolarAppComposition.makeSiteSettingsController())
    }

    var body: some Scene {
        WindowGroup {
            VStack {
                UnpolarInertStatusView(snapshot: snapshot) {
                    showingSettings = true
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
                UnpolarSettingsSheetContainer(controller: settingsController) {
                    showingSettings = false
                }
            }
        }
    }
}
