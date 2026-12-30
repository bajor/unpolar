import ConsentAdapters
import ConsentComposition
import Foundation
import PropertyBased
import SharedContracts
import Testing

@testable import ConsentDomain

@Suite(
    "Consent state, local record, and live authority @task-032 @REQ-INFORMED-CONSENT @entry-consent-20261227-01"
)
struct ConsentStateTests {
    private static let privacyDigestHex =
        "1111111111111111111111111111111111111111111111111111111111111111"
    private static let termsDigestHex =
        "2222222222222222222222222222222222222222222222222222222222222222"
    private static let updatedPrivacyDigestHex =
        "3333333333333333333333333333333333333333333333333333333333333333"

    private func makeTempDir() throws -> URL {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-consent-032-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    private func makeDocumentSet(
        agreementVersion: String = "r1-2026-12",
        privacyDigest: String = ConsentStateTests.privacyDigestHex,
        termsDigest: String = ConsentStateTests.termsDigestHex
    ) throws -> AgreementDocumentSet {
        let privacy = try AgreementDocument(
            documentId: "privacy-notice",
            version: "1.0",
            sha256: try SHA256Digest(privacyDigest)
        )
        let terms = try AgreementDocument(
            documentId: "local-processing-terms",
            version: "1.0",
            sha256: try SHA256Digest(termsDigest)
        )
        return try AgreementDocumentSet(
            agreementVersion: agreementVersion,
            documents: [privacy, terms]
        )
    }

    /// @task-080a @entry-consent-20261230-01
    @Test(
        "PureSHA256 matches FIPS 180-4 NIST and block-boundary vectors @task-032 @REQ-INFORMED-CONSENT",
        arguments: [
            ("", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
            ("abc", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"),
            (
                String(repeating: "a", count: 55),
                "9f4390f8d30c2dd92ec9f095b65e2b9ae9b0a925a5258e241c9f1e910f734318"
            ),
            (
                "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",
                "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"
            ),
            (
                String(repeating: "a", count: 64),
                "ffe054fe7ae0cb6dc65c3af9b61d5209f439851db43d0ba5997337df154668eb"
            ),
            (
                String(repeating: "a", count: 119),
                "31eba51c313a5c08226adf18d4a359cfdfd8d2e816b13f4af952f7ea6584dcfb"
            ),
            (
                String(repeating: "a", count: 120),
                "2f3d335432c70b580af0e8e1b3674a7c020d683aa5f73aaaedfdc55af904c21c"
            ),
        ]
    )
    func pureSHA256MatchesNISTAndBlockBoundaryVectors(input: String, expectedHex: String) {
        #expect(PureSHA256.digestHex(Array(input.utf8)) == expectedHex)
    }

    @Test("AgreementDocumentSet validates non-empty unique documents and order-independent digest @task-032")
    func agreementDocumentSetValidationAndCanonicalDigest() throws {
        let docA = try AgreementDocument(
            documentId: "privacy",
            version: "1.0",
            sha256: try SHA256Digest(Self.privacyDigestHex)
        )
        let docB = try AgreementDocument(
            documentId: "terms",
            version: "1.0",
            sha256: try SHA256Digest(Self.termsDigestHex)
        )
        let ordered = try AgreementDocumentSet(agreementVersion: "r1-v1", documents: [docA, docB])
        let reversed = try AgreementDocumentSet(agreementVersion: "r1-v1", documents: [docB, docA])
        #expect(ordered == reversed)
        #expect(ordered.compositeDigest == reversed.compositeDigest)

        let changedDigest = try makeDocumentSet(privacyDigest: Self.updatedPrivacyDigestHex)
        let baseline = try makeDocumentSet()
        #expect(changedDigest.compositeDigest != baseline.compositeDigest)

        #expect(throws: ConsentStoreError.corrupt) {
            _ = try AgreementDocumentSet(agreementVersion: "r1-v1", documents: [])
        }
        #expect(throws: ConsentStoreError.corrupt) {
            _ = try AgreementDocumentSet(agreementVersion: "r1-v1", documents: [docA, docA])
        }
        #expect(throws: ConsentStoreError.corrupt) {
            _ = try AgreementDocument(
                documentId: "bad id!",
                version: "1.0",
                sha256: try SHA256Digest(Self.privacyDigestHex)
            )
        }
    }

