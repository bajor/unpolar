#!/bin/sh
set -eu

# Cross-volume-safe APFS clonefile packaging for UnpolarBundledModel.framework (Tasks 018 & 071a).
# Populates strictly one platform default model per archive from build/bundled-models/<profile>/
# (fetched and verified by `tools/repo fetch-artifact --from-lock perf/bundled-models.lock.json`).
SRC_DIR="${SRCROOT}/platform/apple/shared/BundledModel"
DST_DIR="${TARGET_BUILD_DIR}/${UNLOCALIZED_RESOURCES_FOLDER_PATH}"
PROFILE="${UNPOLAR_BUNDLED_MODEL_PROFILE:-}"

copy_clonefile() {
    src="$1"
    dst="$2"
    rm -f "${dst}"
    cp -c "${src}" "${dst}" 2>/dev/null || cp "${src}" "${dst}"
    chmod 0644 "${dst}"
}

mkdir -p "${DST_DIR}"

if [ -z "${PROFILE}" ]; then
    copy_clonefile "${SRC_DIR}/BundledModelManifest.json" "${DST_DIR}/BundledModelManifest.json"
    if [ "${UNPOLAR_SKIP_BUNDLED_WEIGHTS:-0}" = "1" ]; then
        exit 0
    fi
    exit 0
fi

STAGED_DIR="${SRCROOT}/build/bundled-models/${PROFILE}"
if [ ! -f "${STAGED_DIR}/BundledModelManifest.json" ]; then
    echo "MODEL-02: missing staged bundled model directory '${STAGED_DIR}'. Run: tools/repo fetch-artifact --from-lock perf/bundled-models.lock.json" >&2
    exit 1
fi

case "${PROFILE}" in
    ios-decision)
        WEIGHT_FILE="pico-t-Q8_0.gguf"
        META_FILES="BundledModelManifest.json CALIBRATION.gguf.json basal.json chat_template.jinja ios-decision.provenance.json ios-decision.release.json pico-t-derivation-record.json pico-t-tokenizer.json tokenizer_config.json"
        ;;
    macos-decision)
        WEIGHT_FILE="basal-omni-pico-Q8_0.gguf"
        META_FILES="BundledModelManifest.json CALIBRATION.gguf.json basal.json chat_template.jinja macos-decision.provenance.json macos-decision.release.json tokenizer.json tokenizer_config.json"
        ;;
    *)
        echo "MODEL-02: unsupported UNPOLAR_BUNDLED_MODEL_PROFILE '${PROFILE}'" >&2
        exit 1
        ;;
esac

for rel in ${META_FILES}; do
    if [ ! -f "${STAGED_DIR}/${rel}" ]; then
        echo "MODEL-02: missing required staged file '${STAGED_DIR}/${rel}'" >&2
        exit 1
    fi
    copy_clonefile "${STAGED_DIR}/${rel}" "${DST_DIR}/${rel}"
done

if [ "${UNPOLAR_SKIP_BUNDLED_WEIGHTS:-0}" = "1" ]; then
    exit 0
fi

if [ ! -f "${STAGED_DIR}/${WEIGHT_FILE}" ]; then
    echo "MODEL-02: missing required staged GGUF weight '${STAGED_DIR}/${WEIGHT_FILE}'" >&2
    exit 1
fi
copy_clonefile "${STAGED_DIR}/${WEIGHT_FILE}" "${DST_DIR}/${WEIGHT_FILE}"
