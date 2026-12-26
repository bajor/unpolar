public import ConsentAdapters
public import ConsentDomain
import Foundation

/// Composition entry point exposing the feature-owned `ConsentFileStore` to `platform-apple` (`DEP-01`).
public enum ConsentStoreComposition: Sendable {
    public typealias Record = ConsentRecord
    public typealias DecisionKind = ConsentDecisionKind
    public typealias WriteRole = ConsentStoreWriteRole
    public typealias ReadResult = ConsentStoreReadResult
    public typealias StoreError = ConsentStoreError
    public typealias ContainerLocation = ConsentStoreContainerLocation
    public typealias Store = ConsentFileStore
    public typealias Schema = ConsentStoreSchema

    public static func makeStore(
        locationProvider: @escaping @Sendable () -> ConsentStoreContainerLocation
    ) -> ConsentFileStore {
        ConsentFileStore(locationProvider: locationProvider)
    }
}
