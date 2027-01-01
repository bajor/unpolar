import DecisionContract
import ModelAdmission
import SharedContracts

/// Pure mapping between `SharedContracts` mirror DTOs and `DecisionKit.DecisionContract` types (`DEP-01`, `PURE-01`).
public enum DecisionContractBridge: Sendable {
    public static func toEngineProfile(_ profile: ModelProfile) -> ModelProfileKind {
        switch profile {
        case .iosDecision: return .iosDecision
        case .macosDecision: return .macosDecision
        }
    }

    public static func toProductProfile(_ profile: ModelProfileKind) -> ModelProfile {
        switch profile {
        case .iosDecision: return .iosDecision
        case .macosDecision: return .macosDecision
        }
    }

    public static func toEngineDigest(
        _ digest: SharedContracts.SHA256Digest
    ) -> DecisionContract.SHA256Digest {
        guard let converted = DecisionContract.SHA256Digest(rawValue: digest.rawValue) else {
            preconditionFailure(
                "SharedContracts.SHA256Digest invariant guarantees 64 lowercase hex characters")
        }
        return converted
    }

    public static func toProductDigest(
        _ digest: DecisionContract.SHA256Digest,
        field: String = "sha256"
    ) throws(ContractDecodeError) -> SharedContracts.SHA256Digest {
        try SharedContracts.SHA256Digest(digest.rawValue, field: field)
    }

    public static func toProductLanguage(_ language: DecisionLanguage) -> PromptLanguage {
        switch language {
        case .english: return .english
        case .polish: return .polish
        }
    }

    public static func toEngineModelTuple(
        _ tuple: SharedContracts.ModelTuple,
        runtimeBinaryDigest: SharedContracts.SHA256Digest,
        nUbatch: Int
    ) throws(PreparationStampValidationError) -> DecisionContract.ModelTuple {
        try DecisionContract.ModelTuple(
            profile: toEngineProfile(tuple.profile),
            tupleSHA256: toEngineDigest(tuple.tupleSha256),
            tokenizerDigest: toEngineDigest(tuple.tokenizerSha256),
            runtimeBinaryDigest: toEngineDigest(runtimeBinaryDigest),
            nUbatch: nUbatch
        )
    }

    public static func toEngineQuestion(
        _ question: SharedContracts.PromptQuestion
    ) throws(PromptQuestionValidationError) -> DecisionContract.PromptQuestion {
        try DecisionContract.PromptQuestion(
            questionText: question.question,
            answers: question.answers
        )
    }

    public static func toProductObservation(
        _ observation: DecisionContract.FilterObservation,
        expectedQuestionDigest: SharedContracts.SHA256Digest,
        modelTupleSha256: SharedContracts.SHA256Digest
    ) -> InferenceObservationOutcome {
        switch observation {
        case .unavailable(let reason):
            let mapped: ObservationUnavailableReason =
                switch reason {
                case .notLoaded, .modelTupleMismatch: .modelNotReady
                case .promptTooLong: .promptTooLong
                case .decodeFailed, .nonFiniteReadout, .invalidPrompt: .inferenceFailed
                }
            return InferenceObservationOutcome(
                observation: .unavailable(mapped),
                language: nil,
                stateReuseUsed: false,
                stateWasCapped: false
            )
        case .answered(let rawProbs, _, let provenance):
            let language = toProductLanguage(provenance.language)
            var probabilities: [Probability] = []
            probabilities.reserveCapacity(rawProbs.count)
            for raw in rawProbs {
                guard let prob = try? Probability(Double(raw)) else {
                    return InferenceObservationOutcome(
                        observation: .unavailable(.inferenceFailed),
                        language: language,
                        stateReuseUsed: provenance.stateReuseUsed,
                        stateWasCapped: provenance.stateWasCapped
                    )
                }
                probabilities.append(prob)
            }
            let answered =
                (try? SharedContracts.FilterObservation.makeAnswered(
                    probabilities: probabilities,
                    questionDigest: expectedQuestionDigest,
                    modelTupleSha256: modelTupleSha256
                )) ?? .unavailable(.inferenceFailed)
            return InferenceObservationOutcome(
                observation: answered,
                language: language,
                stateReuseUsed: provenance.stateReuseUsed,
                stateWasCapped: provenance.stateWasCapped
            )
        }
    }
}

