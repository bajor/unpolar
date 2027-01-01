import Foundation
public import ModelManagementAdapters
public import ModelManagementDomain
import SharedContracts

/// Composition entry point exposing feature-owned `model-management` stores, inference port,
/// prompt-fit port, bounded probability cache, and containing-app preparation coordinator to
/// `platform-apple` (`DEP-01`, `030`, `072a`).
public enum ModelManagementStoreComposition: Sendable {
    public typealias Schema = PreparationStampStoreSchema
    public typealias WriteRole = PreparationStampWriteRole
    public typealias ReadResult = PreparationStampReadResult
    public typealias StoreError = PreparationStampStoreError
    public typealias ContainerLocation = PreparationStampContainerLocation
    public typealias StampRecord = PreparationStampRecord
    public typealias Store = PreparationStampFileStore
    public typealias StampBridge = PreparationStampBridge
    public typealias ContractBridge = DecisionContractBridge
    public typealias CacheEntry = ProbabilityCacheEntry
    public typealias SlidingCapState = SlidingMinuteCapState
    public typealias PreDecodeDecision = PreDecodeAdmissionDecision
    public typealias PostDecodeDecision = PostDecodeCompletionDecision
    public typealias AdmissionPolicy = InferenceAdmissionPolicy
    public typealias ProbabilityCache = BoundedProbabilityLRUCache
    public typealias PromptFitAdapter = DecisionKitPromptFitAdapter
    public typealias InferenceAdapter = DecisionKitInferenceAdapter
    public typealias BundledDescriptor = BundledModelDescriptor
    public typealias BundledLocator = BundledModelDirectoryLocator
    public typealias LocatorError = BundledModelLocatorError
    public typealias PreparationExecutor = ModelPreparationExecutor
    public typealias LivePreparationExecutor = LiveModelPreparationExecutor
    public typealias PreparationStatus = ContainingAppPreparationStatus
    public typealias AppCoordinator = ContainingAppModelCoordinator
    public typealias StampStatus = ExtensionStampStatus
    public typealias EngineFootprint = ExtensionEngineFootprint
    public typealias ExtensionEngine = ExtensionEngineController

    public static func makeExtensionEngineController(
        descriptorProvider: @escaping @Sendable () -> BundledModelDescriptor?,
        stampStore: PreparationStampFileStore,
        inferenceAdapter: DecisionKitInferenceAdapter = DecisionKitInferenceAdapter()
    ) -> ExtensionEngineController {
        ExtensionEngineController(
            descriptorProvider: descriptorProvider,
            stampStore: stampStore,
            inferenceAdapter: inferenceAdapter
        )
    }

    public static func makeDeterministicExtensionEngineController(
        descriptorProvider: @escaping @Sendable () -> BundledModelDescriptor?,
        stampStore: PreparationStampFileStore,
        onLoad: @escaping @Sendable () -> ModelReadiness? = { nil },
        onAsk: @escaping @Sendable (String, SharedContracts.PromptQuestion) -> [Double] = { _, question in
            Array(
                repeating: 1.0 / Double(max(1, question.answers.count)),
                count: question.answers.count
            )
        },
        onUnload: @escaping @Sendable () -> Void = {}
    ) -> ExtensionEngineController {
        ExtensionEngineController.makeDeterministic(
            descriptorProvider: descriptorProvider,
            stampStore: stampStore,
            onLoad: onLoad,
            onAsk: onAsk,
            onUnload: onUnload
        )
    }

    public static func makeSyntheticDescriptor(
        artifactDigest: SharedContracts.SHA256Digest,
        runtimeBinaryDigest: SharedContracts.SHA256Digest,
        tokenizerDigest: SharedContracts.SHA256Digest,
        nUbatch: Int = 128
    ) throws -> BundledModelDescriptor {
        try BundledModelDirectoryLocator.makeSyntheticDescriptor(
            artifactDigest: artifactDigest,
            runtimeBinaryDigest: runtimeBinaryDigest,
            tokenizerDigest: tokenizerDigest,
            nUbatch: nUbatch
        )
    }

    public static func loadBundledDescriptor(in directoryURL: URL) -> BundledModelDescriptor? {
        try? BundledModelDirectoryLocator.loadDescriptor(in: directoryURL)
    }

    public static func loadDefaultBundledDescriptor(mainBundle: Bundle = .main) -> BundledModelDescriptor? {
        try? BundledModelDirectoryLocator.loadDefaultDescriptor(mainBundle: mainBundle)
    }

    public static func makePreparationStampStore(
        locationProvider: @escaping @Sendable () -> PreparationStampContainerLocation
    ) -> PreparationStampFileStore {
        PreparationStampFileStore(locationProvider: locationProvider)
    }

    public static func makePromptFitPort(
        descriptorProvider: @escaping @Sendable () -> BundledModelDescriptor?
    ) -> DecisionKitPromptFitAdapter {
        DecisionKitPromptFitAdapter(sourceResolver: { tuple in
            guard let descriptor = descriptorProvider(),
                descriptor.modelTuple == tuple,
                let nCtx = descriptor.spec.envelope.nCtx
            else {
                return nil
            }
            return DecisionKitPromptFitAdapter.BoundTokenizerSource(
                tokenizerURL: descriptor.tokenizerURL,
                binding: descriptor.tokenizerBinding,
                spec: descriptor.spec,
                nCtx: nCtx
            )
        })
    }

    public static func makeContainingAppCoordinator(
        descriptorProvider: @escaping @Sendable () -> BundledModelDescriptor?,
        stampStore: PreparationStampFileStore,
        promptFitAdapter: DecisionKitPromptFitAdapter? = nil,
        idleUnloadNanoseconds: UInt64 = ContainingAppModelCoordinator.defaultIdleUnloadNanoseconds
    ) -> ContainingAppModelCoordinator {
        ContainingAppModelCoordinator(
            descriptorProvider: descriptorProvider,
            stampStore: stampStore,
            promptFitAdapter: promptFitAdapter,
            idleUnloadNanoseconds: idleUnloadNanoseconds
        )
    }
}
