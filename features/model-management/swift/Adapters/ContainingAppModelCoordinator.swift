import BasalRuntime
import CoreFoundation
import DecisionContract
import Foundation
import ModelAdmission
import ModelManagementDomain
import ModelPreparation
import SharedContracts
import os

/// Injectable preparation runner enabling deterministic unit tests without mutating production logic.
public protocol ModelPreparationExecutor: Sendable {
    func prepare(
        descriptor: BundledModelDescriptor,
        stagingParentDirectory: URL,
        deadline: MonotonicDeadline?
    ) throws(ModelPreparationError) -> DecisionContract.PreparationStamp
}

/// Live `ModelPreparationExecutor` delegating verification and self-check to `DecisionKit.ModelPreparation`.
public struct LiveModelPreparationExecutor: ModelPreparationExecutor {
    public init() {}

    public func prepare(
        descriptor: BundledModelDescriptor,
        stagingParentDirectory: URL,
        deadline: MonotonicDeadline?
    ) throws(ModelPreparationError) -> DecisionContract.PreparationStamp {
        let runtimeSettings: RuntimeSettings
        do {
            runtimeSettings = try descriptor.validatedRuntimeSettings()
        } catch {
            throw .selfCheckFailed(detail: error.description)
        }
        let scratchDir =
            stagingParentDirectory
            .appendingPathComponent(".unpolar-prep-\(UUID().uuidString)", isDirectory: true)
        do {
            try FileManager.default.createDirectory(
                at: scratchDir,
                withIntermediateDirectories: true
            )
        } catch {
            throw .invalidReleaseDirectory("failed creating protected staging directory")
        }
        defer { try? FileManager.default.removeItem(at: scratchDir) }
        let result = try ModelPreparation.prepare(
            releaseDirectory: descriptor.directoryURL,
            manifest: descriptor.manifest,
            spec: descriptor.spec,
            runtimeSettings: runtimeSettings,
            stampDirectory: scratchDir,
            ignoredRelativePaths: descriptor.ignoredRelativePaths,
            deadline: deadline
        )
        return result.stamp
    }
}

/// Outcome of a containing-app preparation check or execution (`072a`, `B3`).
public enum ContainingAppPreparationStatus: Equatable, Sendable {
    case ready(ActiveModelIdentity)
    case locked
    case unavailable(String)
}

