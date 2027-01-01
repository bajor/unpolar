import Combine
import Foundation
import ModelManagementComposition
import SharedContracts
import UnpolarBundledModel

/// Progress steps displayed during first-launch on-device model preparation (`041a` Deliver #3, `30.6`).
public enum ModelPreparationStep: Equatable, Sendable {
    case verifyingBundle
    case runningSelfCheck
    case savingStamp
}

/// Privacy-safe failure categories surfaced when model preparation cannot complete (`041a` Deliver #3).
public enum ModelPreparationFailureKind: Error, Equatable, Sendable {
    case enginePendingWiring
    case stampStorageError
    case verificationFailed
}

/// Explicit sum type for the containing app's `ModelPreparation` UX state (`041a` Deliver #3).
/// Wired to the live `ModelPreparation` port in task `074`; never writes a Safari toolbar badge (`MODEL-03`).
public enum AppModelPreparationState: Equatable, Sendable {
    case needsPreparation
    case preparing(progressFraction: Double?, step: ModelPreparationStep)
    case ready
    case failed(ModelPreparationFailureKind)
}

/// Read-only active model provenance metadata rendered in **Legal & About** (`041a` Deliver #1).
/// Live active provenance is populated once task `074` wires the real `ModelPreparation` port.
public struct ActiveModelProvenanceSummary: Equatable, Sendable {
    public let profile: String?
    public let modelId: String?
    public let tupleDigestPrefix: String?

    public init(
        profile: String?,
        modelId: String?,
        tupleDigestPrefix: String?
    ) {
        self.profile = profile
        self.modelId = modelId
        self.tupleDigestPrefix = tupleDigestPrefix
    }

    public static func fromBundledManifest(
        _ manifest: BundledModelManifest?
    ) -> ActiveModelProvenanceSummary {
        let prefix = manifest?.tupleSha256.map { String($0.prefix(12)) }
        return ActiveModelProvenanceSummary(
            profile: manifest?.profile,
            modelId: manifest?.modelId,
            tupleDigestPrefix: prefix
        )
    }
}

/// Progress callback invoked by a `ModelPreparationRunner` (`041a` Deliver #3).
public typealias ModelPreparationProgressHandler = @Sendable (Double?, ModelPreparationStep) -> Void

/// Pluggable async preparation runner replaced by task `074`'s real `ModelPreparation` port (`041a` Deliver #3).
public typealias ModelPreparationRunner =
    @Sendable (ModelPreparationProgressHandler) async -> Result<Void, ModelPreparationFailureKind>

/// Containing-app controller coordinating `NeedsPreparation` recovery, first-launch progress,
/// error/retry states, and read-only model provenance (`041a` Deliver #1 & #3, `MODEL-03`).
@MainActor
public final class AppModelPreparationController: ObservableObject {
    @Published public private(set) var state: AppModelPreparationState
    @Published public private(set) var provenance: ActiveModelProvenanceSummary

    private let stampStore: ModelManagementStoreComposition.Store
    private let readinessProvider: @Sendable () -> ModelReadiness
    private let runner: ModelPreparationRunner
    private var activeTask: Task<Void, Never>?

    public init(
        stampStore: ModelManagementStoreComposition.Store,
        readinessProvider: @escaping @Sendable () -> ModelReadiness = { .needsPreparation },
        provenance: ActiveModelProvenanceSummary = .fromBundledManifest(BundledModelBundle.loadManifest()),
        runner: @escaping ModelPreparationRunner = AppModelPreparationController.defaultPre074Runner
    ) {
        self.stampStore = stampStore
        self.readinessProvider = readinessProvider
        self.provenance = provenance
        self.runner = runner
        self.state = Self.evaluateInitialState(
            stampStore: stampStore,
            readiness: readinessProvider()
        )
    }

    deinit {
        activeTask?.cancel()
    }

    public var isPreparing: Bool {
        if case .preparing = state { return true }
        return false
    }

    public var needsRecoveryBanner: Bool {
        switch state {
        case .needsPreparation, .failed:
            return true
        case .preparing, .ready:
            return false
        }
    }

    /// Loads authoritative preparation state on screen appearance.
    public func loadOnAppear() {
        refresh()
    }

    /// Re-reads persisted `PreparationStamp` and readiness status without interrupting active work.
    public func refresh() {
        guard !isPreparing else { return }
        let refreshed = Self.evaluateInitialState(stampStore: stampStore, readiness: readinessProvider())
        if case .failed = state, refreshed != .ready {
            return
        }
        state = refreshed
    }

