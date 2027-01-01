import Combine
import ConsentComposition
import CryptoKit
import FilterSettingsComposition
import Foundation
import SharedContracts

/// Privacy-safe display projection of a persisted consent record for Agreement/Settings UI (`PRIV-03`).
public struct AgreementRecordSummary: Equatable, Sendable {
    public let consentRevision: Int64
    public let isAccepted: Bool
    public let documentVersion: String
    public let documentDigestHex: String
    public let recordedAtUtc: String
    public let appVersion: String
}

/// One site row shown during post-agreement onboarding (`041`, `041-bdd` B6, B8, `31.5` item 6).
public struct OnboardingSiteRow: Identifiable, Equatable, Sendable {
    public let siteId: SiteId
    public let name: String
    public let reads: [String]
    public let isImported: Bool
    public let enabled: Bool

    public var id: String { siteId.rawValue }
}

/// Presentation stage derived from `ConsentAuthority`, verified legal bundle, and onboarding completion (`A2`).
public enum AppAgreementStage: Equatable, Sendable {
    case agreement
    case onboardingSites
    case complete
}

/// User-facing error surfaced if agreement persistence, site onboarding, or legal verification fails (`041`).
public enum AppAgreementErrorKind: Equatable, Sendable {
    case legalBundleUnavailable
    case consentStorageError
    case withdrawFailed
    case sitePreferencesUnreadable
    case sitePreferenceConflict
}

/// UI-only completion tracker persisting the `consentRevision` for which the user tapped Continue
/// on site onboarding. Never acts as a consent store (`A2`), and defaults to incomplete so an app
/// termination right after `consentAuthority.accept(...)` always resumes onboarding on relaunch.
struct OnboardingCompletionTracker: Sendable {
    private let key: String

    init(scopeIdentifier: String) {
        let digest = SHA256.hash(data: Data(scopeIdentifier.utf8))
            .prefix(8)
            .map { String(format: "%02x", $0) }
            .joined()
        self.key = "app.unpolar.onboarding.completedConsentRevision.\(digest)"
    }

    func markCompleted(consentRevision: Int64) {
        UserDefaults.standard.set(Int(consentRevision), forKey: key)
    }

    func clear() {
        UserDefaults.standard.removeObject(forKey: key)
    }

    func isCompleted(consentRevision: Int64) -> Bool {
        guard let stored = UserDefaults.standard.object(forKey: key) as? Int else {
            return false
        }
        return Int64(stored) == consentRevision
    }
}

/// Containing-app agreement, onboarding, and withdrawal controller (`041`, `041-bdd` B1–B10, A1–A3).
/// Composes task 032's `ConsentAuthority` and `ConsentFileStore` directly without
/// defining a second consent state (`A2`).
@MainActor
public final class AppAgreementController: ObservableObject {
    @Published public private(set) var authorization: ConsentStoreComposition.AuthorizationOutcome
    @Published public private(set) var recordSummary: AgreementRecordSummary?
    @Published public private(set) var stage: AppAgreementStage
    @Published public private(set) var onboardingSites: [OnboardingSiteRow]
    @Published public private(set) var declinedNoticeVisible: Bool = false
    @Published public private(set) var agreementError: AppAgreementErrorKind?
    @Published public private(set) var withdrawalFailedPendingRetry: Bool = false
    @Published public var selectedLanguage: R1LegalLanguage
    @Published public var hasTickedAcceptance: Bool = false

    public let legalBundle: R1LegalDocumentBundle?

    private let consentStore: ConsentStoreComposition.Store
    private let consentAuthority: ConsentStoreComposition.Authority
    private let preferencesAuthority: FilterSettingsStoreComposition.StateAuthority
    private let preferencesStore: FilterSettingsStoreComposition.PreferencesStore
    private let importedSitesStore: FilterSettingsStoreComposition.ImportedSitesStore
    private let onboardingTracker: OnboardingCompletionTracker
    private let clockUtcProvider: @Sendable () -> String
    private let appVersionProvider: @Sendable () -> String
    private var onboardingLoadFailed: Bool = false
    private var onStateChanged: (() -> Void)?

