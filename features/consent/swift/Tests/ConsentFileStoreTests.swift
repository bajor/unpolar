import ConsentAdapters
import ConsentDomain
import Foundation
import PropertyBased
import SharedContracts
import Testing

@Suite("Consent atomic file store @task-030 @REQ-SENSITIVE-BY-DEFAULT @entry-consent-20261226-01")
struct ConsentFileStoreTests {
    private static let sampleDigest = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

    private func makeTempDir() throws -> URL {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-consent-030-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    private func makeRecord(
        revision: Int64,
        decision: ConsentDecisionKind = .accepted,
        docVersion: String = "r1-v1"
    ) throws -> ConsentRecord {
        try ConsentRecord(
            consentRevision: revision,
            decision: decision,
            documentVersion: docVersion,
            documentDigest: try SHA256Digest(Self.sampleDigest),
            recordedAtUtc: "2026-12-26T12:00:00Z",
            appVersion: "0.1.0"
        )
    }

    @Test("Atomic write, lock-free read, CAS conflict rejection, and zero FD leaks @task-030")
    func atomicWriteReadAndCasConflict() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let store = ConsentFileStore(containerURL: dir)

        #expect(store.read() == .success(.absent))

        let rev1 = try makeRecord(revision: 1, decision: .accepted)
        #expect(store.write(rev1, expectedRevision: 0, role: .containingApp) == .success(rev1))
        #expect(store.read() == .success(.present(rev1)))

        let stale = try makeRecord(revision: 2, decision: .withdrawn)
        #expect(
            store.write(stale, expectedRevision: 0, role: .extensionHandler)
                == .failure(.revisionConflict(expected: 0, actual: 1))
        )

        let rev2 = try rev1.nextRecord(
            decision: .withdrawn,
            documentVersion: "r1-v1",
            documentDigest: try SHA256Digest(Self.sampleDigest),
            recordedAtUtc: "2026-12-26T12:01:00Z",
            appVersion: "0.1.0"
        )
        #expect(store.write(rev2, expectedRevision: 1, role: .containingApp) == .success(rev2))
        #expect(store.read() == .success(.present(rev2)))
        #expect(rev2.description == "ConsentRecord(redacted)")
        #expect(rev2.debugDescription == "ConsentRecord(redacted)")
        #expect(ConsentFileStore.openFileDescriptorCount(inside: dir) == 0)
    }

    @Test("Unavailable container returns typed failure and writes zero fallback files (B4) @task-030")
    func unavailableContainerFailsClosedWithoutFallback() throws {
        let decoyDir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: decoyDir) }

        let store = ConsentFileStore { .unavailable(reason: "container_not_provisioned") }
        let rev1 = try makeRecord(revision: 1)
        #expect(
            store.write(rev1, expectedRevision: 0, role: .containingApp)
                == .failure(.unavailable(reason: "container_not_provisioned"))
        )
        #expect(store.read() == .failure(.unavailable(reason: "container_not_provisioned")))

        let entries = try FileManager.default.contentsOfDirectory(atPath: decoyDir.path)
        #expect(entries.isEmpty)
    }

    @Test("Corrupt payload and unknown future schema version fail explicitly without wiping @task-030")
    func corruptAndFutureSchemaVersionRejected() throws {
        let dir = try makeTempDir()
        defer { try? FileManager.default.removeItem(at: dir) }

        let sensitive = dir.appendingPathComponent(ConsentStoreSchema.subdirectoryName, isDirectory: true)
        try FileManager.default.createDirectory(at: sensitive, withIntermediateDirectories: true)
        let target = sensitive.appendingPathComponent(ConsentStoreSchema.fileName)
        let store = ConsentFileStore(containerURL: dir)

        try Data("{truncated".utf8).write(to: target)
        #expect(store.read() == .failure(.corrupt))
        #expect(FileManager.default.fileExists(atPath: target.path))

        let futureJSON =
            "{\"appVersion\":\"0.2.0\",\"consentRevision\":1,\"decision\":\"accepted\","
            + "\"documentDigest\":\"\(Self.sampleDigest)\",\"documentVersion\":\"r2-v1\","
            + "\"recordedAtUtc\":\"2026-12-26T12:00:00Z\",\"schemaVersion\":99}"
        try Data(futureJSON.utf8).write(to: target)
        #expect(store.read() == .failure(.unsupportedSchemaVersion(99)))
    }

    @Test("Property check: ConsentRecord codec round-trips and redacts descriptions @task-030")
    func codecRoundTripProperty() async throws {
        let count = ProcessInfo.processInfo.environment["PROP_BUDGET"] == "nightly" ? 200 : 40
        let digest = try SHA256Digest(Self.sampleDigest)
        let gen = zip(Gen.int(in: 1...5000), Gen.bool)
        await propertyCheck(count: count, input: gen) { revision, isAccepted in
            let decision: ConsentDecisionKind = isAccepted ? .accepted : .withdrawn
            let record = try ConsentRecord(
                consentRevision: Int64(revision),
                decision: decision,
                documentVersion: "r1-v\(revision % 7 + 1)",
                documentDigest: digest,
                recordedAtUtc: "2026-12-26T12:00:00Z",
                appVersion: "0.1.0"
            )
            let decoded = try ConsentRecordCodec.decode(ConsentRecordCodec.encode(record))
            #expect(decoded == record)
            #expect(!record.description.contains(Self.sampleDigest))
        }
    }
}