    @Test(
        "B1-B4: Missing, current, outdated on digest change, and withdrawal @task-032 @REQ-INFORMED-CONSENT"
    )
    func behavioralMissingCurrentOutdatedAndWithdrawal() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let docsV1 = try makeDocumentSet()
        let appAuthority = ConsentStoreComposition.makeAuthority(currentDocuments: docsV1) { .available(dir) }
        let extAuthority = ConsentStoreComposition.makeAuthority(currentDocuments: docsV1) { .available(dir) }

        // B1: No consent record -> both app and extension get missing, unauthorized.
        let appB1 = appAuthority.currentAuthorization()
        let extB1 = extAuthority.currentAuthorization()
        #expect(appB1 == .denied(.unauthorized(state: .missing, consentRevision: 0)))
        #expect(extB1 == .denied(.unauthorized(state: .missing, consentRevision: 0)))
        #expect(!appB1.isAuthorized && appB1.wireConsentStatus == .missing)
        #expect(appB1.sitePausedReason == .agreementMissing)

        // B2: Accept current document set -> both get current with revision 1.
        let token = try appAuthority.accept(recordedAtUtc: "2026-12-27T01:00:00Z", appVersion: "0.1.0").get()
        #expect(token.consentRevision == 1)
        #expect(appAuthority.currentAuthorization() == .authorized(token))
        #expect(extAuthority.currentAuthorization() == .authorized(token))
        #expect(extAuthority.currentAuthorization().wireConsentStatus == .current)
        #expect(extAuthority.currentAuthorization().sitePausedReason == nil)

        // B3: Document digest changes -> both get outdated, unauthorized.
        let docsDigestChanged = try makeDocumentSet(privacyDigest: Self.updatedPrivacyDigestHex)
        let appB3 = ConsentStoreComposition.makeAuthority(currentDocuments: docsDigestChanged) {
            .available(dir)
        }
        let extB3 = ConsentStoreComposition.makeAuthority(currentDocuments: docsDigestChanged) {
            .available(dir)
        }
        #expect(appB3.currentAuthorization() == .denied(.unauthorized(state: .outdated, consentRevision: 1)))
        #expect(extB3.currentAuthorization() == .denied(.unauthorized(state: .outdated, consentRevision: 1)))
        #expect(extB3.currentAuthorization().wireConsentStatus == .outdated)
        #expect(extB3.currentAuthorization().sitePausedReason == .agreementMissing)

        // B4: Withdraw increments consentRevision and remains unauthorized after fresh authority instances.
        let withdrawnRecord = try appAuthority.withdraw(
            recordedAtUtc: "2026-12-27T01:05:00Z", appVersion: "0.1.0"
        ).get()
        #expect(withdrawnRecord.consentRevision == 2)
        #expect(withdrawnRecord.decision == .withdrawn)

