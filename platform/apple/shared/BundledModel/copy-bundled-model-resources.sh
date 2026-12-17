#!/bin/sh
set -eu

# Cross-volume-safe APFS clonefile packaging for UnpolarBundledModel.framework (task 018 / 071a).
# Always copies the tiny skeleton manifest; skips heavy .gguf weights when
# UNPOLAR_SKIP_BUNDLED_WEIGHTS=1 (for example during swift test).
SRC_DIR="${SRCROOT}/platform/apple/shared/BundledModel"
DST_DIR="${TARGET_BUILD_DIR}/${UNLOCALIZED_RESOURCES_FOLDER_PATH}"

copy_clonefile() {
    src="$1"
    dst="$2"
    rm -f "${dst}"
    cp -c "${src}" "${dst}" 2>/dev/null || cp "${src}" "${dst}"
}

mkdir -p "${DST_DIR}"
copy_clonefile "${SRC_DIR}/BundledModelManifest.json" "${DST_DIR}/BundledModelManifest.json"

if [ "${UNPOLAR_SKIP_BUNDLED_WEIGHTS:-0}" = "1" ]; then
    exit 0
fi
