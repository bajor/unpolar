import BasalRuntime
import Darwin
import DecisionContract
import Foundation
import ModelAdmission
import ModelManagementDomain
import ModelPreparation
import SharedContracts

/// Validated metadata and paths for a read-only bundled default model directory (`072a`, `MODEL-02`).
public struct BundledModelDescriptor: Equatable, Sendable {
    public let directoryURL: URL
    public let releaseManifestFileName: String
    public let derivationRecordFileName: String?
    public let modelId: String
    public let manifest: ReleaseArtifactManifest
    public let profileManifest: ProfileArtifactManifest
    public let spec: ProfileContractSpec
    public let slice: RuntimeSlice
    public let expectedConstants: PreparationConstants
    public let modelTuple: SharedContracts.ModelTuple
    public let engineModelTuple: DecisionContract.ModelTuple
    public let activeModelIdentity: ActiveModelIdentity
    public let tokenizerBinding: TokenizerDigestBinding
    public let tokenizerURL: URL
    public let ignoredRelativePaths: Set<String>

    public init(
        directoryURL: URL,
        releaseManifestFileName: String,
        derivationRecordFileName: String?,
        modelId: String,
        manifest: ReleaseArtifactManifest,
        profileManifest: ProfileArtifactManifest,
        spec: ProfileContractSpec,
        slice: RuntimeSlice,
        expectedConstants: PreparationConstants,
        modelTuple: SharedContracts.ModelTuple,
        engineModelTuple: DecisionContract.ModelTuple,
        activeModelIdentity: ActiveModelIdentity,
        tokenizerBinding: TokenizerDigestBinding,
        tokenizerURL: URL,
        ignoredRelativePaths: Set<String>
    ) {
        self.directoryURL = directoryURL
        self.releaseManifestFileName = releaseManifestFileName
        self.derivationRecordFileName = derivationRecordFileName
        self.modelId = modelId
        self.manifest = manifest
        self.profileManifest = profileManifest
        self.spec = spec
        self.slice = slice
        self.expectedConstants = expectedConstants
        self.modelTuple = modelTuple
        self.engineModelTuple = engineModelTuple
        self.activeModelIdentity = activeModelIdentity
        self.tokenizerBinding = tokenizerBinding
        self.tokenizerURL = tokenizerURL
        self.ignoredRelativePaths = ignoredRelativePaths
    }

    public func validatedRuntimeSettings() throws(RuntimeSettingsViolation) -> RuntimeSettings {
        try RuntimeSettings.build(
            for: spec.profile,
            slice: slice,
            envelope: spec.envelope
        )
    }

    public func makeLoadRequest(
        preparationStamp: DecisionContract.PreparationStamp,
        deadline: MonotonicDeadline? = nil
    ) throws(DecisionEngineError) -> PreparedModelLoadRequest {
        let modelDirectory: BasalModelDirectory
        do {
            modelDirectory = try BasalModelDirectory.loadBound(
                releaseDirectory: directoryURL,
                profile: profileManifest,
                blobs: manifest.blobs,
                calibrationMode: .directoryDefault
            )
        } catch {
            throw .runtimeError(error)
        }
        return PreparedModelLoadRequest(
            modelTuple: engineModelTuple,
            modelDirectory: modelDirectory,
            envelope: spec.envelope,
            slice: slice,
            requestedShape: nil,
            actualBinarySHA256: nil,
            preparationStamp: preparationStamp,
            artifactDigest: profileManifest.tupleSHA256,
            artifactValidationVersion: ArtifactValidation.version,
            placementProbe: nil,
            deadline: deadline
        )
    }
}

/// Errors emitted while locating or parsing the read-only bundled default model (`072a`, `MODEL-02`).
public enum BundledModelLocatorError: Error, Equatable, Sendable, CustomStringConvertible {
    case bundleNotFound
    case skeletonManifest
    case ioFailure(fileName: String, errnoCode: Int32)
    case invalidManifest(String)
    case profileNotFound(String)
    case missingExpectedConstants

