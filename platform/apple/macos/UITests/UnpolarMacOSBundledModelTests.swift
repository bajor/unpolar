import XCTest

/// Physical macOS cross-process read-only bundled model `mmap` verification (Task 071a, B3).
/// @task-071a @REQ-MODEL-ATOMIC @REQ-MODEL-CHOICE @REQ-DEVICE-FLOOR
/// @entry-platform-apple-macos-20261230-01 @entry-platform-apple-20261230-01
final class UnpolarMacOSBundledModelTests: XCTestCase {
    private let config = BundledModelMmapRunner.PlatformConfig(
        platformLabel: "macos",
        safariBundleIdentifier: "com.apple.Safari",
        expectedProfile: "macos-decision",
        expectedFilename: "basal-omni-pico-Q8_0.gguf",
        expectedByteCount: 811_843_104,
        terminateSafariBeforeOpen: false,
        activateAfterOpen: true
    )

    override func setUpWithError() throws {
        continueAfterFailure = true
    }

    /// @device @task-071a @REQ-MODEL-ATOMIC @REQ-MODEL-CHOICE @REQ-DEVICE-FLOOR
    /// @entry-platform-apple-macos-20261230-01 @entry-platform-apple-20261230-01
    @MainActor func testB3ContainingAppAndExtensionMmapSameReadOnlyBundledModelOnMacOS() async throws {
        try await BundledModelMmapRunner.runB3CrossProcessReadOnlyMmap(in: self, config: config)
    }
}