        let restartedApp = ConsentStoreComposition.makeAuthority(currentDocuments: docsV1) { .available(dir) }
        let restartedExt = ConsentStoreComposition.makeAuthority(currentDocuments: docsV1) { .available(dir) }
        #expect(
            restartedApp.currentAuthorization() == .denied(.unauthorized(state: .missing, consentRevision: 2))
        )
        #expect(
            restartedExt.currentAuthorization() == .denied(.unauthorized(state: .missing, consentRevision: 2))
        )
        #expect(ConsentFileStore.openFileDescriptorCount(inside: dir) == 0)
    }

    @Test(
        "B5 & B6: Corrupt/future-schema -> storageError, wrong version -> outdated, stale token refused @task-032"
    )
    func behavioralCorruptWrongVersionAndRevalidation() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let docsV1 = try makeDocumentSet(agreementVersion: "r1-2026-12")
        let docsV2 = try makeDocumentSet(agreementVersion: "r1-2027-01")
        let appAuth = ConsentStoreComposition.makeAuthority(currentDocuments: docsV1) { .available(dir) }
        let extAuth = ConsentStoreComposition.makeAuthority(currentDocuments: docsV1) { .available(dir) }

        // B6: Extension obtains token before app withdraws; revalidation refuses effect.
        let token = try appAuth.accept(recordedAtUtc: "2026-12-27T01:10:00Z", appVersion: "0.1.0").get()
        #expect(!(token is any CustomStringConvertible))
        #expect(!(token is any CustomDebugStringConvertible))
        #expect(extAuth.revalidate(token) == .authorized(token))

        _ = try appAuth.withdraw(recordedAtUtc: "2026-12-27T01:11:00Z", appVersion: "0.1.0").get()
        var effectCount = 0
        let reval = extAuth.withRevalidatedAuthorization(token) { _ -> Int in
            effectCount += 1
            return 42
        }
        #expect(effectCount == 0)
        #expect(reval == .failure(.unauthorized(state: .missing, consentRevision: 2)))

        // B5 (wrong document version): re-accept under v1, query under v2 -> outdated / agreementMissing.
        _ = try appAuth.accept(recordedAtUtc: "2026-12-27T01:12:00Z", appVersion: "0.1.0").get()
        let v2Auth = ConsentStoreComposition.makeAuthority(currentDocuments: docsV2) { .available(dir) }
        #expect(v2Auth.currentAuthorization() == .denied(.unauthorized(state: .outdated, consentRevision: 3)))
        #expect(v2Auth.currentAuthorization().sitePausedReason == .agreementMissing)

        // B5 (corrupt payload): overwrite active revisioned record -> maps explicitly to storageError.
        let sensitiveDir = dir.appendingPathComponent(ConsentStoreSchema.subdirectoryName, isDirectory: true)
        let activeRecordFile = try #require(
            FileManager.default.contentsOfDirectory(at: sensitiveDir, includingPropertiesForKeys: nil)
                .filter {
                    $0.lastPathComponent.hasPrefix("consent-record.v1.r") && $0.pathExtension == "json"
                }
                .sorted { $0.lastPathComponent < $1.lastPathComponent }.last
        )
        try Data("{not-json".utf8).write(to: activeRecordFile)
        let corruptOutcome = extAuth.currentAuthorization()
        #expect(corruptOutcome == .denied(.storageError(.corrupt)) && !corruptOutcome.isAuthorized)
        #expect(corruptOutcome.sitePausedReason == .storageError)
        #expect(corruptOutcome.filteringConflictReason == .storageError)

        // B5 (unknown future schema version): maps explicitly to storageError.
        let futureJSON =
            "{\"appVersion\":\"2.0.0\",\"consentRevision\":9,\"decision\":\"accepted\","
            + "\"documentDigest\":\"\(docsV1.compositeDigest.rawValue)\",\"documentVersion\":\"r1-2026-12\","
            + "\"recordedAtUtc\":\"2026-12-27T01:13:00Z\",\"schemaVersion\":99}"
        try Data(futureJSON.utf8).write(to: activeRecordFile)
        let futureOutcome = extAuth.currentAuthorization()
        #expect(futureOutcome == .denied(.storageError(.unsupportedSchemaVersion(99))))
        #expect(futureOutcome.sitePausedReason == .storageError)

        // Explicit locked outcome mapping.
        let lockedOutcome = ConsentAuthorizationOutcome.denied(.locked)
        #expect(lockedOutcome.sitePausedReason == .locked)
        #expect(lockedOutcome.filteringConflictReason == .storageError)
        #expect(!lockedOutcome.isAuthorized)
    }
}

@Suite("Consent state properties & concurrency @task-032 @REQ-INFORMED-CONSENT @entry-consent-20261227-01")
struct ConsentStatePropertyAndConcurrencyTests {
    private static let privacyDigestHex =
        "1111111111111111111111111111111111111111111111111111111111111111"
    private static let termsDigestHex =
        "2222222222222222222222222222222222222222222222222222222222222222"
    private static let updatedPrivacyDigestHex =
        "3333333333333333333333333333333333333333333333333333333333333333"

