import BasalRuntime
import DecisionContract
import Foundation
import ModelManagementAdapters
import ModelManagementDomain
import ModelPreparation
import SharedContracts
import Testing
import os

/// @task-072a @REQ-LOCAL-INFERENCE @entry-shared-contracts-20270101-01 @entry-model-management-20270101-01
@Suite("Engine pin, stamp, PromptFitPort, LRU, admission @task-072a @REQ-LOCAL-INFERENCE")
struct EnginePinAndPortTests {
    private static let artifactShaA = String(repeating: "a", count: 64)
    private static let artifactShaB = String(repeating: "b", count: 64)
    private static let runtimeShaA = String(repeating: "1", count: 64)
    private static let runtimeShaB = String(repeating: "2", count: 64)
    private static let tokenizerShaA = String(repeating: "3", count: 64)
    private static let tokenizerShaB = String(repeating: "4", count: 64)

    private func makeTempDir(_ label: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-072a-\(label)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private func makeSyntheticDescriptor(
        artifactSha: String = EnginePinAndPortTests.artifactShaA,
        runtimeSha: String = EnginePinAndPortTests.runtimeShaA,
        tokenizerSha: String = EnginePinAndPortTests.tokenizerShaA,
        nUbatch: Int = 128
    ) throws -> BundledModelDescriptor {
        try BundledModelDirectoryLocator.makeSyntheticDescriptor(
            artifactDigest: try SharedContracts.SHA256Digest(artifactSha),
            runtimeBinaryDigest: try SharedContracts.SHA256Digest(runtimeSha),
            tokenizerDigest: try SharedContracts.SHA256Digest(tokenizerSha),
            nUbatch: nUbatch
        )
    }

    @Test(
        "B3 handler refuses un-prepared stamp; routine app update stays usable @task-072a @REQ-LOCAL-INFERENCE"
    )
    func stampUsabilityAndHandlerRefusesToPrepare() async throws {
        let dir = try makeTempDir("b3-stamp")
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = PreparationStampFileStore(containerURL: dir)
        let build1Descriptor = try makeSyntheticDescriptor(nUbatch: 128)
        let loadAttempts = OSAllocatedUnfairLock(initialState: 0)
        let extEngine = ExtensionEngineController.makeDeterministic(
            descriptorProvider: { build1Descriptor },
            stampStore: store,
            onLoad: {
                loadAttempts.withLock { $0 += 1 }
                return .ready
            }
        )
        #expect(extEngine.evaluateStampStatus() == .needsPreparation)
        #expect(extEngine.warmup(timeoutMs: 3_000) == .needsPreparation)
        #expect(loadAttempts.withLock { $0 } == 0)
        #expect(!extEngine.isLoaded)

        let prepCount = OSAllocatedUnfairLock(initialState: 0)
        let coordinator = ContainingAppModelCoordinator(
            descriptorProvider: { build1Descriptor },
            stampStore: store,
            preparationExecutor: StubPreparationExecutor { desc in
                prepCount.withLock { $0 += 1 }
                return desc.expectedConstants.expectedStamp
            }
        )
        #expect(await coordinator.prepareIfNeeded() == .ready(build1Descriptor.activeModelIdentity))
        #expect(prepCount.withLock { $0 } == 1)

        let routineUpdate = try makeSyntheticDescriptor(nUbatch: 128)
        let extAfterUpdate = ExtensionEngineController.makeDeterministic(
            descriptorProvider: { routineUpdate },
            stampStore: store,
            onLoad: {
                loadAttempts.withLock { $0 += 1 }
                return .ready
            }
        )
        #expect(extAfterUpdate.evaluateStampStatus() == .ready(routineUpdate.modelTuple))
        #expect(extAfterUpdate.warmup(timeoutMs: 3_000) == .ready)
        #expect(loadAttempts.withLock { $0 } == 1)
    }

    @Test(
        "B3 changing any stamp-bound field demands containing-app preparation @task-072a @REQ-LOCAL-INFERENCE"
    )
    func stampBoundFieldChangeDemandsRePreparation() async throws {
        let dir = try makeTempDir("b3-invalid")
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = PreparationStampFileStore(containerURL: dir)
        let build1 = try makeSyntheticDescriptor(nUbatch: 128)
        let coordinator1 = ContainingAppModelCoordinator(
            descriptorProvider: { build1 },
            stampStore: store,
            preparationExecutor: StubPreparationExecutor { $0.expectedConstants.expectedStamp }
        )
        #expect(await coordinator1.prepareIfNeeded() == .ready(build1.activeModelIdentity))

        let changedDescriptors = [
            try makeSyntheticDescriptor(artifactSha: Self.artifactShaB, nUbatch: 128),
            try makeSyntheticDescriptor(runtimeSha: Self.runtimeShaB, nUbatch: 128),
            try makeSyntheticDescriptor(tokenizerSha: Self.tokenizerShaB, nUbatch: 128),
            try makeSyntheticDescriptor(nUbatch: 256),
        ]
        for changed in changedDescriptors {
            let changedLoads = OSAllocatedUnfairLock(initialState: 0)
            let changedExt = ExtensionEngineController.makeDeterministic(
                descriptorProvider: { changed },
                stampStore: store,
                onLoad: {
                    changedLoads.withLock { $0 += 1 }
                    return .ready
                }
            )
            #expect(changedExt.evaluateStampStatus() == .needsPreparation)
            #expect(changedExt.warmup(timeoutMs: 3_000) == .needsPreparation)
            #expect(changedLoads.withLock { $0 } == 0)
        }

        let build2 = try makeSyntheticDescriptor(artifactSha: Self.artifactShaB, nUbatch: 256)
        let coordinator2 = ContainingAppModelCoordinator(
            descriptorProvider: { build2 },
            stampStore: store,
            preparationExecutor: StubPreparationExecutor { $0.expectedConstants.expectedStamp }
        )
        #expect(await coordinator2.prepareIfNeeded() == .ready(build2.activeModelIdentity))
        let extAfterBuild2 = ExtensionEngineController.makeDeterministic(
            descriptorProvider: { build2 },
            stampStore: store
        )
        #expect(extAfterBuild2.evaluateStampStatus() == .ready(build2.modelTuple))
    }

    @Test("B4 BoundedProbabilityLRUCache promotes hits, evicts LRU, and honors caps @task-072a")
    func boundedProbabilityCacheLruAndCaps() throws {
        let item1 = try SharedContracts.SHA256Digest(Self.tokenizerShaA)
        let item2 = try SharedContracts.SHA256Digest(Self.tokenizerShaB)
        let lru = BoundedProbabilityLRUCache(
            maxEntries: 2, maxBytes: BoundedProbabilityLRUCache.defaultMaxBytes
        )
        let key1 = try makeCacheKey(item: item1)
        let key2 = try makeCacheKey(item: item2)
        let key3 = try makeCacheKey(item: item1, ctxRev: 2)
        lru.put(key1, entry: try makeCacheEntry(key1, prob: 0.9))
        lru.put(key2, entry: try makeCacheEntry(key2, prob: 0.2))
        #expect(lru.get(key1)?.probabilities.first?.value == 0.9)
        lru.put(key3, entry: try makeCacheEntry(key3, prob: 0.7))
        #expect(lru.count == 2)
        #expect(lru.get(key2) == nil)
        #expect(lru.get(key1) != nil)
        #expect(lru.get(key3) != nil)

        lru.updateMaxEntries(1)
        #expect(lru.count == 1)
        #expect(lru.get(key3) != nil)
        #expect(lru.get(key1) == nil)

        lru.updateMaxEntries(0)
        #expect(lru.count == 0)
        #expect(lru.estimatedBytes == 0)
        lru.put(key1, entry: try makeCacheEntry(key1, prob: 0.5))
        #expect(lru.count == 0)
    }

    @Test(
        "B4 BoundedProbabilityLRUCache enforces byte ceiling, 7-field key distinctness, and drop @task-072a")
    func boundedProbabilityCacheByteCapAndKeyDistinctness() throws {
        let byteBound = 1024
        let byteLru = BoundedProbabilityLRUCache(maxEntries: 100, maxBytes: byteBound)
        for idx in 0..<20 {
            let key = try makeCacheKey(ctxRev: Int64(idx + 1))
            byteLru.put(key, entry: try makeCacheEntry(key, prob: 0.4))
            #expect(byteLru.estimatedBytes <= byteBound)
        }
        #expect(byteLru.count > 0 && byteLru.count < 20)

        let base = try makeCacheKey()
        let variants: [ProbabilityCacheKey] = [
            try makeCacheKey(site: try SiteId("instagram")),
            try makeCacheKey(item: try SharedContracts.SHA256Digest(Self.tokenizerShaB)),
            try makeCacheKey(ctxRev: 2),
            try makeCacheKey(normRev: 2),
            try makeCacheKey(questionDigest: try SharedContracts.SHA256Digest(Self.runtimeShaB)),
            try makeCacheKey(lang: .polish),
            try makeCacheKey(model: try SharedContracts.SHA256Digest(Self.artifactShaB)),
        ]
        #expect(Set([base] + variants).count == 8)

        byteLru.dropAllForMemoryPressure()
        #expect(byteLru.count == 0)
        #expect(byteLru.estimatedBytes == 0)
    }

    @Test(
        "B5 InferenceAdmissionPolicy enforces capReached, predictive drop, late action, and tokens @task-072a"
    )
    func admissionPolicyAndCapRules() throws {
        var cap = SlidingMinuteCapState()
        for idx in 0..<10 {
            let res = cap.evaluateAdmission(nowMs: Int64(1_000 + idx * 100), capPerMinute: 10)
            #expect(res.admitted)
            cap = res.nextState
        }
        #expect(!cap.evaluateAdmission(nowMs: 2_500, capPerMinute: 10).admitted)
        #expect(cap.evaluateAdmission(nowMs: 62_000, capPerMinute: 10).admitted)

        #expect(
            InferenceAdmissionPolicy.decideBeforeDecode(
                remainingMs: 120, lastDecodeMs: 300, lateDecisionAction: .keepVisibleCacheOnly,
                capAllowed: true
            ) == .predictiveDrop
        )
        #expect(
            InferenceAdmissionPolicy.decideBeforeDecode(
                remainingMs: 120, lastDecodeMs: 300, lateDecisionAction: .dimWhenReady, capAllowed: true
            ) == .admit
        )
        #expect(
            InferenceAdmissionPolicy.decideBeforeDecode(
                remainingMs: 500, lastDecodeMs: 100, lateDecisionAction: .keepVisibleCacheOnly,
                capAllowed: false
            ) == .capReached
        )
        #expect(
            InferenceAdmissionPolicy.decideAfterDecode(
                remainingMs: 200, elapsedMs: 350, lateDecisionAction: .keepVisibleCacheOnly
            ) == .lateCacheOnly
        )
        #expect(
            InferenceAdmissionPolicy.decideAfterDecode(
                remainingMs: 200, elapsedMs: 350, lateDecisionAction: .dimWhenReady
            ) == .lateDimWhenReady
        )
        #expect(
            InferenceAdmissionPolicy.decideAfterDecode(
                remainingMs: 400, elapsedMs: 350, lateDecisionAction: .keepVisibleCacheOnly
            ) == .onTime
        )

        let tokenCurrent = try ActivationToken(instanceId: "bg-a", counter: 2)
        let tokenOlder = try ActivationToken(instanceId: "bg-a", counter: 1)
        let tokenNewer = try ActivationToken(instanceId: "bg-a", counter: 3)
        let tokenNewInst = try ActivationToken(instanceId: "bg-b", counter: 1)
        #expect(!InferenceAdmissionPolicy.shouldReplaceToken(current: tokenCurrent, with: tokenOlder))
        #expect(InferenceAdmissionPolicy.shouldReplaceToken(current: tokenCurrent, with: tokenNewer))
        #expect(InferenceAdmissionPolicy.shouldReplaceToken(current: tokenCurrent, with: tokenNewInst))
        #expect(InferenceAdmissionPolicy.isSuperseded(token: tokenOlder, latest: tokenCurrent))
        #expect(!InferenceAdmissionPolicy.isSuperseded(token: tokenNewer, latest: tokenNewer))
    }
}