    public var description: String {
        switch self {
        case .bundleNotFound:
            return "BundledModelLocator: UnpolarBundledModel.framework resource directory not found"
        case .skeletonManifest:
            return "BundledModelLocator: bundled manifest is skeleton (no bundled weights staged)"
        case .ioFailure(let fileName, let code):
            return "BundledModelLocator: failed reading '\(fileName)' (errno \(code))"
        case .invalidManifest(let detail):
            return "BundledModelLocator: invalid manifest (\(detail))"
        case .profileNotFound(let profile):
            return "BundledModelLocator: profile '\(profile)' missing from release manifest"
        case .missingExpectedConstants:
            return "BundledModelLocator: failed deriving expected preparation constants"
        }
    }
}

/// Locates and parses `UnpolarBundledModel.framework` or an explicit bundled model directory
/// via lock-free POSIX I/O (`PERF-05`, zero `Data(contentsOf:)`, zero weight bytes read).
public enum BundledModelDirectoryLocator: Sendable {
    public static let frameworkBundleIdentifier = "app.unpolar.bundled-model"
    public static let manifestFileName = "BundledModelManifest.json"
    private static let maxManifestBytes = 256 * 1024

    private static let frameworkMetadataIgnores: Set<String> = [
        "BundledModelManifest.json",
        "Info.plist",
        "PrivacyInfo.xcprivacy",
        "_CodeSignature",
        "UnpolarBundledModel",
        "Modules",
        "Headers",
        "Assets.car",
        "PkgInfo",
    ]

    /// Resolves the resource root of `UnpolarBundledModel.framework` in the current process bundle.
    public static func defaultResourceDirectoryURL(
        mainBundle: Bundle = .main
    ) -> URL? {
        if let resourceURL = Bundle(identifier: frameworkBundleIdentifier)?.resourceURL {
            if fileExists(resourceURL.appendingPathComponent(manifestFileName)) {
                return resourceURL
            }
        }
        var candidates: [URL] = []
        if let frameworksURL = mainBundle.privateFrameworksURL {
            appendFrameworkCandidates(
                frameworksURL.appendingPathComponent("UnpolarBundledModel.framework", isDirectory: true),
                into: &candidates
            )
        }
        let bundleURL = mainBundle.bundleURL.standardizedFileURL
        let parent = bundleURL.deletingLastPathComponent()
        if parent.lastPathComponent == "PlugIns" {
            let appContainer = parent.deletingLastPathComponent()
            appendFrameworkCandidates(
                appContainer.appendingPathComponent(
                    "Frameworks/UnpolarBundledModel.framework", isDirectory: true),
                into: &candidates
            )
        }
        return candidates.first { fileExists($0.appendingPathComponent(manifestFileName)) }
    }