/// Single containing-app serial actor coordinating `ModelPreparation` and "Try it" preview inference
/// (`072a`, `ADR-0072`).
///
/// Guarantees:
/// - `ModelPreparation` and preview inference never run concurrently inside the containing app.
/// - Preview inference refuses to run until a valid `PreparationStamp` exists.
/// - The preview `DecisionEngine` is unloaded both on `scenePhase == .background` and after an
///   idle timeout so the containing app does not sit idle holding a live engine.
public actor ContainingAppModelCoordinator {
    public static let defaultIdleUnloadNanoseconds: UInt64 = 120_000_000_000

    private let descriptorProvider: @Sendable () -> BundledModelDescriptor?
    private let stampStore: PreparationStampFileStore
    private let preparationExecutor: any ModelPreparationExecutor
    private let previewAdapter: DecisionKitInferenceAdapter
    private let promptFitAdapter: DecisionKitPromptFitAdapter?
    private let idleUnloadNanoseconds: UInt64
    private let residencyLock: CrossProcessModelResidencyLock
    private let extensionYieldRequested = OSAllocatedUnfairLock<Bool>(initialState: false)
    private var idleUnloadTask: Task<Void, Never>?
    private var cachedDescriptor: BundledModelDescriptor?
    private let darwinObserver = OSAllocatedUnfairLock<DarwinEngineLoadObserver?>(initialState: nil)

    public init(
        descriptorProvider: @escaping @Sendable () -> BundledModelDescriptor?,
        stampStore: PreparationStampFileStore,
        preparationExecutor: any ModelPreparationExecutor = LiveModelPreparationExecutor(),
        previewAdapter: DecisionKitInferenceAdapter = DecisionKitInferenceAdapter(),
        promptFitAdapter: DecisionKitPromptFitAdapter? = nil,
        idleUnloadNanoseconds: UInt64 = ContainingAppModelCoordinator.defaultIdleUnloadNanoseconds
    ) {
        self.descriptorProvider = descriptorProvider
        self.stampStore = stampStore
        self.preparationExecutor = preparationExecutor
        self.previewAdapter = previewAdapter
        self.promptFitAdapter = promptFitAdapter
        self.idleUnloadNanoseconds = idleUnloadNanoseconds
        self.residencyLock = CrossProcessModelResidencyLock { stampStore.containerRootURL() }
        let yieldFlag = self.extensionYieldRequested
        let observer = DarwinEngineLoadObserver(
            name: ExtensionEngineController.extensionEngineLoadingNotificationName
        ) { [weak self] in
            yieldFlag.withLock { $0 = true }
            Task { await self?.unloadPreviewNow() }
        }
        darwinObserver.withLock { $0 = observer }
    }

    deinit {
        darwinObserver.withLock { $0 = nil }
        residencyLock.release()
    }

    public var isPreviewLoaded: Bool {
        previewAdapter.isLoaded
    }

    public func activeModelIdentity() -> ActiveModelIdentity? {
        resolveDescriptor()?.activeModelIdentity
    }

    /// Reads the persisted `PreparationStamp` lock-free and compares it against compiled constants.
    public func currentReadiness() -> ModelReadiness {
        guard let descriptor = resolveDescriptor() else {
            return .unavailable(.invalidArtifact)
        }
        switch stampStore.read() {
        case .failure(.locked):
            return .needsPreparation
        case .failure:
            return .needsPreparation
        case .success(.absent):
            return .needsPreparation
        case .success(.present(let record)):
            switch PreparationStampBridge.evaluate(record, against: descriptor.expectedConstants) {
            case .usable:
                return .ready
            case .needsPreparation:
                return .needsPreparation
            }
        }
    }

    /// Ensures a valid 5-field `PreparationStamp` is persisted in App Group `Sensitive/`.
    /// Returns immediately without re-running self-check if the existing stamp is already usable.
    public func prepareIfNeeded(
        deadline: MonotonicDeadline? = nil
    ) -> ContainingAppPreparationStatus {
        guard let descriptor = resolveDescriptor() else {
            return .unavailable("bundled_model_missing")
        }
        switch checkExistingStamp(for: descriptor) {
        case .ready(let identity):
            return .ready(identity)
        case .locked:
            return .locked
        case .needsWrite(let existingRevision):
            unloadPreviewInternal()
            return executeAndPersistStamp(
                descriptor: descriptor,
                existingRevision: existingRevision,
                deadline: deadline
            )
        }
    }

    private enum ExistingStampCheck {
        case ready(ActiveModelIdentity)
        case locked
        case needsWrite(Int64?)
    }

    private func checkExistingStamp(for descriptor: BundledModelDescriptor) -> ExistingStampCheck {
        switch stampStore.read() {
        case .failure(.locked):
            return .locked
        case .success(.present(let record)):
            if case .usable = PreparationStampBridge.evaluate(record, against: descriptor.expectedConstants) {
                return .ready(descriptor.activeModelIdentity)
            }
            return .needsWrite(record.stampRevision)
        case .success(.absent), .failure:
            return .needsWrite(nil)
        }
    }

    private func executeAndPersistStamp(
        descriptor: BundledModelDescriptor,
        existingRevision: Int64?,
        deadline: MonotonicDeadline?
    ) -> ContainingAppPreparationStatus {
        guard let stagingParent = stampStore.protectedStagingParentDirectory() else {
            return .unavailable("container_unavailable")
        }
        guard
            let stamp = try? preparationExecutor.prepare(
                descriptor: descriptor,
                stagingParentDirectory: stagingParent,
                deadline: deadline
            )
        else {
            return .unavailable("preparation_failed")
        }
        return persistPreparationStamp(
            stamp, existingRevision: existingRevision, identity: descriptor.activeModelIdentity
        )
    }

    private func persistPreparationStamp(
        _ stamp: DecisionContract.PreparationStamp,
        existingRevision: Int64?,
        identity: ActiveModelIdentity
    ) -> ContainingAppPreparationStatus {
        guard
            let record = try? PreparationStampBridge.toProductRecord(
                stamp, stampRevision: (existingRevision ?? 0) + 1
            )
        else {
            return .unavailable("stamp_conversion_failed")
        }
        switch stampStore.write(record, expectedRevision: existingRevision, role: .containingApp) {
        case .success:
            return .ready(identity)
        case .failure(.locked):
            return .locked
        case .failure(.revisionConflict(_, let actual)):
            guard let retried = try? PreparationStampBridge.toProductRecord(stamp, stampRevision: actual + 1)
            else {
                return .unavailable("stamp_conversion_failed")
            }
            switch stampStore.write(retried, expectedRevision: actual, role: .containingApp) {
            case .success: return .ready(identity)
            case .failure(.locked): return .locked
            case .failure: return .unavailable("stamp_write_failed")
            }
        case .failure:
            return .unavailable("stamp_write_failed")
        }
    }

    /// Runs a serialized "Try it" preview evaluation against the prepared model tuple (`072a`).
    /// Never runs before a valid `PreparationStamp` exists and reschedules idle unload on return.
    public func runPreview(
        item: BoundedItem,
        siteId: SiteId,
        maxStateTokens: Int,
        questions: [SharedContracts.PromptQuestion],
        autoPrepareIfNeeded: Bool = false
    ) -> [InferenceObservationOutcome] {
        extensionYieldRequested.withLock { $0 = false }
        guard
            let descriptor = resolveDescriptor(),
            let stamp = resolveUsableStamp(for: descriptor, autoPrepareIfNeeded: autoPrepareIfNeeded),
            ensurePreviewLoaded(descriptor: descriptor, stamp: stamp)
        else {
            return unavailableOutcomes(count: questions.count, reason: .modelNotReady)
        }
        let outcomes =
            (try? previewAdapter.withPrefilledState(
                item: item,
                siteId: siteId,
                maxStateTokens: maxStateTokens,
                modelTuple: descriptor.modelTuple
            ) { session in
                questions.map { session.askWithMetadata(question: $0) }
            }) ?? unavailableOutcomes(count: questions.count, reason: .inferenceFailed)
        if extensionYieldRequested.withLock({ $0 }) {
            unloadPreviewInternal()
        } else {
            scheduleIdleUnload()
        }
        return outcomes
    }

    private func ensurePreviewLoaded(
        descriptor: BundledModelDescriptor,
        stamp: DecisionContract.PreparationStamp
    ) -> Bool {
        if previewAdapter.isLoaded && previewAdapter.loadedModelTuple == descriptor.modelTuple {
            return residencyLock.isHeldBySelf || residencyLock.tryAcquireNonBlocking()
        }
        guard residencyLock.tryAcquireNonBlocking() else {
            return false
        }
        do {
            let request = try descriptor.makeLoadRequest(preparationStamp: stamp)
            try previewAdapter.load(request: request, productTuple: descriptor.modelTuple)
            return true
        } catch {
            residencyLock.release()
            return false
        }
    }

    private func unavailableOutcomes(
        count: Int,
        reason: ObservationUnavailableReason
    ) -> [InferenceObservationOutcome] {
        (0..<count).map { _ in
            InferenceObservationOutcome(
                observation: .unavailable(reason),
                language: nil,
                stateReuseUsed: false,
                stateWasCapped: false
            )
        }
    }

    /// Unloads the preview `DecisionEngine` immediately when the containing app enters background (`072a`).
    public func handleSceneDidEnterBackground() async {
        unloadPreviewInternal()
        if let promptFitAdapter {
            await promptFitAdapter.clearCache()
        }
    }

    /// Explicitly unloads the preview engine and cancels any pending idle-unload task.
    public func unloadPreviewNow() {
        unloadPreviewInternal()
    }
}

