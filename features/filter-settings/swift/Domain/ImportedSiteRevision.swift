import SharedContracts

/// Owner descriptor for one `RegistrableDomain` among `effectivelyActive` adapters (`ADR-0098`).
public struct ActiveDomainOwner: Equatable, Hashable, Sendable {
    public let siteId: SiteId
    public let siteName: String
    public let isImported: Bool
}

/// Persisted imported-site entry stored inside `ImportedSiteRevisionRecord` (`080a`, `PRIV-03`).
/// Supports both current `format == 1` documents and future `format != 1` documents (which evaluate
/// to `SiteStatus.unsupported(format:)` while reserving their domains until removed or Restore defaults).
public struct ImportedSiteRecord: Equatable, Hashable, Sendable {
    public let id: ImportedSiteId
    public let format: Int
    public let name: String
    public let matches: [String]
    public let registrableDomains: [RegistrableDomain]
    public let rawDocumentJson: String

    public var siteId: SiteId { id.siteId }
    public var digest: SHA256Digest { id.digest }
    public var digestPrefix: String { String(id.digest.rawValue.prefix(8)) }
    public var isSupportedFormat: Bool { format == SiteDocument.supportedFormatVersion }

    public init(imported: ImportedSite) {
        self.id = imported.id
        self.format = imported.document.format
        self.name = imported.document.name
        self.matches = imported.document.matches
        self.registrableDomains = imported.document.registrableDomains
        self.rawDocumentJson = imported.rawDocumentJson
    }

    /// Internal constructor used by `FilterSettingsRecordCodecs` when decoding persisted records
    /// written by a newer app version with an unsupported `format != 1` (`080a` Verification).
    internal init(
        digest: SHA256Digest,
        format: Int,
        name: String,
        matches: [String],
        registrableDomains: [RegistrableDomain],
        rawDocumentJson: String
    ) throws(FilterSettingsStoreError) {
        guard format >= 1, !name.isEmpty, !matches.isEmpty, !registrableDomains.isEmpty,
            rawDocumentJson.utf8.count <= SiteDocument.maxUtf8Bytes
        else {
            throw .corrupt
        }
        self.id = ImportedSiteId(digest: digest)
        self.format = format
        self.name = name
        self.matches = matches
        self.registrableDomains = registrableDomains
        self.rawDocumentJson = rawDocumentJson
    }

    /// Projects this persisted record into the wire DTO sent in `GetSiteStatusResponse` (`082a`).
    public func toWireEntry() throws(ContractDecodeError) -> ImportedSiteWireEntry {
        try ImportedSiteWireEntry(
            siteId: siteId,
            name: name,
            matches: matches,
            domains: registrableDomains,
            format: format,
            documentJson: isSupportedFormat ? rawDocumentJson : nil
        )
    }
}

/// Device-local `ImportedSiteRevision` entity (`Sensitive/imported-sites.v1.json`, `PRIV-03`, `ADR-0098`).
public struct ImportedSiteRevisionRecord: Equatable, Hashable, Sendable {
    public let schemaVersion: Int
    public let importedSiteRevision: Int64
    public let documents: [ImportedSiteRecord]
    public let removedBundledSiteIds: [SiteId]

    public init(
        schemaVersion: Int = FilterSettingsStoreSchema.currentVersion,
        importedSiteRevision: Int64,
        documents: [ImportedSiteRecord],
        removedBundledSiteIds: [SiteId]
    ) throws(FilterSettingsStoreError) {
        guard schemaVersion == FilterSettingsStoreSchema.currentVersion else {
            throw .unsupportedSchemaVersion(schemaVersion)
        }
        guard importedSiteRevision >= 0, importedSiteRevision <= EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        guard documents.count <= FilterSettingsStoreSchema.maxImportedSites else {
            throw .boundExceeded
        }
        var seenSiteIds: Set<SiteId> = []
        var seenDomains: Set<RegistrableDomain> = []
        for doc in documents {
            guard seenSiteIds.insert(doc.siteId).inserted else {
                throw .corrupt
            }
            for domain in doc.registrableDomains {
                guard seenDomains.insert(domain).inserted else {
                    throw .corrupt
                }
            }
        }
        var seenRemoved: Set<SiteId> = []
        for bundledId in removedBundledSiteIds {
            guard !bundledId.isImported, seenRemoved.insert(bundledId).inserted else {
                throw .corrupt
            }
        }
        self.schemaVersion = schemaVersion
        self.importedSiteRevision = importedSiteRevision
        self.documents = documents
        self.removedBundledSiteIds = removedBundledSiteIds.sorted()
    }

