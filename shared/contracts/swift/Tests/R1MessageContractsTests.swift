import Foundation
import PropertyBased
import SharedContracts
import Testing

private struct FixtureManifest: Decodable {
    let valid: [ValidFixtureEntry]
    let invalid: [InvalidFixtureEntry]
}

private struct ValidFixtureEntry: Decodable {
    let name: String
    let path: String
    let kind: String
}

private struct InvalidFixtureEntry: Decodable {
    let name: String
    let path: String
    let expectedError: String
}

private func sharedFixturesDir() -> URL {
    URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appendingPathComponent("fixtures", isDirectory: true)
}

private func loadManifest() throws -> FixtureManifest {
    let url = sharedFixturesDir().appendingPathComponent("manifest.json")
    let data = try Data(contentsOf: url)
    return try JSONDecoder().decode(FixtureManifest.self, from: data)
}

/// @task-080a @entry-shared-contracts-20261230-03
@Suite(
    "020 R1 message contracts CON-01 @task-020 @entry-shared-contracts-20261221-01"
)
struct R1MessageContractsTests {
    @Test("B1 every golden fixture decodes and re-encodes to exact canonical bytes @REQ-EFFICIENCY")
    func b1GoldenFixturesRoundTripByteIdentically() throws {
        let manifest = try loadManifest()
        #expect(!manifest.valid.isEmpty)
        let baseDir = sharedFixturesDir()

        for entry in manifest.valid {
            let rawBytes = Array(try Data(contentsOf: baseDir.appendingPathComponent(entry.path)))
            let reencoded: [UInt8]
            switch entry.kind {
            case "message":
                let decoded = try ContractCodec.decodeMessage(utf8Bytes: rawBytes)
                reencoded = ContractCodec.encodeMessage(decoded)
            case "previewQuestion":
                let decoded = try ContractCodec.decodePreviewQuestion(utf8Bytes: rawBytes)
                reencoded = ContractCodec.encodePreviewQuestion(decoded)
            case "modelTuple":
                let decoded = try ContractCodec.decodeModelTuple(utf8Bytes: rawBytes)
                reencoded = ContractCodec.encodeModelTuple(decoded)
            default:
                Issue.record("Unexpected fixture kind '\(entry.kind)' for \(entry.name)")
                continue
            }
            #expect(reencoded == rawBytes, "Byte mismatch for fixture '\(entry.name)'")
        }
    }

    @Test("B2 renamed fixture field is rejected as incompatible @REQ-SITE-CHOICE")
    func b2RenamedFieldIsRejected() throws {
        let baseDir = sharedFixturesDir()
        let rawBytes = Array(
            try Data(contentsOf: baseDir.appendingPathComponent("valid/set_filtering.json"))
        )
        let original = try #require(String(bytes: rawBytes, encoding: .utf8))
        let mutated = original.replacingOccurrences(of: "\"enabled\":", with: "\"enabledFlag\":")
        #expect(mutated != original)

        do {
            _ = try ContractCodec.decodeMessage(utf8Bytes: Array(mutated.utf8))
            Issue.record("Expected renamed field candidate to fail decoding")
        } catch let err {
            #expect(err.code == .unknownField || err.code == .missingField)
        }
    }

