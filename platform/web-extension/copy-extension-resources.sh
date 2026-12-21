#!/bin/sh
set -eu

# Copy built Safari Web Extension resources into the signed .appex bundle (Task 019).
# Preserves nested icons/ and _locales/{en,pl}/ directories cleanly under Xcode user script sandboxing.
SRC_DIR="${SRCROOT}/platform/web-extension/dist"
DST_DIR="${TARGET_BUILD_DIR}/${UNLOCALIZED_RESOURCES_FOLDER_PATH}"

if [ ! -f "${SRC_DIR}/manifest.json" ]; then
    echo "error: missing built web-extension resources under platform/web-extension/dist (run 'make build-web-extension')" >&2
    exit 1
fi

for rel in \
    manifest.json \
    background.js \
    popup.html \
    popup.js \
    tokens.css \
    popup.css \
    content.js \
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
