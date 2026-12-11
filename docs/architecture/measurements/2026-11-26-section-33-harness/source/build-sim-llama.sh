#!/bin/zsh
set -e
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
export PATH=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin
export TMPDIR=$SPIKE/tmp
cmake -S $SPIKE/vendor/llama.cpp-b12110 -B $SPIKE/build/llama-sim-blas \
  -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_ARCHITECTURES=arm64 \
  -DCMAKE_OSX_DEPLOYMENT_TARGET=26.0 -DCMAKE_OSX_SYSROOT=iphonesimulator \
  -DGGML_METAL=OFF -DGGML_BLAS=ON -DGGML_BLAS_VENDOR=Apple \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DLLAMA_CURL=OFF \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=OFF \
  -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_COMMON=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5 > /dev/null
cmake --build $SPIKE/build/llama-sim-blas --target llama -j 8 2>&1 | tail -2
find $SPIKE/build/llama-sim-blas -name 'libllama.a' | head -1
echo "BUILD-SIM-DONE"
