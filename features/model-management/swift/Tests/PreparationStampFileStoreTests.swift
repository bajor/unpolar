import Foundation
import ModelManagementAdapters
import ModelManagementDomain
import PropertyBased
import SharedContracts
import Testing

@Suite(
    "PreparationStamp atomic file store @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-model-management-20261226-01"
)
struct PreparationStampFileStoreTests {
    private static let artifactSha = "1111111111111111111111111111111111111111111111111111111111111111"
    private static let runtimeSha = "2222222222222222222222222222222222222222222222222222222222222222"
    private static let tokenizerSha = "3333333333333333333333333333333333333333333333333333333333333333"

    private func makeTempDir() throws -> URL {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-stamp-030-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    @Test(
        "Five-field PreparationStamp persists atomically without OS/app build keys and leaks zero FDs @task-030"
    )
    func fiveFieldStampPersistenceAndCas() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = PreparationStampFileStore(containerURL: dir)

        #expect(store.read() == .success(.absent))
        let stamp1 = try PreparationStampRecord(
            stampRevision: 1,
            artifactDigest: try SHA256Digest(Self.artifactSha),
            artifactValidationVersion: "1.0.0",
            runtimeBinaryDigest: try SHA256Digest(Self.runtimeSha),
            tokenizerDigest: try SHA256Digest(Self.tokenizerSha),
            nUbatch: 64
        )
        #expect(store.write(stamp1, expectedRevision: 0, role: .containingApp) == .success(stamp1))
        #expect(store.read() == .success(.present(stamp1)))
        #expect(!(stamp1 is any CustomStringConvertible))
        #expect(!(stamp1 is any CustomDebugStringConvertible))

        let raw = String(bytes: PreparationStampRecordCodec.encode(stamp1), encoding: .utf8) ?? ""
        #expect(!raw.contains("osBuild"))
        #expect(!raw.contains("appBuild"))

        let stale = try PreparationStampRecord(
            stampRevision: 2,
            artifactDigest: try SHA256Digest(Self.artifactSha),
            artifactValidationVersion: "1.0.0",
            runtimeBinaryDigest: try SHA256Digest(Self.runtimeSha),
            tokenizerDigest: try SHA256Digest(Self.tokenizerSha),
            nUbatch: 128
        )
        #expect(
            store.write(stale, expectedRevision: 0, role: .extensionHandler)
                == .failure(.revisionConflict(expected: 0, actual: 1))
        )
        #expect(store.write(stale, expectedRevision: 1, role: .containingApp) == .success(stale))
        #expect(PreparationStampFileStore.openFileDescriptorCount(inside: dir) == 0)
    }

    @Test("Unavailable container fails closed without writing outside store (B4) @task-030")
    func unavailableContainerFailsClosed() throws {
        let store = PreparationStampFileStore { .unavailable(reason: "entitlement_missing") }
        let stamp = try PreparationStampRecord(
            stampRevision: 1,
            artifactDigest: try SHA256Digest(Self.artifactSha),
            artifactValidationVersion: "1.0.0",
            runtimeBinaryDigest: try SHA256Digest(Self.runtimeSha),
            tokenizerDigest: try SHA256Digest(Self.tokenizerSha),
            nUbatch: 64
        )
        #expect(
            store.write(stamp, expectedRevision: 0, role: .containingApp)
                == .failure(.unavailable(reason: "entitlement_missing"))
        )
    }

    @Test("Property check: PreparationStampRecord codec round-trips across revisions and n_ubatch @task-030")
    func stampCodecRoundTripProperty() async throws {
        let count = ProcessInfo.processInfo.environment["PROP_BUDGET"] == "nightly" ? 200 : 40
        let aSha = try SHA256Digest(Self.artifactSha)
        let rSha = try SHA256Digest(Self.runtimeSha)
        let tSha = try SHA256Digest(Self.tokenizerSha)
        let gen = zip(Gen.int(in: 1...2000), Gen.int(in: 1...1024))
        await propertyCheck(count: count, input: gen) { revision, ubatch in
            let stamp = try PreparationStampRecord(
                stampRevision: Int64(revision),
                artifactDigest: aSha,
                artifactValidationVersion: "1.0.0",
                runtimeBinaryDigest: rSha,
                tokenizerDigest: tSha,
                nUbatch: ubatch
            )
            let decoded = try PreparationStampRecordCodec.decode(PreparationStampRecordCodec.encode(stamp))
            #expect(decoded == stamp)
        }
    }

    /// @task-031 @REQ-SENSITIVE-BY-DEFAULT @entry-model-management-20261226-02
    @Test("Protected Sensitive/ backup exclusion and privacy-safe stamp diagnostics @task-031")
    func protectedStorageBackupExclusionAndDiagnostics() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = PreparationStampFileStore(containerURL: dir)
        let stamp = try PreparationStampRecord(
            stampRevision: 1,
            artifactDigest: try SHA256Digest(Self.artifactSha),
            artifactValidationVersion: "1.0.0-synthetic-031",
            runtimeBinaryDigest: try SHA256Digest(Self.runtimeSha),
            tokenizerDigest: try SHA256Digest(Self.tokenizerSha),
            nUbatch: 64
        )
        #expect(store.write(stamp, expectedRevision: 0, role: .containingApp) == .success(stamp))

        let sensitiveDir = dir.appendingPathComponent(
            PreparationStampStoreSchema.subdirectoryName, isDirectory: true)
        #expect(
            try sensitiveDir.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
        let items = try FileManager.default.contentsOfDirectory(
            at: sensitiveDir,
            includingPropertiesForKeys: [.isExcludedFromBackupKey],
            options: []
        )
        #expect(!items.isEmpty)
        for item in items {
            #expect(try item.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
        }

        try FileManager.default.setAttributes([.posixPermissions: 0o000], ofItemAtPath: sensitiveDir.path)
        defer {
            try? FileManager.default.setAttributes(
                [.posixPermissions: 0o700], ofItemAtPath: sensitiveDir.path)
        }
        let next = try PreparationStampRecord(
            stampRevision: 2,
            artifactDigest: try SHA256Digest(Self.artifactSha),
            artifactValidationVersion: "1.0.0-synthetic-031",
            runtimeBinaryDigest: try SHA256Digest(Self.runtimeSha),
            tokenizerDigest: try SHA256Digest(Self.tokenizerSha),
            nUbatch: 128
        )
        let lockedResult = store.write(next, expectedRevision: 1, role: .extensionHandler)
        guard case .failure(let err) = lockedResult else {
            Issue.record("Expected permission-denied/locked error on chmod 0o000 Sensitive/ directory")
            return
        }
        assertPermissionDeniedBoundary(err)
        #expect(
            !err.description.contains(Self.artifactSha) && !err.description.contains("1.0.0-synthetic-031"))
    }

    private func assertPermissionDeniedBoundary(_ err: PreparationStampStoreError) {
        #if os(iOS)
            #expect(err == .locked)
        #else
            let isIOFailure: Bool
            if case .ioFailure = err { isIOFailure = true } else { isIOFailure = false }
            #expect(isIOFailure, "macOS must not claim iOS .locked semantics; got \(err)")
        #endif
    }
}
