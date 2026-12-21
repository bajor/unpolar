import SwiftUI
import Testing
import Tokens

@Suite("Shared typography tokens @task-P11 @entry-tokens-20261221-01")
struct TokensTests {
    @MainActor
    @Test("Rendered token hierarchy preserves title > text > note heights @task-P11")
    func renderedTokenHierarchyPreservesDistinctSizes() throws {
        #if os(macOS)
            let titleHeight = try #require(ImageRenderer(content: Text("Sample").unpolarFont(.title)).cgImage)
                .height
            let textHeight = try #require(ImageRenderer(content: Text("Sample").unpolarFont(.text)).cgImage)
                .height
            let noteHeight = try #require(ImageRenderer(content: Text("Sample").unpolarFont(.note)).cgImage)
                .height
        #elseif os(iOS)
            let titleHeight = try #require(ImageRenderer(content: Text("Sample").unpolarFont(.title)).uiImage)
                .size.height
            let textHeight = try #require(ImageRenderer(content: Text("Sample").unpolarFont(.text)).uiImage)
                .size.height
            let noteHeight = try #require(ImageRenderer(content: Text("Sample").unpolarFont(.note)).uiImage)
                .size.height
        #endif
        #expect(titleHeight > textHeight)
        #expect(textHeight > noteHeight)
    }
}
