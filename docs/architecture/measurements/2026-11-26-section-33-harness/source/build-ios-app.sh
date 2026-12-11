#!/bin/zsh
set -e
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export TMPDIR=$SPIKE/tmp
PROBE=/Users/m/repos/current/unpolar-architecture/docs/measurements/2026-11-24-decision-runtime-spike/source/probe.c
V=$SPIKE/vendor/llama.cpp-b12110
L=$SPIKE/build/llama-ios-blas
SDK=$(/usr/bin/xcrun --sdk iphoneos --show-sdk-path)
TARGET=arm64-apple-ios26.0
mkdir -p $SPIKE/build/obj
# The archived harness stays unchanged; only its entry point is renamed so the
# app can call it (33.1 rule 6).
/usr/bin/clang -c -O2 -std=c11 -target $TARGET -isysroot "$SDK" -Dmain=probe_main \
  -I $V/include -I $V/ggml/include -o $SPIKE/build/obj/probe.o $PROBE
/usr/bin/clang -c -fobjc-arc -O2 -target $TARGET -isysroot "$SDK" \
  -o $SPIKE/build/obj/main.o $SPIKE/src/main.m
/usr/bin/clang -c -fobjc-arc -O2 -target $TARGET -isysroot "$SDK" \
  -o $SPIKE/build/obj/redaction.o $SPIKE/src/redaction.m
/usr/bin/clang -target $TARGET -isysroot "$SDK" -o $SPIKE/build/HandlerMemoryProbe-ios \
  $SPIKE/build/obj/probe.o $SPIKE/build/obj/main.o $SPIKE/build/obj/redaction.o \
  $L/src/libllama.a $L/ggml/src/libggml.a $L/ggml/src/libggml-base.a \
  $L/ggml/src/libggml-cpu.a $L/ggml/src/ggml-blas/libggml-blas.a \
  -lc++ -framework Foundation -framework UIKit -framework CoreGraphics -framework Accelerate
echo "linked: $(ls -l $SPIKE/build/HandlerMemoryProbe-ios | awk '{print $5}') bytes"
APP=$SPIKE/bundle/HandlerMemoryProbe.app
cp $SPIKE/build/HandlerMemoryProbe-ios $APP/HandlerMemoryProbe
/usr/libexec/PlistBuddy -c 'Add :ProbeGroup string group.org.unpolar.HandlerMemoryProbe' $APP/Info.plist 2>/dev/null || true
/usr/libexec/PlistBuddy -c 'Add :ProbeVariant string baseline' $APP/Info.plist 2>/dev/null || true
/usr/bin/codesign --force --sign A4D0DF588480FF096D34C2FFB3201BEABBBDD958 \
  --entitlements $SPIKE/bundle/app-entitlements.plist --generate-entitlement-der \
  --timestamp=none $APP
/usr/bin/codesign -v --deep --strict $APP && echo "signature verified"
echo "APP-BUILD-DONE"
