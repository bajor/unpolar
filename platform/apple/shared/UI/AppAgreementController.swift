import Combine
import ConsentComposition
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

/// One site row shown during post-agreement onboarding (`041`, `041-bdd` B6, B8).
public struct OnboardingSiteRow: Identifiable, Equatable, Sendable {
    public let siteId: SiteId
    public let name: String
    public let reads: [String]
    public let enabled: Bool

    public var id: String { siteId.rawValue }
}

/// Presentation stage derived directly from `ConsentAuthority` (never a second consent store, `A2`).
public enum AppAgreementStage: Equatable, Sendable {
    case agreement
    case onboardingSites
    case complete
}

/// User-facing error surfaced if agreement persistence or legal bundle verification fails (`041`).
public enum AppAgreementErrorKind: Equatable, Sendable {
    case legalBundleUnavailable
    case storageError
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
    private let clockUtcProvider: @Sendable () -> String
    private let appVersionProvider: @Sendable () -> String
    private var onStateChanged: (() -> Void)?

    public init(
        consentStore: ConsentStoreComposition.Store,
        consentAuthority: ConsentStoreComposition.Authority,
        preferencesAuthority: FilterSettingsStoreComposition.StateAuthority,
        legalBundle: R1LegalDocumentBundle?,
        selectedLanguage: R1LegalLanguage = R1LegalLanguage.preferred(),
        clockUtcProvider: @escaping @Sendable () -> String = AppAgreementController.defaultUTCNow,
        appVersionProvider: @escaping @Sendable () -> String = AppAgreementController.defaultAppVersion
    ) {
        self.consentStore = consentStore
        self.consentAuthority = consentAuthority
        self.preferencesAuthority = preferencesAuthority
        self.legalBundle = legalBundle
        self.selectedLanguage = selectedLanguage
        self.clockUtcProvider = clockUtcProvider
        self.appVersionProvider = appVersionProvider

        let initialAuth = consentAuthority.currentAuthorization()
        self.authorization = initialAuth
        self.recordSummary = Self.readRecordSummary(from: consentStore)
        self.stage = initialAuth.isAuthorized ? .complete : .agreement
        self.onboardingSites = Self.loadOnboardingSites(preferencesAuthority: preferencesAuthority)
        if legalBundle == nil {
            self.agreementError = .legalBundleUnavailable
        }
    }

    public var isAuthorized: Bool {
        authorization.isAuthorized
    }

    public var isOutdated: Bool {
        authorization.wireConsentStatus == .outdated
    }

    public var canAccept: Bool {
        hasTickedAcceptance && legalBundle != nil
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

    /// Re-reads the authoritative `ConsentAuthority` and `PreferencesStateAuthority` stores (`A2`).
    public func refresh() {
        let live = consentAuthority.currentAuthorization()
        authorization = live
        recordSummary = Self.readRecordSummary(from: consentStore)
        onboardingSites = Self.loadOnboardingSites(preferencesAuthority: preferencesAuthority)
        if !live.isAuthorized {
            stage = .agreement
            hasTickedAcceptance = false
        } else if stage == .agreement {
            stage = .complete
        }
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
            onboardingSites = Self.loadOnboardingSites(preferencesAuthority: preferencesAuthority)
            stage = onboardingSites.isEmpty ? .complete : .onboardingSites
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
        let expectedRev = currentPreferencesRevision()
        let result = preferencesAuthority.apply(
            .setSiteFiltering(siteId: siteId, enabled: enabled, expectedRevision: expectedRev),
            role: FilterSettingsStoreComposition.containingAppRole
        )
        if case .storageFailure = result {
            agreementError = .storageError
        } else {
            agreementError = nil
        }
        onboardingSites = Self.loadOnboardingSites(preferencesAuthority: preferencesAuthority)
        onStateChanged?()
    }

    /// Completes post-agreement onboarding and transitions to the main app surface (`B8`).
    public func finishOnboarding() {
        guard isAuthorized else {
            refresh()
            return
        }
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
    public func withdrawAgreement() {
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
        case .failure:
            agreementError = .storageError
            authorization = consentAuthority.currentAuthorization()
        }
    }

    private func currentPreferencesRevision() -> Int64 {
        (try? preferencesAuthority.currentEffectiveRevision(
            consentRevision: authorization.consentRevision
        ))?.preferencesRevision ?? 0
    }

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
        preferencesAuthority: FilterSettingsStoreComposition.StateAuthority
    ) -> [OnboardingSiteRow] {
        let catalog = preferencesAuthority.catalog
        let storedPrefs: [SiteId: Bool]
        if let rev = try? preferencesAuthority.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            consentStoreHealth: .healthy,
            modelReadiness: .ready,
            modelGeneration: 0,
            safariAccess: catalog.sites.map { SiteSafariAccess(siteId: $0.siteId, access: .granted) },
            pluginHealth: catalog.sites.map { SitePluginHealth(siteId: $0.siteId, health: .healthy) }
        ) {
            storedPrefs = Dictionary(
                uniqueKeysWithValues: rev.snapshot.sites.map { entry in
                    (entry.siteId, entry.status != .off)
                }
            )
        } else {
            storedPrefs = [:]
        }
        return catalog.sites.map { entry in
            OnboardingSiteRow(
                siteId: entry.siteId,
                name: entry.name,
                reads: entry.reads,
                enabled: storedPrefs[entry.siteId] ?? true
            )
        }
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
        legalBundleOverride: R1LegalDocumentBundle? = nil,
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
        let verifiedBundle = legalBundleOverride ?? (try? R1LegalBundle.loadVerifiedBundle(bundle: bundle))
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
            legalBundle: verifiedBundle,
            selectedLanguage: selectedLanguage ?? R1LegalLanguage.preferred(),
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