    public static func cleanDefaultAfterReset(
        previousRevision: Int64
    ) throws(FilterSettingsStoreError) -> ImportedSiteRevisionRecord {
        guard previousRevision >= 0, previousRevision < EffectiveStateRevision.maxSafeRevision else {
            throw .corrupt
        }
        return try ImportedSiteRevisionRecord(
            schemaVersion: FilterSettingsStoreSchema.currentVersion,
            importedSiteRevision: previousRevision + 1,
            documents: [],
            removedBundledSiteIds: []
        )
    }

    /// Authoritative `effectivelyActive` predicate (`ADR-0098`, section 7):
    /// a bundled catalog plugin is `effectivelyActive` iff its `SiteId` is not in
    /// `removedBundledSiteIds` AND none of its `RegistrableDomain`s is held by a saved import.
    public static func activeBundledSites(
        catalog: SiteCatalog,
        importedSites: ImportedSiteRevisionRecord?
    ) -> [SiteCatalogEntry] {
        guard let importedSites else { return catalog.sites }
        let removedSet = Set(importedSites.removedBundledSiteIds)
        let importedDomains = Set(importedSites.documents.flatMap(\.registrableDomains))
        return catalog.sites.filter { entry in
            guard !removedSet.contains(entry.siteId) else { return false }
            let entryDomains = entry.matches.map(\.registrableDomain)
            return !entryDomains.contains(where: { importedDomains.contains($0) })
        }
    }

    /// Set of all `effectivelyActive` `SiteId`s (active bundled defaults + all saved imported documents).
    public static func activeSiteIds(
        catalog: SiteCatalog,
        importedSites: ImportedSiteRevisionRecord?
    ) -> Set<SiteId> {
        var ids = Set(activeBundledSites(catalog: catalog, importedSites: importedSites).map(\.siteId))
        if let importedSites {
            for doc in importedSites.documents {
                ids.insert(doc.siteId)
            }
        }
        return ids
    }

    /// Authoritative map of every `RegistrableDomain` owned by an `effectivelyActive` adapter (`ADR-0098`).
    public static func activeDomainOwners(
        catalog: SiteCatalog,
        importedSites: ImportedSiteRevisionRecord?
    ) -> [RegistrableDomain: ActiveDomainOwner] {
        var owners: [RegistrableDomain: ActiveDomainOwner] = [:]
        for entry in activeBundledSites(catalog: catalog, importedSites: importedSites) {
            let owner = ActiveDomainOwner(siteId: entry.siteId, siteName: entry.name, isImported: false)
            for match in entry.matches {
                owners[match.registrableDomain] = owner
            }
        }
        if let importedSites {
            for doc in importedSites.documents {
                let owner = ActiveDomainOwner(siteId: doc.siteId, siteName: doc.name, isImported: true)
                for domain in doc.registrableDomains {
                    owners[domain] = owner
                }
            }
        }
        return owners
    }

    /// All `RegistrableDomain`s covered by at least one `effectivelyActive` site (`FilterTransition` `AddFilter`).
    public static func activeCoveredDomains(
        catalog: SiteCatalog,
        importedSites: ImportedSiteRevisionRecord?
    ) -> Set<RegistrableDomain> {
        Set(activeDomainOwners(catalog: catalog, importedSites: importedSites).keys)
    }
}

/// Preview of what `RestoreDefaultSites` will replace so UI confirmation names every colliding import (`081`, B10).
public struct RestoreDefaultsPreview: Equatable, Hashable, Sendable {
    public let restoredBundledSiteIds: [SiteId]
    public let collidingImports: [ImportedSiteRecord]
    public let preservedImports: [ImportedSiteRecord]

    public var hasChanges: Bool {
        !restoredBundledSiteIds.isEmpty || !collidingImports.isEmpty
    }
}

/// Pure `ImportedSiteTransition` commands (`080a`, `ADR-0098`).
public enum ImportedSiteCommand: Equatable, Hashable, Sendable {
    case importConfirmed(ImportedSite, expectedRevision: Int64)
    case removeImportedSite(SiteId, expectedRevision: Int64)
    case removeBundledSite(SiteId, expectedRevision: Int64)
    case restoreDefaultSites(expectedRevision: Int64)

