import FilterSettingsAdapters
import FilterSettingsComposition
import FilterSettingsDomain
import Foundation
import PropertyBased
import SharedContracts
import Testing

private enum ImportedSitesTestFixtures {
    static func repoRoot() -> URL {
        URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
    }

    static func loadBundledPSL() throws -> PublicSuffixList {
        let pslURL = repoRoot().appendingPathComponent("shared/contracts/sites/public_suffix_list.dat")
        let text = try String(contentsOf: pslURL, encoding: .utf8)
        return PublicSuffixList(pslText: text)
    }

    static func makeBundledCatalog() throws -> SiteCatalog {
        let xMatches = [
            try SiteCatalogMatch(
                pattern: "https://x.com/*",
                registrableDomain: try RegistrableDomain("x.com"),
                canonicalDomain: try RegistrableDomain("x.com")
            ),
            try SiteCatalogMatch(
                pattern: "https://twitter.com/*",
                registrableDomain: try RegistrableDomain("twitter.com"),
                canonicalDomain: try RegistrableDomain("x.com")
            ),
        ]
        let igMatches = [
            try SiteCatalogMatch(
                pattern: "https://www.instagram.com/*",
                registrableDomain: try RegistrableDomain("instagram.com"),
                canonicalDomain: try RegistrableDomain("instagram.com")
            )
        ]
        return try SiteCatalog(sites: [
            try SiteCatalogEntry(siteId: try SiteId("x"), name: "X", matches: xMatches, reads: ["posts"]),
            try SiteCatalogEntry(
                siteId: try SiteId("instagram"), name: "Instagram", matches: igMatches, reads: ["posts"]),
        ])
    }

    static func makeValidDocumentBytes(name: String, host: String) -> [UInt8] {
        let json =
            #"{"format":1,"name":"\#(name)","matches":["https://\#(host)/*"],"#
            + #""items":[{"container":"article.post","text":["p.body"]}]}"#
        return Array(json.utf8)
    }

    static func makeSeededFilter(
        id: String,
        domain: String,
        questionId: String
    ) throws -> FilterRevisionRecord {
        try FilterRevisionRecord(
            filterRevision: 1,
            filters: [
                try StoredDomainFilter(
                    filterId: try FilterId(id),
                    domain: try RegistrableDomain(domain),
                    active: true,
                    questionIds: [try QuestionId(questionId)]
                )
            ]
        )
    }

    static func latestDiskText(in dir: URL) throws -> String {
        let sensitiveDir = dir.appendingPathComponent("Sensitive", isDirectory: true)
        let files = try FileManager.default.contentsOfDirectory(
            at: sensitiveDir, includingPropertiesForKeys: nil)
        let stem = String(FilterSettingsStoreSchema.importedSitesFileName.dropLast(5))
        let latestSlot = try #require(
            files.filter { $0.lastPathComponent.hasPrefix(stem) }
                .max { $0.lastPathComponent < $1.lastPathComponent }
        )
        return try String(contentsOf: latestSlot, encoding: .utf8)
    }
}

/// @task-080a @entry-filter-settings-20261230-02
@Suite("080a SiteDocument conformance and PSL @task-080a @REQ-IMPORTED-SITES @REQ-SITE-CHOICE")
struct SiteDocumentAndImportedSitesTests {
    @Test("PSL parser matches official Mozilla test_psl.txt vectors @task-080a @REQ-IMPORTED-SITES")
    func pslMatchesOfficialMozillaTestVectors() throws {
        let psl = try ImportedSitesTestFixtures.loadBundledPSL()
        let testURL = ImportedSitesTestFixtures.repoRoot()
            .appendingPathComponent("shared/contracts/sites/test_psl.txt")
        let raw = try String(contentsOf: testURL, encoding: .utf8)
        var checked = 0
        for line in raw.split(separator: "\n", omittingEmptySubsequences: false) {
            let trimmed = line.trimmingCharacters(in: .whitespacesAndNewlines)
            if trimmed.isEmpty || trimmed.hasPrefix("//") { continue }
            guard trimmed.hasPrefix("checkPublicSuffix("), trimmed.hasSuffix(");") else { continue }
            let inner = String(trimmed.dropFirst("checkPublicSuffix(".count).dropLast(2))
            let parts = inner.split(separator: ",", maxSplits: 1).map {
                $0.trimmingCharacters(in: .whitespaces)
            }
            guard parts.count == 2 else { continue }
            let inputStr = Self.parseTestPSLArg(parts[0])
            let expectedStr = Self.parseTestPSLArg(parts[1])
            let actual = inputStr.flatMap { psl.registrableDomainString(for: $0) }
            #expect(actual == expectedStr, "PSL mismatch for input \(String(describing: inputStr))")
            checked += 1
        }
        #expect(checked >= 75)
    }

