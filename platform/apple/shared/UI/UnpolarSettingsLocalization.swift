import FilterSettingsComposition
import Foundation
import SharedContracts

/// Accessible info topics for the three device-local `DecisionSettings` controls (`040`, `ADR-0057`, `B6`).
public enum DecisionSettingInfoTopic: String, Identifiable, Equatable, Hashable, Sendable {
    case timeout
    case window
    case cache

    public var id: String { rawValue }
}

/// Localized EN/PL string formatters backed exclusively by `Localizable.xcstrings` (`040`, section 6 item 6).
/// Matches the extension popup's `_locales/{en,pl}/messages.json` wording 1:1.
public enum UnpolarSettingsLocalization: Sendable {
    private static func localized(_ key: String.LocalizationValue) -> String {
        String(localized: key, bundle: .main)
    }

    public static func statusLine(for wording: FilterSettingsStoreComposition.StatusWording) -> String {
        switch wording {
        case .onSafariUnknown:
            return localized("settings.status.on.safari_unknown")
        case .onNoFilters:
            return localized("settings.status.on.no_filters")
        case .onActiveQuestions(let count):
            return String(format: localized("settings.status.on.active_questions"), count)
        case .paused(let reason):
            return pausedLine(for: reason)
        case .off:
            return localized("settings.status.off")
        case .modelUnavailable(let reason):
            return String(
                format: localized("settings.status.model_unavailable"),
                unavailableReasonLabel(reason)
            )
        case .needsSafariAccess:
            return localized("settings.status.needs_safari_access")
        case .degradedExtractionBroken:
            return localized("settings.status.degraded.extraction_broken")
        case .degradedReducedRate(let reason):
            return String(
                format: localized("settings.status.degraded.reduced_rate"),
                degradedReasonLabel(reason)
            )
        }
    }

    public static func readsLine(_ reads: [String]) -> String {
        String(format: localized("settings.site.reads_format"), reads.joined(separator: ", "))
    }

    public static func siteSwitchAccessibilityLabel(siteName: String) -> String {
        String(format: localized("settings.site.switch_label"), siteName)
    }

    public static func revisionLine(_ revision: Int64) -> String {
        String(format: localized("settings.revision_format"), revision)
    }

    public static func decisionRevisionLine(_ revision: Int64) -> String {
        String(format: localized("settings.decision_wait.revision_format"), revision)
    }

    public static func conflictMessage(for conflict: AppSettingsConflictKind) -> String {
        switch conflict {
        case .staleRevision(let rev):
            return String(format: localized("settings.conflict.stale_revision"), rev)
        case .agreementMissing:
            return localized("settings.conflict.agreement_missing")
        case .unknownSite:
            return localized("settings.conflict.unknown_site")
        case .storageError:
            return localized("settings.conflict.storage_error")
        }
    }

    public static func decisionErrorMessage(for error: AppDecisionSettingsErrorKind) -> String {
        switch error {
        case .invalidNumber:
            return localized("settings.decision_wait.error.invalid_number")
        case .timeoutOutOfRange(let minSec, let maxSec, let stepSec):
            return String(
                format: localized("settings.decision_wait.error.timeout_range"),
                minSec, maxSec, stepSec
            )
        case .windowOutOfRange(let minVal, let maxVal):
            return String(format: localized("settings.decision_wait.error.window_range"), minVal, maxVal)
        case .cacheEntriesOutOfRange(let minVal, let maxVal):
            return String(format: localized("settings.decision_wait.error.cache_range"), minVal, maxVal)
        case .staleRevision(let rev):
            return String(format: localized("settings.decision_wait.error.stale_revision"), rev)
        case .storageError:
            return localized("settings.decision_wait.error.storage_error")
        }
    }

    public static func infoTitle(for topic: DecisionSettingInfoTopic) -> String {
        switch topic {
        case .timeout:
            return localized("settings.decision_wait.timeout.info_title")
        case .window:
            return localized("settings.decision_wait.window.info_title")
        case .cache:
            return localized("settings.decision_wait.cache.info_title")
        }
    }

    public static func infoBody(for topic: DecisionSettingInfoTopic) -> String {
        switch topic {
        case .timeout:
            return localized("settings.decision_wait.timeout.info_body")
        case .window:
            return localized("settings.decision_wait.window.info_body")
        case .cache:
            return localized("settings.decision_wait.cache.info_body")
        }
    }

    private static func pausedLine(for reason: PausedReason) -> String {
        switch reason {
        case .locked: return localized("settings.status.paused.locked")
        case .storageError: return localized("settings.status.paused.storage_error")
        case .agreementMissing: return localized("settings.status.paused.agreement_missing")
        case .filteringOff: return localized("settings.status.paused.filtering_off")
        case .settingsPending: return localized("settings.status.paused.settings_pending")
        case .needsPreparation: return localized("settings.status.paused.needs_preparation")
        case .warmingUp: return localized("settings.status.paused.warming_up")
        }
    }

    private static func unavailableReasonLabel(_ reason: ModelUnavailableReason) -> String {
        switch reason {
        case .memory: return localized("settings.reason.memory")
        case .thermal: return localized("settings.reason.thermal")
        case .lowPowerMode: return localized("settings.reason.low_power_mode")
        case .repeatedCrashes: return localized("settings.reason.repeated_crashes")
        case .slowDevicePause: return localized("settings.reason.slow_device_pause")
        case .noMetal: return localized("settings.reason.no_metal")
        case .invalidArtifact: return localized("settings.reason.invalid_artifact")
        }
    }

    private static func degradedReasonLabel(_ reason: DegradedReason) -> String {
        switch reason {
        case .extractionBroken: return localized("settings.status.degraded.extraction_broken")
        case .slowDevice: return localized("settings.reason.slow_device")
        case .memoryPressure: return localized("settings.reason.memory_pressure")
        }
    }
}
