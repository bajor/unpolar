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

/// Presentation stage derived from `ConsentAuthority`, verified legal bundle, and pending onboarding (`A2`).
public enum AppAgreementStage: Equatable, Sendable {
    case agreement
    case onboardingSites
    case complete
}

/// User-facing error surfaced if agreement persistence, site onboarding, or legal verification fails (`041`).
public enum AppAgreementErrorKind: Equatable, Sendable {
    case legalBundleUnavailable
    case sitePreferenceConflict
    case storageError
}

/// Lightweight UI-only tracker remembering whether post-agreement site onboarding was interrupted
/// before the user tapped Continue. Never acts as a consent store (`A2`).
struct OnboardingPendingTracker: Sendable {
    private let key: String

    init(scopeIdentifier: String) {
        let digest = SHA256.hash(data: Data(scopeIdentifier.utf8))
            .prefix(8)
            .map { String(format: "%02x", $0) }
            .joined()
        self.key = "app.unpolar.onboarding.pendingConsentRevision.\(digest)"
    }

    func markPending(consentRevision: Int64) {
        UserDefaults.standard.set(Int(consentRevision), forKey: key)
    }

    func clear() {
        UserDefaults.standard.removeObject(forKey: key)
    }

    func isPending(consentRevision: Int64) -> Bool {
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
    @Published public var selectedLanguage: R1LegalLanguage
    @Published public var hasTickedAcceptance: Bool = false

    public let legalBundle: R1LegalDocumentBundle?

    private let consentStore: ConsentStoreComposition.Store
    private let consentAuthority: ConsentStoreComposition.Authority
    private let preferencesAuthority: FilterSettingsStoreComposition.StateAuthority
    private let preferencesStore: FilterSettingsStoreComposition.PreferencesStore
    private let importedSitesStore: FilterSettingsStoreComposition.ImportedSitesStore
    private let onboardingTracker: OnboardingPendingTracker
    private let clockUtcProvider: @Sendable () -> String
    private let appVersionProvider: @Sendable () -> String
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
        self.onboardingTracker = OnboardingPendingTracker(scopeIdentifier: onboardingScopeIdentifier)
        self.clockUtcProvider = clockUtcProvider
        self.appVersionProvider = appVersionProvider

        let initialAuth = consentAuthority.currentAuthorization()
        let initialSites = Self.loadOnboardingSites(
            catalog: preferencesAuthority.catalog,
            preferencesStore: preferencesStore,
            importedSitesStore: importedSitesStore
        )
        self.authorization = initialAuth
        self.recordSummary = Self.readRecordSummary(from: consentStore)
        self.onboardingSites = initialSites
        if legalBundle == nil {
            self.agreementError = .legalBundleUnavailable
            self.stage = .agreement
        } else if initialAuth.isAuthorized {
            let resumeOnboarding =
                onboardingTracker.isPending(consentRevision: initialAuth.consentRevision)
                && !initialSites.isEmpty
            self.stage = resumeOnboarding ? .onboardingSites : .complete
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
        isAuthorized && agreementError == nil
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

    /// Re-reads the authoritative `ConsentAuthority` and active site inventory (`A2`).
    public func refresh() {
        let live = consentAuthority.currentAuthorization()
        let nextSummary = Self.readRecordSummary(from: consentStore)
        let nextSites = Self.loadOnboardingSites(
            catalog: preferencesAuthority.catalog,
            preferencesStore: preferencesStore,
            importedSitesStore: importedSitesStore
        )
        if authorization != live { authorization = live }
        if recordSummary != nextSummary { recordSummary = nextSummary }
        if onboardingSites != nextSites { onboardingSites = nextSites }
        if legalBundle == nil, agreementError != .legalBundleUnavailable {
            agreementError = .legalBundleUnavailable
        }
        let nextStage = resolvedStage(for: live, sites: nextSites)
        if stage != nextStage { stage = nextStage }
        if nextStage == .agreement, hasTickedAcceptance { hasTickedAcceptance = false }
    }

    private func resolvedStage(
        for live: ConsentStoreComposition.AuthorizationOutcome,
        sites: [OnboardingSiteRow]
    ) -> AppAgreementStage {
        guard legalBundle != nil, live.isAuthorized else { return .agreement }
        if onboardingTracker.isPending(consentRevision: live.consentRevision) && !sites.isEmpty {
            return .onboardingSites
        }
        return stage == .agreement ? .complete : stage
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
            agreementError = nil
            declinedNoticeVisible = false
            authorization = consentAuthority.currentAuthorization()
            recordSummary = Self.readRecordSummary(from: consentStore)
            onboardingSites = Self.loadOnboardingSites(
                catalog: preferencesAuthority.catalog,
                preferencesStore: preferencesStore,
                importedSitesStore: importedSitesStore
            )
            if onboardingSites.isEmpty {
                onboardingTracker.clear()
                stage = .complete
            } else {
                onboardingTracker.markPending(consentRevision: authorization.consentRevision)
                stage = .onboardingSites
            }
            onStateChanged?()
        case .failure:
            agreementError = .storageError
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
        switch result {
        case .committed:
            agreementError = nil
        case .conflict:
            agreementError = .sitePreferenceConflict
        case .storageFailure:
            agreementError = .storageError
        }
        onboardingSites = Self.loadOnboardingSites(
            catalog: preferencesAuthority.catalog,
            preferencesStore: preferencesStore,
            importedSitesStore: importedSitesStore
        )
        onStateChanged?()
    }

    /// Completes post-agreement onboarding and transitions to the main app surface (`B8`).
    public func finishOnboarding() {
        guard canFinishOnboarding else {
            if !isAuthorized { refresh() }
            return
        }
        onboardingTracker.clear()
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
            agreementError = .storageError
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
    ) -> [OnboardingSiteRow] {
        let savedChoices: [SiteId: Bool]
        if case .success(.present(let prefs)) = preferencesStore.read() {
            savedChoices = Dictionary(
                uniqueKeysWithValues: prefs.siteChoices.map { ($0.siteId, $0.enabled) }
            )
        } else {
            savedChoices = [:]
        }

        let removedBundled: Set<SiteId>
        let importedDocs: [FilterSettingsStoreComposition.ImportedSiteEntry]
        if case .success(.present(let importedRev)) = importedSitesStore.read() {
            removedBundled = Set(importedRev.removedBundledSiteIds)
            importedDocs = importedRev.documents
        } else {
            removedBundled = []
            importedDocs = []
        }

        let bundledRows = catalog.sites
            .filter { !removedBundled.contains($0.siteId) }
            .map { entry in
                OnboardingSiteRow(
                    siteId: entry.siteId,
                    name: entry.name,
                    reads: entry.reads,
                    isImported: false,
                    enabled: savedChoices[entry.siteId] ?? true
                )
            }

        let importedRows = importedDocs.map { doc in
            OnboardingSiteRow(
                siteId: doc.siteId,
                name: doc.name,
                reads: importedSiteReadSummary(doc),
                isImported: true,
                enabled: savedChoices[doc.siteId] ?? true
            )
        }

        return bundledRows + importedRows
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
            currentDocuments ?? verifiedBundle?.documentSet ?? defaultR1AgreementDocuments()
        let resolvedCatalog = catalog ?? resolveAgreementCatalog(bundle: bundle, arguments: arguments)
        let consentAuthority = stores.consentAuthority(currentDocuments: resolvedDocs)
        let preferencesAuthority = stores.preferencesAuthority(catalog: resolvedCatalog)
        #if DEBUG
            UnpolarFixtureSettingsSupport.applyAgreementFixtureSeeds(
                appGroupOverride: effectiveOverride,
                arguments: arguments,
                consentStore: stores.consent,
                consentAuthority: consentAuthority
            )
        #endif
        return AppAgreementController(
            consentStore: stores.consent,
            consentAuthority: consentAuthority,
            preferencesAuthority: preferencesAuthority,
            preferencesStore: stores.filterSettings.userPreferences,
            importedSitesStore: stores.filterSettings.importedSites,
            legalBundle: verifiedBundle,
            selectedLanguage: selectedLanguage ?? R1LegalLanguage.preferred(),
            onboardingScopeIdentifier: effectiveOverride?.path ?? "default",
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
