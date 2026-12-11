#!/bin/zsh
set -e
SPIKE=/private/tmp/claude-501/-Users-m-repos-current-unpolar-architecture/847aa92e-ec8e-4876-b34d-2a28dd3a92c4/scratchpad/spike
export TMPDIR=$SPIKE/tmp
mkdir -p $TMPDIR
export PATH=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin
cd $SPIKE/vendor
[ -d llama.cpp-b12110 ] || tar xzf llama.cpp-b12110.tar.gz
echo "=== source extracted: $(ls -d llama.cpp-b12110) ==="
cmake -S $SPIKE/vendor/llama.cpp-b12110 -B $SPIKE/build/llama-mac-blas \
  -DGGML_METAL=OFF -DGGML_BLAS=ON -DGGML_BLAS_VENDOR=Apple \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DLLAMA_CURL=OFF \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=OFF \
  -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_COMMON=OFF \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build $SPIKE/build/llama-mac-blas --target llama -j 8
echo "=== libs ==="
find $SPIKE/build/llama-mac-blas -name '*.a' | sort
echo "BUILD-MAC-DONE"
