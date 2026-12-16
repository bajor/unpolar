import SwiftUI

@main
struct UnpolarIOSApp: App {
    private let snapshot = UnpolarAppComposition.makeInertSnapshot()

    var body: some Scene {
        WindowGroup {
            UnpolarInertStatusView(snapshot: snapshot)
        }
    }
}