    @Test("B3 B4 A1 A2 invalid fixtures fail with exact explicit rejection codes @REQ-INFORMED-CONSENT")
    func b3B4A1A2InvalidFixturesReturnExplicitRejections() throws {
        let manifest = try loadManifest()
        #expect(!manifest.invalid.isEmpty)
        let baseDir = sharedFixturesDir()

        for entry in manifest.invalid {
            let rawBytes = Array(try Data(contentsOf: baseDir.appendingPathComponent(entry.path)))
            guard let expectedCode = ContractDecodeErrorCode(rawValue: entry.expectedError) else {
                Issue.record("Unknown expectedError '\(entry.expectedError)' in manifest")
                continue
            }
            do {
                _ = try ContractCodec.decodeMessage(utf8Bytes: rawBytes)
                Issue.record("Expected invalid fixture '\(entry.name)' to fail with \(expectedCode)")
            } catch let err {
                #expect(
                    err.code == expectedCode,
                    "Fixture '\(entry.name)' returned \(err.code), expected \(expectedCode)"
                )
            }
        }
    }

    @Test("B5 fixture-only limits fail release build resolution naming the limit @REQ-EFFICIENCY")
    func b5FixtureOnlyLimitsFailInReleaseConfiguration() throws {
        _ = try ContractLimits.resolve(for: .debug)
        _ = try ContractLimits.resolve(for: .test)

        do {
            _ = try ContractLimits.resolve(for: .release)
            Issue.record("Release configuration must fail while fixture-only limits exist")
        } catch let err {
            #expect(err.code == .fixtureOnlyLimitInRelease)
            #expect(err.field == "ios_sync_warmup_cap_ms")
            #expect(err.detail.contains("ios_sync_warmup_cap_ms"))
        }

        let measuredOverrides: [String: ContractLimitSpec] = [
            "ios_sync_warmup_cap_ms": ContractLimitSpec(
                name: "ios_sync_warmup_cap_ms",
                value: 3000,
                qualification: .measured(source: "test-override")
            ),
            "max_native_control_payload_bytes": ContractLimitSpec(
                name: "max_native_control_payload_bytes",
                value: 16384,
                qualification: .measured(source: "test-override")
            ),
            "reveal_lru_max_entries": ContractLimitSpec(
                name: "reveal_lru_max_entries",
                value: 512,
                qualification: .measured(source: "test-override")
            ),
        ]
        let releaseResolved = try ContractLimits.resolve(
            for: .release,
            overrides: measuredOverrides
        )
        #expect(releaseResolved.iosSyncWarmupCapMs == 3000)
    }

    @Test("A1 A3 single contract field registry excludes all R2 fields and covers all valid fixtures")
    func a1A3RegistryExcludesR2FieldsAndCoversGoldenFixtures() throws {
        let forbidden = ContractBoundaryPolicy.forbiddenR2Fields
        let generic = ContractBoundaryPolicy.genericEnvelopeFields
        for (msgType, fields) in ContractBoundaryPolicy.r1MessageFields {
            for field in fields {
                #expect(!forbidden.contains(field), "R2 field '\(field)' leaked into \(msgType)")
                #expect(!generic.contains(field), "Generic key '\(field)' leaked into \(msgType)")
            }
        }

        let manifest = try loadManifest()
        let baseDir = sharedFixturesDir()
        var coveredTypes: Set<String> = []
        for entry in manifest.valid where entry.kind == "message" {
            let rawBytes = Array(try Data(contentsOf: baseDir.appendingPathComponent(entry.path)))
            let parsed = try PureJSON.parse(utf8Bytes: rawBytes)
            if case .object(let dict) = parsed, case .string(let typeName) = dict["type"] {
                coveredTypes.insert(typeName)
            }
        }
        #expect(coveredTypes == Set(ContractBoundaryPolicy.r1MessageFields.keys))
    }

    @Test("R1 control bypass and SiteStatus ordering @REQ-REVEAL-PRECEDENCE @REQ-SITE-CHOICE")
    func r1ControlBypassAndSiteStatusOrdering() throws {
        #expect(SiteStatus.off.precedenceRank < SiteStatus.modelUnavailable(.memory).precedenceRank)
        #expect(SiteStatus.paused(.locked).precedenceRank < SiteStatus.off.precedenceRank)

        let token = try ActivationToken(instanceId: "bg-1", counter: 1)
        let rev = try EffectiveStateRevision(
            preferencesRevision: 1,
            consentRevision: 1,
            filterRevision: 1,
            decisionSettingsRevision: 1,
            modelGeneration: 1
        )
        let controlReqs: [NativeRequest] = [
            .supersede(SupersedeRequest(requestId: try RequestId("r1"), token: token)),
            .getSiteStatus(
                try GetSiteStatusRequest(requestId: try RequestId("r2"), safariAccess: [], pluginHealth: [])),
            .setSiteFiltering(
                try SetSiteFilteringRequest(
                    requestId: try RequestId("r3"),
                    siteId: try SiteId("x"),
                    enabled: false,
                    expectedRevision: 1
                )
            ),
            .setFiltering(
                try SetFilteringRequest(
                    requestId: try RequestId("r4"),
                    enabled: false,
                    expectedRevision: 1
                )
            ),
            .markSeen(try MarkSeenRequest(requestId: try RequestId("r5"), siteIds: [try SiteId("x")])),
        ]
        for req in controlReqs {
            #expect(req.bypassesSerialExecutor == true)
        }
        let warmup = try WarmupRequest(
            requestId: try RequestId("r6"),
            token: token,
            expectedEffectiveRevision: rev,
            platform: .ios,
            warmupTimeoutMs: 3000
        )
        #expect(NativeRequest.warmup(warmup).bypassesSerialExecutor == false)
    }

    @Test("5-field monotonic revision and Threshold step property checks @REQ-USER-FILTERS")
    func r1RevisionAndThresholdPropertyChecks() async throws {
        let sampleCount = try PropertyTestBudget.sampleCount()
        let revGen = zip(
            Gen.int(in: 0...1000),
            Gen.int(in: 0...1000),
            Gen.int(in: 0...1000),
            Gen.int(in: 0...1000),
            Gen.int(in: 0...1000)
        )
        await propertyCheck(count: sampleCount, input: revGen) { pref, consent, filt, dec, model in
            let current = try EffectiveStateRevision(
                preferencesRevision: Int64(pref),
                consentRevision: Int64(consent),
                filterRevision: Int64(filt),
                decisionSettingsRevision: Int64(dec),
                modelGeneration: Int64(model)
            )
            let reset = try current.nextAfterReset()
            #expect(reset.preferencesRevision == current.preferencesRevision + 1)
            #expect(reset.consentRevision == current.consentRevision + 1)
            #expect(reset.filterRevision == current.filterRevision + 1)
            #expect(reset.decisionSettingsRevision == current.decisionSettingsRevision + 1)
            #expect(reset.modelGeneration == current.modelGeneration + 1)
        }

        await propertyCheck(count: sampleCount, input: Gen.int(in: 1...19)) { twentieths in
            let threshold = try Threshold(twentieths: twentieths)
            let reparsed = try Threshold(threshold.value)
            #expect(reparsed == threshold)
        }
    }
}

