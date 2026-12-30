import SharedContracts

/// Pure Swift Mozilla Public Suffix List (ICANN + PRIVATE) parser and domain resolver (`PURE-01`, `080a`).
/// Matches `tools/repo/psl.py` and `@unpolar/sites-contract/site-document` `parsePublicSuffixList` 1:1.
public struct PublicSuffixList: Equatable, Hashable, Sendable {
    private static let punycodeBase = 36
    private static let punycodeTMin = 1
    private static let punycodeTMax = 26
    private static let punycodeSkew = 38
    private static let punycodeDamp = 700
    private static let punycodeInitialBias = 72
    private static let punycodeInitialN: UInt32 = 128

    private let exactRules: Set<String>
    private let wildcardRules: Set<String>
    private let exceptionRules: Set<String>

    public init(pslText: String) {
        var exact: Set<String> = []
        var wildcard: Set<String> = []
        var exception: Set<String> = []

        for rawLine in pslText.split(whereSeparator: { $0 == "\n" || $0 == "\r" }) {
            let trimmed = Self.trimAsciiWhitespace(rawLine)
            guard !trimmed.isEmpty, !trimmed.hasPrefix("//") else { continue }
            let token = trimmed.split(whereSeparator: Self.isAsciiWhitespace).first.map(String.init) ?? ""
            guard !token.isEmpty else { continue }
            if token.hasPrefix("!") {
                if let labels = Self.normalizeLabels(String(token.dropFirst())) {
                    exception.insert(labels.joined(separator: "."))
                }
            } else if token.hasPrefix("*.") {
                if let labels = Self.normalizeLabels(String(token.dropFirst(2))) {
                    wildcard.insert(labels.joined(separator: "."))
                }
            } else if let labels = Self.normalizeLabels(token) {
                exact.insert(labels.joined(separator: "."))
            }
        }
        self.exactRules = exact
        self.wildcardRules = wildcard
        self.exceptionRules = exception
    }

    /// Resolves the lowercase registrable domain string for `host`, or `nil` if `host` is a public suffix or invalid.
    public func registrableDomainString(for host: String) -> String? {
        let trimmed = host.hasSuffix(".") ? String(host.dropLast()) : host
        guard let asciiLabels = Self.normalizeLabels(trimmed) else { return nil }
        let suffixLen = publicSuffixLength(asciiLabels)
        guard asciiLabels.count > suffixLen else { return nil }
        let rawLabels = trimmed.lowercased().split(separator: ".", omittingEmptySubsequences: false).map(
            String.init)
        return rawLabels.suffix(suffixLen + 1).joined(separator: ".")
    }

    /// Resolves a validated `RegistrableDomain` for a lowercase ASCII `host`, or `nil` when none exists.
    public func registrableDomain(for host: String) -> RegistrableDomain? {
        guard let domainString = registrableDomainString(for: host) else { return nil }
        return try? RegistrableDomain(domainString)
    }

    private func publicSuffixLength(_ labels: [String]) -> Int {
        var bestLen = 1
        for start in 0..<labels.count {
            let suffix = Array(labels[start...])
            let key = suffix.joined(separator: ".")
            if exceptionRules.contains(key) {
                return suffix.count - 1
            }
            if exactRules.contains(key) && suffix.count > bestLen {
                bestLen = suffix.count
            }
            if suffix.count >= 2 {
                let tailKey = suffix.dropFirst().joined(separator: ".")
                if wildcardRules.contains(tailKey) && suffix.count > bestLen {
                    bestLen = suffix.count
                }
            }
        }
        return bestLen
    }

    private static func isAsciiWhitespace(_ char: Character) -> Bool {
        char == " " || char == "\t" || char == "\r" || char == "\n"
    }

    private static func trimAsciiWhitespace(_ raw: Substring) -> Substring {
        var start = raw.startIndex
        var end = raw.endIndex
        while start < end && isAsciiWhitespace(raw[start]) {
            start = raw.index(after: start)
        }
        while end > start {
            let prev = raw.index(before: end)
            if !isAsciiWhitespace(raw[prev]) { break }
            end = prev
        }
        return raw[start..<end]
    }

    private static func normalizeLabels(_ raw: String) -> [String]? {
        guard !raw.isEmpty, !raw.hasPrefix(".") else { return nil }
        let parts = raw.lowercased().split(separator: ".", omittingEmptySubsequences: false)
        var encoded: [String] = []
        encoded.reserveCapacity(parts.count)
        for part in parts {
            guard let ascii = encodeAsciiLabel(String(part)) else { return nil }
            encoded.append(ascii)
        }
        return encoded
    }

    private static func encodeAsciiLabel(_ label: String) -> String? {
        guard !label.isEmpty else { return nil }
        if label.unicodeScalars.allSatisfy({ $0.value <= 0x7f }) {
            return label
        }
        return punycodeEncodeLabel(label)
    }

    private static func encodeBasicDigit(_ digit: Int) -> Character {
        let ascii: UInt32 = digit < 26 ? UInt32(digit + 97) : UInt32(digit - 26 + 48)
        return Character(Unicode.Scalar(ascii)!)
    }

    private static func adaptBias(delta: Int, numPoints: Int, firstTime: Bool) -> Int {
        var adjusted = firstTime ? (delta / punycodeDamp) : (delta >> 1)
        adjusted += adjusted / numPoints
        var factor = 0
        let threshold = ((punycodeBase - punycodeTMin) * punycodeTMax) >> 1
        while adjusted > threshold {
            adjusted /= (punycodeBase - punycodeTMin)
            factor += punycodeBase
        }
        return factor + ((punycodeBase - punycodeTMin + 1) * adjusted) / (adjusted + punycodeSkew)
    }

    private static func punycodeEncodeLabel(_ label: String) -> String {
        let codePoints = label.unicodeScalars.map(\.value)
        var output: [Character] = []
        for codePoint in codePoints where codePoint < 0x80 {
            output.append(Character(Unicode.Scalar(codePoint)!))
        }
        let basicLength = output.count
        var handled = basicLength
        if basicLength > 0 { output.append("-") }

        var currentN = punycodeInitialN
        var delta = 0
        var bias = punycodeInitialBias

        while handled < codePoints.count {
            var minCodePoint = UInt32.max
            for codePoint in codePoints where codePoint >= currentN && codePoint < minCodePoint {
                minCodePoint = codePoint
            }
            delta += Int(minCodePoint - currentN) * (handled + 1)
            currentN = minCodePoint

            for codePoint in codePoints {
                if codePoint < currentN {
                    delta += 1
                } else if codePoint == currentN {
                    output.append(contentsOf: encodePunycodeDeltas(delta: delta, bias: bias))
                    bias = adaptBias(delta: delta, numPoints: handled + 1, firstTime: handled == basicLength)
                    delta = 0
                    handled += 1
                }
            }
            delta += 1
            currentN += 1
        }
        return "xn--" + String(output)
    }

    private static func encodePunycodeDeltas(delta: Int, bias: Int) -> [Character] {
        var encoded: [Character] = []
        var quotient = delta
        var kVal = punycodeBase
        while true {
            let threshold: Int
            if kVal <= bias {
                threshold = punycodeTMin
            } else if kVal >= bias + punycodeTMax {
                threshold = punycodeTMax
            } else {
                threshold = kVal - bias
            }
            if quotient < threshold { break }
            let span = punycodeBase - threshold
            encoded.append(encodeBasicDigit(threshold + ((quotient - threshold) % span)))
            quotient = (quotient - threshold) / span
            kVal += punycodeBase
        }
        encoded.append(encodeBasicDigit(quotient))
        return encoded
    }
}