extension EnginePinAndPortTests {
    @Test("ContainingAppModelCoordinator blocks preview before stamp and unloads on background @task-072a")
    func containingAppCoordinatorUnload() async throws {
        let dir = try makeTempDir("coord-unload")
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = PreparationStampFileStore(containerURL: dir)
        let descriptor = try makeSyntheticDescriptor()
        let coordinator = ContainingAppModelCoordinator(
            descriptorProvider: { descriptor },
            stampStore: store,
            preparationExecutor: StubPreparationExecutor { desc in desc.expectedConstants.expectedStamp },
            idleUnloadNanoseconds: 50_000_000
        )
        let item = try BoundedItem(
            stateText: "Synthetic post text for preview",
            itemDigest: try SharedContracts.SHA256Digest(Self.artifactShaA),
            contextRevision: 1,
            normalizationRevision: 1
        )
        let question = try SharedContracts.PromptQuestion(
            questionId: try QuestionId("q-sports"),
            question: "Is this post about sports?",
            answers: ["Yes", "No"],
            questionDigest: try SharedContracts.SHA256Digest(Self.runtimeShaA)
        )
        let beforePrep = await coordinator.runPreview(
            item: item,
            siteId: try SiteId("x"),
            maxStateTokens: 600,
            questions: [question],
            autoPrepareIfNeeded: false
        )
        #expect(beforePrep.count == 1)
        #expect(beforePrep[0].observation == SharedContracts.FilterObservation.unavailable(.modelNotReady))

        await coordinator.handleSceneDidEnterBackground()
        #expect(!(await coordinator.isPreviewLoaded))

        // While ExtensionEngineController holds residency lock, preview refuses to overlap.
        #expect(await coordinator.prepareIfNeeded() == .ready(descriptor.activeModelIdentity))
        let extController = ExtensionEngineController.makeDeterministic(
            descriptorProvider: { descriptor }, stampStore: store)
        #expect(extController.warmup(timeoutMs: 1_000) == .ready)
        let blockedPreview = await coordinator.runPreview(
            item: item,
            siteId: try SiteId("x"),
            maxStateTokens: 600,
            questions: [question],
            autoPrepareIfNeeded: false
        )
        #expect(blockedPreview.count == 1)
        #expect(
            blockedPreview[0].observation == SharedContracts.FilterObservation.unavailable(.modelNotReady))
        extController.unload()
    }

    @Test(
        "PromptFitPort measures format-2 prompt fit on staged pico-t tokenizer without GGUF/Metal @task-072a")
    func promptFitPortMeasuresStagedTokenizer() async throws {
        let repoRoot = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
        let stagedIOSDir = repoRoot.appendingPathComponent(
            "build/bundled-models/ios-decision", isDirectory: true)
        guard
            FileManager.default.fileExists(
                atPath: stagedIOSDir.appendingPathComponent("BundledModelManifest.json").path
            )
        else { return }
        let iosDescriptor = try BundledModelDirectoryLocator.loadDescriptor(
            in: stagedIOSDir, slice: .iosArm64)
        let promptFit = DecisionKitPromptFitAdapter { tuple in
            guard tuple == iosDescriptor.modelTuple, let nCtx = iosDescriptor.spec.envelope.nCtx else {
                return nil
            }
            return DecisionKitPromptFitAdapter.BoundTokenizerSource(
                tokenizerURL: iosDescriptor.tokenizerURL,
                binding: iosDescriptor.tokenizerBinding,
                spec: iosDescriptor.spec,
                nCtx: nCtx
            )
        }
        let fit = await promptFit.measurePromptFit(
            questionDraft: "Is this post promotional advertising?",
            answersDraft: ["Yes", "No"],
            activeModelTuple: iosDescriptor.modelTuple
        )
        guard case .success(let report) = fit else {
            Issue.record("Expected PromptFitPort success on staged pico-t tokenizer, got \(fit)")
            return
        }
        #expect(report.fits)
        #expect(report.filterTokens > 0 && report.filterTokens < 424)
        #expect(report.postTokenAllowance >= report.minPostTokenAllowance)
        #expect(report.maxContextTokens == 1024)
    }

    @Test(
        "ReleaseManifestParser accepts fused_adapter_sha256 and rejects malformed min_os_versions @task-072a")
    func releaseManifestParserHandlesFusedAdapterAndStrictMinOS() throws {
        let sha = Self.artifactShaA
        let validJSON = """
            {"schema":1,"kind":"release","release_kind":"bundled-default","release_id":"r-1","sequence":1,
             "audience":"public","stream_id":"s-1","trained_filters":[],"suggested_filters":[],
             "blobs":[{"path":"m.gguf","bytes":8,"sha256":"\(sha)"}],
             "profiles":[{"profile":"ios-decision","format":"gguf","runtime":"llama.cpp","derivation":"trim",
               "ledger_load_increment":1,"tuple_sha256":"\(sha)","model_path":"m.gguf","tokenizer_path":"t.json",
               "basal_json_path":"b.json","chat_template_path":"c.jinja","calibration_path":"cal.json",
               "provenance_path":"p.json","basal_base_sha256":"\(sha)","fused_adapter_sha256":"\(sha)",
               "input_contract_sha256":"\(sha)","runtime_envelope_sha256":"\(sha)","min_app_version":"0.1.0",
               "min_os_versions":{"ios":"26.0"}}]}
            """
        let decoded = try ReleaseManifestParser.decode(utf8Bytes: Array(validJSON.utf8))
        #expect(decoded.profiles.first?.fusedAdapterSHA256?.rawValue == sha)
        #expect(decoded.profiles.first?.minOSVersions.ios == "26.0")

        let badMinOSJSON = validJSON.replacingOccurrences(of: "\"ios\":\"26.0\"", with: "\"ios\":26")
        #expect(throws: ReleaseManifestParser.ParseError.invalidField("ios")) {
            _ = try ReleaseManifestParser.decode(utf8Bytes: Array(badMinOSJSON.utf8))
        }
    }

    private func makeCacheKey(
        site: SiteId? = nil,
        item: SharedContracts.SHA256Digest? = nil,
        ctxRev: Int64 = 1,
        normRev: Int64 = 1,
        questionDigest: SharedContracts.SHA256Digest? = nil,
        lang: PromptLanguage = .english,
        model: SharedContracts.SHA256Digest? = nil
    ) throws -> ProbabilityCacheKey {
        ProbabilityCacheKey(
            siteId: try site ?? SiteId("x"),
            itemDigest: try item ?? SharedContracts.SHA256Digest(Self.tokenizerShaA),
            contextRevision: ctxRev,
            normalizationRevision: normRev,
            questionDigest: try questionDigest ?? SharedContracts.SHA256Digest(Self.runtimeShaA),
            language: lang,
            modelTupleHash: try model ?? SharedContracts.SHA256Digest(Self.artifactShaA)
        )
    }

    private func makeCacheEntry(_ key: ProbabilityCacheKey, prob: Double) throws -> ProbabilityCacheEntry {
        ProbabilityCacheEntry(
            probabilities: [try Probability(prob), try Probability(1.0 - prob)],
            questionDigest: key.questionDigest,
            modelTupleSha256: key.modelTupleHash,
            language: key.language,
            keyEstimatedBytes: key.estimatedBytes
        )
    }
}

private struct StubPreparationExecutor: ModelPreparationExecutor {
    let builder: @Sendable (BundledModelDescriptor) -> DecisionContract.PreparationStamp

    func prepare(
        descriptor: BundledModelDescriptor,
        stagingParentDirectory _: URL,
        deadline _: MonotonicDeadline?
    ) throws(ModelPreparationError) -> DecisionContract.PreparationStamp {
        builder(descriptor)
    }
}