    /// Starts or retries on-device model preparation via the injected `ModelPreparation` port seam.
    public func startPreparation() {
        guard !isPreparing else { return }
        state = .preparing(progressFraction: 0.1, step: .verifyingBundle)
        let currentRunner = runner
        let reportProgress: ModelPreparationProgressHandler = { [weak self] fraction, step in
            Task { @MainActor [weak self] in
                guard let self, self.isPreparing else { return }
                self.state = .preparing(progressFraction: fraction, step: step)
            }
        }
        activeTask = Task { @MainActor [weak self] in
            let outcome = await currentRunner(reportProgress)
            guard let self, !Task.isCancelled else { return }
            switch outcome {
            case .success:
                self.state = .ready
            case .failure(let kind):
                self.state = .failed(kind)
            }
            self.activeTask = nil
        }
    }

    private static func evaluateInitialState(
        stampStore: ModelManagementStoreComposition.Store,
        readiness: ModelReadiness
    ) -> AppModelPreparationState {
        switch readiness {
        case .ready:
            return .ready
        case .needsPreparation, .warmingUp, .unavailable:
            switch stampStore.read() {
            case .failure:
                return .failed(.stampStorageError)
            case .success:
                return .needsPreparation
            }
        }
    }

    public nonisolated static let defaultPre074Runner: ModelPreparationRunner = { reportProgress in
        reportProgress(0.25, .verifyingBundle)
        return .failure(.enginePendingWiring)
    }
}

extension UnpolarAppComposition {
    /// Creates the containing app's `ModelPreparation` UX controller (`041a` Deliver #3).
    @MainActor
    public static func makeModelPreparationController(
        readinessProvider: (@Sendable () -> ModelReadiness)? = nil,
        runner: ModelPreparationRunner? = nil,
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> AppModelPreparationController {
        let effectiveOverride: URL?
        #if DEBUG
            effectiveOverride =
                appGroupOverride
                ?? UnpolarFixtureSettingsSupport.resolveSandboxAppGroupOverride(arguments: arguments)
        #else
            effectiveOverride = appGroupOverride
        #endif
        let stores = makeR1Stores(appGroupOverride: effectiveOverride, arguments: arguments)
        let resolvedReadiness = readinessProvider ?? resolveShellModelReadiness(arguments: arguments)
        let resolvedRunner = runner ?? resolveShellPreparationRunner(arguments: arguments)
        return AppModelPreparationController(
            stampStore: stores.preparationStamp,
            readinessProvider: resolvedReadiness,
            provenance: .fromBundledManifest(BundledModelBundle.loadManifest()),
            runner: resolvedRunner
        )
    }

    private static func resolveShellModelReadiness(
        arguments: [String]
    ) -> @Sendable () -> ModelReadiness {
        #if DEBUG
            let prefix = "--unpolar-fixture-model-readiness="
            if let raw = UnpolarFixtureSettingsSupport.argumentValue(prefix: prefix, in: arguments) {
                let parsed = UnpolarFixtureSettingsSupport.parseModelReadiness(raw)
                return { parsed }
            }
        #else
            _ = arguments
        #endif
        return { .needsPreparation }
    }

    private static func resolveShellPreparationRunner(
        arguments: [String]
    ) -> ModelPreparationRunner {
        #if DEBUG
            let prefix = "--unpolar-fixture-model-prep-mode="
            if let mode = UnpolarFixtureSettingsSupport.argumentValue(prefix: prefix, in: arguments) {
                if mode == "succeed" {
                    return { reportProgress in
                        reportProgress(0.5, .runningSelfCheck)
                        reportProgress(0.9, .savingStamp)
                        return .success(Void())
                    }
                }
                if mode == "fail" {
                    return { reportProgress in
                        reportProgress(0.3, .verifyingBundle)
                        return .failure(.verificationFailed)
                    }
                }
                if mode == "fail-then-succeed" {
                    let attempts = FixtureAttemptCounter()
                    return { reportProgress in
                        let attempt = await attempts.increment()
                        reportProgress(0.45, .verifyingBundle)
                        try? await Task.sleep(nanoseconds: 650_000_000)
                        if attempt == 1 {
                            return .failure(.verificationFailed)
                        }
                        reportProgress(0.85, .savingStamp)
                        try? await Task.sleep(nanoseconds: 250_000_000)
                        return .success(Void())
                    }
                }
            }
        #else
            _ = arguments
        #endif
        return AppModelPreparationController.defaultPre074Runner
    }
}

#if DEBUG
    private actor FixtureAttemptCounter {
        private var count = 0

        func increment() -> Int {
            count += 1
            return count
        }
    }
#endif