/// Pure bridge evaluating product `PreparationStampRecord` against compiled `DecisionContract` constants (`072a`).
public enum PreparationStampBridge: Sendable {
    /// Compiled `ArtifactValidation` version from pinned `DecisionKit.ModelAdmission`.
    public static let compiledArtifactValidationVersion: Int = ArtifactValidation.version

    public static func toEngineStamp(
        _ record: PreparationStampRecord
    ) -> DecisionContract.PreparationStamp? {
        guard let versionInt = Int(record.artifactValidationVersion), versionInt > 0 else {
            return nil
        }
        return try? DecisionContract.PreparationStamp(
            artifactDigest: DecisionContractBridge.toEngineDigest(record.artifactDigest),
            artifactValidationVersion: versionInt,
            runtimeBinaryDigest: DecisionContractBridge.toEngineDigest(record.runtimeBinaryDigest),
            tokenizerDigest: DecisionContractBridge.toEngineDigest(record.tokenizerDigest),
            nUbatch: record.nUbatch
        )
    }

    public static func toProductRecord(
        _ stamp: DecisionContract.PreparationStamp,
        stampRevision: Int64
    ) throws -> PreparationStampRecord {
        let artifact = try DecisionContractBridge.toProductDigest(
            stamp.artifactDigest, field: "artifactDigest")
        let runtime = try DecisionContractBridge.toProductDigest(
            stamp.runtimeBinaryDigest, field: "runtimeBinaryDigest"
        )
        let tokenizer = try DecisionContractBridge.toProductDigest(
            stamp.tokenizerDigest, field: "tokenizerDigest"
        )
        return try PreparationStampRecord(
            stampRevision: stampRevision,
            artifactDigest: artifact,
            artifactValidationVersion: String(stamp.artifactValidationVersion),
            runtimeBinaryDigest: runtime,
            tokenizerDigest: tokenizer,
            nUbatch: stamp.nUbatch
        )
    }

    /// Evaluates a persisted `PreparationStampRecord` against compiled build constants (`B3`, ADR-0064 decision 11).
    /// Deliberately ignores OS build and app build number so routine app-build updates stay `.usable`.
    public static func evaluate(
        _ record: PreparationStampRecord?,
        against expected: PreparationConstants
    ) -> PreparationReadiness {
        guard let record else {
            return .needsPreparation(.missingStamp)
        }
        guard let engineStamp = toEngineStamp(record) else {
            return .needsPreparation(.corruptedStamp("invalid_artifact_validation_version"))
        }
        return DecisionContract.PreparationStamp.evaluate(engineStamp, against: expected)
    }

    /// Builds expected `PreparationConstants` for a profile's bundled release manifest and active runtime slice.
    public static func expectedConstants(
        for manifest: ReleaseArtifactManifest,
        spec: ProfileContractSpec,
        slice: RuntimeSlice
    ) -> PreparationConstants? {
        guard let profileEntry = manifest.profiles.first(where: { $0.profile == spec.profile.rawValue }),
            let tokenizerBlob = manifest.blobs.first(where: { $0.path == profileEntry.tokenizerPath }),
            let runtimeBinaryDigest = spec.envelope.buildBinarySHA256[slice.rawValue] ?? nil,
            let nUbatch = spec.envelope.nUbatch
        else {
            return nil
        }
        return try? PreparationConstants(
            artifactDigest: profileEntry.tupleSHA256,
            artifactValidationVersion: ArtifactValidation.version,
            runtimeBinaryDigest: runtimeBinaryDigest,
            tokenizerDigest: tokenizerBlob.sha256,
            nUbatch: nUbatch
        )
    }