    private static func parseTestPSLArg(_ raw: String) -> String? {
        if raw == "null" { return nil }
        if raw.hasPrefix("'"), raw.hasSuffix("'") { return String(raw.dropFirst().dropLast()) }
        return raw
    }

    @Test("B1: Pinned @unpolar/sites conformance valid and 72 refusals match @task-080a @REQ-IMPORTED-SITES")
    func conformanceFixturesPassExactly() throws {
        let psl = try ImportedSitesTestFixtures.loadBundledPSL()
        let confDir = ImportedSitesTestFixtures.repoRoot()
            .appendingPathComponent("node_modules/@unpolar/sites/packages/contract/conformance")
        let validBytes = Array(try Data(contentsOf: confDir.appendingPathComponent("valid.example.json")))
        let imported = try SiteDocumentValidator.validate(
            utf8Bytes: validBytes,
            psl: psl,
            nfcNormalize: { $0.precomposedStringWithCanonicalMapping }
        )
        #expect(imported.document.format == 1)
        #expect(imported.siteId.isImported)
        #expect(imported.siteId.rawValue == "imported-\(imported.digest.rawValue)")

        let refusalsData = try Data(contentsOf: confDir.appendingPathComponent("refusals.json"))
        let rootObj = try #require(JSONSerialization.jsonObject(with: refusalsData) as? [String: Any])
        let refusals = try #require(rootObj["refusals"] as? [[String: Any]])
        #expect(refusals.count >= 70)

        for entry in refusals {
            try verifyRefusalFixture(entry, psl: psl)
        }
    }