@Suite("020 boundary hardening regressions @task-020 @entry-shared-contracts-20261221-01")
struct R1ContractBoundaryHardeningTests {
    @Test("Canonical float parity, hostile flat JSON, and IEEE-754 safe integer bounds")
    func canonicalFloatHostileArrayAndSafeIntChecks() throws {
        #expect(PureJSON.encodeCanonicalString(.double(0.00001)) == "0.00001")
        #expect(PureJSON.encodeCanonicalString(.double(0.000001)) == "0.000001")
        #expect(PureJSON.encodeCanonicalString(.double(1e-7)) == "1e-7")
        #expect(PureJSON.encodeCanonicalString(.double(0.0000005)) == "5e-7")
        #expect(PureJSON.encodeCanonicalString(.double(1.0)) == "1")
        #expect(PureJSON.encodeCanonicalString(.double(-0.0)) == "0")

        let hostileArray = "[" + Array(repeating: "0", count: 8_000).joined(separator: ",") + "]"
        let nestedRow = "[" + Array(repeating: "0", count: 100).joined(separator: ",") + "]"
        let nestedHostile = "[" + Array(repeating: nestedRow, count: 60).joined(separator: ",") + "]"
        for hostile in [hostileArray, nestedHostile] {
            do {
                _ = try PureJSON.parse(utf8Bytes: Array(hostile.utf8))
                Issue.record("Expected hostile JSON payload to be rejected")
            } catch let err {
                #expect(err.code == .malformedJson)
            }
        }

        // Int64.min (-9223372036854775808) must not trap; unsafe ints decode as double, not int.
        for unsafeLiteral in ["9007199254740992", "-9223372036854775808"] {
            let parsedUnsafe = try PureJSON.parse(utf8Bytes: Array("{\"v\":\(unsafeLiteral)}".utf8))
            if case .object(let dict) = parsedUnsafe, case .int = dict["v"] {
                Issue.record("Expected \(unsafeLiteral) not to decode as exact safe integer")
            }
        }
        #expect(PureJSON.encodeCanonicalString(.double(9_007_199_254_740_992.0)) == "9007199254740992")
        #expect(throws: ContractDecodeError.self) {
            _ = try EffectiveStateRevision(
                preferencesRevision: 9_007_199_254_740_992,
                consentRevision: 0,
                filterRevision: 0,
                decisionSettingsRevision: 0,
                modelGeneration: 0
            )
        }
    }

    @Test("Max-size macOS ItemBatchResponse round-trips and Object.prototype type names fail cleanly")
    func maxSizeMacOSBatchAndPrototypeTypes() throws {
        let digest = try SHA256Digest(String(repeating: "a", count: 64), field: "digest")
        let probs = try [0.1, 0.2, 0.3, 0.2, 0.2].map { try Probability($0) }
        let obs = try FilterObservation.makeAnswered(
            probabilities: probs,
            questionDigest: digest,
            modelTupleSha256: digest
        )
        let results = try (1...8).map { idx in
            try BatchItemResult(
                itemId: try ItemId("post-\(idx)"),
                sightingId: try SightingId("sight-\(idx)"),
                contentRevision: 1,
                decision: .visible(observations: Array(repeating: obs, count: 9))
            )
        }
        let response = try ItemBatchResponse(
            requestId: try RequestId("req-max"),
            token: try ActivationToken(instanceId: "bg-1", counter: 1),
            effectiveRevision: try EffectiveStateRevision(
                preferencesRevision: 1,
                consentRevision: 1,
                filterRevision: 1,
                decisionSettingsRevision: 1,
                modelGeneration: 1
            ),
            results: results,
            stateTransition: nil
        )
        let envelope = try ContractMessage(
            requiredCapabilities: [.r1InferenceCore],
            body: .nativeResponse(.itemBatch(response))
        )
        let encoded = ContractCodec.encodeMessage(envelope)
        let decoded = try ContractCodec.decodeMessage(utf8Bytes: encoded)
        #expect(decoded == envelope)

        for badType in ["toString", "constructor", "__proto__"] {
            let payload =
                "{\"schemaVersion\":\"1.0.0\",\"requiredCapabilities\":[],\"type\":\"\(badType)\"}"
            do {
                _ = try ContractCodec.decodeMessage(utf8Bytes: Array(payload.utf8))
                Issue.record("Expected '\(badType)' to be rejected")
            } catch let err {
                #expect(err.code == .invalidEnum)
            }
        }
    }

    @Test("Strict origin validation and privacy-safe descriptions @REQ-NO-COLLECTION")
    func strictOriginAndPrivacyRedactionChecks() throws {
        #expect((try? OriginString("https://x.com")) != nil)
        #expect((try? OriginString("https://x.com:8443")) != nil)
        #expect((try? OriginString("http://127.0.0.1:4173")) != nil)
        for badOrigin in [
            "http://127.0.0.1.evil.example",
            "https://x.com/path",
            "https://x.com?q=1",
            "https://user@x.com",
            "https://x.com:0",
            "https://x.com:080",
            "https://x.com:70000",
        ] {
            #expect(throws: ContractDecodeError.self) {
                _ = try OriginString(badOrigin)
            }
        }

        let secretPost = "PRIVATE_POST_BODY_SHOULD_NEVER_LOG"
        let secretQuestion = "PRIVATE_QUESTION_SHOULD_NEVER_LOG"
        let digest = try SHA256Digest(String(repeating: "a", count: 64), field: "digest")
        let bounded = try BoundedItem(
            stateText: secretPost,
            itemDigest: digest,
            contextRevision: 1,
            normalizationRevision: 1
        )
        #expect(!String(describing: bounded).contains(secretPost))
        #expect(!String(reflecting: bounded).contains(secretPost))

        let prompt = try PromptQuestion(
            questionId: try QuestionId("q-1"),
            question: secretQuestion,
            answers: ["Yes", "No"],
            questionDigest: digest
        )
        let preview = try PreviewQuestionDTO(
            promptQuestion: prompt,
            hidingAnswerIndices: [0],
            threshold: try Threshold(0.6)
        )
        #expect(!String(describing: prompt).contains(secretQuestion))
        #expect(!String(reflecting: prompt).contains(secretQuestion))
        #expect(!String(describing: preview).contains(secretQuestion))
        #expect(!String(reflecting: preview).contains(secretQuestion))
    }

    @Test(
        "CON-01 consent statuses match fixtures @task-032 @REQ-INFORMED-CONSENT @entry-shared-contracts-20261227-01"
    )
    func consentStatusParityAcrossFixtures() throws {
        #expect(ConsentStatus.allCases.map(\.rawValue) == ["missing", "current", "outdated"])
        let expected: [(String, ConsentStatus)] = [
            ("valid/get_site_status_paused_variants.json", .missing),
            ("valid/get_site_status_response.json", .current),
            ("valid/get_site_status_consent_outdated.json", .outdated),
        ]
        for (relPath, expectedStatus) in expected {
            let raw = try Data(contentsOf: sharedFixturesDir().appendingPathComponent(relPath))
            let decoded = try ContractCodec.decodeMessage(utf8Bytes: Array(raw))
            guard case .nativeResponse(.getSiteStatus(let response)) = decoded.body else {
                Issue.record("Expected GetSiteStatusResponse in \(relPath)")
                continue
            }
            #expect(response.consentStatus == expectedStatus)
            #expect(ContractCodec.encodeMessage(decoded) == Array(raw))
        }
    }

    /// @task-039 @REQ-SITE-CHOICE @entry-shared-contracts-20261227-03
    @Test("A3 Swift decodes popup preference commands as task-020 CON-01 messages @task-039")
    func popupPreferenceCommandsDecodeInSwift() throws {
        let samples = [
            #"{"enabled":false,"expectedRevision":3,"requestId":"popup-site-1","#
                + #""requiredCapabilities":["r1.control.bypass"],"schemaVersion":"1.0.0","#
                + #""siteId":"alpha-feed","type":"SetSiteFiltering"}"#,
            #"{"enabled":false,"expectedRevision":4,"requestId":"popup-global-2","#
                + #""requiredCapabilities":["r1.control.bypass"],"schemaVersion":"1.0.0","#
                + #""type":"SetFiltering"}"#,
            #"{"pluginHealth":[{"health":{"kind":"ok"},"siteId":"alpha-feed"}],"#
                + #""requestId":"popup-state-1","requiredCapabilities":[],"#
                + #""safariAccess":[{"access":"granted","siteId":"alpha-feed"}],"#
                + #""schemaVersion":"1.0.0","type":"GetSiteStatus"}"#,
            #"{"requestId":"popup-seen-1","requiredCapabilities":[],"#
                + #""schemaVersion":"1.0.0","siteIds":["alpha-feed"],"type":"MarkSeen"}"#,
        ]
        var decodedTypes: [String] = []
        for json in samples {
            let bytes = Array(json.utf8)
            let decoded = try ContractCodec.decodeMessage(utf8Bytes: bytes)
            #expect(ContractCodec.encodeMessage(decoded) == bytes)
            switch decoded.body {
            case .nativeRequest(.setSiteFiltering(let req)):
                #expect(req.siteId.rawValue == "alpha-feed" && !req.enabled && req.expectedRevision == 3)
                decodedTypes.append("SetSiteFiltering")
            case .nativeRequest(.setFiltering(let req)):
                #expect(!req.enabled && req.expectedRevision == 4)
                decodedTypes.append("SetFiltering")
            case .nativeRequest(.getSiteStatus(let req)):
                #expect(req.safariAccess.count == 1 && req.pluginHealth.count == 1)
                decodedTypes.append("GetSiteStatus")
            case .nativeRequest(.markSeen(let req)):
                #expect(req.siteIds.map(\.rawValue) == ["alpha-feed"])
                decodedTypes.append("MarkSeen")
            default:
                Issue.record("Unexpected decoded message body")
            }
        }
        #expect(decodedTypes == ["SetSiteFiltering", "SetFiltering", "GetSiteStatus", "MarkSeen"])
    }

    /// @task-042 @REQ-SITE-CHOICE @entry-shared-contracts-20261229-01
    @Test("CON-01 SiteStateChanged transitions and invariants decode symmetrically in Swift @task-042")
    func siteStateChangedTransitionsDecodeInSwift() throws {
        let fixtures = [
            ("valid/site_state_changed_stop.json", SiteStateTransition.stopAndReveal, false),
            ("valid/site_state_changed_reevaluate.json", SiteStateTransition.reEvaluateCached, true),
        ]
        for (relPath, expectedTransition, expectedResubmit) in fixtures {
            let raw = Array(try Data(contentsOf: sharedFixturesDir().appendingPathComponent(relPath)))
            let decoded = try ContractCodec.decodeMessage(utf8Bytes: raw)
            #expect(ContractCodec.encodeMessage(decoded) == raw)
            guard case .extensionMessage(.siteStateChanged(let msg)) = decoded.body else {
                Issue.record("Expected SiteStateChanged for \(relPath)")
                continue
            }
            #expect(msg.transition == expectedTransition)
            #expect(msg.reSubmitVisibleItems == expectedResubmit)
        }
    }
}

