#!/bin/sh
set -eu

# Copy built Safari Web Extension resources into the signed .appex bundle (Tasks 019 & 020a).
# Uses the same native build tooling for Debug/Test and Release configurations (A3):
# - Release ALWAYS packages production platform/web-extension/dist/ with zero fixture hosts or resources.
# - Debug with UNPOLAR_SAFARI_FIXTURE_ROUTE=YES packages build/web-extension-fixture/manifest.json
#   (127.0.0.1:41973 loopback only) and fixture-canary.js alongside the task-019 bundle.
SRC_DIR="${SRCROOT}/platform/web-extension/dist"
FIXTURE_DIR="${SRCROOT}/build/web-extension-fixture"
DST_DIR="${TARGET_BUILD_DIR}/${UNLOCALIZED_RESOURCES_FOLDER_PATH}"

if [ ! -f "${SRC_DIR}/manifest.json" ]; then
    echo "error: missing built web-extension resources under platform/web-extension/dist (run 'make check-web-extension')" >&2
    exit 1
fi

for rel in \
    popup.html \
    tokens.css \
    popup.css \
    _locales/en/messages.json \
    _locales/pl/messages.json \
    icons/icon-16.png \
    icons/icon-32.png \
    icons/icon-48.png \
    icons/icon-96.png \
    icons/icon-128.png
do
    mkdir -p "$(dirname "${DST_DIR}/${rel}")"
    cp -f "${SRC_DIR}/${rel}" "${DST_DIR}/${rel}"
done

if [ "${CONFIGURATION:-Release}" = "Debug" ] && [ "${UNPOLAR_SAFARI_FIXTURE_ROUTE:-NO}" = "YES" ]; then
    if [ ! -f "${FIXTURE_DIR}/manifest.json" ] || [ ! -f "${FIXTURE_DIR}/fixture-canary.js" ] || [ ! -f "${FIXTURE_DIR}/content.js" ] || [ ! -f "${FIXTURE_DIR}/content-imported.js" ] || [ ! -f "${FIXTURE_DIR}/background.js" ] || [ ! -f "${FIXTURE_DIR}/popup.js" ] || [ ! -f "${FIXTURE_DIR}/content-x.js" ] || [ ! -f "${FIXTURE_DIR}/content-instagram.js" ]; then
        echo "error: missing built Debug fixture web-extension resources under build/web-extension-fixture (run 'make check-web-extension')" >&2
        exit 1
    fi
    cp -f "${FIXTURE_DIR}/manifest.json" "${DST_DIR}/manifest.json"
    cp -f "${FIXTURE_DIR}/background.js" "${DST_DIR}/background.js"
    cp -f "${FIXTURE_DIR}/popup.js" "${DST_DIR}/popup.js"
    cp -f "${FIXTURE_DIR}/content.js" "${DST_DIR}/content.js"
    cp -f "${FIXTURE_DIR}/content-imported.js" "${DST_DIR}/content-imported.js"
    cp -f "${FIXTURE_DIR}/content-x.js" "${DST_DIR}/content-x.js"
    cp -f "${FIXTURE_DIR}/content-instagram.js" "${DST_DIR}/content-instagram.js"
    cp -f "${FIXTURE_DIR}/fixture-canary.js" "${DST_DIR}/fixture-canary.js"
else
    cp -f "${SRC_DIR}/manifest.json" "${DST_DIR}/manifest.json"
    cp -f "${SRC_DIR}/background.js" "${DST_DIR}/background.js"
    cp -f "${SRC_DIR}/popup.js" "${DST_DIR}/popup.js"
    cp -f "${SRC_DIR}/content.js" "${DST_DIR}/content.js"
    cp -f "${SRC_DIR}/content-imported.js" "${DST_DIR}/content-imported.js"
    if [ -n "${UNPOLAR_WEB_EXT_SITE_X_INPUT:-}" ] && [ -n "${UNPOLAR_WEB_EXT_SITE_X_OUTPUT:-}" ]; then
        cp -f "${UNPOLAR_WEB_EXT_SITE_X_INPUT}" "${UNPOLAR_WEB_EXT_SITE_X_OUTPUT}"
    fi
    if [ -n "${UNPOLAR_WEB_EXT_SITE_INSTAGRAM_INPUT:-}" ] && [ -n "${UNPOLAR_WEB_EXT_SITE_INSTAGRAM_OUTPUT:-}" ]; then
        cp -f "${UNPOLAR_WEB_EXT_SITE_INSTAGRAM_INPUT}" "${UNPOLAR_WEB_EXT_SITE_INSTAGRAM_OUTPUT}"
    fi
    rm -f "${DST_DIR}/fixture-canary.js" "${DST_DIR}/fixture-catalog.json"
    if [ -n "${UNPOLAR_WEB_EXT_FIXTURE_OUTPUT:-}" ] && [ "${UNPOLAR_WEB_EXT_FIXTURE_OUTPUT}" != "${DST_DIR}/fixture-canary.js" ]; then
        mkdir -p "$(dirname "${UNPOLAR_WEB_EXT_FIXTURE_OUTPUT}")"
        : > "${UNPOLAR_WEB_EXT_FIXTURE_OUTPUT}"
    fi
fi
