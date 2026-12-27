# Hardware & Environment Compatibility Report

## Inspected Execution Environment (This Sandbox)
> Note: This project was built and verified inside a Linux cloud sandbox rather than directly on the target **Acer Swift Lite 14** Windows laptop. The specifications below reflect actual live diagnostics from the sandbox. Run `scripts/inspect_hardware.ps1` on the Acer Swift Lite 14 to record its exact Windows configuration.

| Attribute | Measured Value |
|---|---|
| OS / Kernel | Debian GNU/Linux 12 (bookworm), `6.12.105+` x86_64 |
| CPU | Intel(R) Xeon(R) Platinum 8481C |
| Logical CPUs | 2 vCPUs (1 thread/core, 2 cores) |
| Installed RAM | 7.8 GiB total (6.9 GiB available at inspection) |
| Disk Free | 13 GB free of 19 GB mounted |
| GPU | None detected (CPU-only inference baseline) |
| Python | 3.11.2 |
| Node.js / npm | v18.20.4 / 9.2.0 |
| Local Inference Runtime | `llama-cpp-python` v0.3.38 (CPU wheel) |
| Embedding Runtime | `fastembed` (ONNX Runtime CPU, `BAAI/bge-small-en-v1.5`) |
| Media / Browser | `ffmpeg`, `chromium`, `playwright` installed |

## Measured Local Inference Smoke Test
- **Model:** `Ministral-3-3B-Instruct-2512-Q4_K_M.gguf` (2.147 GB)
- **Load time:** `6.23s`
- **Process RSS before load:** `25.8 MB`
- **Process RSS after load (`n_ctx=2048`):** `3,929.1 MB` (~3.84 GiB)
- **Decode speed (2 vCPUs):** `4.07 tok/s` (28 tokens in `6.87s`)
- **Full RAG query end-to-end (with `budget_chars=2100`):** ~14.6s – 69.1s depending on prompt length & output tokens on 2 vCPUs; significantly faster (typically 3–5×) on modern multi-core laptop CPUs with 8–16 threads.

## Memory Budget Recommendation for Acer Swift Lite 14
- **16 GB RAM:** Runs `Ministral 3 3B Instruct 2512 (Q4_K_M)` comfortably at `n_ctx=4096–8192`.
- **8 GB RAM:** Use `n_ctx=2048`, close heavy browser tabs, or switch to the fallback `Qwen3 1.7B (Q4_K_M)` if RAM pressure exceeds 85%.