extension ContainingAppModelCoordinator {
    private func resolveDescriptor() -> BundledModelDescriptor? {
        if let cachedDescriptor {
            return cachedDescriptor
        }
        let resolved = descriptorProvider()
        cachedDescriptor = resolved
        return resolved
    }

    private func readUsableEngineStamp(
        for descriptor: BundledModelDescriptor
    ) -> DecisionContract.PreparationStamp? {
        guard case .success(.present(let record)) = stampStore.read() else {
            return nil
        }
        guard case .usable = PreparationStampBridge.evaluate(record, against: descriptor.expectedConstants)
        else {
            return nil
        }
        return PreparationStampBridge.toEngineStamp(record)
    }

    private func resolveUsableStamp(
        for descriptor: BundledModelDescriptor,
        autoPrepareIfNeeded: Bool
    ) -> DecisionContract.PreparationStamp? {
        if let existing = readUsableEngineStamp(for: descriptor) {
            return existing
        }
        guard autoPrepareIfNeeded, case .ready = prepareIfNeeded() else {
            return nil
        }
        return readUsableEngineStamp(for: descriptor)
    }

    private func scheduleIdleUnload() {
        idleUnloadTask?.cancel()
        let delayNs = idleUnloadNanoseconds
        guard delayNs > 0 else {
            unloadPreviewInternal()
            return
        }
        idleUnloadTask = Task { [weak self] in
            do {
                try await Task.sleep(nanoseconds: delayNs)
            } catch {
                return
            }
            await self?.unloadPreviewInternal()
        }
    }

    private func unloadPreviewInternal() {
        idleUnloadTask?.cancel()
        idleUnloadTask = nil
        previewAdapter.unload()
        residencyLock.release()
        extensionYieldRequested.withLock { $0 = false }
    }
}

private final class DarwinEngineLoadObserver: Sendable {
    private let handler: @Sendable () -> Void

    init(name: String, handler: @escaping @Sendable () -> Void) {
        self.handler = handler
        let pointer = Unmanaged.passUnretained(self).toOpaque()
        CFNotificationCenterAddObserver(
            CFNotificationCenterGetDarwinNotifyCenter(),
            pointer,
            { _, observer, _, _, _ in
                guard let observer else { return }
                let box = Unmanaged<DarwinEngineLoadObserver>.fromOpaque(observer).takeUnretainedValue()
                box.handler()
            },
            name as CFString,
            nil,
            .deliverImmediately
        )
    }

    deinit {
        let pointer = Unmanaged.passUnretained(self).toOpaque()
        CFNotificationCenterRemoveEveryObserver(CFNotificationCenterGetDarwinNotifyCenter(), pointer)
    }
}