    /// Builds privacy-safe `ActiveModelIdentity` for `Legal & About` provenance display (`072a`, `074`).
    public static func makeActiveModelIdentity(
        manifest: ReleaseArtifactManifest,
        profileSpec: ProfileContractSpec,
        modelId: String,
        expectedConstants: PreparationConstants
    ) -> ActiveModelIdentity? {
        guard
            let profileEntry = manifest.profiles.first(where: { $0.profile == profileSpec.profile.rawValue }),
            let tupleSha = try? DecisionContractBridge.toProductDigest(profileEntry.tupleSHA256),
            let tokSha = try? DecisionContractBridge.toProductDigest(expectedConstants.tokenizerDigest),
            let rtSha = try? DecisionContractBridge.toProductDigest(expectedConstants.runtimeBinaryDigest)
        else {
            return nil
        }
        return ActiveModelIdentity(
            profile: DecisionContractBridge.toProductProfile(profileSpec.profile),
            releaseId: manifest.releaseID,
            modelId: modelId,
            modelFilename: profileEntry.modelPath,
            tupleSha256: tupleSha,
            tokenizerSha256: tokSha,
            runtimeBinaryDigest: rtSha,
            artifactValidationVersion: expectedConstants.artifactValidationVersion,
            nUbatch: expectedConstants.nUbatch
        )
    }
}

/// Pure RFC 8259 parser decoding `<profile>.release.json` into `DecisionContract.ReleaseArtifactManifest` (`PURE-01`).
public enum ReleaseManifestParser: Sendable {
    public enum ParseError: Error, Equatable, Sendable {
        case invalidJSON
        case missingField(String)
        case invalidField(String)
    }

    private static let allowedReleaseKeys: Set<String> = [
        "schema", "kind", "release_kind", "release_id", "sequence", "created_at", "key_id",
        "audience", "stream_id", "trained_filters", "suggested_filters", "blobs", "profiles",
    ]
    private static let allowedBlobKeys: Set<String> = ["path", "bytes", "sha256"]
    private static let allowedMinOSKeys: Set<String> = ["ios", "ipados", "macos"]
    private static let allowedProfileKeys: Set<String> = [
        "profile", "format", "runtime", "derivation", "ledger_load_increment", "tuple_sha256",
        "model_path", "tokenizer_path", "basal_json_path", "chat_template_path", "calibration_path",
        "provenance_path", "basal_base_sha256", "fused_adapter_sha256", "input_contract_sha256",
        "runtime_envelope_sha256", "min_app_version", "min_os_versions", "derived_from",
        "derivation_recipe_sha256", "derivation_record_sha256", "training_dataset_sha256",
        "measurement_record_sha256",
    ]

    public static func decode(utf8Bytes: [UInt8]) throws(ParseError) -> ReleaseArtifactManifest {
        let root = try parseRootObject(utf8Bytes: utf8Bytes)
        try rejectUnknownKeys(root, allowed: allowedReleaseKeys)
        let releaseKindRaw = try requireString(root, "release_kind")
        guard let releaseKind = ReleaseKind(rawValue: releaseKindRaw) else {
            throw .invalidField("release_kind")
        }
        let blobs = try decodeArray(root, key: "blobs", transform: decodeBlob)
        let profiles = try decodeArray(root, key: "profiles", transform: decodeProfile)
        try rejectNonEmptyArray(root["trained_filters"], field: "trained_filters")
        let suggestedFilters = try decodeSuggestedFilters(root["suggested_filters"])
        return ReleaseArtifactManifest(
            schema: try requireInt(root, "schema"),
            kind: try requireString(root, "kind"),
            releaseKind: releaseKind,
            releaseID: try requireString(root, "release_id"),
            sequence: try requireUInt64(root, "sequence"),
            createdAt: try optionalString(root, "created_at"),
            keyID: try optionalString(root, "key_id"),
            audience: try requireString(root, "audience"),
            streamID: try requireString(root, "stream_id"),
            trainedFilters: [],
            suggestedFilters: suggestedFilters,
            blobs: blobs,
            profiles: profiles
        )
    }