    public var expectedRevision: Int64 {
        switch self {
        case .importConfirmed(_, let rev),
            .removeImportedSite(_, let rev),
            .removeBundledSite(_, let rev),
            .restoreDefaultSites(let rev):
            return rev
        }
    }
}

/// Typed rejection reasons returned by `ImportedSiteTransition` (`080a`, B2–B6).
public enum ImportedSiteTransitionError: Error, Equatable, Hashable, Sendable {
    case staleRevision(expected: Int64, actual: Int64)
    case maxDocumentsReached(limit: Int)
    case domainCollision(domain: RegistrableDomain, existingSiteName: String)
    case unknownSite(SiteId)
    case revisionOverflow
}

/// Pure result of `ImportedSiteTransition.apply` with fail-safe preference cleanup (`ADR-0098`).
public enum ImportedSiteTransitionOutcome: Equatable, Hashable, Sendable {
    case updated(record: ImportedSiteRevisionRecord, preferenceSiteIdsToClear: Set<SiteId>)
    case unchanged(record: ImportedSiteRevisionRecord?, preferenceSiteIdsToClear: Set<SiteId>)
    case rejected(ImportedSiteTransitionError)
}

/// Pure, deterministic imported-site and bundled-tombstone state transitions (`PURE-01`, `080a`, `ADR-0098`).
public enum ImportedSiteTransition: Sendable {
    /// Computes which bundled defaults would be restored and which colliding imported sites would be replaced.
    public static func previewRestoreDefaults(
        current: ImportedSiteRevisionRecord?,
        catalog: SiteCatalog
    ) -> RestoreDefaultsPreview {
        let catalogIds = Set(catalog.sites.map(\.siteId))
        let defaultDomains = Set(catalog.sites.flatMap { $0.matches.map(\.registrableDomain) })
        let removedSet = Set(current?.removedBundledSiteIds ?? [])
        let restored = catalog.sites.map(\.siteId).filter {
            removedSet.contains($0) && catalogIds.contains($0)
        }
        var colliding: [ImportedSiteRecord] = []
        var preserved: [ImportedSiteRecord] = []
        for doc in current?.documents ?? [] {
            if doc.registrableDomains.contains(where: { defaultDomains.contains($0) }) {
                colliding.append(doc)
            } else {
                preserved.append(doc)
            }
        }
        return RestoreDefaultsPreview(
            restoredBundledSiteIds: restored,
            collidingImports: colliding,
            preservedImports: preserved
        )
    }

    public static func apply(
        command: ImportedSiteCommand,
        current: ImportedSiteRevisionRecord?,
        catalog: SiteCatalog
    ) -> ImportedSiteTransitionOutcome {
        let currentRev = current?.importedSiteRevision ?? 0
        guard command.expectedRevision == currentRev else {
            return .rejected(.staleRevision(expected: command.expectedRevision, actual: currentRev))
        }
        guard currentRev < EffectiveStateRevision.maxSafeRevision else {
            return .rejected(.revisionOverflow)
        }
        switch command {
        case .importConfirmed(let imported, _):
            return applyImportConfirmed(imported, current: current, currentRev: currentRev, catalog: catalog)
        case .removeImportedSite(let siteId, _):
            return applyRemoveImported(siteId, current: current, currentRev: currentRev)
        case .removeBundledSite(let siteId, _):
            return applyRemoveBundled(siteId, current: current, currentRev: currentRev, catalog: catalog)
        case .restoreDefaultSites:
            return applyRestoreDefaults(current: current, currentRev: currentRev, catalog: catalog)
        }
    }

    private static func applyImportConfirmed(
        _ imported: ImportedSite,
        current: ImportedSiteRevisionRecord?,
        currentRev: Int64,
        catalog: SiteCatalog
    ) -> ImportedSiteTransitionOutcome {
        let existingDocs = current?.documents ?? []
        let isDuplicate = existingDocs.contains {
            $0.digest == imported.digest && $0.rawDocumentJson == imported.rawDocumentJson
        }
        if isDuplicate {
            // Re-importing identical bytes still clears any orphaned Off preference left by a prior crash.
            return .unchanged(record: current, preferenceSiteIdsToClear: [imported.siteId])
        }
        let owners = ImportedSiteRevisionRecord.activeDomainOwners(catalog: catalog, importedSites: current)
        for domain in imported.document.registrableDomains {
            if let owner = owners[domain] {
                return .rejected(.domainCollision(domain: domain, existingSiteName: owner.siteName))
            }
        }
        guard existingDocs.count < FilterSettingsStoreSchema.maxImportedSites else {
            return .rejected(.maxDocumentsReached(limit: FilterSettingsStoreSchema.maxImportedSites))
        }
        let nextDocs = existingDocs + [ImportedSiteRecord(imported: imported)]
        do {
            let next = try ImportedSiteRevisionRecord(
                importedSiteRevision: currentRev + 1,
                documents: nextDocs,
                removedBundledSiteIds: current?.removedBundledSiteIds ?? []
            )
            // Guard against any orphaned Off choice left if a crash interrupted a prior removal's cleanup.
            return .updated(record: next, preferenceSiteIdsToClear: [imported.siteId])
        } catch {
            return .rejected(.revisionOverflow)
        }
    }

