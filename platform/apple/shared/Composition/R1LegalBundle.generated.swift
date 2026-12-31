// Generated from platform/apple/shared/legal/legal-manifest.json (Task 041, LEGAL-01).
// Do not edit digests by hand; update platform/apple/shared/legal/*.md and regenerate manifest + bindings.

import ConsentComposition
import Foundation
import SharedContracts

/// Supported languages for canonical packaged R1 legal texts (`041`, `31.6`).
public enum R1LegalLanguage: String, CaseIterable, Equatable, Hashable, Sendable {
    case english = "en"
    case polish = "pl"

    public static func preferred(
        for preferredLanguages: [String] = Locale.preferredLanguages
    ) -> R1LegalLanguage {
        for tag in preferredLanguages {
            let lowered = tag.lowercased()
            if lowered == "pl" || lowered.hasPrefix("pl-") || lowered.hasPrefix("pl_") {
                return .polish
            }
            if lowered == "en" || lowered.hasPrefix("en-") || lowered.hasPrefix("en_") {
                return .english
            }
        }
        return .english
    }
}

/// Canonical R1 legal document kinds required by section 31.5 and 31.6 (`041`).
public enum R1LegalDocumentKind: String, CaseIterable, Equatable, Hashable, Sendable {
    case summary
    case privacyPolicy = "privacy-policy"
    case termsOfUse = "terms-of-use"
    case aiNotice = "ai-notice"
}

/// Immutable descriptor binding one packaged R1 legal resource to its exact SHA-256 digest (`A1`).
public struct R1LegalDocumentDescriptor: Identifiable, Equatable, Hashable, Sendable {
    public let documentId: String
    public let language: R1LegalLanguage
    public let kind: R1LegalDocumentKind
    public let resourceName: String
    public let resourceExtension: String
    public let version: String
    public let sha256Hex: String

    public var id: String { documentId }
}

/// Verified packaged R1 legal document loaded from the app bundle (`041`, `A1`).
public struct R1LoadedLegalDocument: Identifiable, Equatable, Hashable, Sendable {
    public let descriptor: R1LegalDocumentDescriptor
    public let bodyMarkdown: String
    public let verifiedDigestHex: String

    public var id: String { descriptor.documentId }
}

/// Failure loading or verifying packaged R1 legal texts against their generated digests.
public enum R1LegalBundleError: Error, Equatable, Sendable {
    case missingResource(documentId: String, resourceName: String)
    case unreadableUTF8(documentId: String)
    case digestMismatch(documentId: String, expected: String, actual: String)
}

/// Complete, digest-verified set of packaged EN and PL R1 legal documents (`041`, `B1`, `B3`, `A1`).
public struct R1LegalDocumentBundle: Equatable, Sendable {
    public let agreementVersion: String
    public let documentSet: ConsentStoreComposition.DocumentSet
    public let documents: [R1LoadedLegalDocument]

    public func documents(for language: R1LegalLanguage) -> [R1LoadedLegalDocument] {
        let order: [R1LegalDocumentKind] = [.summary, .termsOfUse, .privacyPolicy, .aiNotice]
        return order.compactMap { kind in
            documents.first { $0.descriptor.language == language && $0.descriptor.kind == kind }
        }
    }

    public func document(language: R1LegalLanguage, kind: R1LegalDocumentKind) -> R1LoadedLegalDocument? {
        documents.first { $0.descriptor.language == language && $0.descriptor.kind == kind }
    }
}

/// Authoritative generated digest bindings for canonical R1 EN/PL legal documents (`041`, `LEGAL-01`).
public enum R1LegalBundle: Sendable {
    public static let agreementVersion = "r1-2026-12-31"
    public static let expectedCompositeDigestHex =
        "27bea090889904840dfaa303d6073042ebe23f4bca71fcd2723a6503d2611df4"

    public static let descriptors: [R1LegalDocumentDescriptor] = [
        R1LegalDocumentDescriptor(
            documentId: "en-ai-notice",
            language: .english,
            kind: .aiNotice,
            resourceName: "en-ai-notice",
            resourceExtension: "md",
            version: "1.0",
            sha256Hex: "759444ba66149e016c359fa748415f29bf79be013991918617807b65871628f3"
        ),
        R1LegalDocumentDescriptor(
            documentId: "en-privacy-policy",
            language: .english,
            kind: .privacyPolicy,
            resourceName: "en-privacy-policy",
            resourceExtension: "md",
            version: "1.0",
            sha256Hex: "f8d69eb14c91e4c335a0d405c41339bb0499482251d38bfb45920136c1edefe9"
        ),
        R1LegalDocumentDescriptor(
            documentId: "en-summary",
            language: .english,
            kind: .summary,
            resourceName: "en-summary",
            resourceExtension: "md",
            version: "1.0",
            sha256Hex: "7a1dfde69b2a447cd6df48edc62ade5c7301c23151603ad25049636aa81d0e70"
        ),
        R1LegalDocumentDescriptor(
            documentId: "en-terms-of-use",
            language: .english,
            kind: .termsOfUse,
            resourceName: "en-terms-of-use",
            resourceExtension: "md",
            version: "1.0",
            sha256Hex: "af37066ea3a507156d57725051ee51489756bf3ba4cce53ed487ac8c1005fc8c"
        ),
        R1LegalDocumentDescriptor(
            documentId: "pl-ai-notice",
            language: .polish,
            kind: .aiNotice,
            resourceName: "pl-ai-notice",
            resourceExtension: "md",
            version: "1.0",
            sha256Hex: "b4d346260407b4902ed2a9c4b5b8298abb4ee46518ded0a470ac604509a9c64f"
        ),
        R1LegalDocumentDescriptor(
            documentId: "pl-privacy-policy",
            language: .polish,
            kind: .privacyPolicy,
            resourceName: "pl-privacy-policy",
            resourceExtension: "md",
            version: "1.0",
            sha256Hex: "431ba93cc0c6221262561f1032460186c6c60a46b6df9314b8447b88c7f0cae8"
        ),
        R1LegalDocumentDescriptor(
            documentId: "pl-summary",
            language: .polish,
            kind: .summary,
            resourceName: "pl-summary",
            resourceExtension: "md",
            version: "1.0",
            sha256Hex: "88b12c6b9c4998d9e2b69546c755a45fab1a732aa2d4f6498dddca8c02cbccde"
        ),
        R1LegalDocumentDescriptor(
            documentId: "pl-terms-of-use",
            language: .polish,
            kind: .termsOfUse,
            resourceName: "pl-terms-of-use",
            resourceExtension: "md",
            version: "1.0",
            sha256Hex: "e00128ae13792251730a0001ae8261b9117d4b279396f31fa0611d2dd5a467eb"
        ),
    ]