    private func verifyRefusalFixture(_ entry: [String: Any], psl: PublicSuffixList) throws {
        let caseId = try #require(entry["id"] as? String)
        let expectedField = try #require(entry["expectedField"] as? String)
        let expectedLimit = try #require(entry["expectedLimit"] as? String)
        let inputBytes: [UInt8]
        if let rawText = entry["raw"] as? String {
            inputBytes = Array(rawText.utf8)
        } else if let rawNums = entry["rawBytes"] as? [Int] {
            inputBytes = rawNums.map { UInt8($0 & 0xff) }
        } else if let docObj = entry["document"] {
            inputBytes = Array(try JSONSerialization.data(withJSONObject: docObj, options: []))
        } else {
            Issue.record("Unknown refusal fixture shape for \(caseId)")
            return
        }
        do {
            _ = try SiteDocumentValidator.validate(
                utf8Bytes: inputBytes,
                psl: psl,
                nfcNormalize: { $0.precomposedStringWithCanonicalMapping }
            )
            Issue.record("Expected refusal for \(caseId) (\(expectedField) / \(expectedLimit))")
        } catch let err {
            let matches = err.field == expectedField && err.limit.rawValue == expectedLimit
            #expect(
                matches,
                "Fixture \(caseId): got (\(err.field), \(err.limit.rawValue)) != (\(expectedField), \(expectedLimit))"
            )
        }
    }

    @Test("B2: One active adapter per domain refuses collisions @task-080a @REQ-IMPORTED-SITES")
    func domainCollisionRefusedAgainstActiveBundledAndSavedImport() throws {
        let psl = try ImportedSitesTestFixtures.loadBundledPSL()
        let catalog = try ImportedSitesTestFixtures.makeBundledCatalog()

        for host in ["x.com", "mobile.x.com", "twitter.com"] {
            let bytes = ImportedSitesTestFixtures.makeValidDocumentBytes(name: "Custom X", host: host)
            do {
                _ = try SiteDocumentValidator.validateForImport(
                    utf8Bytes: bytes, psl: psl, catalog: catalog, importedSites: nil)
                Issue.record("Expected collision refusal for \(host)")
            } catch let err {
                #expect(err.limit == .matchesDomainCollision)
                #expect(err.collidingSiteName == "X")
            }
        }

        let firstBytes = ImportedSitesTestFixtures.makeValidDocumentBytes(
            name: "Forum One", host: "forum.example.com")
        let first = try SiteDocumentValidator.validateForImport(
            utf8Bytes: firstBytes, psl: psl, catalog: catalog, importedSites: nil)
        let saved = try ImportedSiteRevisionRecord(
            importedSiteRevision: 1,
            documents: [ImportedSiteRecord(imported: first)],
            removedBundledSiteIds: []
        )
        let secondBytes = ImportedSitesTestFixtures.makeValidDocumentBytes(
            name: "Forum Two", host: "m.example.com")
        do {
            _ = try SiteDocumentValidator.validateForImport(
                utf8Bytes: secondBytes, psl: psl, catalog: catalog, importedSites: saved)
            Issue.record("Expected collision refusal against saved import on example.com")
        } catch let err {
            #expect(err.limit == .matchesDomainCollision)
            #expect(err.collidingDomain == (try RegistrableDomain("example.com")))
            #expect(err.collidingSiteName == "Forum One")
        }
    }

    @Test("B3: 33rd imported document refused naming limit 32 @task-080a @REQ-IMPORTED-SITES")
    func max32ImportedDocumentsEnforced() throws {
        let psl = try ImportedSitesTestFixtures.loadBundledPSL()
        let catalog = try ImportedSitesTestFixtures.makeBundledCatalog()
        var current: ImportedSiteRevisionRecord?
        for idx in 1...32 {
            let bytes = ImportedSitesTestFixtures.makeValidDocumentBytes(
                name: "Site \(idx)", host: "site\(idx).example\(idx).com")
            let imported = try SiteDocumentValidator.validateForImport(
                utf8Bytes: bytes, psl: psl, catalog: catalog, importedSites: current)
            let rev = current?.importedSiteRevision ?? 0
            let outcome = ImportedSiteTransition.apply(
                command: .importConfirmed(imported, expectedRevision: rev),
                current: current,
                catalog: catalog
            )
            guard case .updated(let next, _) = outcome else {
                Issue.record("Expected import #\(idx) to commit")
                return
            }
            current = next
        }
        #expect(current?.documents.count == 32)
        let bytes33 = ImportedSitesTestFixtures.makeValidDocumentBytes(
            name: "Site 33", host: "site33.example33.com")
        let imported33 = try SiteDocumentValidator.validateForImport(
            utf8Bytes: bytes33, psl: psl, catalog: catalog, importedSites: current)
        let outcome33 = ImportedSiteTransition.apply(
            command: .importConfirmed(imported33, expectedRevision: 32),
            current: current,
            catalog: catalog
        )
        #expect(outcome33 == .rejected(.maxDocumentsReached(limit: 32)))
        #expect(current?.documents.count == 32)
    }
}

/// @task-080a @entry-filter-settings-20261230-02
@Suite(
    "080a ImportedSites tombstones and RestoreDefaultSites @task-080a @REQ-IMPORTED-SITES @REQ-SITE-CHOICE")
struct ImportedSitesAuthorityTests {
    @Test("B4 & B5: Idempotent import, removal wipes disk, filters intact @task-080a @REQ-IMPORTED-SITES")
    func idempotentReimportStartsOnAndRemovalPreservesFilters() throws {
        let psl = try ImportedSitesTestFixtures.loadBundledPSL()
        let catalog = try ImportedSitesTestFixtures.makeBundledCatalog()
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-080a-\(UUID().uuidString)", isDirectory: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores(
            locationProvider: { .available(dir) }, psl: psl)
        let authority = stores.preferencesAuthority(catalog: catalog)
        let seededFilter = try ImportedSitesTestFixtures.makeSeededFilter(
            id: "flt-example", domain: "example.com", questionId: "q-1")
        _ = try stores.filterRevision.write(seededFilter, expectedRevision: 0, role: .containingApp).get()

