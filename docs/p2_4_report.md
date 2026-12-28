# P2.4 — Offline Evaluation Correction & Qwen3.5-9B L4 Preparation

Branch: `feat/p2-runtime` (not merged). Scope: evaluation correctness, frozen
P2.3 dataset identity, offline replay of all 1,600 `Qwen3.5-0.8B` predictions,
and Colab L4 preparation for `Qwen3.5-9B` (`bf16`, `sdpa`, `batch_size=1`,
`thinking_mode=False`, `do_sample=False`, no `causal_conv1d`/`flash-linear-attention`,
no quantization, no offloading).

## 1. Frozen P2.3 dataset identity (`configs/p2/p2_3_dataset_freeze.json`)

- **`manifest_sha256`:** `5f75bf7d127b1499ac93d96c749c1b35b6b7c1f6287d5b5deac8da2a760cfd06`
- **`requests_sha256`:** `0d3b67fb28f05a94db9929247eca685508cc4b2b90626245fc3670e0638ac006`
- **`images_count`:** `400` PNGs
- **`images_sha256`:** `35de3feb270079bd17a7f6e79e535f8cad5253099441711ff2268c8a4943b518`
- **Stratified pilot IDs (`configs/p2/p2_4_pilot_ids_64.json`):** `64` deterministic requests (`2` templates × `2` langs × `4` O/S/T/R variants × `4` task profiles).

## 2. Corrected offline replay of `Qwen3.5-0.8B` (`n = 1,600`, 32 cells × 50)

Original artifacts under `runs/docfaith_p2_3/run_qwen3.5-0.8b_bf16_full_clean/`
were preserved untouched. Corrected report written to
`runs/docfaith_p2_3/p2_4_corrected_eval_0.8b/corrected_eval.json`.

| Profile & Lang | Strict Metrics (`O / S / T / R`) | Diagnostic / Recovered Metrics |
|---|---|---|
| **`answer_only_vqa` (EN & VI)** | `strict_em = 0.0`, `ANLS = 0.7905`, `trunc = 0.0` | **`ws_normalized_em = 1.000`** (`400/400`) |
| **`document_ocr` (EN)** | `strict_cer = 0.0970–0.0974`, **`WER = 0.000`** | **`ws_independent_content_error_rate = 0.000`** (`layout_ws: 200/200`) |
| **`document_ocr` (VI)** | `strict_cer = 0.1173–0.1422`, `WER = 0.0547–0.0949` | `ws_content_err = 0.52–0.70` (`tone: 121`, `vowel_quality: 94`, `numeric: 7`, `layout_ws: 200`) |
| **`grounded_vqa` (EN)** | `parse = 0.04–0.08`, `schema = 0.00–0.04`, `ans = 0.00–0.02`, **`iou = 0.0`**, **`joint = 0.0`** | `trunc = 0.02–0.06` |
| **`grounded_vqa` (VI)** | `parse = 0.30–0.38`, `schema = 0.10–0.24`, `ans = 0.30–0.38`, **`iou = 0.0`**, **`joint = 0.0`** | `trunc = 0.06–0.08`; **answer-only `selective_acc = 0.18`** (`stable=0.733`, `target=1.0`, `rival=0.80`) |
| **`kie_standard` (EN)** | `strict_json_valid = 0.0`, `micro_f1 = 0.0`, `doc_em = 0.0` | **`recoverable = 1.0`**, `multiset_cov = 92.1%–94.7%`, `sku_price_ok = 111`, `sku_price_bad = 0` |
| **`kie_standard` (VI)** | `strict_json_valid = 0.0`, `micro_f1 = 0.0`, `doc_em = 0.0` | **`recoverable = 1.0`**, `multiset_cov = 97.1%–98.2%`, `sku_price_ok = 0` (non-matching key names) |

## 3. Colab L4 configuration for `Qwen3.5-9B`

Notebook: `https://colab.research.google.com/github/anatwork14/vlm-benchmark/blob/feat/p2-runtime/notebooks/colab_l4_benchmark.ipynb`

```python
MODEL_KEY = "qwen3.5-9b"
RUN_MODE = "pilot"          # 64 deterministic stratified requests
PROFILE = False
RESUME = True
PRECISION = "bf16"
ATTN_IMPL = "sdpa"
MAX_NEW_TOKENS = 256
USE_DRIVE = True
```

Do **not** install `causal_conv1d` or `flash-linear-attention`, do **not**
quantize, and do **not** offload to CPU for the primary comparison.