    /// Loads and validates `BundledModelDescriptor` from `directoryURL` (reading only tiny JSON files).
    public static func loadDescriptor(
        in directoryURL: URL,
        slice: RuntimeSlice = BasalRuntimeModule.activeSlice,
        specOverride: ProfileContractSpec? = nil
    ) throws(BundledModelLocatorError) -> BundledModelDescriptor {
        let resolvedDir = directoryURL.resolvingSymlinksInPath().standardizedFileURL
        let header = try parseBundledHeader(in: resolvedDir, fallbackModelId: slice.profile.rawValue)
        let releaseManifest = try decodeReleaseManifest(in: resolvedDir, fileName: header.releaseManifestFile)
        let spec = specOverride ?? ProfileContractSpec.defaultR1Spec(for: slice.profile)
        guard
            let profileManifest = releaseManifest.profiles.first(where: {
                $0.profile == spec.profile.rawValue
            })
        else {
            throw .profileNotFound(spec.profile.rawValue)
        }
        guard
            let expectedConstants = PreparationStampBridge.expectedConstants(
                for: releaseManifest, spec: spec, slice: slice
            ),
            let tokenizerBinding = profileManifest.tokenizerBinding(from: releaseManifest.blobs),
            let activeIdentity = PreparationStampBridge.makeActiveModelIdentity(
                manifest: releaseManifest,
                profileSpec: spec,
                modelId: header.modelId,
                expectedConstants: expectedConstants
            )
        else {
            throw .missingExpectedConstants
        }
        let (productTuple, engineTuple) = try buildTuples(
            profileManifest: profileManifest, spec: spec, activeIdentity: activeIdentity
        )
        var ignored = frameworkMetadataIgnores.union([header.releaseManifestFile])
        if let derivationRecordFile = header.derivationRecordFile { ignored.insert(derivationRecordFile) }
        return BundledModelDescriptor(
            directoryURL: resolvedDir,
            releaseManifestFileName: header.releaseManifestFile,
            derivationRecordFileName: header.derivationRecordFile,
            modelId: header.modelId,
            manifest: releaseManifest,
            profileManifest: profileManifest,
            spec: spec,
            slice: slice,
            expectedConstants: expectedConstants,
            modelTuple: productTuple,
            engineModelTuple: engineTuple,
            activeModelIdentity: activeIdentity,
            tokenizerBinding: tokenizerBinding,
            tokenizerURL: resolvedDir.appendingPathComponent(
                profileManifest.tokenizerPath, isDirectory: false),
            ignoredRelativePaths: ignored
        )
    }

    public static func loadDefaultDescriptor(
        mainBundle: Bundle = .main,
        slice: RuntimeSlice = BasalRuntimeModule.activeSlice
    ) throws(BundledModelLocatorError) -> BundledModelDescriptor {
        guard let dir = defaultResourceDirectoryURL(mainBundle: mainBundle) else {
            throw .bundleNotFound
        }
        return try loadDescriptor(in: dir, slice: slice)
    }
}

extension BundledModelDirectoryLocator {
    private struct BundledManifestHeader {
        let releaseManifestFile: String
        let modelId: String
        let derivationRecordFile: String?
    }

    private static func appendFrameworkCandidates(_ frameworkURL: URL, into candidates: inout [URL]) {
        candidates.append(frameworkURL.appendingPathComponent("Versions/A/Resources", isDirectory: true))
        candidates.append(frameworkURL.appendingPathComponent("Resources", isDirectory: true))
        candidates.append(frameworkURL)
    }

    private static func parseBundledHeader(
        in resolvedDir: URL,
        fallbackModelId: String
    ) throws(BundledModelLocatorError) -> BundledManifestHeader {
        let bundledBytes = try readSmallFilePosix(
            at: resolvedDir.appendingPathComponent(manifestFileName, isDirectory: false),
            fileName: manifestFileName
        )
        let bundledRoot: PureJSONValue
        do {
            bundledRoot = try PureJSON.parse(utf8Bytes: bundledBytes)
        } catch {
            throw .invalidManifest("BundledModelManifest.json invalid JSON")
        }
        guard case .object(let bundledMap) = bundledRoot else {
            throw .invalidManifest("BundledModelManifest.json root must be object")
        }
        if case .string(let status)? = bundledMap["status"], status == "skeleton" {
            throw .skeletonManifest
        }
        guard case .string(let releaseManifestFile)? = bundledMap["release_manifest"],
            !releaseManifestFile.isEmpty && !releaseManifestFile.contains("/")
                && !releaseManifestFile.contains("..")
        else {
            throw .invalidManifest("missing release_manifest field")
        }
        let modelId: String =
            if case .string(let rawId)? = bundledMap["model_id"], !rawId.isEmpty {
                rawId
            } else {
                fallbackModelId
            }
        let derivationRecordFile = parseOptionalSafeName(bundledMap["derivation_record"])
        return BundledManifestHeader(
            releaseManifestFile: releaseManifestFile,
            modelId: modelId,
            derivationRecordFile: derivationRecordFile
        )
    }

    private static func parseOptionalSafeName(_ value: PureJSONValue?) -> String? {
        guard case .string(let raw)? = value, !raw.isEmpty && !raw.contains("/") else { return nil }
        return raw
    }