        let bytesV1 = ImportedSitesTestFixtures.makeValidDocumentBytes(
            name: "Example Forum", host: "forum.example.com")
        let importedV1 = try SiteDocumentValidator.validateForImport(
            utf8Bytes: bytesV1, psl: psl, catalog: catalog, importedSites: nil)
        #expect(
            authority.apply(.importConfirmed(importedV1, expectedRevision: 0), role: .containingApp)
                == .committed(revision: 1, changed: true))
        #expect(
            authority.apply(.importConfirmed(importedV1, expectedRevision: 1), role: .containingApp)
                == .committed(revision: 1, changed: false))

        let status = try authority.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready,
            safariAccess: [SiteSafariAccess(siteId: importedV1.siteId, access: .granted)]
        )
        let entry = try #require(status.snapshot.sites.first { $0.siteId == importedV1.siteId })
        #expect(status.effectiveRevision.importedSiteRevision == 1 && entry.status == .active)
        #expect(entry.activeQuestions == 1)

        #expect(
            authority.apply(.removeImportedSite(importedV1.siteId, expectedRevision: 1), role: .containingApp)
                == .committed(revision: 2, changed: true))
        let diskText = try ImportedSitesTestFixtures.latestDiskText(in: dir)
        #expect(!diskText.contains("Example Forum") && !diskText.contains("forum.example.com"))
        #expect(try stores.filterRevision.read().get() == .present(seededFilter))

        let bytesV2 = ImportedSitesTestFixtures.makeValidDocumentBytes(
            name: "Example Forum 2", host: "forum.example.com")
        let importedV2 = try SiteDocumentValidator.validateForImport(
            utf8Bytes: bytesV2,
            psl: psl,
            catalog: catalog,
            importedSites: try authority.readImportedSites().get().recordOrNil
        )
        #expect(importedV2.siteId != importedV1.siteId)
        #expect(
            authority.apply(.importConfirmed(importedV2, expectedRevision: 2), role: .containingApp)
                == .committed(revision: 3, changed: true))
    }

    @Test(
        "B6: RemoveBundledSite frees domain and RestoreDefaultSites swaps collisions @task-080a @REQ-IMPORTED-SITES"
    )
    func removeBundledReplaceAndRestoreDefaults() throws {
        let psl = try ImportedSitesTestFixtures.loadBundledPSL()
        let catalog = try ImportedSitesTestFixtures.makeBundledCatalog()
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-080a-b6-\(UUID().uuidString)", isDirectory: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores(
            locationProvider: { .available(dir) }, psl: psl)
        let authority = stores.preferencesAuthority(catalog: catalog)
        let xId = try SiteId("x")
        let xFilter = try ImportedSitesTestFixtures.makeSeededFilter(
            id: "flt-x", domain: "x.com", questionId: "qx-1")
        _ = try stores.filterRevision.write(xFilter, expectedRevision: 0, role: .containingApp).get()

        #expect(
            authority.apply(
                .setSiteFiltering(siteId: xId, enabled: false, expectedRevision: 0), role: .containingApp)
                == .committed(revision: 1, changed: true))
        #expect(
            authority.apply(.removeBundledSite(xId, expectedRevision: 0), role: .containingApp)
                == .committed(revision: 1, changed: true))

        let afterRemove = try authority.evaluateSiteStatus(
            consentStatus: .current, consentRevision: 1, modelReadiness: .ready)
        #expect(!afterRemove.snapshot.sites.contains { $0.siteId == xId })
        #expect(try stores.filterRevision.read().get() == .present(xFilter))

        let customX = try commitImported(
            name: "Custom X", host: "x.com", expectedRev: 1, authority: authority, psl: psl)
        let exampleSite = try commitImported(
            name: "Example Forum", host: "forum.example.com", expectedRev: 2, authority: authority, psl: psl)
        let preview = authority.previewRestoreDefaults()
        #expect(preview.restoredBundledSiteIds == [xId])
        #expect(preview.collidingImports.map(\.name) == ["Custom X"])
        #expect(preview.preservedImports.map(\.name) == ["Example Forum"])

        #expect(
            authority.apply(.restoreDefaultSites(expectedRevision: 3), role: .containingApp)
                == .committed(revision: 4, changed: true))
        let afterRestore = try authority.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready,
            safariAccess: [
                SiteSafariAccess(siteId: xId, access: .granted),
                SiteSafariAccess(siteId: exampleSite.siteId, access: .granted),
            ]
        )
        let restoredX = try #require(afterRestore.snapshot.sites.first { $0.siteId == xId })
        #expect(restoredX.status == .active && restoredX.activeQuestions == 1)
        #expect(!afterRestore.snapshot.sites.contains { $0.siteId == customX.siteId })
        #expect(afterRestore.snapshot.sites.contains { $0.siteId == exampleSite.siteId })
        #expect(try stores.filterRevision.read().get() == .present(xFilter))
    }

    private func commitImported(
        name: String,
        host: String,
        expectedRev: Int64,
        authority: PreferencesStateAuthority,
        psl: PublicSuffixList
    ) throws -> ImportedSite {
        let imported = try SiteDocumentValidator.validateForImport(
            utf8Bytes: ImportedSitesTestFixtures.makeValidDocumentBytes(name: name, host: host),
            psl: psl,
            catalog: authority.catalog,
            importedSites: try authority.readImportedSites().get().recordOrNil
        )
        #expect(
            authority.apply(.importConfirmed(imported, expectedRevision: expectedRev), role: .containingApp)
                == .committed(revision: expectedRev + 1, changed: true))
        return imported
    }

    @Test(
        "Unsupported future format wins over Paused; app update suppresses collisions @task-080a @REQ-IMPORTED-SITES"
    )
    func unsupportedFormatAndAppUpdateSuppression() throws {
        let psl = try ImportedSitesTestFixtures.loadBundledPSL()
        let catalog = try ImportedSitesTestFixtures.makeBundledCatalog()
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-080a-unsup-\(UUID().uuidString)", isDirectory: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let futureDigest = try seedUnsupportedAndCollidingFile(in: dir)
        let stores = FilterSettingsStoreComposition.makeStores(
            locationProvider: { .available(dir) }, psl: psl)
        let authority = stores.preferencesAuthority(catalog: catalog)
        let status = try authority.evaluateSiteStatus(
            consentStatus: .missing,
            consentRevision: 0,
            modelReadiness: .needsPreparation
        )
        #expect(!status.snapshot.sites.contains { $0.siteId.rawValue == "x" })
        #expect(status.snapshot.sites.contains { $0.siteId.rawValue == "instagram" })
        let futureEntry = try #require(
            status.snapshot.sites.first { $0.siteId.rawValue == "imported-\(futureDigest)" })
        #expect(futureEntry.status == .unsupported(format: 2))
        #expect(futureEntry.status.precedenceRank < SiteStatus.paused(.agreementMissing).precedenceRank)

        let reset = try stores.importedSites.resetAtomically(role: .containingApp).get()
        #expect(
            reset.importedSiteRevision == 6 && reset.documents.isEmpty && reset.removedBundledSiteIds.isEmpty)
    }

    private func seedUnsupportedAndCollidingFile(in dir: URL) throws -> String {
        let xBytes = ImportedSitesTestFixtures.makeValidDocumentBytes(name: "User X", host: "x.com")
        let xString = try #require(String(bytes: xBytes, encoding: .utf8))
        let xDigest = PureSHA256.digestHex(xBytes)
        let futureJson =
            #"{"format":2,"name":"Future Site","matches":["https://future.example.com/*"],"items":[]}"#
        let futureDigest = PureSHA256.digestHex(Array(futureJson.utf8))
        let persistedJson = """
            {
              "schemaVersion": 1,
              "importedSiteRevision": 5,
              "removedBundledSiteIds": [],
              "documents": [
                {
                  "digest": "\(xDigest)",
                  "format": 1,
                  "name": "User X",
                  "matches": ["https://x.com/*"],
                  "registrableDomains": ["x.com"],
                  "rawDocumentJson": \(PureJSON.encodeCanonicalString(.string(xString)))
                },
                {
                  "digest": "\(futureDigest)",
                  "format": 2,
                  "name": "Future Site",
                  "matches": ["https://future.example.com/*"],
                  "registrableDomains": ["example.com"],
                  "rawDocumentJson": \(PureJSON.encodeCanonicalString(.string(futureJson)))
                }
              ]
            }
            """
        let sensitiveDir = dir.appendingPathComponent("Sensitive", isDirectory: true)
        try FileManager.default.createDirectory(at: sensitiveDir, withIntermediateDirectories: true)
        try Data(persistedJson.utf8).write(
            to: sensitiveDir.appendingPathComponent(FilterSettingsStoreSchema.importedSitesFileName),
            options: .atomic
        )
        return futureDigest
    }

    @Test(
        "A2: Public SiteId rejects imported- prefix and extension cannot mutate @task-080a @REQ-IMPORTED-SITES"
    )
    func importedSiteIdNamespaceProtected() throws {
        let fakeDigest = String(repeating: "a", count: 64)
        #expect(throws: ContractDecodeError.self) {
            _ = try SiteId("imported-\(fakeDigest)")
        }
        let catalog = try ImportedSitesTestFixtures.makeBundledCatalog()
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-080a-role-\(UUID().uuidString)", isDirectory: true)
        defer { try? FileManager.default.removeItem(at: dir) }
        let stores = FilterSettingsStoreComposition.makeStores(locationProvider: { .available(dir) })
        let authority = stores.preferencesAuthority(catalog: catalog)
        #expect(
            authority.apply(.removeBundledSite(try SiteId("x"), expectedRevision: 0), role: .extensionHandler)
                == .forbiddenRole
        )
    }
}