    private static func rejectUnknownKeys(
        _ map: [String: PureJSONValue],
        allowed: Set<String>
    ) throws(ParseError) {
        for key in map.keys where !allowed.contains(key) {
            throw .invalidField(key)
        }
    }

    private static func rejectNonEmptyArray(_ value: PureJSONValue?, field: String) throws(ParseError) {
        guard let value else { return }
        guard case .array(let arr) = value, arr.isEmpty else { throw .invalidField(field) }
    }

    private static func decodeSuggestedFilters(
        _ value: PureJSONValue?
    ) throws(ParseError) -> [SuggestedFilterEntry] {
        guard let value else { return [] }
        guard case .array(let list) = value else { throw .invalidField("suggested_filters") }
        var entries: [SuggestedFilterEntry] = []
        entries.reserveCapacity(list.count)
        for item in list {
            entries.append(try decodeOneSuggestedFilter(item))
        }
        return entries
    }

    private static func decodeOneSuggestedFilter(
        _ value: PureJSONValue
    ) throws(ParseError) -> SuggestedFilterEntry {
        guard case .object(let map) = value else { throw .invalidField("suggested_filters") }
        try rejectUnknownKeys(map, allowed: ["filter", "hiding_answers", "cluster_size"])
        guard case .object(let filterMap)? = map["filter"] else {
            throw .missingField("suggested_filters.filter")
        }
        try rejectUnknownKeys(filterMap, allowed: ["id", "question", "answers"])
        let answers = try requireStringArray(filterMap, "answers")
        let hiding = try requireStringArray(map, "hiding_answers")
        return SuggestedFilterEntry(
            filter: FilterSpecEntry(
                id: try requireString(filterMap, "id"),
                question: try requireString(filterMap, "question"),
                answers: answers
            ),
            hidingAnswers: hiding,
            clusterSize: try requireUInt64(map, "cluster_size")
        )
    }

    private static func requireStringArray(
        _ map: [String: PureJSONValue],
        _ key: String
    ) throws(ParseError) -> [String] {
        guard case .array(let items)? = map[key] else { throw .missingField(key) }
        var result: [String] = []
        result.reserveCapacity(items.count)
        for item in items {
            guard case .string(let text) = item else { throw .invalidField(key) }
            result.append(text)
        }
        return result
    }

    private static func parseRootObject(utf8Bytes: [UInt8]) throws(ParseError) -> [String: PureJSONValue] {
        let parsed: PureJSONValue
        do {
            parsed = try PureJSON.parse(utf8Bytes: utf8Bytes)
        } catch {
            throw .invalidJSON
        }
        guard case .object(let root) = parsed else {
            throw .invalidJSON
        }
        return root
    }

    private static func decodeArray<T>(
        _ root: [String: PureJSONValue],
        key: String,
        transform: (PureJSONValue) throws(ParseError) -> T
    ) throws(ParseError) -> [T] {
        guard case .array(let rawItems)? = root[key] else {
            throw .missingField(key)
        }
        var results: [T] = []
        results.reserveCapacity(rawItems.count)
        for item in rawItems {
            results.append(try transform(item))
        }
        return results
    }

    private static func decodeBlob(_ value: PureJSONValue) throws(ParseError) -> BlobEntry {
        guard case .object(let map) = value else {
            throw .invalidField("blobs")
        }
        try rejectUnknownKeys(map, allowed: allowedBlobKeys)
        return BlobEntry(
            path: try requireString(map, "path"),
            bytes: try requireUInt64(map, "bytes"),
            sha256: try requireDigest(map, "sha256")
        )
    }

