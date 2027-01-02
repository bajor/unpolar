import ConsentComposition
import FilterSettingsComposition
import Foundation
import SharedContracts

extension AppSiteSettingsController {
    /// Validates pasted JSON strictly in memory without writing to storage (`081-bdd` B1, B2).
    public func validatePastedDocument() {
        let currentRecord: FilterSettingsStoreComposition.ImportedSitesRecord?
        switch source.preferencesAuthority.readImportedSites() {
        case .success(.absent):
            currentRecord = nil
        case .success(.present(let record)):
            currentRecord = record
        case .failure:
            pendingImport = nil
            importRefusal = .storageError
            return
        }
        guard let psl = source.psl else {
            pendingImport = nil
            importRefusal = .storageError
            return
        }
        do {
            let validated = try FilterSettingsStoreComposition.DocumentValidator.validateForImport(
                utf8Bytes: Array(pastedDocumentInput.utf8),
                psl: psl,
                catalog: source.preferencesAuthority.catalog,
                importedSites: currentRecord,
                nfcNormalize: { $0.precomposedStringWithCanonicalMapping }
            )
            let existingDocs = currentRecord?.documents ?? []
            let isIdempotentSame = existingDocs.contains {
                $0.digest == validated.digest && $0.rawDocumentJson == validated.rawDocumentJson
            }
            let maxSites = FilterSettingsStoreComposition.Schema.maxImportedSites
            if !isIdempotentSame && existingDocs.count >= maxSites {
                pendingImport = nil
                importRefusal = .maxDocumentsReached(limit: maxSites)
                return
            }
            importRefusal = nil
            pendingImport = validated
        } catch let error {
            pendingImport = nil
            importRefusal = .validation(
                field: error.field,
                limit: error.limit.rawValue,
                message: error.message,
                collidingDomain: error.collidingDomain?.rawValue,
                collidingSiteName: error.collidingSiteName
            )
        }
    }

    /// Commits the previewed imported site document as On (`081-bdd` B1, B3, B8).
    public func confirmPendingImport() {
        guard let pending = pendingImport else { return }
        let auth = source.consentAuthority.currentAuthorization()
        guard case .authorized = auth else {
            refresh(syncDraftInputs: false)
            importRefusal = auth.filteringConflictReason == .storageError ? .storageError : .agreementMissing
            return
        }
        let outcome = source.preferencesAuthority.apply(
            .importConfirmed(pending, expectedRevision: snapshot.effectiveRevision.importedSiteRevision),
            role: FilterSettingsStoreComposition.containingAppRole
        )
        switch outcome {
        case .committed:
            pastedDocumentInput = ""
            pendingImport = nil
            importRefusal = nil
            refresh(syncDraftInputs: false)
        case .rejected(let rejection, let currentRevision):
            pendingImport = nil
            importRefusal = AppSiteSettingsSnapshotBuilder.mapImportRejection(
                rejection,
                currentRevision: currentRevision
            )
            refresh(syncDraftInputs: false)
        case .forbiddenRole, .storageFailure:
            pendingImport = nil
            importRefusal = .storageError
            refresh(syncDraftInputs: false)
        }
    }

    public func cancelPendingImport() {
        pendingImport = nil
        importRefusal = nil
    }

    public func requestRemoveSite(_ site: AppSiteRowViewState) {
        pendingRemovalSite = site
    }

    public func cancelRemoveSite() {
        pendingRemovalSite = nil
    }

    /// Removes the selected bundled default or imported site while preserving domain filters (`081` B4, B9).
    public func confirmRemoveSite() {
        guard let site = pendingRemovalSite else { return }
        pendingRemovalSite = nil
        let expectedRev = snapshot.effectiveRevision.importedSiteRevision
        let command: FilterSettingsStoreComposition.ImportedSiteCmd =
            site.isImported
            ? .removeImportedSite(site.siteId, expectedRevision: expectedRev)
            : .removeBundledSite(site.siteId, expectedRevision: expectedRev)
        let outcome = source.preferencesAuthority.apply(
            command,
            role: FilterSettingsStoreComposition.containingAppRole
        )
        refresh(syncDraftInputs: false)
        preferencesAlert = AppSiteSettingsSnapshotBuilder.mapImportedCommandAlert(outcome)
    }

    /// Loads the confirmation preview naming every colliding imported document on default domains (`081` B10).
    public func prepareRestoreDefaults() {
        restoreDefaultsPreview = source.preferencesAuthority.previewRestoreDefaults()
    }

    public func cancelRestoreDefaults() {
        restoreDefaultsPreview = nil
    }

    /// Restores bundled defaults, clears tombstones, and replaces only colliding imports (`081` B10).
    public func confirmRestoreDefaults() {
        restoreDefaultsPreview = nil
        let outcome = source.preferencesAuthority.apply(
            .restoreDefaultSites(expectedRevision: snapshot.effectiveRevision.importedSiteRevision),
            role: FilterSettingsStoreComposition.containingAppRole
        )
        refresh(syncDraftInputs: false)
        preferencesAlert = AppSiteSettingsSnapshotBuilder.mapImportedCommandAlert(outcome)
    }

