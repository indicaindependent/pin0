# Install

Tested on: Ubuntu 26.04 LTS, NVIDIA RTX 5070 12 GB (driver 595.112.07, CUDA 13.2), llama.cpp commit `a537382b`, Python 3.14. Other recent Linux distributions and NVIDIA cards with 12 GB or more should work; they are untested.

## 1. Prerequisites
```bash
sudo apt install git cmake build-essential curl openssl python3
```
Plus the NVIDIA driver and the CUDA toolkit (`nvcc --version` should work). Pin 0 itself needs no pip packages.

## 2. Get the code
```bash
git clone https://github.com/indicaindependent/pin0.git
cd pin0
```

## 3. Build llama.cpp and download the models
```bash
bash scripts/install.sh
```
This:
- clones llama.cpp into `src/llama.cpp` and checks out the tested commit
- builds `llama-server` with CUDA (`-DGGML_CUDA=ON`). Set `PIN0_CUDA_ARCH=120` (or your card's arch) if `native` fails
- downloads two models into `models/` and checks each sha256:

| File | Size | sha256 | Licence |
|---|---|---|---|
| [gpt-oss-20b-MXFP4.gguf](https://huggingface.co/ggml-org/gpt-oss-20b-GGUF) | 12.1 GB | `27cd6c43...ae35901` | Apache-2.0 |
| [embeddinggemma-300M-Q8_0.gguf](https://huggingface.co/ggml-org/embeddinggemma-300M-GGUF) | 334 MB | `b5ce9d77...0490d63` | [Gemma Terms of Use](https://ai.google.dev/gemma/terms) |

By downloading EmbeddingGemma you accept Google's Gemma Terms of Use.

## 4. TLS and passphrase
```bash
bash scripts/make-cert.sh     # self-signed cert in web/tls/
python3 web/setpass.py        # 16+ characters; stored only as an scrypt hash
```
`setpass.py` reads the passphrase from the terminal (nothing echoes), so run it in an interactive shell, not from a script.

## 5. Start
```bash
bash scripts/start.sh
```
Open `https://127.0.0.1:8480`, accept the self-signed certificate warning once, and log in. The first message takes longer while both models load (about 10 GB of VRAM). See [RUN.md](RUN.md) for settings.

## Troubleshooting
- **"GPU busy"**: Pin 0 refuses to load when free VRAM is below `PIN0_MIN_FREE_MIB` (default 11222). Close other GPU apps, or lower it carefully: the two models used about 10.2 GB together when measured.
- **Build fails on CUDA arch**: `PIN0_CUDA_ARCH=86 bash scripts/install.sh` (30-series), `89` (40-series), `120` (50-series).
- **Port in use**: `PIN0_PORT=8490 bash scripts/start.sh`.