    private static func decodeProfile(_ value: PureJSONValue) throws(ParseError) -> ProfileArtifactManifest {
        guard case .object(let map) = value else {
            throw .invalidField("profiles")
        }
        try rejectUnknownKeys(map, allowed: allowedProfileKeys)
        let derivRaw = try requireString(map, "derivation")
        guard let derivation = ModelDerivationKind(rawValue: derivRaw) else {
            throw .invalidField("derivation")
        }
        guard case .object(let minOSMap)? = map["min_os_versions"] else {
            throw .missingField("min_os_versions")
        }
        try rejectUnknownKeys(minOSMap, allowed: allowedMinOSKeys)
        let minOS = MinOSVersions(
            ios: try optionalString(minOSMap, "ios"),
            ipados: try optionalString(minOSMap, "ipados"),
            macos: try optionalString(minOSMap, "macos")
        )
        return ProfileArtifactManifest(
            profile: try requireString(map, "profile"),
            format: try requireString(map, "format"),
            runtime: try requireString(map, "runtime"),
            derivation: derivation,
            ledgerLoadIncrement: try requireUInt64(map, "ledger_load_increment"),
            tupleSHA256: try requireDigest(map, "tuple_sha256"),
            modelPath: try requireString(map, "model_path"),
            tokenizerPath: try requireString(map, "tokenizer_path"),
            basalJSONPath: try requireString(map, "basal_json_path"),
            chatTemplatePath: try requireString(map, "chat_template_path"),
            calibrationPath: try requireString(map, "calibration_path"),
            provenancePath: try requireString(map, "provenance_path"),
            basalBaseSHA256: try requireDigest(map, "basal_base_sha256"),
            fusedAdapterSHA256: try optionalDigest(map, "fused_adapter_sha256"),
            inputContractSHA256: try requireDigest(map, "input_contract_sha256"),
            runtimeEnvelopeSHA256: try requireDigest(map, "runtime_envelope_sha256"),
            minAppVersion: try requireString(map, "min_app_version"),
            minOSVersions: minOS,
            derivedFrom: try optionalDigest(map, "derived_from"),
            derivationRecipeSHA256: try optionalDigest(map, "derivation_recipe_sha256"),
            derivationRecordSHA256: try optionalDigest(map, "derivation_record_sha256"),
            measurementRecordSHA256: try optionalDigest(map, "measurement_record_sha256")
        )
    }

    private static func requireString(
        _ map: [String: PureJSONValue],
        _ key: String
    ) throws(ParseError) -> String {
        guard case .string(let value)? = map[key], !value.isEmpty else {
            throw .missingField(key)
        }
        return value
    }

    private static func optionalString(
        _ map: [String: PureJSONValue],
        _ key: String
    ) throws(ParseError) -> String? {
        guard let rawValue = map[key] else { return nil }
        if case .null = rawValue { return nil }
        guard case .string(let value) = rawValue, !value.isEmpty else {
            throw .invalidField(key)
        }
        return value
    }

    private static func requireInt(_ map: [String: PureJSONValue], _ key: String) throws(ParseError) -> Int {
        guard case .int(let raw)? = map[key], let exact = Int(exactly: raw) else {
            throw .missingField(key)
        }
        return exact
    }

    private static func requireUInt64(
        _ map: [String: PureJSONValue],
        _ key: String
    ) throws(ParseError) -> UInt64 {
        guard case .int(let raw)? = map[key], raw >= 0 else {
            throw .missingField(key)
        }
        return UInt64(raw)
    }

    private static func requireDigest(
        _ map: [String: PureJSONValue],
        _ key: String
    ) throws(ParseError) -> DecisionContract.SHA256Digest {
        let raw = try requireString(map, key)
        guard let digest = DecisionContract.SHA256Digest(rawValue: raw) else {
            throw .invalidField(key)
        }
        return digest
    }

    private static func optionalDigest(
        _ map: [String: PureJSONValue],
        _ key: String
    ) throws(ParseError) -> DecisionContract.SHA256Digest? {
        guard let rawValue = map[key] else { return nil }
        if case .null = rawValue { return nil }
        guard case .string(let raw) = rawValue, let digest = DecisionContract.SHA256Digest(rawValue: raw)
        else {
            throw .invalidField(key)
        }
        return digest
    }
}
