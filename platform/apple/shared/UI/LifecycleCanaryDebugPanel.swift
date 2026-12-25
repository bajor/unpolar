#if DEBUG
    import Foundation
    import SwiftUI
    import Tokens

    /// Debug-only UI controls shown ONLY when `--unpolar-023-canary-ui` is passed by Task 023 XCUITests.
    /// Normal Debug launches (`022` smoke, `P10` UX, `P12` visual) and all Release builds render zero canary UI.
    public struct LifecycleCanaryDebugPanel: View {
        @State private var statusText: String
        @State private var traceText: String = ""

        public init() {
            _statusText = State(initialValue: Self.applyInitialLaunchAction())
        }

        public static var isEnabledByLaunchArguments: Bool {
            ProcessInfo.processInfo.arguments.contains("--unpolar-023-canary-ui")
        }

        public var body: some View {
            VStack(spacing: 8) {
                Text(statusText)
                    .unpolarFont(.note)
                    .accessibilityIdentifier("unpolar.023.canary.status")
                HStack(spacing: 8) {
                    Button("Canary Site On (rev 1)") {
                        writeCanary(revision: 1, siteOn: true)
                    }
                    .accessibilityIdentifier("unpolar.023.canary.site-on")
                    Button("Canary Site Off (rev 2)") {
                        writeCanary(revision: 2, siteOn: false)
                    }
                    .accessibilityIdentifier("unpolar.023.canary.site-off")
                }
                HStack(spacing: 8) {
                    Button("Canary Dump Trace") {
                        dumpTrace()
                    }
                    .accessibilityIdentifier("unpolar.023.canary.dump-trace")
                    Button("Canary Cleanup") {
                        let leftover = LifecycleCanaryStore.cleanup()
                        statusText = "unpolar-023-app:cleaned:leftover=\(leftover)"
                        traceText = ""
                    }
                    .accessibilityIdentifier("unpolar.023.canary.cleanup")
                }
                if !traceText.isEmpty {
                    Text(traceText)
                        .unpolarFont(.note)
                        .accessibilityIdentifier("unpolar.023.canary.trace")
                }
            }
            .padding(.top, 8)
        }

        private func writeCanary(revision: Int, siteOn: Bool) {
            let runId = Self.launchValue(after: "--unpolar-023-run-id") ?? "1"
            do {
                try LifecycleCanaryStore.writeState(
                    LifecycleCanaryState(preferencesRevision: revision, siteOn: siteOn, runId: runId)
                )
                statusText = "unpolar-023-app:wrote:rev=\(revision):siteOn=\(siteOn)"
            } catch {
                statusText = "unpolar-023-app:error:write-failed"
            }
        }

        private func dumpTrace() {
            let entries = LifecycleCanaryStore.readNativeTrace()
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.sortedKeys]
            if let data = try? encoder.encode(entries), let json = String(bytes: data, encoding: .utf8) {
                traceText = "unpolar-023-native-trace:\(json)"
            } else {
                traceText = "unpolar-023-native-trace:[]"
            }
        }

        private static func applyInitialLaunchAction() -> String {
            let args = ProcessInfo.processInfo.arguments
            if args.contains("--unpolar-023-canary-cleanup") {
                let leftover = LifecycleCanaryStore.cleanup()
                return "unpolar-023-app:cleaned:leftover=\(leftover)"
            }
            if args.contains("--unpolar-023-canary-write-state") {
                let rev = Int(launchValue(after: "--unpolar-023-rev") ?? "1") ?? 1
                let siteOn = (launchValue(after: "--unpolar-023-site-on") ?? "true") == "true"
                let runId = launchValue(after: "--unpolar-023-run-id") ?? "1"
                do {
                    try LifecycleCanaryStore.writeState(
                        LifecycleCanaryState(preferencesRevision: rev, siteOn: siteOn, runId: runId)
                    )
                    return "unpolar-023-app:wrote:rev=\(rev):siteOn=\(siteOn)"
                } catch {
                    return "unpolar-023-app:error:write-failed"
                }
            }
            return "unpolar-023-app:ready"
        }

        private static func launchValue(after flag: String) -> String? {
            let args = ProcessInfo.processInfo.arguments
            guard let idx = args.firstIndex(of: flag), args.index(after: idx) < args.endIndex else {
                return nil
            }
            return args[args.index(after: idx)]
        }
    }
#endif