/// @task-040a @REQ-AGENCY @REQ-EFFICIENCY @entry-shared-contracts-20261230-02
@Suite("040a v2 DecisionWait and Prefetch Contracts @task-040a")
struct DecisionWaitV2ContractTests {
    /// @task-040a @REQ-AGENCY @REQ-EFFICIENCY @entry-shared-contracts-20261230-02
    @Test("A2 040a v2 waitSettings bounds and remainingMs<=60000 in Swift @task-040a")
    func v2DecisionWaitBoundsInSwift() throws {
        let minDTO = try DecisionWaitSettingsDTO(
            timeoutMs: 1000, lateDecisionAction: .dimWhenReady, windowItems: 0,
            lookaheadItems: 0, maxVisibleItems: 1, classificationCapPerMinute: 10, cacheEntries: 0
        )
        #expect(minDTO.lateDecisionAction == .dimWhenReady && minDTO.cacheEntries == 0)

        let nonMultipleCache = try DecisionWaitSettingsDTO(
            timeoutMs: 60_000, lateDecisionAction: .keepVisibleCacheOnly, windowItems: 20,
            lookaheadItems: 10, maxVisibleItems: 16, classificationCapPerMinute: 120, cacheEntries: 150
        )
        #expect(nonMultipleCache.cacheEntries == 150)

        #expect(throws: ContractDecodeError.self) {
            _ = try DecisionWaitSettingsDTO(
                timeoutMs: 0, windowItems: 10, lookaheadItems: 3, cacheEntries: 2000
            )
        }
        #expect(throws: ContractDecodeError.self) {
            _ = try DecisionWaitSettingsDTO(
                timeoutMs: 5000, windowItems: 2, lookaheadItems: 3, cacheEntries: 2000
            )
        }
        #expect(throws: ContractDecodeError.self) {
            _ = try DecisionWaitSettingsDTO(
                timeoutMs: 5000, windowItems: 10, lookaheadItems: 3, maxVisibleItems: 0,
                classificationCapPerMinute: 60, cacheEntries: 2000
            )
        }
        #expect(throws: ContractDecodeError.self) {
            _ = try DecisionWaitSettingsDTO(
                timeoutMs: 5000, windowItems: 10, lookaheadItems: 3, maxVisibleItems: 16,
                classificationCapPerMinute: 62, cacheEntries: 2000
            )
        }
        #expect(throws: ContractDecodeError.self) { _ = try RemainingMs(60_001) }
        _ = try RemainingMs(60_000)
    }

    /// @task-040a @REQ-AGENCY @REQ-EFFICIENCY @entry-shared-contracts-20261230-02
    @Test("A2 040a v2 fixtures, prefetch delta, and new UndecidedReason cases @task-040a")
    func v2FixturesAndPrefetchDeltaRoundTripInSwift() throws {
        let v2Fixtures = [
            "valid/get_site_status_response_v2_custom.json",
            "valid/item_batch_v2_bounds.json",
            "valid/item_batch_response_v2_reasons.json",
            "valid/window_update_prefetch_delta.json",
        ]
        for relPath in v2Fixtures {
            let raw = Array(try Data(contentsOf: sharedFixturesDir().appendingPathComponent(relPath)))
            let decoded = try ContractCodec.decodeMessage(utf8Bytes: raw)
            #expect(ContractCodec.encodeMessage(decoded) == raw, "Round-trip mismatch for \(relPath)")
        }

        let reasonsPath = sharedFixturesDir().appendingPathComponent(
            "valid/item_batch_response_v2_reasons.json"
        )
        let reasonsMsg = try ContractCodec.decodeMessage(utf8Bytes: Array(try Data(contentsOf: reasonsPath)))
        guard case .nativeResponse(.itemBatch(let batchResp)) = reasonsMsg.body else {
            Issue.record("Expected ItemBatchResponse")
            return
        }
        #expect(batchResp.results.map(\.decision) == [.undecided(.capReached), .undecided(.lateCacheOnly)])

        let winPath = sharedFixturesDir().appendingPathComponent("valid/window_update_prefetch_delta.json")
        let winRaw = try String(contentsOf: winPath, encoding: .utf8)
        let negativeDelta = winRaw.replacingOccurrences(
            of: "\"prefetchedEnteredViewportDelta\":2",
            with: "\"prefetchedEnteredViewportDelta\":-1"
        )
        #expect(negativeDelta != winRaw)
        #expect(throws: ContractDecodeError.self) {
            _ = try ContractCodec.decodeMessage(utf8Bytes: Array(negativeDelta.utf8))
        }
    }
}
