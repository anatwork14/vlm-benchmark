# P2.0 — VLM Capability & Diagnostic Benchmark Runtime

Branch: `feat/p2-runtime` (branched from `28a0b08`, PR #1 preserved untouched).
This runtime is strictly for unmodified native VLM evaluation, failure analysis,
component timing, and diagnostic measurement. No model training, architecture
modification, or weight download is performed here.

## Supported models (`docfaith/runtime.py`)

| Config key | Official HF ID | Architecture | Processor | Local cache status (observed 2026-12-28) |
|---|---|---|---|---|
| `qwen3.5-0.8b` | `Qwen/Qwen3.5-0.8B` | `Qwen3_5ForConditionalGeneration` | `AutoProcessor` | Metadata snapshot only (`132K`, rev `2fc06364...`) — **no weights** |
| `qwen3.5-2b` | `Qwen/Qwen3.5-2B` | `Qwen3_5ForConditionalGeneration` | `AutoProcessor` | **Not cached** |
| `qwen3.5-4b` | `Qwen/Qwen3.5-4B` | `Qwen3_5ForConditionalGeneration` | `AutoProcessor` | Metadata snapshot only (`180K`, rev `851bf6e8...`) — **no weights** |
| `qwen3.5-9b` | `Qwen/Qwen3.5-9B` | `Qwen3_5ForConditionalGeneration` | `AutoProcessor` | **Not cached** |

`Qwen35Adapter` defaults to `local_files_only=True` and lazy-imports `torch` and
`transformers` only when `load()` is explicitly called.

## Hardware observed

- GPU: `NVIDIA GeForce RTX 3060` (`12,288 MiB` total, `3,711 MiB` free at probe time, driver `610.88`).
- `torch` / `transformers` are **not** installed in `.venv-data` or system Python.
- Note: `Qwen3.5-9B` in `bf16` (~18 GB weights) exceeds a single 12 GB RTX 3060 without offloading or a larger GPU.

## Experiment configurations (`configs/p2/`)

- `configs/p2/matrix/`: **16 reproducible configs** (`4 models × 4 task profiles`: `region_ocr`, `kie_standard`, `vqa`, `grounded_vqa`).
- `configs/p2/pilot.json`: pilot config (`NOT_EXECUTED_AWAITING_WEIGHTS_AND_AUTHORIZATION`).

## Instrumentation coverage (`InstrumentationRecord`)

| Category | Fields | Verification status |
|---|---|---|
| Stage timings (ms) | `image_load_ms`, `preprocess_ms`, `h2d_ms`, `vision_ms`, `merge_ms`, `prefill_ms`, `decode_ms`, `parse_ms` | Non-double-counting; unavailable stages stay `null`. `vision_ms`/`merge_ms`/`prefill_ms` require architecture-specific hooks during `profile=True` runs. |
| Latency / throughput | `ttft_ms`, `tpot_ms`, `e2e_ms`, `throughput_tok_s` | Tested on CPU/mock (`tpot_ms`, `throughput_tok_s` exact formulas). |
| Memory (MiB) | `peak_alloc_mib`, `peak_reserved_mib` | `null` on CPU/mock; CUDA peak stats wired when `torch.cuda.is_available()`. |
| Tokens | `input_text_tokens`, `visual_tokens_pre_merge`, `visual_tokens_post_merge`, `generated_tokens` | Pre/post-merge derived from `image_grid_thw` and `merge_size`. |

Clean latency runs (`profile=False`) and profiling runs (`profile=True`) are
explicitly separated.

## Failure taxonomy (`classify_outcome`)

Raw outputs are preserved unmodified (never silently repaired). Every request is
tagged with one of: `ok`, `recognition_error`, `incorrect_value`,
`invalid_serialization`, `missing_field`, `refusal`, `truncation`, `timeout`,
`runtime_error`.

## Authorization & isolation

`run_experiment()` enforces the exact same pre-inference authorization guard as
`docfaith.inference`: a companion `manifest.jsonl` is required next to
`requests.jsonl`, and any `origin != "synthetic"` or unverified `pii_status`
record raises `ValueError` **before** `adapter.load()` is called.

## Future pilot execution command (do NOT run until weights + clearance exist)

```bash
# In a GPU environment with torch, transformers, local Qwen3.5 weights,
# and an explicitly authorized allowlist manifest.jsonl + requests.jsonl:
python -c '
from pathlib import Path
from docfaith.runtime import ModelConfig, Qwen35Adapter, run_experiment
cfg = ModelConfig(model_key="qwen3.5-0.8b", precision="bf16", max_new_tokens=256, local_files_only=True)
adapter = Qwen35Adapter(cfg)
print(run_experiment(Path("runs/authorized_pilot/requests.jsonl"), Path("runs/p2_pilot_out.jsonl"), adapter, profile=False, resume=True))
'
```

## Validation status

- **CPU / mocked unit & E2E tests:** `56/56` PASS (`49` existing + `7` P2.0 runtime tests in `tests/test_p2_runtime.py`).
- **GPU-verified:** **None yet** (awaiting `torch`/`transformers` GPU environment, downloaded weights, and human data clearance).
