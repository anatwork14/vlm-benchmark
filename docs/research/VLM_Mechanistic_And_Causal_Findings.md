# VLM Mechanistic and Causal Findings (P2.3–P2.9)

> **Status:** `P2_9_SCIENTIFIC_CONSOLIDATION_COMPLETE` (CPU-only consolidation; zero active GPUs)  
> **Dataset:** Frozen P2.3 synthetic (`manifest_sha256: 5f75bf7d127b1499ac93d96c749c1b35b6b7c1f6287d5b5deac8da2a760cfd06`, 100 original documents, 10 templates, 400 images across `O/S/T/R`, 1,600 requests/model, 6,400 total predictions)  
> **Checkpoints:** `Qwen/Qwen3.5-0.8B@2fc06364`, `Qwen/Qwen3.5-2B@15852e8c`, `Qwen/Qwen3.5-4B@851bf6e8`, `Qwen/Qwen3.5-9B@c2022362`  
> **Matched Backend (`P2.8`):** `NVIDIA L4` (`22,563.1 MiB`), `bf16`, `sdpa`, `flash-linear-attention==0.6.2`, `torch 2.14.1+cu130`, `transformers 5.24.1`, `enable_thinking=False`

---

## 1. Executive Summary

The central replicated finding of P2.3–P2.9 is **localized counterfactual evidence sensitivity at the post-merger visual interface**:

- Patching **only `~4.8%` (`13.7 / 285.7`)** of post-merger visual tokens mapped from the target evidence bounding box recovers **`87.12%` macro-mean** margin in discovery (`n=24` `O/T` pairs × 4 models) and **`81.92%` macro-mean** in held-out replication (`n=76` pairs × 4 models), with **`302 / 304` (`99.34%`)** preference sign switches (`m1 < 0 → mp > 0`).
- Matched random controls recover **`0.00%–0.51%`** and non-target replacement (`~95.2%` of tokens) recovers **`0.94%–5.30%`**.

---

## 2. Architecture & Backend-Matched Timing (`docs/p2_8/p2_8_continuation_results.json`)

| Model | Vision Blocks | Mean Vis Tokens | Mean Prefill | Median | P95 | Throughput | Peak Alloc | Peak Reserved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **0.8B** (`2fc06364`) | `12` | `314.9` | `77.20 ms` | `77.22 ms` | `78.29 ms` | `2,849.9 vis_tok/s` | `2,092.6 MiB` | `2,720.0 MiB` |
| **2B** (`15852e8c`) | `24` | `314.9` | `92.66 ms` | `92.45 ms` | `94.65 ms` | `2,374.2 vis_tok/s` | `4,693.3 MiB` | `5,426.0 MiB` |
| **4B** (`851bf6e8`) | `24` | `314.9` | `114.14 ms` | `113.99 ms` | `116.32 ms` | `1,927.5 vis_tok/s` | `9,187.4 MiB` | `9,208.0 MiB` |
| **9B** (`c2022362`) | `27` | `314.9` | `166.26 ms` | `165.21 ms` | `173.47 ms` | `1,323.2 vis_tok/s` | `18,424.6 MiB` | `19,148.0 MiB` |

---

## 3. Corrected Baseline Performance (P2.5 / P2.7)

- **OCR:** `2B` VI strict CER > 10% (`0.1041`) was **99.0% whitespace/formatting** (`ws_norm_CER = 0.0010`, `200/200` tab/newline mismatch). `4B` excelled on VI OCR (`ws_norm_CER = 0.0016`, `content_EM = 0.9850`) but regressed on EN OCR (`22/200` column-major table reads). `9B` eliminated `4B`'s EN reading-order errors (`ws_norm_CER = 0.0000`, `content_EM = 1.0000`).
- **KIE:** **100% (`1,600 / 1,600`)** of outputs were wrapped in Markdown ```` ```json ```` fences (strict parse `0.0`). After deterministic unfencing: `9B` reached **`200/200` EN** and **`198/200` VI** recovered EM. Only **2 residual shared KIE failures** remained (`tmpl_03_dense_ledger__vi__04`, `T` and `R`).
- **Answer-only VQA:** at ceiling (`0.990–1.000` across all 4 models).
- **Grounded VQA:** even after correcting `0–1000 → pixel` coordinates and deterministic schema adapters (`bbox_2d`/`text_content`), `mIoU` remained **`0.0000–0.0201`** and `Joint_adapter` remained **`0.000–0.015`**.
- **Assisted Row-ID Localization (`n=40`):** `0.8B: 0/40 (0.0%)`, `2B: 0/40 (0.0%)`, `4B: 1/40 (2.5%)`, `9B: 11/40 (27.5%)` — proving poor explicit spatial indexing persists even without bbox coordinate serialization.

---

## 4. Counterfactual Dependence & Full 100-Pair Selective Causal Patching

### Counterfactual Evidence Dependence (`n=40` paired `O/T/R`, `enable_thinking=False`)

| Model | `orig_ok` | `target_changed_match_new` | `rival_changed_preserves_orig` | `mask_nontarget_preserves` | `mask_target_changes` |
| --- | ---: | ---: | ---: | ---: | ---: |
| **0.8B** | `40/40` | `40/40` | `40/40` | `40/40` | `23/40` (`57.5%`) |
| **2B** | `40/40` | `38/40` | `40/40` | `40/40` | `26/40` (`65.0%`) |
| **4B** | `40/40` | `40/40` | `40/40` | `40/40` | `17/40` (`42.5%`) |
| **9B** | `40/40` | `40/40` | `40/40` | `40/40` | `36/40` (`90.0%`) |

### Selective Post-Merger Causal Patching (Discovery `n=24` vs Held-Out `n=76`)

| Model | Discovery `P3_target` (`n=24`) | Held-Out `P3_target` Mean / Median (`n=76`) | Held-Out Random | Held-Out Non-Target | Sign Switches |
| --- | ---: | ---: | ---: | ---: | ---: |
| **0.8B** | `+0.9059` | **`+0.9233` / `+0.9821`** | `+0.0003` | `+0.0094` | `76 / 76` |
| **2B** | `+0.8235` | **`+0.7389` / `+0.7592`** | `+0.0051` | `+0.0530` | `74 / 76` |
| **4B** | `+0.8910` | **`+0.8195` / `+0.9285`** | `+0.0001` | `+0.0122` | `76 / 76` |
| **9B** | `+0.8645` | **`+0.7950` / `+0.8010`** | `+0.0028` | `+0.0213` | `76 / 76` |
| **Macro** | **`+0.8712`** | **`+0.8192`** | **`+0.0021`** | **`+0.0240`** | **`302 / 304`** |

---

## 5. Hypothesis Assessment & Limitations

- **Supported:** Localized counterfactual evidence sensitivity at the post-merger interface (`~4.8%` target tokens drive `81.9%` held-out recovery); formatting/serialization dominates strict KIE and `2B` VI OCR errors; vision encoder depth differs across sizes (`12 / 24 / 24 / 27` blocks).
- **Not claimed / unresolved:** This study does **not** demonstrate harmful Visual Merger information loss, autonomous recoverability via latent recurrence (ORBIT), actual token-pruning speedup (STARLIGHT-TEMPO), or generalization to natural non-synthetic failures.
- **Technical status:** Zero active GPUs (`153.07 CU` remaining, `0.00/hr`). Branch: `feat/p2-runtime` (not merged into `main`).
