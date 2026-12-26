#if DEBUG
    import Foundation
    import SwiftUI
    import Tokens

    /// Debug-only UI controls shown ONLY when `--unpolar-030-store-ui` is passed by Task 030 XCUITests.
    /// Normal Debug launches and all Release builds render zero canary UI.
    public struct StoreQualificationDebugPanel: View {
        @State private var statusText: String
        @State private var reportText: String = ""

        public init() {
            _statusText = State(initialValue: Self.applyInitialLaunchAction())
        }

        public static var isEnabledByLaunchArguments: Bool {
            ProcessInfo.processInfo.arguments.contains("--unpolar-030-store-ui")
        }

        public var body: some View {
            VStack(spacing: 8) {
                Text(statusText)
                    .unpolarFont(.note)
                    .accessibilityIdentifier("unpolar.030.store.status")
                HStack(spacing: 8) {
                    Button("030 Seed") {
                        statusText = StoreQualificationCanary.seedAllSixStores()
                    }
                    .accessibilityIdentifier("unpolar.030.store.seed")
                    Button("030 B1 Burst") {
                        statusText = "unpolar-030-app:b1-waiting:pid=\(getpid())"
                        Task.detached(priority: .userInitiated) {
                            let result = StoreQualificationCanary.runAppB1ConcurrentBurst(
                                waitForBarrier: true)
                            await MainActor.run {
                                statusText = result
                            }
                        }
                    }
                    .accessibilityIdentifier("unpolar.030.store.b1")
                    Button("030 B2 Stage") {
                        statusText = StoreQualificationCanary.stageB2PartialTempFile()
                    }
                    .accessibilityIdentifier("unpolar.030.store.b2")
                }
                HStack(spacing: 8) {
                    Button("030 Verify All") {
                        statusText = StoreQualificationCanary.verifyAllSixStoresAfterRestart()
                    }
                    .accessibilityIdentifier("unpolar.030.store.verify")
                    Button("030 B4+B5") {
                        statusText = StoreQualificationCanary.verifyAppB4AndB5()
                    }
                    .accessibilityIdentifier("unpolar.030.store.b4b5")
                    Button("030 Ext Report") {
                        dumpExtensionReport()
                    }
                    .accessibilityIdentifier("unpolar.030.store.dump-ext")
                    Button("030 Cleanup") {
                        let leftover = StoreQualificationCanary.cleanup()
                        statusText = "unpolar-030-app:cleaned:leftover=\(leftover)"
                        reportText = ""
                    }
                    .accessibilityIdentifier("unpolar.030.store.cleanup")
                }
                if !reportText.isEmpty {
                    Text(reportText)
                        .unpolarFont(.note)
                        .accessibilityIdentifier("unpolar.030.store.ext-report")
                }
            }
            .padding(.top, 8)
        }

        private func dumpExtensionReport() {
            guard let report = StoreQualificationCanary.readExtensionReport() else {
                reportText = "unpolar-030-ext:missing"
                return
            }
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            if let data = try? encoder.encode(report), let text = String(bytes: data, encoding: .utf8) {
                reportText = "unpolar-030-ext:\(text)"
            } else {
                reportText = "unpolar-030-ext:encode-error"
            }
        }

        private static func applyInitialLaunchAction() -> String {
            let args = ProcessInfo.processInfo.arguments
            if args.contains("--unpolar-030-cleanup") {
                let leftover = StoreQualificationCanary.cleanup()
                return "unpolar-030-app:cleaned:leftover=\(leftover)"
            }
            if args.contains("--unpolar-030-seed") {
                return StoreQualificationCanary.seedAllSixStores()
            }
            if args.contains("--unpolar-030-b1-burst") {
                return StoreQualificationCanary.runAppB1ConcurrentBurst(iterations: 25)
            }
            if args.contains("--unpolar-030-b2-interrupt") {
                _ = StoreQualificationCanary.stageB2PartialTempFile()
                DispatchQueue.global(qos: .userInitiated).async {
                    _ = StoreQualificationCanary.runAppB2AckedBurst(iterations: 400)
                }
                return "unpolar-030-app:b2-running:pid=\(getpid())"
            }
            if args.contains("--unpolar-030-b2-verify") {
                return StoreQualificationCanary.verifyB2AfterKill()
            }
            if args.contains("--unpolar-030-verify") {
                return StoreQualificationCanary.verifyAllSixStoresAfterRestart()
            }
            return "unpolar-030-app:ready:pid=\(getpid())"
        }
    }
#endif
