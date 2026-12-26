import SwiftUI

@main
struct UnpolarMacOSApp: App {
    private let snapshot = UnpolarAppComposition.makeInertSnapshot()

    var body: some Scene {
        WindowGroup {
            VStack {
                UnpolarInertStatusView(snapshot: snapshot)
                #if DEBUG
                    if LifecycleCanaryDebugPanel.isEnabledByLaunchArguments {
                        LifecycleCanaryDebugPanel()
                    }
                    if StoreQualificationDebugPanel.isEnabledByLaunchArguments {
                        StoreQualificationDebugPanel()
                    }
                #endif
            }
            .frame(minWidth: 360, minHeight: 220)
        }
    }
}
