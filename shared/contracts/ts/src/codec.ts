/**
 * Strict handwritten TypeScript decoder and canonical encoder for R1 messages (Task 020, CON-01).
 */

import { parseContractSchemaVersion } from "./schemaVersion.js";
import {
  FIXTURE_CONTRACT_LIMITS,
  MAX_SUPPORTED_CONTRACT_MINOR,
  R1_MESSAGE_FIELD_REGISTRY,
  SUPPORTED_CONTRACT_MAJOR,
  type ContractResult,
  type ResolvedContractLimits,
  contractErr,
  contractOk,
} from "./errorsAndLimits.js";
import type { ContractMessage } from "./messages.js";
import {
  MODEL_PROFILES,
  type ModelTuple,
  type PreviewQuestionDTO,
  createPreviewQuestionDTO,
  createPromptQuestion,
  validateSha256,
} from "./primitives.js";
import { type PureJsonValue, encodeCanonicalJsonUtf8, parseStrictJsonUtf8 } from "./pureJson.js";
import {
  decodeCapabilities,
  mapResults,
  rejectForbiddenKeys,
  requireArray,
  requireEnum,
  requireExactKeys,
  requireFiniteNumber,
  requireObject,
  requireString,
} from "./codecHelpers.js";
import { decodeTypedMessage } from "./codecMessages.js";