    /// Authoritative `AgreementDocumentSet` binding all EN and PL R1 legal documents by exact SHA-256.
    public static func currentDocumentSet() -> ConsentStoreComposition.DocumentSet {
        do {
            let docs = try descriptors.map { descriptor in
                try ConsentStoreComposition.Document(
                    documentId: descriptor.documentId,
                    version: descriptor.version,
                    sha256: try SHA256Digest(descriptor.sha256Hex)
                )
            }
            let set = try ConsentStoreComposition.DocumentSet(
                agreementVersion: agreementVersion,
                documents: docs
            )
            precondition(
                set.compositeDigest.rawValue == expectedCompositeDigestHex,
                "Generated R1 legal composite digest mismatch."
            )
            return set
        } catch {
            preconditionFailure("Generated R1 legal document set must always construct.")
        }
    }

    /// Fail-closed sentinel document set used when packaged legal texts cannot be verified (`041`).
    public static func unverifiableSentinelDocumentSet() -> ConsentStoreComposition.DocumentSet {
        do {
            return try ConsentStoreComposition.DocumentSet(
                agreementVersion: "unverifiable-legal-bundle",
                documents: [
                    try ConsentStoreComposition.Document(
                        documentId: "unverifiable",
                        version: "0",
                        sha256: try SHA256Digest(String(repeating: "0", count: 64))
                    )
                ]
            )
        } catch {
            preconditionFailure("Unverifiable sentinel document set must always construct.")
        }
    }

    /// Loads packaged `ACKNOWLEDGEMENTS.md` from `bundle` or its containing app bundle (`31.5`, `31.6`).
    public static func loadAcknowledgementsText(bundle: Bundle = .main) -> String? {
        guard
            let url = resolveResourceURL(
                name: "ACKNOWLEDGEMENTS",
                extension: "md",
                in: bundle
            ),
            let data = try? Data(contentsOf: url),
            let text = String(data: data, encoding: .utf8)
        else { return nil }
        return text
    }

    /// Loads every packaged EN and PL legal document from `bundle` (or containing `.app` when run from `.appex`)
    /// and verifies exact SHA-256 digests (`A1`, fail-closed).
    public static func loadVerifiedBundle(
        bundle: Bundle = .main
    ) throws(R1LegalBundleError) -> R1LegalDocumentBundle {
        var loaded: [R1LoadedLegalDocument] = []
        loaded.reserveCapacity(descriptors.count)
        for descriptor in descriptors {
            guard
                let resourceURL = resolveResourceURL(
                    name: descriptor.resourceName,
                    extension: descriptor.resourceExtension,
                    in: bundle
                ),
                let data = try? Data(contentsOf: resourceURL)
            else {
                throw .missingResource(
                    documentId: descriptor.documentId,
                    resourceName: "\(descriptor.resourceName).\(descriptor.resourceExtension)"
                )
            }
            let actualHex = PureSHA256.digestHex(Array(data))
            guard actualHex == descriptor.sha256Hex else {
                throw .digestMismatch(
                    documentId: descriptor.documentId,
                    expected: descriptor.sha256Hex,
                    actual: actualHex
                )
            }
            guard let text = String(data: data, encoding: .utf8) else {
                throw .unreadableUTF8(documentId: descriptor.documentId)
            }
            loaded.append(
                R1LoadedLegalDocument(
                    descriptor: descriptor,
                    bodyMarkdown: text,
                    verifiedDigestHex: actualHex
                )
            )
        }
        return R1LegalDocumentBundle(
            agreementVersion: agreementVersion,
            documentSet: currentDocumentSet(),
            documents: loaded
        )
    }

    private static func resolveResourceURL(
        name: String,
        extension ext: String,
        in bundle: Bundle
    ) -> URL? {
        if let direct = bundle.url(forResource: name, withExtension: ext) {
            return direct
        }
        guard bundle.bundleURL.pathExtension == "appex" else {
            return nil
        }
        let parent = bundle.bundleURL.deletingLastPathComponent().deletingLastPathComponent()
        let filename = "\(name).\(ext)"
        let candidates = [
            parent.appendingPathComponent(filename),
            parent.appendingPathComponent("Resources/\(filename)"),
        ]
        return candidates.first { FileManager.default.isReadableFile(atPath: $0.path) }
    }
}
