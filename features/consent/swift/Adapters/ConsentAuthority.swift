import ConsentDomain
import Foundation
import SharedContracts

/// Device-local durable consent authority backed directly by the protected App Group
/// `ConsentFileStore` (`032`, `032-bdd` B1–B6, A1).
///
/// Stateless by design: holds zero cached authorization decisions so every `currentAuthorization()`
/// and `revalidate(_:)` performs a live lock-free read against the shared App Group container.
public struct ConsentAuthority: Sendable {
    public static let defaultMaxCASRetries = 8

    private let store: ConsentFileStore
    public let currentDocuments: AgreementDocumentSet

    public init(
        store: ConsentFileStore,
        currentDocuments: AgreementDocumentSet
    ) {
        self.store = store
        self.currentDocuments = currentDocuments
    }

    public init(
        currentDocuments: AgreementDocumentSet,
        locationProvider: @escaping @Sendable () -> ConsentStoreContainerLocation
    ) {
        self.store = ConsentFileStore(locationProvider: locationProvider)
        self.currentDocuments = currentDocuments
    }

    /// Reads the live device-local consent record from the protected App Group store and evaluates
    /// authorization against `currentDocuments` (`B1`–`B5`). Never caches prior decisions.
    public func currentAuthorization() -> ConsentAuthorizationOutcome {
        switch store.read() {
        case .success(.absent):
            return .unauthorized(state: .missing, consentRevision: 0)
        case .success(.present(let record)):
            if let token = ConsentAuthorizationToken.issueIfAuthorized(
                record: record,
                currentDocuments: currentDocuments
            ) {
                return .authorized(token)
            }
            let state = AgreementStateMachine.evaluate(
                record: record,
                currentDocuments: currentDocuments
            )
            let unauthState: UnauthorizedAgreementState = (state == .outdated) ? .outdated : .missing
            return .unauthorized(state: unauthState, consentRevision: record.consentRevision)
        case .failure(.locked):
            return .locked
        case .failure(let error):
            return .storageError(error)
        }
    }

    /// Revalidates a previously acquired `ConsentAuthorizationToken` immediately before any reading
    /// or filtering effect by performing a fresh live read from the protected App Group store (`B6`).
    public func revalidate(_ token: ConsentAuthorizationToken) -> ConsentAuthorizationOutcome {
        let live = currentAuthorization()
        guard case .authorized(let fresh) = live else {
            return live
        }
        guard fresh.documentVersion == token.documentVersion,
            fresh.documentDigest == token.documentDigest,
            fresh.consentRevision >= token.consentRevision
        else {
            return .unauthorized(state: .outdated, consentRevision: fresh.consentRevision)
        }
        return .authorized(fresh)
    }

    /// Executes `perform` if and only if live revalidation of `token` succeeds (`B6`).
    /// If another process withdrew consent or documents changed, `perform` is never invoked.
    public func withRevalidatedAuthorization<T>(
        _ token: ConsentAuthorizationToken,
        perform: (ConsentAuthorizationToken) throws -> T
    ) rethrows -> Result<T, ConsentRevalidationFailure> {
        switch revalidate(token) {
        case .authorized(let fresh):
            return .success(try perform(fresh))
        case .unauthorized(let state, let revision):
            return .failure(.unauthorized(state: state, consentRevision: revision))
        case .locked:
            return .failure(.locked)
        case .storageError(let error):
            return .failure(.storageError(error))
        }
    }

    /// Persists explicit acceptance of `currentDocuments` with monotonic `consentRevision` CAS (`B2`).
    public func accept(
        recordedAtUtc: String,
        appVersion: String,
        role: ConsentStoreWriteRole = .containingApp,
        maxCASRetries: Int = Self.defaultMaxCASRetries
    ) -> Result<ConsentAuthorizationToken, ConsentStoreError> {
        let command = AgreementCommand.accept(
            documentSet: currentDocuments,
            recordedAtUtc: recordedAtUtc,
            appVersion: appVersion
        )
        switch commitCommand(command, role: role, maxCASRetries: maxCASRetries) {
        case .success(let saved):
            guard
                let token = ConsentAuthorizationToken.issueIfAuthorized(
                    record: saved,
                    currentDocuments: currentDocuments
                )
            else {
                return .failure(.corrupt)
            }
            return .success(token)
        case .failure(let error):
            return .failure(error)
        }
    }

    /// Persists explicit withdrawal with monotonic `consentRevision + 1` CAS so all open Safari tabs
    /// observe the new combined effective state revision and stop filtering (`B4`, `B6`, `31.5`).
    public func withdraw(
        recordedAtUtc: String,
        appVersion: String,
        role: ConsentStoreWriteRole = .containingApp,
        maxCASRetries: Int = Self.defaultMaxCASRetries
    ) -> Result<ConsentRecord, ConsentStoreError> {
        let command = AgreementCommand.withdraw(
            documentSet: currentDocuments,
            recordedAtUtc: recordedAtUtc,
            appVersion: appVersion
        )
        return commitCommand(command, role: role, maxCASRetries: maxCASRetries)
    }

    private func commitCommand(
        _ command: AgreementCommand,
        role: ConsentStoreWriteRole,
        maxCASRetries: Int
    ) -> Result<ConsentRecord, ConsentStoreError> {
        let attempts = max(1, maxCASRetries)
        var lastConflict: ConsentStoreError = .revisionConflict(expected: 0, actual: 0)
        for _ in 0..<attempts {
            let currentRecord: ConsentRecord?
            switch store.read() {
            case .success(.absent):
                currentRecord = nil
            case .success(.present(let existing)):
                currentRecord = existing
            case .failure(let error):
                return .failure(error)
            }
            let nextRecord: ConsentRecord
            do {
                nextRecord = try AgreementStateMachine.apply(
                    command: command,
                    currentRecord: currentRecord
                ).record
            } catch {
                return .failure(error)
            }
            let expectedRevision = currentRecord?.consentRevision ?? 0
            switch store.write(nextRecord, expectedRevision: expectedRevision, role: role) {
            case .success(let committed):
                return .success(committed)
            case .failure(.revisionConflict(let expected, let actual)):
                lastConflict = .revisionConflict(expected: expected, actual: actual)
                continue
            case .failure(let error):
                return .failure(error)
            }
        }
        return .failure(lastConflict)
    }
}