@Suite("080a ImportedSites regressions @task-080a @REQ-IMPORTED-SITES @REQ-SITE-CHOICE")
struct ImportedSitesRegressionTests {
    @Test("NFC reload, PSL domains, and re-import orphaned Off recovery @task-080a @REQ-IMPORTED-SITES")
    func nfcReloadAndOrphanedOffRecovery() throws {
        let psl = try ImportedSitesTestFixtures.loadBundledPSL()
        let catalog = try ImportedSitesTestFixtures.makeBundledCatalog()
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-080a-reg1-\(UUID().uuidString)", isDirectory: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores(
            locationProvider: { .available(dir) }, psl: psl)
        let authority = stores.preferencesAuthority(catalog: catalog)
        let decomposedBytes = ImportedSitesTestFixtures.makeValidDocumentBytes(
            name: "Cafe\u{0302} UK", host: "forum.example.co.uk")
        let imported = try SiteDocumentValidator.validateForImport(
            utf8Bytes: decomposedBytes,
            psl: psl,
            catalog: catalog,
            importedSites: nil,
            nfcNormalize: { $0.precomposedStringWithCanonicalMapping }
        )
        #expect(
            authority.apply(.importConfirmed(imported, expectedRevision: 0), role: .containingApp)
                == .committed(revision: 1, changed: true))
        let reloaded = try #require(try stores.importedSites.read().get().recordOrNil)
        let firstDoc = try #require(reloaded.documents.first)
        let wireEntry = try firstDoc.toWireEntry()
        #expect(wireEntry.name == "Caf\u{00ea} UK")
        #expect(wireEntry.domains == [try RegistrableDomain("example.co.uk")])

        #expect(
            authority.apply(
                .setSiteFiltering(siteId: imported.siteId, enabled: false, expectedRevision: 0),
                role: .containingApp) == .committed(revision: 1, changed: true))
        #expect(
            authority.apply(.importConfirmed(imported, expectedRevision: 1), role: .containingApp)
                == .committed(revision: 1, changed: false))
        let after = try authority.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready,
            safariAccess: [SiteSafariAccess(siteId: imported.siteId, access: .granted)]
        )
        let entry = try #require(after.snapshot.sites.first { $0.siteId == imported.siteId })
        #expect(entry.status == .active)
    }

    @Test("RestoreDefaultSites preserves untouched bundled Off choice @task-080a @REQ-SITE-CHOICE")
    func restoreDefaultsPreservesUntouchedBundledOff() throws {
        let psl = try ImportedSitesTestFixtures.loadBundledPSL()
        let catalog = try ImportedSitesTestFixtures.makeBundledCatalog()
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("unpolar-080a-reg2-\(UUID().uuidString)", isDirectory: true)
        defer { try? FileManager.default.removeItem(at: dir) }

        let stores = FilterSettingsStoreComposition.makeStores(
            locationProvider: { .available(dir) }, psl: psl)
        let authority = stores.preferencesAuthority(catalog: catalog)
        let xId = try SiteId("x")
        let igId = try SiteId("instagram")

        #expect(
            authority.apply(
                .setSiteFiltering(siteId: igId, enabled: false, expectedRevision: 0),
                role: .containingApp) == .committed(revision: 1, changed: true))
        #expect(
            authority.apply(.removeBundledSite(xId, expectedRevision: 0), role: .containingApp)
                == .committed(revision: 1, changed: true))
        #expect(
            authority.apply(.restoreDefaultSites(expectedRevision: 1), role: .containingApp)
                == .committed(revision: 2, changed: true))
        let after = try authority.evaluateSiteStatus(
            consentStatus: .current,
            consentRevision: 1,
            modelReadiness: .ready,
            safariAccess: [
                SiteSafariAccess(siteId: xId, access: .granted),
                SiteSafariAccess(siteId: igId, access: .granted),
            ]
        )
        let xStatus = try #require(after.snapshot.sites.first { $0.siteId == xId })
        let igStatus = try #require(after.snapshot.sites.first { $0.siteId == igId })
        #expect(xStatus.status == .active)
        #expect(igStatus.status == .off)
    }
}

extension FilterSettingsReadResult {
    fileprivate var recordOrNil: Record? {
        if case .present(let record) = self { return record }
        return nil
    }
}
