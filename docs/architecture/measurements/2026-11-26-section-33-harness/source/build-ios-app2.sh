#!/bin/zsh
set -e
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export TMPDIR=$SPIKE/tmp
V=$SPIKE/vendor/llama.cpp-b12110; L=$SPIKE/build/llama-ios-blas
SDK=$(/usr/bin/xcrun --sdk iphoneos --show-sdk-path); T=arm64-apple-ios26.0
/usr/bin/clang -c -O2 -fobjc-arc -target $T -isysroot "$SDK" -Dmain=tokbeside_main \
  -I $V/include -I $V/ggml/include -o $SPIKE/build/obj/tokbeside.o $SPIKE/src/tokbeside.m
/usr/bin/clang -c -fobjc-arc -O2 -target $T -isysroot "$SDK" -o $SPIKE/build/obj/main.o $SPIKE/src/main.m
LIBS=($L/src/libllama.a $L/ggml/src/libggml.a $L/ggml/src/libggml-base.a $L/ggml/src/libggml-cpu.a $L/ggml/src/ggml-blas/libggml-blas.a)
/usr/bin/clang -target $T -isysroot "$SDK" -o $SPIKE/build/HandlerMemoryProbe-ios \
  $SPIKE/build/obj/probe.o $SPIKE/build/obj/main.o $SPIKE/build/obj/redaction.o \
  $SPIKE/build/obj/tokbeside.o $LIBS \
  -lc++ -framework Foundation -framework UIKit -framework CoreGraphics -framework Accelerate
APP=$SPIKE/bundle/HandlerMemoryProbe.app
cp $SPIKE/build/HandlerMemoryProbe-ios $APP/HandlerMemoryProbe
/usr/bin/codesign --force --sign A4D0DF588480FF096D34C2FFB3201BEABBBDD958 \
  --entitlements $SPIKE/bundle/app-entitlements.plist --generate-entitlement-der --timestamp=none $APP
echo "APP2-DONE"
