import FilterSettingsComposition
import Foundation
import SharedContracts

/// Accessible info topics for all seven device-local `DecisionSettings` controls (`040`, `040a`, `ADR-0097`).
public enum DecisionSettingInfoTopic: String, Identifiable, Equatable, Hashable, Sendable, CaseIterable {
    case timeout
    case lateDecisionAction
    case window
    case lookahead
    case maxVisible
    case classificationCap
    case cache

    public var id: String { rawValue }
}

/// Localized EN/PL string formatters backed exclusively by `Localizable.xcstrings` (`040`, `040a`).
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

    public static func lateDecisionActionLabel(for action: LateDecisionAction) -> String {
        switch action {
        case .keepVisibleCacheOnly:
            return localized("settings.decision_wait.late_action.keep_visible")
        case .dimWhenReady:
            return localized("settings.decision_wait.late_action.dim_when_ready")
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
        case .lookaheadOutOfRange(let minVal, let maxVal):
            return String(
                format: localized("settings.decision_wait.error.lookahead_range"), minVal, maxVal)
        case .lookaheadExceedsWindow(let lookahead, let window):
            return String(
                format: localized("settings.decision_wait.error.lookahead_exceeds_window"),
                lookahead, window
            )
        case .maxVisibleOutOfRange(let minVal, let maxVal):
            return String(
                format: localized("settings.decision_wait.error.max_visible_range"), minVal, maxVal)
        case .classificationCapOutOfRange(let minVal, let maxVal, let stepVal):
            return String(
                format: localized("settings.decision_wait.error.cap_range"),
                minVal, maxVal, stepVal
            )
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
        case .lateDecisionAction:
            return localized("settings.decision_wait.late_action.info_title")
        case .window:
            return localized("settings.decision_wait.window.info_title")
        case .lookahead:
            return localized("settings.decision_wait.lookahead.info_title")
        case .maxVisible:
            return localized("settings.decision_wait.max_visible.info_title")
        case .classificationCap:
            return localized("settings.decision_wait.cap.info_title")
        case .cache:
            return localized("settings.decision_wait.cache.info_title")
        }
    }

    public static func infoBody(for topic: DecisionSettingInfoTopic) -> String {
        switch topic {
        case .timeout:
            return localized("settings.decision_wait.timeout.info_body")
        case .lateDecisionAction:
            return localized("settings.decision_wait.late_action.info_body")
        case .window:
            return localized("settings.decision_wait.window.info_body")
        case .lookahead:
            return localized("settings.decision_wait.lookahead.info_body")
        case .maxVisible:
            return localized("settings.decision_wait.max_visible.info_body")
        case .classificationCap:
            return localized("settings.decision_wait.cap.info_body")
        case .cache:
            return localized("settings.decision_wait.cache.info_body")
        }
    }

    public static func tuningHintMessage(for hint: FilterSettingsStoreComposition.TuningHint) -> String {
        switch hint {
        case .raiseTimeoutOrDimLate:
            return localized("settings.tuning_stats.hint.raise_timeout_or_dim_late")
        case .lowerOffScreenWindow:
            return localized("settings.tuning_stats.hint.lower_off_screen_window")
        case .increaseLookahead:
            return localized("settings.tuning_stats.hint.increase_lookahead")
        case .increaseCacheSize:
            return localized("settings.tuning_stats.hint.increase_cache_size")
        case .raisePerMinuteCap:
            return localized("settings.tuning_stats.hint.raise_per_minute_cap")
        case .reduceLoadForThrottles:
            return localized("settings.tuning_stats.hint.reduce_load_for_throttles")
        }
    }

    public static func speedLine(_ summary: FilterSettingsStoreComposition.TuningSummary) -> String {
        String(
            format: localized("settings.tuning_stats.speed_format"),
            formatMs(summary.estimatedP50Ms),
            formatMs(summary.estimatedP95Ms),
            formatMs(summary.meanDecodeMs),
            summary.decodedCount
        )
    }

    public static func timelinessLine(_ summary: FilterSettingsStoreComposition.TuningSummary) -> String {
        String(
            format: localized("settings.tuning_stats.timeliness_format"),
            summary.onTimeCount,
            summary.lateDimmedCount,
            summary.lateCacheOnlyCount,
            summary.expiredBeforeStartCount
        )
    }

    public static func cacheLine(_ summary: FilterSettingsStoreComposition.TuningSummary) -> String {
        String(
            format: localized("settings.tuning_stats.cache_format"),
            formatPercent(summary.cacheHitRatePercent),
            summary.cacheCurrentEntries,
            summary.cacheCapacityEntries,
            summary.cacheEvictions
        )
    }

    public static func prefetchLine(_ summary: FilterSettingsStoreComposition.TuningSummary) -> String {
        String(
            format: localized("settings.tuning_stats.prefetch_format"),
            summary.prefetchedOffScreenCount,
            formatPercent(summary.scrolledIntoViewPercent),
            summary.visibleWaitedForDecodeCount
        )
    }

    public static func throttlesLine(_ summary: FilterSettingsStoreComposition.TuningSummary) -> String {
        String(
            format: localized("settings.tuning_stats.throttles_format"),
            summary.governorStepDownCount,
            summary.capPerMinuteDeferCount,
            summary.memoryCacheDropCount,
            summary.thermalOrLowPowerPauseCount
        )
    }

    private static func formatMs(_ value: Int?) -> String {
        guard let value else { return "—" }
        return "\(value) ms"
    }

    private static func formatPercent(_ value: Int?) -> String {
        guard let value else { return "—" }
        return "\(value)%"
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