    public init(
        consentStore: ConsentStoreComposition.Store,
        consentAuthority: ConsentStoreComposition.Authority,
        preferencesAuthority: FilterSettingsStoreComposition.StateAuthority,
        preferencesStore: FilterSettingsStoreComposition.PreferencesStore,
        importedSitesStore: FilterSettingsStoreComposition.ImportedSitesStore,
        legalBundle: R1LegalDocumentBundle?,
        selectedLanguage: R1LegalLanguage = R1LegalLanguage.preferred(),
        onboardingScopeIdentifier: String = "default",
        clockUtcProvider: @escaping @Sendable () -> String = AppAgreementController.defaultUTCNow,
        appVersionProvider: @escaping @Sendable () -> String = AppAgreementController.defaultAppVersion
    ) {
        self.consentStore = consentStore
        self.consentAuthority = consentAuthority
        self.preferencesAuthority = preferencesAuthority
        self.preferencesStore = preferencesStore
        self.importedSitesStore = importedSitesStore
        self.legalBundle = legalBundle
        self.selectedLanguage = selectedLanguage
        self.onboardingTracker = OnboardingCompletionTracker(scopeIdentifier: onboardingScopeIdentifier)
        self.clockUtcProvider = clockUtcProvider
        self.appVersionProvider = appVersionProvider

        let initialAuth = consentAuthority.currentAuthorization()
        let loaded = Self.loadOnboardingSites(
            catalog: preferencesAuthority.catalog,
            preferencesStore: preferencesStore,
            importedSitesStore: importedSitesStore
        )
        self.authorization = initialAuth
        self.recordSummary = Self.readRecordSummary(from: consentStore)
        self.onboardingSites = loaded.rows
        self.onboardingLoadFailed = loaded.loadFailed
        if legalBundle == nil {
            self.agreementError = .legalBundleUnavailable
            self.stage = .agreement
        } else if initialAuth.isAuthorized {
            let needsOnboarding =
                !onboardingTracker.isCompleted(consentRevision: initialAuth.consentRevision)
                && (!loaded.rows.isEmpty || loaded.loadFailed)
            self.stage = needsOnboarding ? .onboardingSites : .complete
            if needsOnboarding && loaded.loadFailed {
                self.agreementError = .sitePreferencesUnreadable
            }
        } else {
            self.stage = .agreement
        }
    }

    public var isAuthorized: Bool {
        legalBundle != nil && authorization.isAuthorized
    }

    public var isOutdated: Bool {
        authorization.wireConsentStatus == .outdated
    }

    public var canAccept: Bool {
        hasTickedAcceptance && legalBundle != nil
    }

    public var canFinishOnboarding: Bool {
        isAuthorized && agreementError == nil && !onboardingLoadFailed
    }

    public var hasEnabledImportedOnboardingSites: Bool {
        onboardingSites.contains { $0.isImported && $0.enabled }
    }

    /// Canonical domains of currently enabled built-in sites derived from the generated `SiteCatalog` (`SITE-01`).
    public var enabledBuiltInOnboardingDomains: [String] {
        let domainBySiteId = Dictionary(
            uniqueKeysWithValues: preferencesAuthority.catalog.sites.compactMap { entry in
                entry.matches.first.map { (entry.siteId, $0.canonicalDomain.rawValue) }
            }
        )
        return
            onboardingSites
            .filter { $0.enabled && !$0.isImported }
            .map { domainBySiteId[$0.siteId] ?? $0.name }
    }

    public var activeAgreementVersion: String {
        legalBundle?.agreementVersion ?? consentAuthority.currentDocuments.agreementVersion
    }

    public var activeCompositeDigestHex: String {
        legalBundle?.documentSet.compositeDigest.rawValue
            ?? consentAuthority.currentDocuments.compositeDigest.rawValue
    }

    public var currentLanguageDocuments: [R1LoadedLegalDocument] {
        legalBundle?.documents(for: selectedLanguage) ?? []
    }

    public var enabledOnboardingSiteNames: [String] {
        onboardingSites.filter(\.enabled).map(\.name)
    }

    public func setOnStateChanged(_ handler: @escaping () -> Void) {
        onStateChanged = handler
    }

    /// Loads authoritative consent state on screen appearance (`A2`).
    public func loadOnAppear() {
        refresh()
    }
}

