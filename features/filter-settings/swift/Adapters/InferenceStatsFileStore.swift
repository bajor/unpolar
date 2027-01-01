import FilterSettingsDomain
import Foundation

/// Feature-owned atomic generation-scoped file store for `InferenceRuntimeStats` (`ADR-0097`, `040a`).
///
/// Reads and writes strictly `Sensitive/inference-stats-g<resetGeneration>.json` inside the
/// protected App Group container (`isExcludedFromBackup` everywhere, `NSFileProtectionComplete` on
/// iOS/iPadOS, zero `RuntimeState/` fallback, zero wall-clock timestamps).
public struct InferenceStatsFileStore: Sendable {
    private let fileIO: FilterSettingsAtomicFileIO

    public init(locationProvider: @escaping @Sendable () -> FilterSettingsContainerLocation) {
        self.fileIO = FilterSettingsAtomicFileIO(
            fileName: FilterSettingsStoreSchema.inferenceStatsFileName(generation: 0),
            locationProvider: locationProvider
        )
    }

    public init(containerURL: URL) {
        self.init(locationProvider: { .available(containerURL) })
    }

    /// Reads strictly `Sensitive/inference-stats-g<generation>.json` (`040a-bdd` B5).
    /// Returns `.absent` if missing, or fails closed if corrupt or generation-mismatched.
    public func read(
        generation: Int64
    ) -> Result<FilterSettingsReadResult<InferenceRuntimeStats>, FilterSettingsStoreError> {
        guard generation >= 0 else {
            return .failure(.corrupt)
        }
        let fileName = FilterSettingsStoreSchema.inferenceStatsFileName(generation: generation)
        switch fileIO.readExactFile(named: fileName) {
        case .success(nil):
            return .success(.absent)
        case .success(let bytes?):
            do {
                let decoded = try InferenceStatsCodecs.decode(bytes)
                guard decoded.resetGeneration == generation else {
                    return .failure(.corrupt)
                }
                return .success(.present(decoded))
            } catch {
                return .failure(error)
            }
        case .failure(let error):
            return .failure(error)
        }
    }

    /// Atomically writes `Sensitive/inference-stats-g<stats.resetGeneration>.json` via protected
    /// temp file + `F_FULLFSYNC` + `rename(2)` + directory sync (`PRIV-03`).
    public func write(
        _ stats: InferenceRuntimeStats,
        role: FilterSettingsWriteRole
    ) -> Result<InferenceRuntimeStats, FilterSettingsStoreError> {
        let fileName = FilterSettingsStoreSchema.inferenceStatsFileName(generation: stats.resetGeneration)
        let bytes = InferenceStatsCodecs.encode(stats)
        switch fileIO.writeExactFileAtomically(named: fileName, bytes: bytes, role: role) {
        case .success:
            return .success(stats)
        case .failure(let error):
            return .failure(error)
        }
    }

    /// Best-effort unlinks stale `Sensitive/inference-stats-g<M>.json` files with `M < minKeptGeneration`.
    public func pruneOlderGenerations(below minKeptGeneration: Int64) {
        guard minKeptGeneration > 0 else { return }
        fileIO.pruneGenerationFiles(
            prefix: FilterSettingsStoreSchema.inferenceStatsFilePrefix,
            belowGeneration: minKeptGeneration
        )
    }

    /// Best-effort unlinks every `Sensitive/inference-stats-g*.json` file during last-resort `ENOSPC` reset.
    public func pruneAllGenerations() {
        fileIO.pruneGenerationFiles(
            prefix: FilterSettingsStoreSchema.inferenceStatsFilePrefix,
            belowGeneration: nil
        )
    }
}
