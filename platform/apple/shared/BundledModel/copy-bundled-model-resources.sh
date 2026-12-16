#!/bin/sh
set -eu

# Cross-volume-safe APFS clonefile packaging for UnpolarBundledModel.framework (task 018 / 071a).
# Skips heavy GGUF weights when UNPOLAR_SKIP_BUNDLED_WEIGHTS=1 (e.g., swift test).
SRC="${SRCROOT}/platform/apple/shared/BundledModel/BundledModelManifest.json"
DST_DIR="${TARGET_BUILD_DIR}/${UNLOCALIZED_RESOURCES_FOLDER_PATH}"
DST="${DST_DIR}/BundledModelManifest.json"

mkdir -p "${DST_DIR}"
rm -f "${DST}"
cp -c "${SRC}" "${DST}" 2>/dev/null || cp "${SRC}" "${DST}"