extension AppAgreementController {
    /// Re-reads the authoritative `ConsentAuthority` and active site inventory (`A2`).
    public func refresh() {
        let live = consentAuthority.currentAuthorization()
        let nextSummary = Self.readRecordSummary(from: consentStore)
        let loaded = Self.loadOnboardingSites(
            catalog: preferencesAuthority.catalog,
            preferencesStore: preferencesStore,
            importedSitesStore: importedSitesStore
        )
        if authorization != live { authorization = live }
        if recordSummary != nextSummary { recordSummary = nextSummary }
        if onboardingSites != loaded.rows { onboardingSites = loaded.rows }
        onboardingLoadFailed = loaded.loadFailed
        let nextStage = resolvedStage(for: live, sites: loaded.rows, loadFailed: loaded.loadFailed)
        syncErrorStateAfterRefresh(loadFailed: loaded.loadFailed, targetStage: nextStage)
        if stage != nextStage { stage = nextStage }
        if nextStage == .agreement, hasTickedAcceptance { hasTickedAcceptance = false }
    }

    private func syncErrorStateAfterRefresh(loadFailed: Bool, targetStage: AppAgreementStage) {
        if legalBundle == nil {
            if agreementError != .legalBundleUnavailable { agreementError = .legalBundleUnavailable }
            return
        }
        if withdrawalFailedPendingRetry {
            if agreementError != .withdrawFailed { agreementError = .withdrawFailed }
            return
        }
        if loadFailed && targetStage == .onboardingSites {
            if agreementError != .sitePreferencesUnreadable {
                agreementError = .sitePreferencesUnreadable
            }
            return
        }
        let isRecoverableSiteError =
            agreementError == .sitePreferencesUnreadable || agreementError == .sitePreferenceConflict
        if isRecoverableSiteError {
            agreementError = nil
        }
    }

    private func resolvedStage(
        for live: ConsentStoreComposition.AuthorizationOutcome,
        sites: [OnboardingSiteRow],
        loadFailed: Bool
    ) -> AppAgreementStage {
        guard legalBundle != nil, live.isAuthorized else { return .agreement }
        let completed = onboardingTracker.isCompleted(consentRevision: live.consentRevision)
        if !completed && (!sites.isEmpty || loadFailed) {
            return .onboardingSites
        }
        return .complete
    }

    /// Records explicit user acceptance bound to the exact packaged document digests (`B3`).
    public func acceptAgreement() {
        guard legalBundle != nil else {
            agreementError = .legalBundleUnavailable
            return
        }
        guard hasTickedAcceptance else { return }
        let result = consentAuthority.accept(
            recordedAtUtc: clockUtcProvider(),
            appVersion: appVersionProvider(),
            role: .containingApp
        )
        switch result {
        case .success:
            withdrawalFailedPendingRetry = false
            declinedNoticeVisible = false
            authorization = consentAuthority.currentAuthorization()
            recordSummary = Self.readRecordSummary(from: consentStore)
            let loaded = Self.loadOnboardingSites(
                catalog: preferencesAuthority.catalog,
                preferencesStore: preferencesStore,
                importedSitesStore: importedSitesStore
            )
            onboardingSites = loaded.rows
            onboardingLoadFailed = loaded.loadFailed
            agreementError = loaded.loadFailed ? .sitePreferencesUnreadable : nil
            if loaded.rows.isEmpty && !loaded.loadFailed {
                onboardingTracker.markCompleted(consentRevision: authorization.consentRevision)
                stage = .complete
            } else {
                stage = .onboardingSites
            }
            onStateChanged?()
        case .failure:
            agreementError = .consentStorageError
            authorization = consentAuthority.currentAuthorization()
        }
    }

    /// Declines the agreement without writing any consent record or authorizing filtering (`B2`).
    public func declineAgreement() {
        hasTickedAcceptance = false
        declinedNoticeVisible = true
        authorization = consentAuthority.currentAuthorization()
        recordSummary = Self.readRecordSummary(from: consentStore)
        stage = .agreement
        onStateChanged?()
    }

    /// Commits a per-site onboarding toggle immediately to `Sensitive/` preferences (`B8`).
    public func setOnboardingSiteEnabled(siteId: SiteId, enabled: Bool) {
        guard isAuthorized else {
            refresh()
            return
        }
        let expectedRev =
            (try? preferencesAuthority.currentEffectiveRevision(
                consentRevision: authorization.consentRevision
            ))?.preferencesRevision ?? 0
        let result = preferencesAuthority.apply(
            .setSiteFiltering(siteId: siteId, enabled: enabled, expectedRevision: expectedRev),
            role: FilterSettingsStoreComposition.containingAppRole
        )
        let loaded = Self.loadOnboardingSites(
            catalog: preferencesAuthority.catalog,
            preferencesStore: preferencesStore,
            importedSitesStore: importedSitesStore
        )
        onboardingSites = loaded.rows
        onboardingLoadFailed = loaded.loadFailed
        switch result {
        case .committed:
            agreementError = loaded.loadFailed ? .sitePreferencesUnreadable : nil
        case .conflict:
            agreementError = .sitePreferenceConflict
        case .storageFailure:
            agreementError = .sitePreferencesUnreadable
        }
        onStateChanged?()
    }

