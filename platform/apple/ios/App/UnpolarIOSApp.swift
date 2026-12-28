import SwiftUI

@main
struct UnpolarIOSApp: App {
    private let snapshot = UnpolarAppComposition.makeInertSnapshot()
    @StateObject private var settingsController = UnpolarAppComposition.makeSiteSettingsController()
    @State private var showingSettings = false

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