    private static func decodeReleaseManifest(
        in resolvedDir: URL,
        fileName: String
    ) throws(BundledModelLocatorError) -> ReleaseArtifactManifest {
        let releaseBytes = try readSmallFilePosix(
            at: resolvedDir.appendingPathComponent(fileName, isDirectory: false),
            fileName: fileName
        )
        do {
            return try ReleaseManifestParser.decode(utf8Bytes: releaseBytes)
        } catch {
            throw .invalidManifest("\(fileName): \(error)")
        }
    }

    private static func buildTuples(
        profileManifest: ProfileArtifactManifest,
        spec: ProfileContractSpec,
        activeIdentity: ActiveModelIdentity
    ) throws(BundledModelLocatorError) -> (SharedContracts.ModelTuple, DecisionContract.ModelTuple) {
        do {
            let runtimeEnvelopeSha = try DecisionContractBridge.toProductDigest(
                profileManifest.runtimeEnvelopeSHA256,
                field: "runtimeEnvelopeSha256"
            )
            let productTuple = SharedContracts.ModelTuple(
                profile: DecisionContractBridge.toProductProfile(spec.profile),
                tupleSha256: activeIdentity.tupleSha256,
                runtimeEnvelopeSha256: runtimeEnvelopeSha,
                tokenizerSha256: activeIdentity.tokenizerSha256
            )
            let engineTuple = try DecisionContractBridge.toEngineModelTuple(
                productTuple,
                runtimeBinaryDigest: activeIdentity.runtimeBinaryDigest,
                nUbatch: activeIdentity.nUbatch
            )
            return (productTuple, engineTuple)
        } catch {
            throw .invalidManifest("failed building ModelTuple")
        }
    }

    /// Creates a synthetic `BundledModelDescriptor` for deterministic host/platform tests without
    /// requiring staged GGUF weights (`072a-bdd` B3–B5).
    public static func makeSyntheticDescriptor(
        artifactDigest: SharedContracts.SHA256Digest,
        runtimeBinaryDigest: SharedContracts.SHA256Digest,
        tokenizerDigest: SharedContracts.SHA256Digest,
        nUbatch: Int = 128
    ) throws -> BundledModelDescriptor {
        let profileSpec = ProfileContractSpec.defaultR1Spec(for: BasalRuntimeModule.activeProfile)
        let tupleSha = DecisionContractBridge.toEngineDigest(artifactDigest)
        let tokSha = DecisionContractBridge.toEngineDigest(tokenizerDigest)
        let rtSha = DecisionContractBridge.toEngineDigest(runtimeBinaryDigest)
        let (manifest, profileManifest) = makeSyntheticManifest(
            profileSpec: profileSpec, tupleSha: tupleSha, tokSha: tokSha
        )
        let expectedConstants = try PreparationConstants(
            artifactDigest: tupleSha,
            artifactValidationVersion: ArtifactValidation.version,
            runtimeBinaryDigest: rtSha,
            tokenizerDigest: tokSha,
            nUbatch: nUbatch
        )
        let activeIdentity = ActiveModelIdentity(
            profile: DecisionContractBridge.toProductProfile(profileSpec.profile),
            releaseId: manifest.releaseID,
            modelId: "synthetic-pico",
            modelFilename: "model.gguf",
            tupleSha256: artifactDigest,
            tokenizerSha256: tokenizerDigest,
            runtimeBinaryDigest: runtimeBinaryDigest,
            artifactValidationVersion: ArtifactValidation.version,
            nUbatch: nUbatch
        )
        let (productTuple, engineTuple) = try buildTuples(
            profileManifest: profileManifest, spec: profileSpec, activeIdentity: activeIdentity
        )
        let syntheticDir = URL(fileURLWithPath: "/nonexistent/synthetic-bundled-model", isDirectory: true)
        return BundledModelDescriptor(
            directoryURL: syntheticDir,
            releaseManifestFileName: "release.json",
            derivationRecordFileName: nil,
            modelId: "synthetic-pico",
            manifest: manifest,
            profileManifest: profileManifest,
            spec: profileSpec,
            slice: BasalRuntimeModule.activeSlice,
            expectedConstants: expectedConstants,
            modelTuple: productTuple,
            engineModelTuple: engineTuple,
            activeModelIdentity: activeIdentity,
            tokenizerBinding: TokenizerDigestBinding(path: "tokenizer.json", bytes: 512, sha256: tokSha),
            tokenizerURL: syntheticDir.appendingPathComponent("tokenizer.json"),
            ignoredRelativePaths: []
        )
    }

