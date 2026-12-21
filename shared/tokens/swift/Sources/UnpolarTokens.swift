// Generated from shared/tokens/tokens.json by `tools/repo gen-tokens` (GEN-01). Do not edit by hand.

import SwiftUI

/// Shared base typography sizes bound to platform Dynamic Type and system text styles (STYLE-01, P11).
public enum UnpolarTextSize: CaseIterable, Sendable {
    case title
    case text
    case note

    public var textStyle: Font.TextStyle {
        switch self {
        case .title: return .largeTitle
        case .text: return .body
        case .note: return .footnote
        }
    }

    public var font: Font {
        Font.system(textStyle)
    }
}

extension View {
    /// Apply a shared unpolar typography token bound to the native platform text style.
    public func unpolarFont(_ size: UnpolarTextSize) -> some View {
        font(size.font)
    }
}
