import XCTest

/// Physical iPadOS cross-process read-only bundled model `mmap` verification (Task 071a, B3).
/// @task-071a @REQ-MODEL-ATOMIC @REQ-MODEL-CHOICE @REQ-DEVICE-FLOOR
/// @entry-platform-apple-ios-20261230-01 @entry-platform-apple-20261230-01
final class UnpolarIOSBundledModelTests: XCTestCase {
    private let config = BundledModelMmapRunner.PlatformConfig(
        platformLabel: "ipados",
        safariBundleIdentifier: "com.apple.mobilesafari",
        expectedProfile: "ios-decision",
        expectedFilename: "pico-t-Q8_0.gguf",
        expectedByteCount: 575_628_192,
        terminateSafariBeforeOpen: true,
        activateAfterOpen: false
    )

    override func setUpWithError() throws {
        continueAfterFailure = true
    }

    /// @device @task-071a @REQ-MODEL-ATOMIC @REQ-MODEL-CHOICE @REQ-DEVICE-FLOOR
    /// @entry-platform-apple-ios-20261230-01 @entry-platform-apple-20261230-01
    @MainActor func testB3ContainingAppAndExtensionMmapSameReadOnlyBundledModelOnIPadOS() async throws {
        try await BundledModelMmapRunner.runB3CrossProcessReadOnlyMmap(in: self, config: config)
    }

    /// @device @task-072a @REQ-LOCAL-INFERENCE @REQ-DEVICE-FLOOR
    /// @entry-platform-apple-ios-20270101-01 @entry-perf-20270101-01
    @MainActor func test072aPhysicalThreePIDHandlerPeakWithFilledCache() async throws {
        try await BundledModelMmapRunner.run072aThreePIDHandlerPeak(in: self, config: config)
    }
}