/** Strictly decode a versioned R1 wire message from UTF-8 JSON bytes (`CON-01`). */
export function decodeContractMessage(
  utf8Bytes: Uint8Array,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<ContractMessage> {
  const parsed = parseStrictJsonUtf8(utf8Bytes);
  if (!parsed.ok) return parsed;
  const rootRes = requireObject(parsed.value, "root");
  if (!rootRes.ok) return rootRes;
  const guard = rejectForbiddenKeys(rootRes.value, true);
  if (!guard.ok) return guard;

  const versionStr = requireString(rootRes.value, "schemaVersion");
  if (!versionStr.ok) return versionStr;
  const parsedVer = parseContractSchemaVersion(versionStr.value);
  if (
    !parsedVer.ok ||
    parsedVer.value.major !== SUPPORTED_CONTRACT_MAJOR ||
    parsedVer.value.minor > MAX_SUPPORTED_CONTRACT_MINOR
  ) {
    return contractErr(
      "unsupported_version",
      "schemaVersion",
      `Unsupported schemaVersion '${versionStr.value}'.`,
    );
  }

  const capsRes = decodeCapabilities(rootRes.value);
  if (!capsRes.ok) return capsRes;
  const typeRes = requireString(rootRes.value, "type");
  if (!typeRes.ok) return typeRes;
  const allowed = Object.prototype.hasOwnProperty.call(R1_MESSAGE_FIELD_REGISTRY, typeRes.value)
    ? R1_MESSAGE_FIELD_REGISTRY[typeRes.value]
    : undefined;
  if (allowed === undefined) {
    return contractErr("invalid_enum", "type", `Unknown R1 message type '${typeRes.value}'.`);
  }
  const exact = requireExactKeys(rootRes.value, allowed);
  if (!exact.ok) return exact;

  return decodeTypedMessage(
    typeRes.value,
    rootRes.value,
    versionStr.value,
    capsRes.value,
    utf8Bytes.byteLength,
    limits,
  );
}

/** Strictly decode a standalone `PreviewQuestionDTO` JSON document (`CON-01`). */
export function decodePreviewQuestionDTO(
  utf8Bytes: Uint8Array,
  limits: ResolvedContractLimits = FIXTURE_CONTRACT_LIMITS,
): ContractResult<PreviewQuestionDTO> {
  const parsed = parseStrictJsonUtf8(utf8Bytes);
  if (!parsed.ok) return parsed;
  const obj = requireObject(parsed.value, "root");
  if (!obj.ok) return obj;
  const keys = requireExactKeys(obj.value, ["hidingAnswerIndices", "promptQuestion", "threshold"]);
  if (!keys.ok) return keys;
  const pqObj = requireObject(obj.value["promptQuestion"], "promptQuestion");
  if (!pqObj.ok) return pqObj;
  const pqKeys = requireExactKeys(pqObj.value, [
    "answers",
    "question",
    "questionDigest",
    "questionId",
  ]);
  if (!pqKeys.ok) return pqKeys;
  const qId = requireString(pqObj.value, "questionId");
  if (!qId.ok) return qId;
  const question = requireString(pqObj.value, "question");
  if (!question.ok) return question;
  const rawAnswers = requireArray(pqObj.value["answers"], "answers");
  if (!rawAnswers.ok) return rawAnswers;
  const answers = mapResults(rawAnswers.value, (el) =>
    el.kind === "string"
      ? contractOk(el.value)
      : contractErr("invalid_type", "answers", "Expected string answer."),
  );
  if (!answers.ok) return answers;
  const qDigest = requireString(pqObj.value, "questionDigest");
  if (!qDigest.ok) return qDigest;
  const promptQuestion = createPromptQuestion(
    {
      questionId: qId.value,
      question: question.value,
      answers: answers.value,
      questionDigest: qDigest.value,
    },
    limits,
  );
  if (!promptQuestion.ok) return promptQuestion;

  const rawIndices = requireArray(obj.value["hidingAnswerIndices"], "hidingAnswerIndices");
  if (!rawIndices.ok) return rawIndices;
  const indices = mapResults(rawIndices.value, (el) =>
    el.kind === "int" && Number.isSafeInteger(el.value)
      ? contractOk(el.value)
      : contractErr("invalid_type", "hidingAnswerIndices", "Expected integer index."),
  );
  if (!indices.ok) return indices;
  const threshold = requireFiniteNumber(obj.value["threshold"], "threshold");
  if (!threshold.ok) return threshold;
  return createPreviewQuestionDTO(promptQuestion.value, indices.value, threshold.value);
}

/** Strictly decode a standalone `ModelTuple` JSON document (`CON-01`). */
export function decodeModelTuple(utf8Bytes: Uint8Array): ContractResult<ModelTuple> {
  const parsed = parseStrictJsonUtf8(utf8Bytes);
  if (!parsed.ok) return parsed;
  const obj = requireObject(parsed.value, "root");
  if (!obj.ok) return obj;
  const keys = requireExactKeys(obj.value, [
    "profile",
    "runtimeEnvelopeSha256",
    "tokenizerSha256",
    "tupleSha256",
  ]);
  if (!keys.ok) return keys;
  const profile = requireEnum(obj.value, "profile", MODEL_PROFILES);
  if (!profile.ok) return profile;
  const tRaw = requireString(obj.value, "tupleSha256");
  if (!tRaw.ok) return tRaw;
  const tupleSha256 = validateSha256(tRaw.value, "tupleSha256");
  if (!tupleSha256.ok) return tupleSha256;
  const rRaw = requireString(obj.value, "runtimeEnvelopeSha256");
  if (!rRaw.ok) return rRaw;
  const runtimeEnvelopeSha256 = validateSha256(rRaw.value, "runtimeEnvelopeSha256");
  if (!runtimeEnvelopeSha256.ok) return runtimeEnvelopeSha256;
  const kRaw = requireString(obj.value, "tokenizerSha256");
  if (!kRaw.ok) return kRaw;
  const tokenizerSha256 = validateSha256(kRaw.value, "tokenizerSha256");
  if (!tokenizerSha256.ok) return tokenizerSha256;
  return contractOk(
    Object.freeze({
      profile: profile.value,
      tupleSha256: tupleSha256.value,
      runtimeEnvelopeSha256: runtimeEnvelopeSha256.value,
      tokenizerSha256: tokenizerSha256.value,
    }),
  );
}

// Canonical encoders

function toPureJson(value: unknown): PureJsonValue {
  if (value === null) return Object.freeze({ kind: "null" });
  if (typeof value === "boolean") return Object.freeze({ kind: "bool", value });
  if (typeof value === "string") return Object.freeze({ kind: "string", value });
  if (typeof value === "number") {
    return Number.isSafeInteger(value)
      ? Object.freeze({ kind: "int", value: value === 0 ? 0 : value })
      : Object.freeze({ kind: "double", value: value === 0 ? 0 : value });
  }
  if (Array.isArray(value)) {
    return Object.freeze({ kind: "array", value: Object.freeze(value.map(toPureJson)) });
  }
  const entries = Object.entries(value as Readonly<Record<string, unknown>>)
    .filter(([k, v]) => v !== undefined && !(k === "prefetchedEnteredViewportDelta" && v === 0))
    .map(([k, v]) => [k === "windowSnapshot" ? "window" : k, toPureJson(v)] as const);
  return Object.freeze({ kind: "object", value: Object.freeze(Object.fromEntries(entries)) });
}

/** Encode a validated `ContractMessage` to deterministic canonical UTF-8 JSON bytes (`CON-01`). */
export function encodeContractMessage(message: ContractMessage): Uint8Array {
  return encodeCanonicalJsonUtf8(toPureJson(message));
}

export function encodePreviewQuestionDTO(dto: PreviewQuestionDTO): Uint8Array {
  return encodeCanonicalJsonUtf8(toPureJson(dto));
}

export function encodeModelTuple(tuple: ModelTuple): Uint8Array {
  return encodeCanonicalJsonUtf8(toPureJson(tuple));
}
