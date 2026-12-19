import Foundation

/// Compiled Mach-O anchor inside `UnpolarBundledModel.framework` (ADR-0064 decision 11).
///
/// Both the containing app and sandboxed extensions/XPC services resolve the single
/// read-only embedded model bundle via `Bundle(for: BundledModelMarker.self)` without
/// copying weights into the App Group container.
public final class BundledModelMarker: Sendable {
    public init() {}
}

/// Read-only descriptor of the embedded `UnpolarBundledModel.framework` bundle.
public enum BundledModelBundle {
    public static let manifestFilename = "BundledModelManifest"
    public static let manifestExtension = "json"

    public static var bundle: Bundle {
        Bundle(for: BundledModelMarker.self)
    }

    public static var manifestURL: URL? {
        bundle.url(forResource: manifestFilename, withExtension: manifestExtension)
    }

    /// Returns any `.gguf` weight files embedded inside the framework bundle.
    /// In task 018 (skeleton), this must always be empty; task 071a populates one
    /// platform-specific default model per archive.
    public static func bundledWeightURLs() -> [URL] {
        guard let resourceURL = bundle.resourceURL else {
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
        return entries.filter { $0.pathExtension.lowercased() == "gguf" }
    }
}
