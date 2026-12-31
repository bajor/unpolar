import Foundation
import Testing

@testable import UnpolarIOS

/// Behavioral and architecture tests for task 041 on iOS/iPadOS (`041-bdd` B1–B6, B8–B10, A1–A3).
/// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE @REQ-SENSITIVE-BY-DEFAULT @REQ-NO-COLLECTION @REQ-FREE
/// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
@Suite("iOS Agreement and Withdrawal UI @task-041")
struct UnpolarIOSAgreementTests {
    /// @task-041 @REQ-INFORMED-CONSENT @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B1 B2 B3: Fresh unticked agreement, decline refusal, and exact-digest acceptance")
    func freshDeclineAndExactDigestAcceptance() throws {
        let dir = try Self.makeTempDir("b1-b3")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english,
            clockUtcProvider: { "2026-12-31T12:00:00Z" }, appVersionProvider: { "0.1.0" },
            appGroupOverride: dir
        )
        let bridge = UnpolarAppComposition.makeLiveExtensionBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(), catalog: catalog, appGroupOverride: dir
        )

        #expect(controller.stage == .agreement && !controller.hasTickedAcceptance && !controller.canAccept)
        #expect(controller.currentLanguageDocuments.count == 4)
        let b1Status = bridge.handleSafariMessageObject(Self.statusReq("req-041-b1"), sender: Self.sender)
        #expect(b1Status["consentStatus"] as? String == "missing")
        let b1Sites = try #require(b1Status["sites"] as? [[String: Any]])
        #expect(
            b1Sites.allSatisfy {
                ($0["status"] as? [String: Any])?["reason"] as? String == "agreementMissing"
            })

        controller.declineAgreement()
        #expect(controller.declinedNoticeVisible && !controller.isAuthorized)
        let b2Set = bridge.handleSafariMessageObject(
            [
                "schemaVersion": "1.0.0", "requiredCapabilities": [], "requestId": "req-041-b2",
                "type": "SetFiltering", "enabled": false, "expectedRevision": 0,
            ],
            sender: Self.sender
        )
        #expect(
            b2Set["committed"] as? Bool == false && b2Set["conflictReason"] as? String == "agreementMissing")
        let b2Batch = bridge.handleSafariMessageObject(
            Self.itemBatchReq("req-041-b2-batch", consentRevision: 0), sender: Self.sender
        )
        #expect(b2Batch["stateTransition"] as? String == "stopAndReveal")

        controller.hasTickedAcceptance = true
        #expect(controller.canAccept)
        controller.acceptAgreement()
        #expect(controller.isAuthorized && controller.stage == .onboardingSites)
        let summary = try #require(controller.recordSummary)
        #expect(summary.documentVersion == R1LegalBundle.agreementVersion)
        #expect(summary.documentDigestHex == R1LegalBundle.expectedCompositeDigestHex)
    }

    /// @task-041 @REQ-INFORMED-CONSENT @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B4: Changed packaged document re-prompts agreement and refuses extension until accepted")
    func outdatedDocumentRePromptsAndRefusesExtension() throws {
        let dir = try Self.makeTempDir("b4")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        #expect(controller.isAuthorized)

        let updatedDocs = try UnpolarAppComposition.ConsentDocumentSet(
            agreementVersion: "r1-2027-01-01",
            documents: [
                try UnpolarAppComposition.ConsentDocument(
                    documentId: "en-privacy-policy",
                    version: "2.0",
                    sha256: try UnpolarAppComposition.Digest(String(repeating: "f", count: 64))
                )
            ]
        )
        let outdatedController = UnpolarAppComposition.makeAgreementController(
            currentDocuments: updatedDocs, catalog: catalog, appGroupOverride: dir
        )
        let outdatedBridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: updatedDocs,
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        #expect(outdatedController.stage == .agreement && outdatedController.isOutdated)
        #expect(!outdatedController.isAuthorized)
        let b4Status = outdatedBridge.handleSafariMessageObject(
            Self.statusReq("req-041-b4"), sender: Self.sender
        )
        #expect(b4Status["consentStatus"] as? String == "outdated")
        let b4Batch = outdatedBridge.handleSafariMessageObject(
            Self.itemBatchReq("req-041-b4-batch", consentRevision: 1), sender: Self.sender
        )
        #expect(b4Batch["stateTransition"] as? String == "stopAndReveal")
    }

    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B6 B8: Onboarding starts all on, commits off immediately, and scopes Safari guidance")
    func onboardingCommitsSiteOffAndScopesSafariGuidance() throws {
        let dir = try Self.makeTempDir("b6-b8")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        let bridge = UnpolarAppComposition.makeSiteStatusBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )

        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        #expect(controller.onboardingSites.count == 2 && controller.onboardingSites.allSatisfy(\.enabled))

        let relaunched = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        #expect(relaunched.stage == .onboardingSites)

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        relaunched.setOnboardingSiteEnabled(siteId: alphaId, enabled: false)
        #expect(relaunched.enabledOnboardingSiteNames == ["Beta"])
        let guidance = UnpolarAgreementLocalization.onboardingSafariEnabledSitesLine(
            relaunched.enabledOnboardingSiteNames
        )
        #expect(guidance.contains("Beta") && !guidance.contains("Alpha"))

        let b8Status = bridge.handleSafariMessageObject(Self.statusReq("req-041-b8"), sender: Self.sender)
        let b8Sites = try #require(b8Status["sites"] as? [[String: Any]])
        #expect(Self.siteKind(in: b8Sites, siteId: "alpha") == "off")
        #expect(Self.siteKind(in: b8Sites, siteId: "beta") == "on")
        relaunched.finishOnboarding()
        #expect(relaunched.stage == .complete)
        #expect(
            UnpolarAppComposition.makeAgreementController(
                catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
            ).stage == .complete
        )
    }

    /// @task-041 @REQ-INFORMED-CONSENT @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B5: Withdrawal refuses native requests immediately with stopAndReveal and preserves filters")
    func withdrawalRefusesNativeRequestsAndPreservesFilters() throws {
        let dir = try Self.makeTempDir("b5")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )

        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        controller.setOnboardingSiteEnabled(
            siteId: try UnpolarAppComposition.SiteIdentifier("alpha"), enabled: false
        )
        controller.finishOnboarding()
        try Self.seedBetaFilter(in: stores)

        let withdrawn = controller.withdrawAgreement()
        #expect(withdrawn && controller.stage == .agreement && !controller.isAuthorized)

        let liveExtensionBridge = UnpolarAppComposition.makeLiveExtensionBridgeHandler(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            appGroupOverride: dir
        )
        let b5Status = liveExtensionBridge.handleSafariMessageObject(
            Self.statusReq("req-041-b5"), sender: Self.sender
        )
        #expect(b5Status["consentStatus"] as? String == "missing")
        let b5Batch = liveExtensionBridge.handleSafariMessageObject(
            Self.itemBatchReq(
                "req-041-b5-batch", consentRevision: 1, preferencesRevision: 1, filterRevision: 1),
            sender: Self.sender
        )
        #expect(b5Batch["stateTransition"] as? String == "stopAndReveal")
        #expect((b5Batch["effectiveRevision"] as? [String: Int])?["consentRevision"] == 2)

        guard case .present(let filterRec) = try stores.filterSettings.filterRevision.read().get() else {
            Issue.record("B5 violation: local FilterRevision was erased on withdrawal")
            return
        }
        #expect(filterRec.filters.count == 1 && filterRec.filters[0].domain.rawValue == "beta.example")
        guard case .present(let prefRec) = try stores.filterSettings.userPreferences.read().get() else {
            Issue.record("B5 violation: local UserPreferences were erased on withdrawal")
            return
        }
        #expect(prefRec.preferencesRevision == 1)
    }

    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SENSITIVE-BY-DEFAULT @REQ-NO-COLLECTION @REQ-FREE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @Test("B9 B10 A1: Packaged EN/PL legal texts match exact bound digests and R1 declarations")
    func packagedLegalTextsMatchDigestsAndR1Declarations() throws {
        let verified = try R1LegalBundle.loadVerifiedBundle()
        #expect(verified.agreementVersion == R1LegalBundle.agreementVersion && verified.documents.count == 8)
        #expect(verified.documentSet.compositeDigest.rawValue == R1LegalBundle.expectedCompositeDigestHex)

        let manifestURL = try #require(Bundle.main.url(forResource: "legal-manifest", withExtension: "json"))
        let manifestJSON = try #require(
            try JSONSerialization.jsonObject(with: try Data(contentsOf: manifestURL)) as? [String: Any]
        )
        #expect(manifestJSON["agreementVersion"] as? String == R1LegalBundle.agreementVersion)
        #expect(manifestJSON["compositeDigest"] as? String == R1LegalBundle.expectedCompositeDigestHex)

        try Self.assertSummaryClauses(verified)
        Self.assertAllDocumentsComplyWithB10(verified.documents)
    }
}