    /// Completes post-agreement onboarding and transitions to the main app surface (`B8`).
    public func finishOnboarding() {
        guard canFinishOnboarding else {
            if !isAuthorized { refresh() }
            return
        }
        onboardingTracker.markCompleted(consentRevision: authorization.consentRevision)
        stage = .complete
        onStateChanged?()
        #if DEBUG
            UnpolarFixtureSettingsSupport.cleanupSandboxSubdirIfRequested(
                arguments: ProcessInfo.processInfo.arguments,
                flag: "--unpolar-fixture-cleanup-on-continue"
            )
        #endif
    }

    /// Withdraws the agreement via `ConsentAuthority.withdraw` without erasing local filters/settings (`B5`).
    /// Returns `true` only when the durable withdrawal record committed cleanly.
    @discardableResult
    public func withdrawAgreement() -> Bool {
        let result = consentAuthority.withdraw(
            recordedAtUtc: clockUtcProvider(),
            appVersion: appVersionProvider(),
            role: .containingApp
        )
        switch result {
        case .success:
            agreementError = nil
            withdrawalFailedPendingRetry = false
            declinedNoticeVisible = false
            hasTickedAcceptance = false
            onboardingTracker.clear()
            authorization = consentAuthority.currentAuthorization()
            recordSummary = Self.readRecordSummary(from: consentStore)
            stage = .agreement
            onStateChanged?()
            #if DEBUG
                UnpolarFixtureSettingsSupport.cleanupSandboxSubdirIfRequested(
                    arguments: ProcessInfo.processInfo.arguments,
                    flag: "--unpolar-fixture-cleanup-on-withdraw"
                )
            #endif
            return true
        case .failure:
            agreementError = .withdrawFailed
            withdrawalFailedPendingRetry = true
            authorization = consentAuthority.currentAuthorization()
            recordSummary = Self.readRecordSummary(from: consentStore)
            return false
        }
    }
}

extension AppAgreementController {
    private static func readRecordSummary(
        from store: ConsentStoreComposition.Store
    ) -> AgreementRecordSummary? {
        guard case .success(.present(let record)) = store.read() else {
            return nil
        }
        return AgreementRecordSummary(
            consentRevision: record.consentRevision,
            isAccepted: record.decision == .accepted,
            documentVersion: record.documentVersion,
            documentDigestHex: record.documentDigest.rawValue,
            recordedAtUtc: record.recordedAtUtc,
            appVersion: record.appVersion
        )
    }

    private static func loadOnboardingSites(
        catalog: SiteCatalog,
        preferencesStore: FilterSettingsStoreComposition.PreferencesStore,
        importedSitesStore: FilterSettingsStoreComposition.ImportedSitesStore
    ) -> (rows: [OnboardingSiteRow], loadFailed: Bool) {
        var loadFailed = false
        let savedChoices: [SiteId: Bool]
        switch preferencesStore.read() {
        case .success(.present(let prefs)):
            savedChoices = Dictionary(
                uniqueKeysWithValues: prefs.siteChoices.map { ($0.siteId, $0.enabled) }
            )
        case .success(.absent):
            savedChoices = [:]
        case .failure:
            savedChoices = [:]
            loadFailed = true
        }

        let importedRecord: FilterSettingsStoreComposition.ImportedSitesRecord?
        switch importedSitesStore.read() {
        case .success(.present(let record)):
            importedRecord = record
        case .success(.absent):
            importedRecord = nil
        case .failure:
            importedRecord = nil
            loadFailed = true
        }

        let activeBundled = FilterSettingsStoreComposition.ImportedSitesRecord.activeBundledSites(
            catalog: catalog,
            importedSites: importedRecord
        )
        let bundledRows = activeBundled.map { entry in
            OnboardingSiteRow(
                siteId: entry.siteId,
                name: entry.name,
                reads: entry.reads,
                isImported: false,
                enabled: savedChoices[entry.siteId] ?? true
            )
        }
        let importedRows = (importedRecord?.documents ?? []).map { doc in
            OnboardingSiteRow(
                siteId: doc.siteId,
                name: doc.name,
                reads: importedSiteReadSummary(doc),
                isImported: true,
                enabled: savedChoices[doc.siteId] ?? true
            )
        }
        return (bundledRows + importedRows, loadFailed)
    }