    private static func makeSyntheticManifest(
        profileSpec: ProfileContractSpec,
        tupleSha: DecisionContract.SHA256Digest,
        tokSha: DecisionContract.SHA256Digest
    ) -> (ReleaseArtifactManifest, ProfileArtifactManifest) {
        let blobs: [BlobEntry] = [
            BlobEntry(path: "model.gguf", bytes: 1024, sha256: tupleSha),
            BlobEntry(path: "tokenizer.json", bytes: 512, sha256: tokSha),
            BlobEntry(path: "basal.json", bytes: 128, sha256: tupleSha),
            BlobEntry(path: "chat_template.jinja", bytes: 128, sha256: tupleSha),
            BlobEntry(path: "CALIBRATION.gguf.json", bytes: 128, sha256: tupleSha),
            BlobEntry(path: "provenance.json", bytes: 128, sha256: tupleSha),
        ]
        let profileManifest = ProfileArtifactManifest(
            profile: profileSpec.profile.rawValue,
            format: "gguf",
            runtime: "llama.cpp",
            derivation: .none,
            ledgerLoadIncrement: profileSpec.engineLoadIncrementBytes ?? 1_000_000,
            tupleSHA256: tupleSha,
            modelPath: "model.gguf",
            tokenizerPath: "tokenizer.json",
            basalJSONPath: "basal.json",
            chatTemplatePath: "chat_template.jinja",
            calibrationPath: "CALIBRATION.gguf.json",
            provenancePath: "provenance.json",
            basalBaseSHA256: tupleSha,
            inputContractSHA256: profileSpec.expectedInputContractSHA256,
            runtimeEnvelopeSHA256: profileSpec.expectedRuntimeEnvelopeSHA256,
            minAppVersion: "1.0.0",
            minOSVersions: MinOSVersions(ios: "26.0", ipados: "26.0", macos: "26.0")
        )
        let manifest = ReleaseArtifactManifest(
            releaseKind: .bundledDefault,
            releaseID: "synthetic-r1-072a",
            sequence: 1,
            audience: "public",
            streamID: "synthetic",
            blobs: blobs,
            profiles: [profileManifest]
        )
        return (manifest, profileManifest)
    }

    private static func fileExists(_ url: URL) -> Bool {
        Darwin.access(url.path, R_OK) == 0
    }

    private static func readSmallFilePosix(
        at url: URL,
        fileName: String
    ) throws(BundledModelLocatorError) -> [UInt8] {
        let fileDescriptor = Darwin.open(url.path, O_RDONLY)
        if fileDescriptor < 0 {
            throw .ioFailure(fileName: fileName, errnoCode: errno)
        }
        defer { _ = Darwin.close(fileDescriptor) }
        var output: [UInt8] = []
        var buffer = [UInt8](repeating: 0, count: 4096)
        while true {
            let readCount = Darwin.read(fileDescriptor, &buffer, buffer.count)
            if readCount < 0 {
                let code = errno
                if code == EINTR { continue }
                throw .ioFailure(fileName: fileName, errnoCode: code)
            }
            if readCount == 0 { break }
            if output.count + readCount > maxManifestBytes {
                throw .invalidManifest("\(fileName) exceeds \(maxManifestBytes) bytes")
            }
            output.append(contentsOf: buffer[0..<readCount])
        }
        return output
    }
}
