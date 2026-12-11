#!/bin/zsh
set -e
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export TMPDIR=$SPIKE/tmp
V=$SPIKE/vendor/llama.cpp-b12110
L=$SPIKE/build/llama-ios-blas
SDK=$(/usr/bin/xcrun --sdk iphoneos --show-sdk-path)
TARGET=arm64-apple-ios26.0
/usr/bin/clang -c -fobjc-arc -O2 -target $TARGET -isysroot "$SDK" -I $SPIKE/src \
  -o $SPIKE/build/obj/handler.o $SPIKE/src/handler.m
/usr/bin/clang -target $TARGET -isysroot "$SDK" -e _NSExtensionMain -fapplication-extension -o $SPIKE/build/HandlerMemoryProbeExtension \
  $SPIKE/build/obj/handler.o $SPIKE/build/obj/probe.o \
  $L/src/libllama.a $L/ggml/src/libggml.a $L/ggml/src/libggml-base.a \
  $L/ggml/src/libggml-cpu.a $L/ggml/src/ggml-blas/libggml-blas.a \
  -lc++ -framework Foundation -framework SafariServices -framework Accelerate
echo "handler linked: $(ls -l $SPIKE/build/HandlerMemoryProbeExtension | awk '{print $5}') bytes"
APP=$SPIKE/bundle/HandlerMemoryProbe.app
EXT=$APP/PlugIns/HandlerMemoryProbeExtension.appex
rm -rf $APP/PlugIns && mkdir -p $EXT
cp $SPIKE/build/HandlerMemoryProbeExtension $EXT/
cp $SPIKE/src/web/* $EXT/
cp "$HOME/Library/Developer/Xcode/UserData/Provisioning Profiles/19d015ec-d5be-4928-9523-fa5fe1e04009.mobileprovision" $EXT/embedded.mobileprovision
cat > $EXT/Info.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key><string>en</string>
  <key>CFBundleExecutable</key><string>HandlerMemoryProbeExtension</string>
  <key>CFBundleIdentifier</key><string>org.unpolar.HandlerMemoryProbe.Extension</string>
  <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
  <key>CFBundleName</key><string>unpolar section 33 probe</string>
  <key>CFBundleDisplayName</key><string>unpolar section 33 probe</string>
  <key>CFBundlePackageType</key><string>XPC!</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundleVersion</key><string>22</string>
  <key>CFBundleSupportedPlatforms</key><array><string>iPhoneOS</string></array>
  <key>MinimumOSVersion</key><string>26.0</string>
  <key>DTPlatformName</key><string>iphoneos</string>
  <key>ProbeGroup</key><string>group.org.unpolar.HandlerMemoryProbe</string>
  <key>ProbeVariant</key><string>engine</string>
  <key>NSExtension</key>
  <dict>
    <key>NSExtensionPointIdentifier</key><string>com.apple.Safari.web-extension</string>
    <key>NSExtensionPrincipalClass</key><string>SafariWebExtensionHandler</string>
  </dict>
</dict>
</plist>
PLIST
/usr/bin/codesign --force --sign A4D0DF588480FF096D34C2FFB3201BEABBBDD958 \
  --entitlements $SPIKE/bundle/ext-entitlements.plist --generate-entitlement-der \
  --timestamp=none $EXT
/usr/bin/codesign --force --sign A4D0DF588480FF096D34C2FFB3201BEABBBDD958 \
  --entitlements $SPIKE/bundle/app-entitlements.plist --generate-entitlement-der \
  --timestamp=none $APP
/usr/bin/codesign -v --deep --strict $APP && echo "app+appex signature verified"
echo "APPEX-BUILD-DONE"
