import SwiftUI
import Tokens

private enum LocalResetFocusTarget: Hashable {
    case resetButton
}

/// Reusable confirmation-gated "Delete all local filters and reset settings" control (`041a` Deliver #4,
/// `B2`, `B3`, `REQ-SENSITIVE-BY-DEFAULT`, `STYLE-01`, `ios-app-ux`, `macos-app-ux`).
/// Mounted in Settings and kept reachable on Agreement/outdated screens without requiring re-acceptance.
public struct UnpolarLocalResetControlView: View {
    @ObservedObject private var settingsController: AppSiteSettingsController
    @State private var showingConfirmation = false
    @AccessibilityFocusState private var accessibilityFocus: LocalResetFocusTarget?
    @FocusState private var keyboardFocus: LocalResetFocusTarget?

    public init(settingsController: AppSiteSettingsController) {
        self.settingsController = settingsController
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if let status = settingsController.localResetStatus {
                Text(statusKey(for: status))
                    .unpolarFont(.note)
                    .fontWeight(.semibold)
                    .accessibilityIdentifier("unpolar.localReset.statusBanner")
            }

            Button("local_reset.button", role: .destructive) {
                showingConfirmation = true
            }
            .unpolarFont(.text)
            .accessibilityIdentifier("unpolar.localReset.button")
            .accessibilityFocused($accessibilityFocus, equals: .resetButton)
            .focused($keyboardFocus, equals: .resetButton)

            Text("local_reset.footer")
                .unpolarFont(.note)
                .foregroundStyle(.secondary)
                .accessibilityIdentifier("unpolar.localReset.footer")
        }
        .alert(
            Text("local_reset.confirm_title"),
            isPresented: $showingConfirmation
        ) {
            Button("local_reset.confirm_action", role: .destructive) {
                settingsController.confirmDeleteAllLocalData()
                accessibilityFocus = .resetButton
                keyboardFocus = .resetButton
            }
            .accessibilityIdentifier("unpolar.localReset.confirm")

            Button("settings.import.preview.cancel", role: .cancel) {
                accessibilityFocus = .resetButton
                keyboardFocus = .resetButton
            }
            .accessibilityIdentifier("unpolar.localReset.cancel")
        } message: {
            Text("local_reset.confirm_message")
        }
    }

    private func statusKey(for status: AppLocalResetStatus) -> LocalizedStringKey {
        switch status {
        case .succeeded:
            return "local_reset.status.succeeded"
        case .completedWithNoSpaceFallback:
            return "local_reset.status.no_space_fallback"
        case .failed(let error):
            return error == .locked
                ? "local_reset.status.failed_locked"
                : "local_reset.status.failed_storage"
        }
    }
}
