#!/bin/zsh
set -e
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export TMPDIR=$SPIKE/tmp
PROBE=/Users/m/repos/current/unpolar-architecture/docs/measurements/2026-11-24-decision-runtime-spike/source/probe.c
V=$SPIKE/vendor/llama.cpp-b12110
L=$SPIKE/build/llama-sim-blas
SDK=$(/usr/bin/xcrun --sdk iphonesimulator --show-sdk-path)
T=arm64-apple-ios26.0-simulator
mkdir -p $SPIKE/build/obj-sim
/usr/bin/clang -c -O2 -std=c11 -target $T -isysroot "$SDK" -Dmain=probe_main \
  -I $V/include -I $V/ggml/include -o $SPIKE/build/obj-sim/probe.o $PROBE
for f in main redaction; do
  /usr/bin/clang -c -fobjc-arc -O2 -target $T -isysroot "$SDK" -o $SPIKE/build/obj-sim/$f.o $SPIKE/src/$f.m
done
/usr/bin/clang -c -fobjc-arc -O2 -target $T -isysroot "$SDK" -I $SPIKE/src \
  -o $SPIKE/build/obj-sim/handler.o $SPIKE/src/handler.m
LIBS=($L/src/libllama.a $L/ggml/src/libggml.a $L/ggml/src/libggml-base.a $L/ggml/src/libggml-cpu.a $L/ggml/src/ggml-blas/libggml-blas.a)
/usr/bin/clang -target $T -isysroot "$SDK" -o $SPIKE/build/sim-app-exec \
  $SPIKE/build/obj-sim/probe.o $SPIKE/build/obj-sim/main.o $SPIKE/build/obj-sim/redaction.o $LIBS \
  -lc++ -framework Foundation -framework UIKit -framework CoreGraphics -framework Accelerate
/usr/bin/clang -target $T -isysroot "$SDK" -e _NSExtensionMain -fapplication-extension \
  -o $SPIKE/build/sim-ext-exec $SPIKE/build/obj-sim/handler.o $SPIKE/build/obj-sim/probe.o $LIBS \
  -lc++ -framework Foundation -framework SafariServices -framework Accelerate
APP=$SPIKE/bundle-sim/HandlerMemoryProbe.app
EXT=$APP/PlugIns/HandlerMemoryProbeExtension.appex
rm -rf $SPIKE/bundle-sim && mkdir -p $EXT
cp $SPIKE/build/sim-app-exec $APP/HandlerMemoryProbe
cp $SPIKE/build/sim-ext-exec $EXT/HandlerMemoryProbeExtension
cp $SPIKE/src/web-mv3/* $EXT/
sed 's|<string>iPhoneOS</string>|<string>iPhoneSimulator</string>|' $SPIKE/bundle/HandlerMemoryProbe.app/Info.plist > $APP/Info.plist
sed 's|<string>iPhoneOS</string>|<string>iPhoneSimulator</string>|' $SPIKE/bundle/HandlerMemoryProbe.app/PlugIns/HandlerMemoryProbeExtension.appex/Info.plist > $EXT/Info.plist
/usr/bin/codesign --force --sign - --entitlements $SPIKE/bundle/sim-ext-entitlements.plist $EXT
/usr/bin/codesign --force --sign - --entitlements $SPIKE/bundle/sim-entitlements.plist $APP
echo "sim bundle: $(du -sh $APP | cut -f1)"
echo "SIM-APP-DONE"
