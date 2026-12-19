#!/usr/bin/env bash
# Pin 0 installer: builds llama.cpp with CUDA and downloads both models, checking their sha256.
# Re-runnable: finished steps are skipped. Needs curl, nvidia-smi, python3; git, cmake, a C++ compiler and the CUDA toolkit only when llama.cpp still has to be built.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LLAMA_COMMIT="a537382b2dbc91d3b8bb15c33c0b0b813299b0e0"   # the llama.cpp commit Pin 0 v1.0.0 was tested on
CUDA_ARCH="${PIN0_CUDA_ARCH:-native}"                     # tested build used 120 (RTX 50-series)
mkdir -p "$ROOT/src" "$ROOT/models" "$ROOT/logs" "$ROOT/web/secret" "$ROOT/web/logs" "$ROOT/web/tls"
chmod 700 "$ROOT/web/secret"

for t in curl nvidia-smi python3 sha256sum; do command -v "$t" >/dev/null || { echo "Missing: $t"; exit 1; }; done
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

if [ ! -x "$ROOT/src/llama.cpp/build/bin/llama-server" ]; then
  for t in git cmake; do command -v "$t" >/dev/null || { echo "Missing: $t (needed to build llama.cpp)"; exit 1; }; done
  [ -d "$ROOT/src/llama.cpp" ] || git clone https://github.com/ggml-org/llama.cpp.git "$ROOT/src/llama.cpp"
  git -C "$ROOT/src/llama.cpp" fetch --quiet origin
  git -C "$ROOT/src/llama.cpp" checkout --quiet "$LLAMA_COMMIT"
  cmake -S "$ROOT/src/llama.cpp" -B "$ROOT/src/llama.cpp/build" -DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES="$CUDA_ARCH" -DLLAMA_CURL=OFF
  cmake --build "$ROOT/src/llama.cpp/build" --config Release -j"$(nproc)" --target llama-server
fi
echo "llama-server: $ROOT/src/llama.cpp/build/bin/llama-server"

fetch() {  # url file sha256
  local f="$ROOT/models/$2"
  if [ -f "$f" ] && echo "$3  $f" | sha256sum -c --quiet 2>/dev/null; then echo "OK (already here): $2"; return; fi
  curl -L --fail -C - -o "$f" "$1"
  echo "$3  $f" | sha256sum -c || { echo "Checksum mismatch: $2. Delete it and run again."; exit 1; }
}
fetch https://huggingface.co/ggml-org/gpt-oss-20b-GGUF/resolve/main/gpt-oss-20b-MXFP4.gguf gpt-oss-20b-MXFP4.gguf 27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901
fetch https://huggingface.co/ggml-org/embeddinggemma-300M-GGUF/resolve/main/embeddinggemma-300M-Q8_0.gguf embeddinggemma-300M-Q8_0.gguf b5ce9d77a3fc4b3b39ccb5643c36777911cc4eb46a66962eadfa3f5f60490d63
echo "Done. Next: bash scripts/make-cert.sh, then python3 web/setpass.py, then bash scripts/start.sh"