extension UnpolarIOSAgreementTests {
    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B5: Unverifiable legal bundle blocks use and failed withdrawal returns false")
    func failClosedBundleAndFailedWithdrawal() throws {
        let dir = try Self.makeTempDir("fail-closed")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let stores = UnpolarAppComposition.makeR1Stores(appGroupOverride: dir)
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        controller.finishOnboarding()

        let unverifiable = AppAgreementController(
            consentStore: stores.consent,
            consentAuthority: stores.consentAuthority(currentDocuments: R1LegalBundle.currentDocumentSet()),
            preferencesAuthority: stores.preferencesAuthority(catalog: catalog),
            preferencesStore: stores.filterSettings.userPreferences,
            importedSitesStore: stores.filterSettings.importedSites,
            legalBundle: nil,
            selectedLanguage: .english,
            onboardingScopeIdentifier: dir.path
        )
        #expect(!unverifiable.isAuthorized && unverifiable.stage == .agreement)
        #expect(unverifiable.agreementError == .legalBundleUnavailable && !unverifiable.canAccept)

        let blockedFile = dir.appendingPathComponent("not-a-directory")
        try Data("x".utf8).write(to: blockedFile)
        let brokenController = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: blockedFile
        )
        #expect(!brokenController.withdrawAgreement())
        #expect(brokenController.agreementError == .storageError)
    }

    /// @task-041 @REQ-INFORMED-CONSENT @REQ-SITE-CHOICE
    /// @entry-platform-apple-20261231-01 @entry-platform-apple-ios-20261231-01
    @MainActor
    @Test("B6 B8: Reacceptance onboarding uses active inventory and saved per-site switches")
    func reacceptanceOnboardingUsesActiveInventoryAndSavedSwitches() throws {
        let dir = try Self.makeTempDir("inventory")
        defer { try? FileManager.default.removeItem(at: dir) }

        let catalog = try Self.makeTwoSiteCatalog()
        let controller = UnpolarAppComposition.makeAgreementController(
            catalog: catalog, selectedLanguage: .english, appGroupOverride: dir
        )
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        controller.finishOnboarding()

        let settings = UnpolarAppComposition.makeSiteSettingsController(
            currentDocuments: R1LegalBundle.currentDocumentSet(),
            catalog: catalog,
            modelReadinessProvider: { .ready },
            appGroupOverride: dir
        )
        settings.pastedDocumentInput = #"""
            {"format":1,"name":"Custom News","matches":["https://news.example/*"],"items":[{"container":"article.post","text":[".headline"]}]}
            """#
        settings.validatePastedDocument()
        settings.confirmPendingImport()

        let alphaId = try UnpolarAppComposition.SiteIdentifier("alpha")
        let betaId = try UnpolarAppComposition.SiteIdentifier("beta")
        let alphaRow = try #require(settings.snapshot.sites.first(where: { $0.siteId == alphaId }))
        settings.requestRemoveSite(alphaRow)
        settings.confirmRemoveSite()
        settings.setSiteFiltering(siteId: betaId, enabled: false)
        settings.setGlobalFiltering(enabled: false)

        #expect(controller.withdrawAgreement())
        controller.hasTickedAcceptance = true
        controller.acceptAgreement()
        #expect(!controller.onboardingSites.contains(where: { $0.siteId == alphaId }))
        let betaRow = try #require(controller.onboardingSites.first(where: { $0.siteId == betaId }))
        #expect(!betaRow.enabled)
        let importedRow = try #require(controller.onboardingSites.first(where: { $0.isImported }))
        #expect(importedRow.name == "Custom News" && importedRow.reads.contains("article.post"))
        #expect(
            importedRow.reads.contains(".headline")
                && controller.enabledOnboardingSiteNames == ["Custom News"])
    }
    private static let sender = NativeBridgeSenderContext(
        originSignal: .unavailableOnSafariNativeBoundary, declaredOrigin: nil, profileIdentifier: nil
    )

    private static func makeTempDir(_ suffix: String) throws -> URL {
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-041-ios-\(suffix)-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private static func makeTwoSiteCatalog() throws -> UnpolarAppComposition.Catalog {
        try UnpolarAppComposition.Catalog(sites: [
            try UnpolarAppComposition.CatalogEntry(
                siteId: try UnpolarAppComposition.SiteIdentifier("alpha"),
                name: "Alpha",
                matches: [
                    try UnpolarAppComposition.CatalogMatch(
                        pattern: "https://alpha.example/*",
                        registrableDomain: try UnpolarAppComposition.Domain("alpha.example"),
                        canonicalDomain: try UnpolarAppComposition.Domain("alpha.example")
                    )
                ],
                reads: ["post text"]
            ),
            try UnpolarAppComposition.CatalogEntry(
                siteId: try UnpolarAppComposition.SiteIdentifier("beta"),
                name: "Beta",
                matches: [
                    try UnpolarAppComposition.CatalogMatch(
                        pattern: "https://beta.example/*",
                        registrableDomain: try UnpolarAppComposition.Domain("beta.example"),
                        canonicalDomain: try UnpolarAppComposition.Domain("beta.example")
                    )
                ],
                reads: ["post captions"]
            ),
        ])
    }

    private static func statusReq(_ id: String, siteIds: [String] = ["alpha", "beta"]) -> [String: Any] {
        [
            "schemaVersion": "1.0.0",
            "requiredCapabilities": [],
            "requestId": id,
            "type": "GetSiteStatus",
            "safariAccess": siteIds.map { ["siteId": $0, "access": "granted"] },
            "pluginHealth": siteIds.map { ["siteId": $0, "health": ["kind": "ok"]] },
        ]
    }

    private static func itemBatchReq(
        _ id: String,
        consentRevision: Int64,
        preferencesRevision: Int64 = 0,
        filterRevision: Int64 = 0
    ) -> [String: Any] {
        [
            "schemaVersion": "1.0.0", "requiredCapabilities": [],
            "requestId": id, "type": "ItemBatch",
            "token": ["instanceId": "bg-041", "counter": 1],
            "siteId": "alpha", "domain": "alpha.example",
            "expectedEffectiveRevision": [
                "preferencesRevision": preferencesRevision, "consentRevision": consentRevision,
                "filterRevision": filterRevision, "decisionSettingsRevision": 0,
                "modelGeneration": 0, "importedSiteRevision": 0,
            ],
            "window": [
                "token": ["instanceId": "bg-041", "counter": 1],
                "sequence": 1, "visible": ["s-1"], "below": [],
            ],
            "items": [
                [
                    "itemId": "post-1", "sightingId": "s-1", "contentRevision": 1,
                    "domBindingId": "dom-1", "remainingMs": 4500, "isVisible": true,
                    "item": [
                        "stateText": "Synthetic post text",
                        "itemDigest": String(repeating: "a", count: 64),
                        "contextRevision": 1, "normalizationRevision": 1,
                    ],
                ]
            ],
        ]
    }

    private static func siteKind(in sites: [[String: Any]], siteId: String) -> String? {
        (sites.first { $0["siteId"] as? String == siteId }?["status"] as? [String: Any])?["kind"] as? String
    }

    private static func seedBetaFilter(in stores: UnpolarR1Stores) throws {
        let savedFilter = try UnpolarAppComposition.FilterRecord(
            filterRevision: 1,
            filters: [
                try UnpolarAppComposition.DomainFilter(
                    filterId: try UnpolarAppComposition.FilterIdentifier("flt-beta"),
                    domain: try UnpolarAppComposition.Domain("beta.example"),
                    active: true,
                    questionIds: [try UnpolarAppComposition.QuestionIdentifier("q-1")]
                )
            ]
        )
        _ = try stores.filterSettings.filterRevision.write(
            savedFilter, expectedRevision: 0, role: .containingApp
        ).get()
    }

    private static func assertSummaryClauses(_ verified: R1LegalDocumentBundle) throws {
        let enSummary = try #require(verified.document(language: .english, kind: .summary))
            .bodyMarkdown.lowercased()
        #expect(
            enSummary.contains(
                "every supported site, including one an update adds, is on until you turn it off"))
        #expect(enSummary.contains("a site turned off stays off"))
        #expect(enSummary.contains("political views"))
        #expect(enSummary.contains("probabilities that can be wrong"))

        let plSummary = try #require(verified.document(language: .polish, kind: .summary))
            .bodyMarkdown.lowercased()
        #expect(
            plSummary.contains("każda obsługiwana strona, w tym dodana przez aktualizację, jest włączona"))
        #expect(plSummary.contains("wyłączona strona pozostaje wyłączona"))
        #expect(plSummary.contains("poglądy polityczne"))
        #expect(plSummary.contains("prawdopodobieństwa, które mogą być błędne"))
    }

    private static func assertAllDocumentsComplyWithB10(_ documents: [R1LoadedLegalDocument]) {
        for doc in documents {
            let violations = validateDocumentR1Compliance(
                body: doc.bodyMarkdown,
                language: doc.descriptor.language,
                kind: doc.descriptor.kind
            )
            #expect(
                violations.isEmpty,
                "B10 violations in \(doc.descriptor.documentId): \(violations.joined(separator: "; "))"
            )
        }

        // Seeded deviations: contradictory iCloud, Premium, telemetry, or collection claims must fail.
        let enPrivacy = documents.first { $0.descriptor.documentId == "en-privacy-policy" }!.bodyMarkdown
        let plPrivacy = documents.first { $0.descriptor.documentId == "pl-privacy-policy" }!.bodyMarkdown
        for contradiction in [
            "Enable iCloud sync in Settings.",
            "Subscribe to Premium for extra features.",
            "Anonymous telemetry helps improve quality.",
            "We collect your posts for analytics.",
        ] {
            #expect(
                !validateDocumentR1Compliance(
                    body: enPrivacy + "\n" + contradiction,
                    language: .english,
                    kind: .privacyPolicy
                ).isEmpty,
                "Seeded EN contradiction must be rejected: \(contradiction)"
            )
        }
        for contradiction in [
            "Włącz synchronizację iCloud w Ustawieniach.",
            "Subskrypcja Premium odblokowuje dodatkowe funkcje.",
            "Anonimowa telemetria pomaga rozwijać aplikację.",
            "Zbieramy Twoje wpisy do analizy.",
        ] {
            #expect(
                !validateDocumentR1Compliance(
                    body: plPrivacy + "\n" + contradiction,
                    language: .polish,
                    kind: .privacyPolicy
                ).isEmpty,
                "Seeded PL contradiction must be rejected: \(contradiction)"
            )
        }
    }

    private static func validateDocumentR1Compliance(
        body: String,
        language: R1LegalLanguage,
        kind: R1LegalDocumentKind
    ) -> [String] {
        var violations: [String] = []
        let lower = body.lowercased()
        if !body.contains("Maciej Bajor") || !body.contains("maciekbajor@gmail.com") {
            violations.append("missing owner legal identity")
        }
        let forbiddenTokens = [
            "anonym", "anonim", "premium", "ok sample", "redaction", "personal model",
            "model import", "rollback", "cloudkit", "storekit", "export",
            "enable icloud sync", "włącz synchronizację icloud",
            "subscribe to", "subskrypcja ", "anonymous telemetry", "anonimowa telemetria",
            "we collect your", "zbieramy twoje",
        ]
        violations.append(
            contentsOf: forbiddenTokens.filter { lower.contains($0) }.map { "forbidden '\($0)'" })
        violations.append(
            contentsOf: validateRequiredLanguageClauses(
                body: body, lower: lower, language: language, kind: kind))
        return violations
    }

    private static func validateRequiredLanguageClauses(
        body: String,
        lower: String,
        language: R1LegalLanguage,
        kind: R1LegalDocumentKind
    ) -> [String] {
        let requiredBody = language == .english ? ["Poland"] : ["Polska"]
        var requiredLower =
            language == .english
            ? [
                "this r1 release collects no user data",
                "no paid features, account, or subscription",
                "never sync", "icloud",
            ]
            : [
                "to wydanie r1 nie zbiera żadnych danych użytkownika",
                "nie ma płatnych funkcji, konta ani subskrypcji",
                "nigdy nie synchronizuj", "icloud",
            ]
        if kind == .privacyPolicy {
            requiredLower.append(
                contentsOf: language == .english
                    ? ["sites, filters, and every other setting stay on the device"]
                    : ["strony, filtry i wszystkie pozostałe ustawienia pozostają na urządzeniu"]
            )
        }
        let missingBody = requiredBody.filter { !body.contains($0) }.map { "missing '\($0)'" }
        let missingLower = requiredLower.filter { !lower.contains($0) }.map { "missing '\($0)'" }
        return missingBody + missingLower
    }
}
