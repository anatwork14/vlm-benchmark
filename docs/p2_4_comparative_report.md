# P2.4 Final Comparative Report — Qwen3.5-0.8B vs Qwen3.5-9B (L4, 1,600 Requests)

Branch: `feat/p2-runtime` (not merged). Both models ran unmodified native
`bf16`, `sdpa`, `batch_size=1`, `thinking_mode=False`, `do_sample=False`,
on the exact **frozen P2.3 synthetic dataset** (`400` PNGs, `1,600` requests,
`manifest_sha256: 5f75bf7d...`).

> **Kernel comparability note:** `Qwen3.5-0.8B` ran with PyTorch fallback
> linear-attention kernels (`causal_conv1d` and `fla` absent), whereas
> `Qwen3.5-9B` full ran with **`flash-linear-attention==0.6.2`** (no
> `causal_conv1d`, no quantization, no offloading). Do not compare raw latency
> across models without accounting for this kernel difference.

> **Scope note:** This is a synthetic development benchmark (`10` templates).
> Results do not imply general population-level superiority on real documents.

## 1. Paired outcomes (`n = 1,600` identical sample IDs)

| Task Profile | `n` | Both Correct | Both Wrong | `0.8B wrong → 9B correct` | `0.8B correct → 9B wrong` |
|---|---:|---:|---:|---:|---:|
| `answer_only_vqa` (ws-norm EM) | 400 | **400** | 0 | 0 | 0 |
| `document_ocr` (ws-indep content) | 400 | 268 | 7 | **123** | 2 |
| `kie_standard` (strict doc EM) | 400 | 0 | 400 | 0 | 0 |
| `grounded_vqa` (strict joint) | 400 | 0 | 400 | 0 | 0 |

## 2. Profile × language breakdown (`n = 200` per cell)

| Profile | Lang | Model | Strict / Primary | Diagnostic / Recovered |
|---|---|---|---|---|
| `document_ocr` | EN | `0.8B` | `WER = 0.000`, `ws_content_err = 0.000` | `layout_ws: 200/200` |
| `document_ocr` | EN | `9B` | `WER = 0.000`, `ws_content_err = 0.000` | `layout_ws: 200/200` |
| `document_ocr` | VI | `0.8B` | `WER = 0.0782`, `ws_content_err = 0.650` | `tone: 121`, `vowel_quality: 94`, `numeric: 7` |
| `document_ocr` | VI | **`9B`** | **`WER = 0.0137`**, **`ws_content_err = 0.045`** | **`tone: 3`, `vowel_quality: 3`, `numeric: 5`** |
| `kie_standard` | EN | `0.8B` | `strict_valid = 0.0` | `rec_doc_em = 0.000`, `ms_cov = 0.930`, `sku_ok = 111` |
| `kie_standard` | EN | **`9B`** | `strict_valid = 0.0` (fenced) | **`rec_doc_em = 1.000`**, `ms_cov = 1.000`, **`sku_ok = 660/660`** |
| `kie_standard` | VI | `0.8B` | `strict_valid = 0.0` | `rec_doc_em = 0.000`, `ms_cov = 0.978`, `sku_ok = 0` |
| `kie_standard` | VI | **`9B`** | `strict_valid = 0.0` (fenced) | **`rec_doc_em = 0.990`**, `ms_cov = 0.999`, **`sku_ok = 660/660`** |
| `answer_only_vqa` | EN/VI | `0.8B` & `9B` | `strict_em = 0.0`, `ANLS = 0.7905` | **`ws_normalized_em = 1.000`** (`400/400`), `trunc = 0.0` |
| `grounded_vqa` | EN | `0.8B` | `joint = 0.0`, `iou = 0.0`, `trunc = 0.045` | `rec_ans_ok = 0.010` |
| `grounded_vqa` | EN | **`9B`** | `joint = 0.0`, `iou = 0.0`, **`trunc = 0.000`** | **`rec_ans_ok = 1.000`** (`200/200`) |
| `grounded_vqa` | VI | `0.8B` | `joint = 0.0`, `iou = 0.0`, `trunc = 0.065` | `rec_ans_ok = 0.325` |
| `grounded_vqa` | VI | **`9B`** | `joint = 0.0`, `iou = 0.0`, **`trunc = 0.000`** | **`rec_ans_ok = 0.945`** (`189/200`) |

## 3. L4 runtime & VRAM summary (`n = 1,600` per model)

| Metric | `Qwen3.5-0.8B` (PyTorch fallback) | `Qwen3.5-9B` (`fla==0.6.2`) |
|---|---:|---:|
| Total E2E time | `3,610.7 s` (`1h 0m`) | `6,915.5 s` (`1h 55m`) |
| `ttft_ms` mean | `126.68 ms` | `271.23 ms` |
| `tpot_ms` mean | `45.81 ms` | `69.76 ms` |
| `e2e_ms` mean | `2,256.71 ms` | `4,322.18 ms` |
| `throughput_tok_s` mean | `20.17 tok/s` | `13.05 tok/s` |
| `generated_tokens` mean | `47.49` | `59.15` |
| Peak VRAM allocated | `1,760.26 MiB` | `18,268.88 MiB` |
| Peak VRAM reserved | `1,856.00 MiB` | `18,332.00 MiB` |

## 4. Key findings & remaining limitations

1. **Scale nearly eliminates Vietnamese diacritic errors** on clean synthetic tables (`tone: 121 → 3`, `vowel_quality: 94 → 3`; `ws_content_err: 65.0% → 4.5%`).
2. **Scale completely unlocks KIE schema & SKU-price binding** after unfencing (`rec_doc_em: 0.0% → 100.0%` EN / `99.0%` VI; `sku_price_ok: 111/0 → 660/660` each).
3. **Both models emit markdown fences** on KIE and Grounded VQA (`strict_valid = 0.0`).
4. **Grounded VQA bbox coordinates remain unresolved (`IoU = 0.0`, `joint = 0.0`)** even though `9B` gets the **answer** right on `100%` (EN) and `94.5%` (VI) with `0%` truncation.
5. **Remaining work:** evaluate `Qwen3.5-2B` and `Qwen3.5-4B` on the same frozen dataset & kernel config, and investigate `9B`'s raw Grounded VQA coordinate convention (e.g., `0–1000` vs pixel coordinates).
