import SwiftUI

@main
struct UnpolarMacOSApp: App {
    private let snapshot = UnpolarAppComposition.makeInertSnapshot()

    var body: some Scene {
        WindowGroup {
            UnpolarInertStatusView(snapshot: snapshot)
                .frame(minWidth: 360, minHeight: 220)
        }
    }
}