    private static func applyRemoveImported(
        _ siteId: SiteId,
        current: ImportedSiteRevisionRecord?,
        currentRev: Int64
    ) -> ImportedSiteTransitionOutcome {
        guard siteId.isImported,
            let existingDocs = current?.documents,
            existingDocs.contains(where: { $0.siteId == siteId })
        else {
            return .rejected(.unknownSite(siteId))
        }
        let nextDocs = existingDocs.filter { $0.siteId != siteId }
        do {
            let next = try ImportedSiteRevisionRecord(
                importedSiteRevision: currentRev + 1,
                documents: nextDocs,
                removedBundledSiteIds: current?.removedBundledSiteIds ?? []
            )
            return .updated(record: next, preferenceSiteIdsToClear: [siteId])
        } catch {
            return .rejected(.revisionOverflow)
        }
    }

    private static func applyRemoveBundled(
        _ siteId: SiteId,
        current: ImportedSiteRevisionRecord?,
        currentRev: Int64,
        catalog: SiteCatalog
    ) -> ImportedSiteTransitionOutcome {
        guard !siteId.isImported, catalog.sites.contains(where: { $0.siteId == siteId }) else {
            return .rejected(.unknownSite(siteId))
        }
        let removed = current?.removedBundledSiteIds ?? []
        if removed.contains(siteId) {
            return .unchanged(record: current, preferenceSiteIdsToClear: [siteId])
        }
        do {
            let next = try ImportedSiteRevisionRecord(
                importedSiteRevision: currentRev + 1,
                documents: current?.documents ?? [],
                removedBundledSiteIds: removed + [siteId]
            )
            return .updated(record: next, preferenceSiteIdsToClear: [siteId])
        } catch {
            return .rejected(.revisionOverflow)
        }
    }

    private static func applyRestoreDefaults(
        current: ImportedSiteRevisionRecord?,
        currentRev: Int64,
        catalog: SiteCatalog
    ) -> ImportedSiteTransitionOutcome {
        let preview = previewRestoreDefaults(current: current, catalog: catalog)
        let currentRemoved = current?.removedBundledSiteIds ?? []
        guard !currentRemoved.isEmpty || !preview.collidingImports.isEmpty else {
            return .unchanged(record: current, preferenceSiteIdsToClear: [])
        }
        let collidingDomains = Set(preview.collidingImports.flatMap(\.registrableDomains))
        var toClear = Set(preview.restoredBundledSiteIds)
        for entry in catalog.sites
        where entry.matches.contains(where: { collidingDomains.contains($0.registrableDomain) }) {
            toClear.insert(entry.siteId)
        }
        for removedImport in preview.collidingImports {
            toClear.insert(removedImport.siteId)
        }
        do {
            let next = try ImportedSiteRevisionRecord(
                importedSiteRevision: currentRev + 1,
                documents: preview.preservedImports,
                removedBundledSiteIds: []
            )
            return .updated(record: next, preferenceSiteIdsToClear: toClear)
        } catch {
            return .rejected(.revisionOverflow)
        }
    }
}

/// Compile-time PRIV-03 guards for imported-site records (`080a`, `081`).
extension DefaultStringInterpolation {
    public func appendInterpolation(
        _ value: ImportedSiteRecord, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: ImportedSiteRecord, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}

    public func appendInterpolation(
        _ value: ImportedSiteRevisionRecord, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: ImportedSiteRevisionRecord, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}

    public func appendInterpolation(
        _ value: ImportedSite, priv03ForbiddenInterpolationA: Bool = false
    ) {}
    public func appendInterpolation(
        _ value: ImportedSite, priv03ForbiddenInterpolationB: UInt8 = 0
    ) {}
}
