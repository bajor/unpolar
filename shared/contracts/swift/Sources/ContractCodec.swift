/// Strict handwritten Swift decoder and canonical encoder for R1 messages and DTOs (`CON-01`).
public enum ContractCodec: Sendable {
    /// Decodes a versioned R1 wire message from UTF-8 JSON bytes with strict field/type/bound checks.
    public static func decodeMessage(
        utf8Bytes: [UInt8],
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) -> ContractMessage {
        let root = try PureJSON.parse(utf8Bytes: utf8Bytes)
        let obj = try requireObject(root, field: "root")
        try rejectForbiddenAndGenericKeys(obj, isRoot: true)

        let schemaVersion = try decodeSchemaVersion(obj)
        let caps = try decodeCapabilities(obj)
        let messageType = try requireString(obj, key: "type")
        guard let allowedFields = ContractBoundaryPolicy.r1MessageFields[messageType] else {
            throw ContractDecodeError(
                code: .invalidEnum,
                field: "type",
                detail: "Unknown R1 message type '\(messageType)'."
            )
        }
        try requireExactKeys(obj, allowed: allowedFields)

        let body = try decodeMessageBody(
            type: messageType,
            obj: obj,
            rawByteCount: utf8Bytes.count,
            limits: limits
        )
        return try ContractMessage(
            schemaVersion: schemaVersion,
            requiredCapabilities: caps,
            body: body
        )
    }

    /// Encodes a `ContractMessage` to deterministic canonical UTF-8 JSON bytes.
    public static func encodeMessage(_ message: ContractMessage) -> [UInt8] {
        PureJSON.encodeCanonicalUTF8(encodeMessageToJSON(message))
    }

    /// Decodes a standalone `PreviewQuestionDTO` JSON document (strict, `CON-01`).
    public static func decodePreviewQuestion(
        utf8Bytes: [UInt8],
        limits: ResolvedContractLimits = ContractLimits.fixtureDefaults
    ) throws(ContractDecodeError) -> PreviewQuestionDTO {
        let root = try PureJSON.parse(utf8Bytes: utf8Bytes)
        return try decodePreviewQuestionObject(root, field: "root", limits: limits)
    }

    /// Encodes a `PreviewQuestionDTO` to deterministic canonical UTF-8 JSON bytes.
    public static func encodePreviewQuestion(_ dto: PreviewQuestionDTO) -> [UInt8] {
        PureJSON.encodeCanonicalUTF8(encodePreviewQuestionJSON(dto))
    }

    /// Decodes a standalone `ModelTuple` JSON document (strict, `CON-01`).
    public static func decodeModelTuple(utf8Bytes: [UInt8]) throws(ContractDecodeError) -> ModelTuple {
        let root = try PureJSON.parse(utf8Bytes: utf8Bytes)
        return try decodeModelTupleObject(root, field: "root")
    }

    /// Encodes a `ModelTuple` to deterministic canonical UTF-8 JSON bytes.
    public static func encodeModelTuple(_ tuple: ModelTuple) -> [UInt8] {
        PureJSON.encodeCanonicalUTF8(encodeModelTupleJSON(tuple))
    }
}

extension ContractCodec {
    private static func decodeSchemaVersion(
        _ obj: [String: PureJSONValue]
    ) throws(ContractDecodeError) -> ContractSchemaVersion {
        let versionRaw = try requireString(obj, key: "schemaVersion")
        let schemaVersion: ContractSchemaVersion
        do {
            schemaVersion = try ContractSchemaVersion.parse(versionRaw)
        } catch {
            throw ContractDecodeError(
                code: .unsupportedVersion,
                field: "schemaVersion",
                detail: "Malformed schemaVersion '\(versionRaw)'."
            )
        }
        guard schemaVersion.major == ContractBoundaryPolicy.supportedMajor,
            schemaVersion.minor <= ContractBoundaryPolicy.maxSupportedMinor
        else {
            throw ContractDecodeError(
                code: .unsupportedVersion,
                field: "schemaVersion",
                detail: "Unsupported schemaVersion '\(schemaVersion.canonicalString)'."
            )
        }
        return schemaVersion
    }

