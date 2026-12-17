#!/bin/sh
set -eu

# Cross-volume-safe APFS clonefile packaging for UnpolarBundledModel.framework (task 018).
# Task 018 ships only the tiny skeleton manifest (zero GGUF weights).
# Task 071a will append weight clonefile steps below the UNPOLAR_SKIP_BUNDLED_WEIGHTS=1 guard.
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
