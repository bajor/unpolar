import Darwin
import Foundation

/// Compiled Mach-O anchor inside `UnpolarBundledModel.framework` (ADR-0064 decision 11).
///
/// Both the containing app and sandboxed extensions/XPC services resolve the single
/// read-only embedded model bundle via `Bundle(for: BundledModelMarker.self)` without
/// copying weights into the App Group container.
public final class BundledModelMarker: Sendable {
    public init() {}
}

/// Verified resource descriptor recorded inside `BundledModelManifest.json` (Task 071a).
public struct BundledModelResourceDescriptor: Codable, Equatable, Sendable {
    public let path: String
    public let bytes: Int64
    public let sha256: String

    public init(path: String, bytes: Int64, sha256: String) {
        self.path = path
        self.bytes = bytes
        self.sha256 = sha256
    }
}

/// Parsed `BundledModelManifest.json` embedded inside `UnpolarBundledModel.framework`.
public struct BundledModelManifest: Codable, Equatable, Sendable {
    public let schema: Int
    public let status: String
    public let profile: String?
    public let platform: String?
    public let modelId: String?
    public let tupleSha256: String?
    public let capMiB: Int?
    public let releaseManifest: String?
    public let provenance: String?
    public let derivationRecord: String?
    public let weights: [BundledModelResourceDescriptor]

    private enum CodingKeys: String, CodingKey {
        case schema
        case status
        case profile
        case platform
        case modelId = "model_id"
        case tupleSha256 = "tuple_sha256"
        case capMiB = "cap_mib"
        case releaseManifest = "release_manifest"
        case provenance
        case derivationRecord = "derivation_record"
        case weights
    }
}

/// Privacy-safe summary proving a single read-only GGUF file was opened and mapped via `mmap(2)`.
public struct MappedWeightSummary: Codable, Equatable, Sendable {
    public let filename: String
    public let resolvedPath: String
    public let byteCount: Int64
    public let deviceId: UInt64
    public let inode: UInt64
    public let magicHeaderASCII: String
    public let isInsideBundledFramework: Bool

    public init(
        filename: String,
        resolvedPath: String,
        byteCount: Int64,
        deviceId: UInt64,
        inode: UInt64,
        magicHeaderASCII: String,
        isInsideBundledFramework: Bool
    ) {
        self.filename = filename
        self.resolvedPath = resolvedPath
        self.byteCount = byteCount
        self.deviceId = deviceId
        self.inode = inode
        self.magicHeaderASCII = magicHeaderASCII
        self.isInsideBundledFramework = isInsideBundledFramework
    }
}

/// Typed failure cases when resolving or read-only `mmap`-ing the bundled default GGUF.
public enum BundledModelMapError: Error, Equatable, Sendable {
    case missingResourceDirectory
    case missingWeightFile
    case multipleWeightFiles(Int)
    case openFailed(Int32)
    case statFailed(Int32)
    case emptyWeightFile
    case mmapFailed(Int32)
}

/// Read-only descriptor of the embedded `UnpolarBundledModel.framework` bundle.
public enum BundledModelBundle {
    public static let manifestFilename = "BundledModelManifest"
    public static let manifestExtension = "json"
    private static let magicHeaderLength = 4

    public static var bundle: Bundle {
        Bundle(for: BundledModelMarker.self)
    }

    public static var manifestURL: URL? {
        bundle.url(forResource: manifestFilename, withExtension: manifestExtension)
    }

    /// Reads `BundledModelManifest.json` via POSIX `open`/`read`/`close` (zero `Data(contentsOf:)`).
    public static func loadManifest() -> BundledModelManifest? {
        guard let url = manifestURL else {
            return nil
        }
        let descriptor = Darwin.open(url.path, O_RDONLY)
        guard descriptor >= 0 else {
            return nil
        }
        defer { _ = Darwin.close(descriptor) }
        var buffer = [UInt8](repeating: 0, count: 4096)
        var rawBytes = Data()
        while true {
            let count = Darwin.read(descriptor, &buffer, buffer.count)
            if count < 0 {
                return nil
            }
            if count == 0 {
                break
            }
            rawBytes.append(contentsOf: buffer[0..<count])
        }
        return try? JSONDecoder().decode(BundledModelManifest.self, from: rawBytes)
    }

    /// Returns any `.gguf` weight files embedded inside the framework bundle.
    /// Task 071a populates strictly one platform-specific default model per archive.
    public static func bundledWeightURLs() -> [URL] {
        guard let resourceURL = bundle.resourceURL?.resolvingSymlinksInPath() else {
            return []
        }
        guard
            let entries = try? FileManager.default.contentsOfDirectory(
                at: resourceURL,
                includingPropertiesForKeys: nil,
                options: [.skipsHiddenFiles]
            )
        else {
            return []
        }
        return
            entries
            .filter { $0.pathExtension.lowercased() == "gguf" }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
    }

    /// Resolves the single read-only `.gguf` weight file embedded inside `UnpolarBundledModel.framework`.
    public static func primaryWeightURL() throws(BundledModelMapError) -> URL {
        guard bundle.resourceURL != nil else {
            throw .missingResourceDirectory
        }
        let weights = bundledWeightURLs()
        if weights.isEmpty {
            throw .missingWeightFile
        }
        if weights.count > 1 {
            throw .multipleWeightFiles(weights.count)
        }
        return weights[0].resolvingSymlinksInPath()
    }

    /// Opens the single bundled `.gguf` read-only and maps it with `mmap(PROT_READ, MAP_PRIVATE)`
    /// to verify cross-process identity (`st_dev`, `st_ino`) and readable GGUF header without copying bytes.
    public static func probeReadOnlyMappedWeight() throws(BundledModelMapError) -> MappedWeightSummary {
        let weightURL = try primaryWeightURL()
        let descriptor = Darwin.open(weightURL.path, O_RDONLY)
        guard descriptor >= 0 else {
            throw .openFailed(errno)
        }
        defer { _ = Darwin.close(descriptor) }

        var statInfo = stat()
        guard Darwin.fstat(descriptor, &statInfo) == 0 else {
            throw .statFailed(errno)
        }
        guard statInfo.st_size >= Int64(magicHeaderLength) else {
            throw .emptyWeightFile
        }

        let mappedLength = Int(statInfo.st_size)
        guard
            let baseAddress = Darwin.mmap(nil, mappedLength, PROT_READ, MAP_PRIVATE, descriptor, 0),
            baseAddress != MAP_FAILED
        else {
            throw .mmapFailed(errno)
        }
        defer { _ = Darwin.munmap(baseAddress, mappedLength) }

        let headerBytes = UnsafeRawBufferPointer(start: baseAddress, count: magicHeaderLength)
        let magicASCII = String(bytes: headerBytes, encoding: .ascii) ?? ""
        let frameworkRoot = bundle.bundleURL.resolvingSymlinksInPath().path
        let insideFramework = weightURL.path.hasPrefix(frameworkRoot + "/")

        return MappedWeightSummary(
            filename: weightURL.lastPathComponent,
            resolvedPath: weightURL.path,
            byteCount: Int64(statInfo.st_size),
            deviceId: UInt64(statInfo.st_dev),
            inode: UInt64(statInfo.st_ino),
            magicHeaderASCII: magicASCII,
            isInsideBundledFramework: insideFramework
        )
    }
}
