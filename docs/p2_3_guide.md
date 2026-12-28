# P2.3 — Multi-Model Synthetic Diagnostic Benchmark & Portable GPU Execution

Branch: `feat/p2-runtime` (not merged). Scope: benchmarking, failure
decomposition, and portable GPU execution for unmodified native Qwen3.5 models.

## 1. Multi-template synthetic diagnostic dataset (`docfaith/synth_p2.py`)

Development-only, deterministic, completely independent of STARLIGHT and BIND:
- **Seed:** `docfaith-p2-3-independent-synth-2026`
- **Template families:** `10` (varying resolution, font size, header position, row density, numeric length, locale formatting)
- **Languages:** `vi`, `en`
- **Originals:** `100` (`10 × 2 × 5`)
- **Variants:** `O`, `S` (2px redraw jitter), `T` (target edit), `R` (rival edit) → **`400` rendered PNGs**
- **Task profiles per image:** `document_ocr`, `kie_standard`, `answer_only_vqa`, `grounded_vqa` → **`1,600` requests per model**
- Validated end-to-end with both `docfaith.evaluate.validate()` and `docfaith.inference.preflight()`.

Generate locally:

```bash
.venv-data/bin/python -m docfaith.synth_p2 runs/p2_3_synth_v1
```

## 2. Portable GPU notebooks (statically validated — NOT yet executed on L4/Kaggle)

| Notebook | Target Hardware | Persistence |
|---|---|---|
| `notebooks/colab_l4_benchmark.ipynb` | Google Colab **NVIDIA L4 (24 GB)** (primary efficiency baseline) | Google Drive (`/content/drive/MyDrive/docfaith_p2_3`) |
| `notebooks/kaggle_benchmark.ipynb` | **Kaggle GPU** (independent replication; hardware detected at runtime) | `/kaggle/working/docfaith_p2_3` + optional attached HF model dataset |

Both notebooks are valid nbformat v4.5 with Python AST-verified code cells and
support **Run All** across all 5 modes (`smoke`, `pilot`, `full`, `profile`,
`evaluate_only`).

## 3. Recommended configuration per GPU

| GPU | Recommended `MODEL_KEY` | `PRECISION` | Notes |
|---|---|---|---|
| **Local RTX 3060 (12 GB)** | `qwen3.5-0.8b`, `qwen3.5-2b`, `qwen3.5-4b` | `bf16` | 9B exceeds 12 GB without offloading |
| **Colab L4 (24 GB)** | `qwen3.5-0.8b`, `qwen3.5-2b`, `qwen3.5-4b`, `qwen3.5-9b` | `bf16` | Primary efficiency comparison hardware; verify 9B VRAM headroom before running |
| **Kaggle GPU (T4 / P100 / L4)** | `qwen3.5-0.8b`–`4b` (check VRAM) | `bf16` if supported, else separate `fp16` run | Never mix `bf16` and `fp16` or different GPU models in one latency comparison |

## 4. Pilot execution instructions

1. Open the notebook on Colab or Kaggle and select the GPU runtime.
2. In the top configuration cell set `MODEL_KEY`, `RUN_MODE = "pilot"`, `PROFILE = False`, `RESUME = True`.
3. Optionally set `PINNED_COMMIT` to the exact Git SHA before running.
4. Click **Run All**. Inspect `execution_receipt.json`, `aggregate_metrics.json`, and `runtime_summary.csv` to estimate full 1,600-request GPU-hours.
5. Switch `RUN_MODE = "full"` and re-run (**safe resume** via immutable `experiment_id`).

## 5. Output artifacts (`docfaith/artifacts.py`)

Every run produces all 11 files:
`experiment_manifest.json`, `environment.json`, `predictions.jsonl`,
`instrumentation.jsonl`, `failure_analysis.jsonl`, `aggregate_metrics.json`,
`per_task_metrics.csv`, `per_template_metrics.csv`, `counterfactual_metrics.csv`,
`runtime_summary.csv`, `execution_receipt.json`.