    /// Builds the localized EN/PL AI instructions prompt purely locally with zero user data (`081` B11).
    public func aiInstructionsPrompt(languageCode: String? = nil) -> String {
        UnpolarSettingsLocalization.aiInstructionsPrompt(
            urls: aiInstructionURLs,
            languageCode: languageCode
        )
    }

    public func markAIInstructionsCopied() {
        copiedAIInstructionsFeedback = true
    }

    public func resetAIInstructionsCopiedFeedback() {
        copiedAIInstructionsFeedback = false
    }
}

extension AppSiteSettingsSnapshotBuilder {
    static func mapImportRejection(
        _ error: FilterSettingsStoreComposition.ImportedSiteError,
        currentRevision: Int64
    ) -> AppSiteImportErrorKind {
        switch error {
        case .staleRevision:
            return .staleRevision(committedRevision: currentRevision)
        case .maxDocumentsReached(let limit):
            return .maxDocumentsReached(limit: limit)
        case .domainCollision(let domain, let existingSiteName):
            return .domainCollision(domain: domain.rawValue, existingSiteName: existingSiteName)
        case .unknownSite, .revisionOverflow:
            return .storageError
        }
    }

    static func mapImportedCommandAlert(
        _ result: FilterSettingsStoreComposition.ImportedSiteCmdResult
    ) -> AppSettingsConflictKind? {
        switch result {
        case .committed:
            return nil
        case .rejected(.staleRevision, let currentRevision):
            return .staleRevision(committedRevision: currentRevision)
        case .rejected(.unknownSite, _):
            return .unknownSite
        case .rejected, .forbiddenRole, .storageFailure:
            return .storageError
        }
    }
}

