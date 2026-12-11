#!/bin/zsh
set -e
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
export TMPDIR=$SPIKE/tmp
export PATH=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin
cmake -S $SPIKE/vendor/llama.cpp-b12110 -B $SPIKE/build/llama-ios-blas \
  -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_ARCHITECTURES=arm64 \
  -DCMAKE_OSX_DEPLOYMENT_TARGET=26.0 -DCMAKE_OSX_SYSROOT=iphoneos \
  -DGGML_METAL=OFF -DGGML_BLAS=ON -DGGML_BLAS_VENDOR=Apple \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DLLAMA_CURL=OFF \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=OFF \
  -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_COMMON=OFF \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build $SPIKE/build/llama-ios-blas --target llama -j 8 -- -quiet 2>/dev/null || cmake --build $SPIKE/build/llama-ios-blas --target llama -j 8
echo "=== ios libs ==="
find $SPIKE/build/llama-ios-blas -name '*.a' | sort
lipo -info $(find $SPIKE/build/llama-ios-blas -name 'libllama.a' | head -1)
echo "BUILD-IOS-DONE"
