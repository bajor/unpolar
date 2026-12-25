import SwiftUI
import Tokens

/// Minimal inert status view shown by both iOS/iPadOS and macOS skeleton apps.
/// Displays localized EN/PL copy using shared typography tokens that scale with
/// Dynamic Type and system text size, with zero account, purchase, or network prompts.
public struct UnpolarInertStatusView: View {
    public let snapshot: UnpolarAppSnapshot

    public init(snapshot: UnpolarAppSnapshot) {
        self.snapshot = snapshot
    }

    public var body: some View {
        VStack(spacing: 12) {
            Text("app.title")
                .unpolarFont(.title)
                .fontWeight(.semibold)
                .accessibilityIdentifier("unpolar.inert.title")
            Text("app.skeleton.status")
                .unpolarFont(.text)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
                .accessibilityIdentifier("unpolar.inert.status.body")
            if snapshot.consentStatus == .missing {
                Text("app.skeleton.consent")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
                    .accessibilityIdentifier("unpolar.inert.consent")
            }
            Text("app.skeleton.privacy")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
                .accessibilityIdentifier("unpolar.inert.privacy")
        }
        .padding(24)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("unpolar.inert.status")
    }
}
