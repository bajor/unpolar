import SwiftUI

/// Minimal inert status view shown by both iOS/iPadOS and macOS skeleton apps.
/// Displays localized EN/PL copy with zero account, purchase, or network prompts.
public struct UnpolarInertStatusView: View {
    public let snapshot: UnpolarAppSnapshot

    public init(snapshot: UnpolarAppSnapshot) {
        self.snapshot = snapshot
    }

    public var body: some View {
        VStack(spacing: 12) {
            Text("app.title")
                .font(.largeTitle)
                .fontWeight(.semibold)
            Text("app.skeleton.status")
                .font(.body)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
            Text("app.skeleton.privacy")
                .font(.footnote)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
        }
        .padding(24)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("unpolar.inert.status")
    }
}
