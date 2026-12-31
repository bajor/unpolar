import SwiftUI
import Tokens

/// Minimal inert status view shown by both iOS/iPadOS and macOS skeleton apps.
/// Displays localized EN/PL copy using shared typography tokens that scale with
/// Dynamic Type and system text size, with zero account, purchase, or network prompts.
public struct UnpolarInertStatusView: View {
    public let snapshot: UnpolarAppSnapshot
    public let onOpenSettings: (() -> Void)?

    public init(snapshot: UnpolarAppSnapshot, onOpenSettings: (() -> Void)? = nil) {
        self.snapshot = snapshot
        self.onOpenSettings = onOpenSettings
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
            if snapshot.consentStatus == .current {
                Text("agreement.status.accepted")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
                    .accessibilityIdentifier("unpolar.inert.consent")
            } else {
                Text("app.skeleton.consent")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
                    .accessibilityIdentifier("unpolar.inert.consent")
                Text("settings.agreement.imported_sites_summary")
                    .unpolarFont(.note)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
                    .accessibilityIdentifier("unpolar.inert.agreement.importedSites")
            }
            Text("app.skeleton.privacy")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
                .accessibilityIdentifier("unpolar.inert.privacy")
            if let onOpenSettings {
                Button("settings.open", action: onOpenSettings)
                    .unpolarFont(.text)
                    .accessibilityIdentifier("unpolar.settings.open")
            }
        }
        .padding(24)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("unpolar.inert.status")
    }
}
