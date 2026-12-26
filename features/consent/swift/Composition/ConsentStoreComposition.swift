public import ConsentAdapters
public import ConsentDomain
import Foundation

/// Composition entry point exposing the feature-owned `ConsentFileStore` and durable
/// `ConsentAuthority` to `platform-apple` (`DEP-01`, `030`, `032`).
public enum ConsentStoreComposition: Sendable {
    public typealias Record = ConsentRecord
    public typealias DecisionKind = ConsentDecisionKind
    public typealias WriteRole = ConsentStoreWriteRole
    public typealias ReadResult = ConsentStoreReadResult
    public typealias StoreError = ConsentStoreError
    public typealias ContainerLocation = ConsentStoreContainerLocation
    public typealias Store = ConsentFileStore
    public typealias Schema = ConsentStoreSchema
    public typealias Document = AgreementDocument
    public typealias DocumentSet = AgreementDocumentSet
    public typealias State = AgreementState
    public typealias UnauthorizedState = UnauthorizedAgreementState
    public typealias Command = AgreementCommand
    public typealias TransitionOutcome = AgreementTransitionOutcome
    public typealias StateMachine = AgreementStateMachine
    public typealias AuthorizationToken = ConsentAuthorizationToken
    public typealias AuthorizationOutcome = ConsentAuthorizationOutcome
    public typealias RevalidationFailure = ConsentRevalidationFailure
    public typealias Authority = ConsentAuthority

    public static func makeStore(
        locationProvider: @escaping @Sendable () -> ConsentStoreContainerLocation
    ) -> ConsentFileStore {
        ConsentFileStore(locationProvider: locationProvider)
    }

    public static func makeAuthority(
        currentDocuments: AgreementDocumentSet,
        locationProvider: @escaping @Sendable () -> ConsentStoreContainerLocation
    ) -> ConsentAuthority {
        ConsentAuthority(currentDocuments: currentDocuments, locationProvider: locationProvider)
    }
}
