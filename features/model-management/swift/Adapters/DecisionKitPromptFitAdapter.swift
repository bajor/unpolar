import BasalRuntime
import DecisionContract
import Foundation
import ModelManagementDomain
import ModelPreparation
import SharedContracts

/// Lightweight containing-app `PromptFitPort` over `DecisionKit`'s `BoundTokenizerLoader`
/// and `Format2PromptTokenCounter` (`section 7`, `BUDGET-04`, `072a`).
///
/// Never loads GGUF weights or initializes Metal shaders.
public actor DecisionKitPromptFitAdapter: PromptFitPort {
    public struct BoundTokenizerSource: Sendable {
        public let tokenizerURL: URL
        public let binding: TokenizerDigestBinding
        public let spec: ProfileContractSpec
        public let nCtx: Int
        public let chatTemplate: Format2ChatTemplate

        public init(
            tokenizerURL: URL,
            binding: TokenizerDigestBinding,
            spec: ProfileContractSpec,
            nCtx: Int,
            chatTemplate: Format2ChatTemplate = .qwen35NoThinking
        ) {
            self.tokenizerURL = tokenizerURL
            self.binding = binding
            self.spec = spec
            self.nCtx = nCtx
            self.chatTemplate = chatTemplate
        }
    }

    private let loader: BoundTokenizerLoader
    private let sourceResolver: @Sendable (SharedContracts.ModelTuple) -> BoundTokenizerSource?

    public init(
        loader: BoundTokenizerLoader = BoundTokenizerLoader(),
        sourceResolver: @escaping @Sendable (SharedContracts.ModelTuple) -> BoundTokenizerSource?
    ) {
        self.loader = loader
        self.sourceResolver = sourceResolver
    }

    public func measurePromptFit(
        questionDraft: String,
        answersDraft: [String],
        activeModelTuple: SharedContracts.ModelTuple
    ) async -> Result<PromptFitResult, PromptFitError> {
        let trimmedQuestion = questionDraft.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedQuestion.isEmpty else {
            return .failure(.invalidQuestion("empty_question"))
        }
        let cleanedAnswers = answersDraft.map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
        guard (2...255).contains(cleanedAnswers.count),
            cleanedAnswers.allSatisfy({ !$0.isEmpty })
        else {
            return .failure(.invalidQuestion("invalid_answers"))
        }
        guard let source = sourceResolver(activeModelTuple) else {
            return .failure(.tokenizerUnavailable("no_bound_tokenizer_for_tuple"))
        }
        do {
            let tokenizer = try await loader.loadTokenizer(
                for: source.binding,
                tokenizerJSONURL: source.tokenizerURL
            )
            let counter = Format2PromptTokenCounter(
                tokenizer: tokenizer,
                chatTemplate: source.chatTemplate
            )
            let language = Format2Language.detect(state: "", instructions: trimmedQuestion)
            let question = try Format2Question(
                name: "prompt-fit",
                kind: .choice,
                instructions: trimmedQuestion,
                language: language,
                keys: cleanedAnswers,
                options: cleanedAnswers
            )
            let report = try counter.evaluatePromptFit(
                question: question,
                spec: source.spec,
                nCtx: source.nCtx,
                orders: 1
            )
            return .success(
                PromptFitResult(
                    filterTokens: report.emptyStatePromptTokens,
                    postTokenAllowance: report.remainingPostTokenAllowance,
                    maxContextTokens: report.nCtx,
                    minPostTokenAllowance: report.minPostTokenAllowance
                )
            )
        } catch let error as Format2PromptError {
            return .failure(.invalidQuestion(error.description))
        } catch {
            return .failure(.tokenizerUnavailable("tokenizer_load_failed"))
        }
    }

    public func clearCache() async {
        await loader.clearCache()
    }
}
