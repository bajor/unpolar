import SharedContracts

/// Pure localized wording key selection for section 6 item 6 `SiteStatus` lines (`038`, `039`, `040`).
/// Keeps app Settings and extension popup status wording and switch enablement rules aligned.
public enum SiteStatusWording: Equatable, Hashable, Sendable {
    case unsupported(format: Int)
    case onSafariUnknown
    case onNoFilters
    case onActiveQuestions(Int)
    case paused(PausedReason)
    case off
    case modelUnavailable(ModelUnavailableReason)
    case needsSafariAccess
    case degradedExtractionBroken
    case degradedReducedRate(DegradedReason)
}

/// Pure UI-agnostic switch state and wording projection derived from `SiteStatus` (`040`, `B1`–`B5`).
public struct SiteSwitchPresentation: Equatable, Hashable, Sendable {
    public let isChecked: Bool
    public let isDisabled: Bool
    public let needsSafariGuidance: Bool
    public let wording: SiteStatusWording
}

/// Pure presentation rules shared by native Settings so switch policy never duplicates in UI (`PURE-01`, `040`).
public enum SiteSettingsPresentation: Sendable {
    /// Mirrors popup `isSiteSwitchChecked`, `isSiteSwitchDisabled`, and `formatSiteStatusLine` (`039`, `040`).
    public static func siteSwitch(
        status: SiteStatus,
        activeQuestions: Int,
        safariAccess: SafariAccessState
    ) -> SiteSwitchPresentation {
        let isChecked: Bool
        switch status {
        case .active, .needsSafariAccess, .degraded, .modelUnavailable:
            isChecked = true
        case .off, .paused, .unsupported:
            isChecked = false
        }
        let isDisabled: Bool
        switch status {
        case .paused, .unsupported:
            isDisabled = true
        default:
            isDisabled = false
        }
        return SiteSwitchPresentation(
            isChecked: isChecked,
            isDisabled: isDisabled,
            needsSafariGuidance: status == .needsSafariAccess,
            wording: statusWording(
                status: status,
                activeQuestions: activeQuestions,
                safariAccess: safariAccess
            )
        )
    }

    /// Mirrors popup `isGlobalSwitchDisabled` (`039`, `040`).
    public static func isGlobalFilteringDisabled(
        consentStatus: ConsentStatus,
        sites: [SiteStatusEntry]
    ) -> Bool {
        if consentStatus != .current {
            return true
        }
        return sites.contains { entry in
            entry.status == .paused(.locked) || entry.status == .paused(.storageError)
        }
    }

    public static func statusWording(
        status: SiteStatus,
        activeQuestions: Int,
        safariAccess: SafariAccessState
    ) -> SiteStatusWording {
        switch status {
        case .unsupported(let format):
            return .unsupported(format: format)
        case .paused(let reason):
            return .paused(reason)
        case .off:
            return .off
        case .modelUnavailable(let reason):
            return .modelUnavailable(reason)
        case .needsSafariAccess:
            return .needsSafariAccess
        case .degraded(.extractionBroken):
            return .degradedExtractionBroken
        case .degraded(let reason):
            return .degradedReducedRate(reason)
        case .active:
            if activeQuestions <= 0 {
                return .onNoFilters
            }
            if safariAccess == .unknown {
                return .onSafariUnknown
            }
            return .onActiveQuestions(activeQuestions)
        }
    }
}