    private func makeTempDir() throws -> URL {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-consent-032-prop-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    private func makeDocumentSet(
        agreementVersion: String = "r1-2026-12",
        privacyDigest: String = ConsentStatePropertyAndConcurrencyTests.privacyDigestHex
    ) throws -> AgreementDocumentSet {
        let privacy = try AgreementDocument(
            documentId: "privacy-notice",
            version: "1.0",
            sha256: try SHA256Digest(privacyDigest)
        )
        let terms = try AgreementDocument(
            documentId: "local-processing-terms",
            version: "1.0",
            sha256: try SHA256Digest(Self.termsDigestHex)
        )
        return try AgreementDocumentSet(
            agreementVersion: agreementVersion,
            documents: [privacy, terms]
        )
    }

    @Test(
        "Property check: pure transitions keep monotonic consentRevision @task-032 @REQ-INFORMED-CONSENT"
    )
    func pureStateTransitionProperties() async throws {
        let count = ProcessInfo.processInfo.environment["PROP_BUDGET"] == "nightly" ? 300 : 60
        let docsA = try makeDocumentSet(agreementVersion: "r1-a", privacyDigest: Self.privacyDigestHex)
        let docsB = try makeDocumentSet(agreementVersion: "r1-b", privacyDigest: Self.privacyDigestHex)
        let docsC = try makeDocumentSet(agreementVersion: "r1-a", privacyDigest: Self.updatedPrivacyDigestHex)
        let catalog = [docsA, docsB, docsC]

        let stepGen = zip(Gen.bool, Gen.int(in: 0...2), Gen.int(in: 0...2))
        let seqGen = stepGen.array(of: 1...12)

        await propertyCheck(count: count, input: seqGen) { steps in
            var record: ConsentRecord?
            var expectedRevision: Int64 = 0
            for (stepIdx, step) in steps.enumerated() {
                let (isAccept, targetIdx, evalIdx) = step
                let targetDocs = catalog[targetIdx]
                let evalDocs = catalog[evalIdx]
                let timestamp = "2026-12-27T02:00:\(String(format: "%02d", stepIdx % 60))Z"
                let cmd: AgreementCommand =
                    isAccept
                    ? .accept(documentSet: targetDocs, recordedAtUtc: timestamp, appVersion: "0.1.0")
                    : .withdraw(documentSet: targetDocs, recordedAtUtc: timestamp, appVersion: "0.1.0")
                let outcome1 = try AgreementStateMachine.apply(command: cmd, currentRecord: record)
                let outcome2 = try AgreementStateMachine.apply(command: cmd, currentRecord: record)
                #expect(outcome1 == outcome2)

                expectedRevision += 1
                #expect(outcome1.record.consentRevision == expectedRevision)
                #expect(outcome1.state == (isAccept ? .current : .missing))

                record = outcome1.record
                let evalState = AgreementStateMachine.evaluate(record: record, currentDocuments: evalDocs)
                let shouldBeCurrent =
                    isAccept
                    && outcome1.record.documentVersion == evalDocs.agreementVersion
                    && outcome1.record.documentDigest == evalDocs.compositeDigest
                #expect(evalState.isFilteringAuthorized == shouldBeCurrent)
                let token = ConsentAuthorizationToken.issueIfAuthorized(
                    record: record, currentDocuments: evalDocs
                )
                #expect((token != nil) == shouldBeCurrent)
                if !isAccept {
                    #expect(evalState == .missing)
                } else if !shouldBeCurrent {
                    #expect(evalState == .outdated)
                }
            }
        }
    }

    @Test(
        "Concurrent accept, withdraw, and document changes keep monotonic revision @task-032"
    )
    func concurrentAcceptWithdrawAndDocumentChanges() async throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let docsV1 = try makeDocumentSet(agreementVersion: "r1-v1", privacyDigest: Self.privacyDigestHex)
        let docsV2 = try makeDocumentSet(
            agreementVersion: "r1-v2", privacyDigest: Self.updatedPrivacyDigestHex)

        let succeededRevisions = await withTaskGroup(of: [Int64].self, returning: [Int64].self) { group in
            for workerId in 0..<6 {
                group.addTask {
                    let docs = (workerId % 2 == 0) ? docsV1 : docsV2
                    let auth = ConsentStoreComposition.makeAuthority(currentDocuments: docs) {
                        .available(dir)
                    }
                    var localRevs: [Int64] = []
                    for iter in 0..<5 {
                        let timestamp =
                            "2026-12-27T03:\(String(format: "%02d", workerId)):\(String(format: "%02d", iter))Z"
                        if (workerId + iter) % 2 == 0 {
                            if case .success(let tok) = auth.accept(
                                recordedAtUtc: timestamp, appVersion: "0.1.0", maxCASRetries: 16
                            ) {
                                localRevs.append(tok.consentRevision)
                            }
                        } else {
                            if case .success(let rec) = auth.withdraw(
                                recordedAtUtc: timestamp, appVersion: "0.1.0", maxCASRetries: 16
                            ) {
                                localRevs.append(rec.consentRevision)
                            }
                        }
                    }
                    return localRevs
                }
            }
            var all: [Int64] = []
            for await batch in group {
                all.append(contentsOf: batch)
            }
            return all
        }

        // Every committed revision is strictly unique and positive (no lost-update revision reuse).
        #expect(!succeededRevisions.isEmpty)
        #expect(Set(succeededRevisions).count == succeededRevisions.count)
        let store = ConsentStoreComposition.makeStore { .available(dir) }
        guard case .success(.present(let finalRecord)) = store.read() else {
            Issue.record("Expected valid non-corrupt final consent record after concurrent transitions")
            return
        }
        #expect(finalRecord.consentRevision == succeededRevisions.max())
        #expect(ConsentFileStore.openFileDescriptorCount(inside: dir) == 0)
    }
}