    static func decodeMessageBody(
        type: String,
        obj: [String: PureJSONValue],
        rawByteCount: Int,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> ContractMessageBody {
        if let inference = try decodeInferenceOrWindowBody(
            type: type,
            obj: obj,
            rawByteCount: rawByteCount,
            limits: limits
        ) {
            return inference
        }
        if let control = try decodeNativeControlBody(
            type: type,
            obj: obj,
            rawByteCount: rawByteCount,
            limits: limits
        ) {
            return control
        }
        return .extensionMessage(try decodeExtensionMessage(type: type, obj: obj, limits: limits))
    }

    private static func decodeInferenceOrWindowBody(
        type: String,
        obj: [String: PureJSONValue],
        rawByteCount: Int,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> ContractMessageBody? {
        switch type {
        case "Warmup":
            return .nativeRequest(.warmup(try decodeWarmupRequest(obj, limits: limits)))
        case "WarmupResponse":
            return .nativeResponse(.warmup(try decodeWarmupResponse(obj)))
        case "ItemBatch":
            guard rawByteCount <= limits.nativeBatchMaxBytes else {
                throw ContractDecodeError(
                    code: .utf8ByteBoundExceeded,
                    field: "root",
                    detail: "ItemBatch exceeds native_batch_max_bytes (\(limits.nativeBatchMaxBytes))."
                )
            }
            return .nativeRequest(.itemBatch(try decodeItemBatchRequest(obj, limits: limits)))
        case "ItemBatchResponse":
            return .nativeResponse(.itemBatch(try decodeItemBatchResponse(obj, limits: limits)))
        case "Window":
            return .nativeRequest(
                .window(
                    WindowUpdateRequest(
                        requestId: try RequestId(try requireString(obj, key: "requestId")),
                        window: try decodeWindow(obj["window"], field: "window", limits: limits)
                    )
                )
            )
        case "WindowAck":
            return .nativeResponse(
                .window(
                    try WindowAckResponse(
                        requestId: try RequestId(try requireString(obj, key: "requestId")),
                        token: try decodeToken(obj["token"], field: "token"),
                        acceptedSequence: try requireInt64(obj, key: "acceptedSequence")
                    )
                )
            )
        default:
            return nil
        }
    }

    private static func decodeNativeControlBody(
        type: String,
        obj: [String: PureJSONValue],
        rawByteCount: Int,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> ContractMessageBody? {
        switch type {
        case "Supersede":
            return .nativeRequest(.supersede(try decodeSupersede(obj)))
        case "SupersedeAck":
            return .nativeResponse(.supersede(try decodeSupersedeAck(obj)))
        case "GetSiteStatus":
            try checkControlPayloadCap(rawByteCount, limits: limits)
            return .nativeRequest(.getSiteStatus(try decodeGetSiteStatusRequest(obj)))
        case "GetSiteStatusResponse":
            return .nativeResponse(.getSiteStatus(try decodeGetSiteStatusResponse(obj, limits: limits)))
        case "SetSiteFiltering":
            try checkControlPayloadCap(rawByteCount, limits: limits)
            return .nativeRequest(.setSiteFiltering(try decodeSetSiteFiltering(obj)))
        case "SetFiltering":
            try checkControlPayloadCap(rawByteCount, limits: limits)
            return .nativeRequest(.setFiltering(try decodeSetFiltering(obj)))
        case "SetFilteringResponse":
            return .nativeResponse(.setFiltering(try decodeSetFilteringResponse(obj)))
        case "MarkSeen":
            try checkControlPayloadCap(rawByteCount, limits: limits)
            return .nativeRequest(.markSeen(try decodeMarkSeen(obj)))
        case "MarkSeenAck":
            return .nativeResponse(.markSeen(try decodeMarkSeenAck(obj)))
        default:
            return nil
        }
    }

    private static func decodeExtensionMessage(
        type: String,
        obj: [String: PureJSONValue],
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) -> ExtensionMessage {
        switch type {
        case "GetPageState":
            return .getPageState(try decodeGetPageState(obj))
        case "PageStateResponse":
            return .pageStateResponse(try decodePageStateResponse(obj, limits: limits))
        case "Activated":
            return .activated(try decodeActivated(obj, limits: limits))
        case "SiteStateChanged":
            return .siteStateChanged(try decodeSiteStateChanged(obj, limits: limits))
        case "ReportPluginHealth":
            return .reportPluginHealth(try decodeReportPluginHealth(obj))
        case "RevealItem":
            return .revealItem(try decodeRevealItem(obj))
        case "GetRevealedItems":
            return .getRevealedItems(try decodeGetRevealedItems(obj))
        case "RevealedItemsResponse":
            return .revealedItemsResponse(try decodeRevealedItemsResponse(obj, limits: limits))
        case "PresentationCommand":
            return .presentationCommand(try decodePresentationCommand(obj))
        default:
            throw ContractDecodeError(
                code: .invalidEnum,
                field: "type",
                detail: "Unknown extension message type '\(type)'."
            )
        }
    }

    static func checkControlPayloadCap(
        _ rawByteCount: Int,
        limits: ResolvedContractLimits
    ) throws(ContractDecodeError) {
        guard rawByteCount <= limits.maxNativeControlPayloadBytes else {
            throw ContractDecodeError(
                code: .utf8ByteBoundExceeded,
                field: "root",
                detail: "Control message exceeds max_native_control_payload_bytes."
            )
        }
    }

    static func rejectForbiddenAndGenericKeys(
        _ obj: [String: PureJSONValue],
        isRoot: Bool
    ) throws(ContractDecodeError) {
        for key in obj.keys.sorted() {
            if ContractBoundaryPolicy.forbiddenR2Fields.contains(key) {
                throw ContractDecodeError(
                    code: .forbiddenR2Field,
                    field: key,
                    detail: "R2/R3 field '\(key)' is forbidden in R1 contracts (REL-01)."
                )
            }
            if isRoot, ContractBoundaryPolicy.genericEnvelopeFields.contains(key) {
                throw ContractDecodeError(
                    code: .genericEnvelopeForbidden,
                    field: key,
                    detail: "Generic command envelope key '\(key)' is forbidden; use typed R1 messages."
                )
            }
        }
    }

    static func requireExactKeys(
        _ obj: [String: PureJSONValue],
        allowed: Set<String>
    ) throws(ContractDecodeError) {
        try rejectForbiddenAndGenericKeys(obj, isRoot: false)
        for key in obj.keys.sorted() where !allowed.contains(key) {
            throw ContractDecodeError(
                code: .unknownField,
                field: key,
                detail: "Unknown field '\(key)'."
            )
        }
    }

    static func requireObject(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> [String: PureJSONValue] {
        guard let value else {
            throw ContractDecodeError(code: .missingField, field: field, detail: "Missing '\(field)'.")
        }
        guard case .object(let dict) = value else {
            throw ContractDecodeError(
                code: .invalidType, field: field, detail: "Expected object for '\(field)'.")
        }
        return dict
    }

    static func requireArray(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> [PureJSONValue] {
        guard let value else {
            throw ContractDecodeError(code: .missingField, field: field, detail: "Missing '\(field)'.")
        }
        guard case .array(let arr) = value else {
            throw ContractDecodeError(
                code: .invalidType, field: field, detail: "Expected array for '\(field)'.")
        }
        return arr
    }

    static func requireString(
        _ obj: [String: PureJSONValue],
        key: String
    ) throws(ContractDecodeError) -> String {
        guard let raw = obj[key] else {
            throw ContractDecodeError(code: .missingField, field: key, detail: "Missing '\(key)'.")
        }
        guard case .string(let text) = raw else {
            throw ContractDecodeError(code: .invalidType, field: key, detail: "Expected string for '\(key)'.")
        }
        return text
    }

    static func requireBool(
        _ obj: [String: PureJSONValue],
        key: String
    ) throws(ContractDecodeError) -> Bool {
        guard let raw = obj[key] else {
            throw ContractDecodeError(code: .missingField, field: key, detail: "Missing '\(key)'.")
        }
        guard case .bool(let flag) = raw else {
            throw ContractDecodeError(
                code: .invalidType, field: key, detail: "Expected boolean for '\(key)'.")
        }
        return flag
    }

    static func requireInt64(
        _ obj: [String: PureJSONValue],
        key: String
    ) throws(ContractDecodeError) -> Int64 {
        guard let raw = obj[key] else {
            throw ContractDecodeError(code: .missingField, field: key, detail: "Missing '\(key)'.")
        }
        guard case .int(let number) = raw else {
            throw ContractDecodeError(
                code: .invalidType, field: key, detail: "Expected integer for '\(key)'.")
        }
        return number
    }

    static func requireInt(
        _ obj: [String: PureJSONValue],
        key: String
    ) throws(ContractDecodeError) -> Int {
        let int64 = try requireInt64(obj, key: key)
        guard let narrow = Int(exactly: int64) else {
            throw ContractDecodeError(
                code: .invalidNumber, field: key, detail: "Integer out of range for '\(key)'.")
        }
        return narrow
    }

    static func requireFiniteDouble(
        _ value: PureJSONValue?,
        field: String
    ) throws(ContractDecodeError) -> Double {
        guard let value else {
            throw ContractDecodeError(code: .missingField, field: field, detail: "Missing '\(field)'.")
        }
        switch value {
        case .int(let intVal):
            return Double(intVal)
        case .double(let doubleVal) where doubleVal.isFinite:
            return doubleVal
        default:
            throw ContractDecodeError(
                code: .invalidType,
                field: field,
                detail: "Expected finite number for '\(field)'."
            )
        }
    }

    static func requireEnum<T: RawRepresentable>(
        _ obj: [String: PureJSONValue],
        key: String,
        as type: T.Type
    ) throws(ContractDecodeError) -> T where T.RawValue == String {
        let raw = try requireString(obj, key: key)
        guard let parsed = T(rawValue: raw) else {
            throw ContractDecodeError(
                code: .invalidEnum,
                field: key,
                detail: "Invalid enum value '\(raw)' for '\(key)'."
            )
        }
        return parsed
    }
}
