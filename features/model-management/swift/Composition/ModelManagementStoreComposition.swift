import Foundation
public import ModelManagementAdapters
public import ModelManagementDomain

/// Composition entry point exposing the feature-owned `PreparationStampFileStore` to `platform-apple` (`DEP-01`).
public enum ModelManagementStoreComposition: Sendable {
    public typealias Schema = PreparationStampStoreSchema
    public typealias WriteRole = PreparationStampWriteRole
    public typealias ReadResult = PreparationStampReadResult
    public typealias StoreError = PreparationStampStoreError
    public typealias ContainerLocation = PreparationStampContainerLocation
    public typealias StampRecord = PreparationStampRecord
    public typealias Store = PreparationStampFileStore

    public static func makePreparationStampStore(
        locationProvider: @escaping @Sendable () -> PreparationStampContainerLocation
    ) -> PreparationStampFileStore {
        PreparationStampFileStore(locationProvider: locationProvider)
    }
}