#if DEBUG
    enum UnpolarFixtureSettingsSupport {
        static let sandboxSubdirPrefix = "--unpolar-app-group-sandbox-subdir="

        static func resolveSandboxAppGroupOverride(arguments: [String]) -> URL? {
            guard let subdir = argumentValue(prefix: sandboxSubdirPrefix, in: arguments) else {
                return nil
            }
            let trimmed = subdir.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty, !trimmed.contains("/"), !trimmed.contains("..") else {
                return nil
            }
            return FileManager.default.temporaryDirectory
                .appendingPathComponent(trimmed, isDirectory: true)
        }

        static func argumentValue(prefix: String, in arguments: [String]) -> String? {
            guard arguments.contains("--unpolar-fixture-mode"),
                let raw = arguments.first(where: { $0.hasPrefix(prefix) })
            else {
                return nil
            }
            let value = String(raw.dropFirst(prefix.count))
            return value.isEmpty ? nil : value
        }

        static func decodeFixtureCatalog(arguments: [String]) -> SiteCatalog? {
            guard let b64 = argumentValue(prefix: "--unpolar-fixture-catalog-base64=", in: arguments),
                let data = Data(base64Encoded: b64)
            else {
                return nil
            }
            return try? SiteCatalogCodec.decode(utf8Bytes: Array(data))
        }

        static func applyFixtureSeeds(
            appGroupOverride: URL?,
            arguments: [String],
            consentAuthority: ConsentStoreComposition.Authority,
            filterStores: FilterSettingsStoreComposition.Stores? = nil
        ) {
            guard arguments.contains("--unpolar-fixture-mode") else { return }
            seedSensitiveFiles(appGroupOverride: appGroupOverride, arguments: arguments)
            let shouldSeedStats = arguments.contains("--unpolar-fixture-seed-tuning-stats")
            if appGroupOverride != nil, let filterStores, shouldSeedStats {
                seedTuningStatsIfInitialGenerationEmpty(in: filterStores)
            }
            guard arguments.contains("--unpolar-fixture-accept-consent") else { return }
            if case .denied = consentAuthority.currentAuthorization() {
                _ = consentAuthority.accept(recordedAtUtc: "2026-12-28T10:00:00Z", appVersion: "0.1.0")
            }
        }

        private static func seedTuningStatsIfInitialGenerationEmpty(
            in filterStores: FilterSettingsStoreComposition.Stores
        ) {
            let generation: Int64
            switch filterStores.decisionSettings.read() {
            case .success(.absent):
                generation = 0
            case .success(.present(let record)):
                generation = record.statsResetGeneration
            case .failure:
                return
            }
            guard generation == 0,
                case .success(.absent) = filterStores.inferenceStats.read(generation: 0)
            else {
                return
            }
            let accumulator = FilterSettingsStoreComposition.StatsAccumulator(
                store: filterStores.inferenceStats
            )
            accumulator.syncGeneration(0)
            accumulator.recordDecode(durationMs: 42, timeliness: .onTime, isVisible: true)
            _ = accumulator.flushNowIfDirty()
        }

        static func applyAgreementFixtureSeeds(
            appGroupOverride: URL?,
            arguments: [String],
            consentStore: ConsentStoreComposition.Store,
            consentAuthority: ConsentStoreComposition.Authority
        ) {
            guard arguments.contains("--unpolar-fixture-mode") else { return }
            seedSensitiveFiles(appGroupOverride: appGroupOverride, arguments: arguments)
            if arguments.contains("--unpolar-fixture-outdated-consent") {
                seedOutdatedConsentIfAbsent(in: consentStore)
                return
            }
            guard arguments.contains("--unpolar-fixture-accept-consent") else { return }
            if case .denied = consentAuthority.currentAuthorization() {
                _ = consentAuthority.accept(recordedAtUtc: "2026-12-28T10:00:00Z", appVersion: "0.1.0")
            }
        }

        private static func seedOutdatedConsentIfAbsent(in consentStore: ConsentStoreComposition.Store) {
            guard case .success(.absent) = consentStore.read() else { return }
            guard let outdatedDigest = try? SHA256Digest(String(repeating: "1", count: 64)) else { return }
            guard
                let outdatedRecord = try? ConsentStoreComposition.Record(
                    schemaVersion: ConsentStoreComposition.Schema.currentVersion,
                    consentRevision: 1,
                    decision: .accepted,
                    documentVersion: "r1-2026-01-01",
                    documentDigest: outdatedDigest,
                    recordedAtUtc: "2026-01-01T00:00:00Z",
                    appVersion: "0.1.0"
                )
            else { return }
            _ = consentStore.write(outdatedRecord, expectedRevision: 0, role: .containingApp)
        }

        static func makeExtensionCommitHook(
            preferencesAuthority: FilterSettingsStoreComposition.StateAuthority,
            arguments: [String]
        ) -> (@Sendable (Int64) -> Void)? {
            guard
                let raw = argumentValue(
                    prefix: "--unpolar-fixture-popup-commit-after-rev=", in: arguments)
            else {
                return nil
            }
            let parts = raw.split(separator: ":", maxSplits: 2)
            guard parts.count == 3,
                let triggerRev = Int64(parts[0]),
                let siteId = try? SiteId(String(parts[1]))
            else {
                return nil
            }
            let enabled = parts[2] == "on"
            return { committedRev in
                guard committedRev == triggerRev else { return }
                _ = preferencesAuthority.apply(
                    .setSiteFiltering(
                        siteId: siteId,
                        enabled: enabled,
                        expectedRevision: triggerRev
                    ),
                    role: FilterSettingsStoreComposition.extensionHandlerRole
                )
            }
        }

        static func parseModelReadiness(_ raw: String) -> ModelReadiness {
            switch raw {
            case "ready": return .ready
            case "warmingUp": return .warmingUp
            case "needsPreparation": return .needsPreparation
            default:
                guard raw.hasPrefix("unavailable:") else { return .needsPreparation }
                let rawReason = String(raw.dropFirst("unavailable:".count))
                return ModelUnavailableReason(rawValue: rawReason).map { .unavailable($0) }
                    ?? .needsPreparation
            }
        }

        static func parseSafariAccess(_ raw: String) -> [String: SafariAccessState] {
            var map: [String: SafariAccessState] = [:]
            for pair in raw.split(separator: ",") {
                let parts = pair.split(separator: ":", maxSplits: 1)
                guard parts.count == 2,
                    let state = SafariAccessState(rawValue: String(parts[1]))
                else { continue }
                map[String(parts[0])] = state
            }
            return map
        }

        static func cleanupSandboxSubdirIfRequested(
            arguments: [String],
            flag: String = "--unpolar-fixture-cleanup-on-done"
        ) {
            guard arguments.contains(flag),
                let target = resolveSandboxAppGroupOverride(arguments: arguments)
            else {
                return
            }
            try? FileManager.default.removeItem(at: target)
        }

        private static func seedSensitiveFiles(appGroupOverride: URL?, arguments: [String]) {
            let prefix = "--unpolar-fixture-seed-sensitive="
            let specs = arguments.filter { $0.hasPrefix(prefix) }
            guard !specs.isEmpty,
                case .available(let containerURL) = AppGroupContainerResolver.resolve(
                    overrideDirectory: appGroupOverride,
                    arguments: arguments
                )
            else {
                return
            }
            let sensitiveDir = containerURL.appendingPathComponent("Sensitive", isDirectory: true)
            try? FileManager.default.createDirectory(at: sensitiveDir, withIntermediateDirectories: true)
            for spec in specs {
                let payload = String(spec.dropFirst(prefix.count))
                let parts = payload.split(separator: ":", maxSplits: 1)
                guard parts.count == 2 else { continue }
                let fileName = String(parts[0])
                guard !fileName.isEmpty, !fileName.contains("/"), !fileName.contains(".."),
                    let bytes = Data(base64Encoded: String(parts[1]))
                else {
                    continue
                }
                try? bytes.write(to: sensitiveDir.appendingPathComponent(fileName), options: .atomic)
            }
        }
    }
#endif