    private static func importedSiteReadSummary(
        _ doc: FilterSettingsStoreComposition.ImportedSiteEntry
    ) -> [String] {
        var summary = doc.matches
        guard let data = doc.rawDocumentJson.data(using: .utf8),
            let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
            let items = root["items"] as? [[String: Any]]
        else { return summary }
        for rule in items {
            if let container = rule["container"] as? String {
                summary.append(container)
            }
            if let selectors = rule["text"] as? [String] {
                summary.append(contentsOf: selectors)
            }
        }
        return summary
    }

    nonisolated public static func defaultUTCNow() -> String {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        formatter.timeZone = TimeZone(secondsFromGMT: 0)
        return formatter.string(from: Date())
    }

    nonisolated public static func defaultAppVersion() -> String {
        (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) ?? "0.1.0"
    }
}

extension UnpolarAppComposition {
    /// Creates the containing app's agreement & withdrawal controller (`041`, `A2`, `DEP-01`).
    @MainActor
    public static func makeAgreementController(
        bundle: Bundle = .main,
        currentDocuments: ConsentStoreComposition.DocumentSet? = nil,
        catalog: SiteCatalog? = nil,
        selectedLanguage: R1LegalLanguage? = nil,
        clockUtcProvider: @escaping @Sendable () -> String = AppAgreementController.defaultUTCNow,
        appVersionProvider: @escaping @Sendable () -> String = AppAgreementController.defaultAppVersion,
        appGroupOverride: URL? = nil,
        arguments: [String] = ProcessInfo.processInfo.arguments
    ) -> AppAgreementController {
        let effectiveOverride: URL?
        #if DEBUG
            effectiveOverride =
                appGroupOverride
                ?? UnpolarFixtureSettingsSupport.resolveSandboxAppGroupOverride(arguments: arguments)
        #else
            effectiveOverride = appGroupOverride
        #endif
        let resolvedPSL = UnpolarAppComposition.loadBundledPublicSuffixList(bundle: bundle)
        let stores = makeR1Stores(
            appGroupOverride: effectiveOverride, arguments: arguments, psl: resolvedPSL
        )
        let verifiedBundle = try? R1LegalBundle.loadVerifiedBundle(bundle: bundle)
        let resolvedDocs =
            currentDocuments ?? verifiedBundle?.documentSet ?? R1LegalBundle.unverifiableSentinelDocumentSet()
        let resolvedCatalog = catalog ?? resolveAgreementCatalog(bundle: bundle, arguments: arguments)
        let consentAuthority = stores.consentAuthority(currentDocuments: resolvedDocs)
        let preferencesAuthority = stores.preferencesAuthority(catalog: resolvedCatalog)
        let scopeId = effectiveOverride?.path ?? "default"
        #if DEBUG
            UnpolarFixtureSettingsSupport.applyAgreementFixtureSeeds(
                appGroupOverride: effectiveOverride,
                arguments: arguments,
                consentStore: stores.consent,
                consentAuthority: consentAuthority
            )
            let seedAccepted =
                arguments.contains("--unpolar-fixture-mode")
                && arguments.contains("--unpolar-fixture-accept-consent")
            if seedAccepted {
                let auth = consentAuthority.currentAuthorization()
                if auth.isAuthorized {
                    OnboardingCompletionTracker(scopeIdentifier: scopeId)
                        .markCompleted(consentRevision: auth.consentRevision)
                }
            }
        #endif
        return AppAgreementController(
            consentStore: stores.consent,
            consentAuthority: consentAuthority,
            preferencesAuthority: preferencesAuthority,
            preferencesStore: stores.filterSettings.userPreferences,
            importedSitesStore: stores.filterSettings.importedSites,
            legalBundle: verifiedBundle,
            selectedLanguage: selectedLanguage ?? R1LegalLanguage.preferred(),
            onboardingScopeIdentifier: scopeId,
            clockUtcProvider: clockUtcProvider,
            appVersionProvider: appVersionProvider
        )
    }

    private static func resolveAgreementCatalog(bundle: Bundle, arguments: [String]) -> SiteCatalog {
        #if DEBUG
            if let fixtureCatalog = UnpolarFixtureSettingsSupport.decodeFixtureCatalog(arguments: arguments) {
                return fixtureCatalog
            }
        #else
            _ = arguments
        #endif
        return loadBundledSiteCatalog(bundle: bundle)
    }
}
