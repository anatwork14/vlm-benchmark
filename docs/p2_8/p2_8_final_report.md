# MISSION P2.8 — Final Diagnostic Campaign Report

> **Status:** `P2_8_PARTIAL_GPU_CAMPAIGN_COMPLETE` (core P0/P1 measurements complete across all 4 models; causal activation patching pending if further GPU time desired)  
> **Hardware:** `NVIDIA L4` (`22,563.1 MiB`, CUDA `13.0`, driver `580.82.07`, `bf16`, `sdpa`, `fla==0.6.2`)  
> **Dataset:** Frozen P2.3 synthetic (`manifest_sha256: 5f75bf7d127b1499ac93d96c749c1b35b6b7c1f6287d5b5deac8da2a760cfd06`)  
> **Remaining Colab Balance:** `155.80 CU` (`l4-p28` still live)

---

## 1. Completed Artifacts (`runs/docfaith_p2_8/`)

- `p2_8_runtime_calibration.json` — hardware & software preflight
- `p2_8_execution_manifest.json` — exact `config.json` metadata & 100-image O-variant stats for all 4 checkpoints
- `p2_8_qwen3_5-{0_8b,2b,4b,9b}_diag.jsonl` — per-image token grids, prefill timings, and VRAM peaks
- `p2_8_continuation_results.json` — warmed backend-matched timing benchmark + `0.8B`/`2B` counterfactuals & resolution sweep
- `p2_8_continuation_2_results.json` — `4B`/`9B` counterfactuals & resolution sweep (`enable_thinking=False`)

---

## 2. Backend-Matched Warmed Timing (`fla==0.6.2`, 5 warmup + 25 runs)

| Model | Mean Vis Tokens | Mean Prefill | Median | P95 | Throughput | Peak Alloc | Peak Reserved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **0.8B** (`2fc06364`) | `314.9` | `77.20 ms` | `77.22 ms` | `78.29 ms` | `2,849.9 vis_tok/s` | `2,092.6 MiB` | `2,720.0 MiB` |
| **2B** (`15852e8c`) | `314.9` | `92.66 ms` | `92.45 ms` | `94.65 ms` | `2,374.2 vis_tok/s` | `4,693.3 MiB` | `5,426.0 MiB` |
| **4B** (`851bf6e8`) | `314.9` | `114.14 ms` | `113.99 ms` | `116.32 ms` | `1,927.5 vis_tok/s` | `9,187.4 MiB` | `9,208.0 MiB` |
| **9B** (`c2022362`) | `314.9` | `166.26 ms` | `165.21 ms` | `173.47 ms` | `1,323.2 vis_tok/s` | `18,424.6 MiB` | `19,148.0 MiB` |

---

## 3. Counterfactual Visual Evidence Dependence (`n = 40` paired `O/T/R` families, `enable_thinking=False`)

| Model | `orig_ok` | `target_changed_match_new` | `target_stays_old` | `rival_changed_preserves_orig` | `mask_nontarget_preserves` | `mask_target_changes` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **0.8B** | `40/40` | `40/40` | `0/40` | `40/40` | `40/40` | `23/40` (`57.5%`) |
| **2B** | `40/40` | `38/40` | `0/40` | `40/40` | `40/40` | `26/40` (`65.0%`) |
| **4B** | `40/40` | `40/40` | `0/40` | `40/40` | `40/40` | `17/40` (`42.5%`) |
| **9B** | `40/40` | `40/40` | `0/40` | `40/40` | `40/40` | **`36/40` (`90.0%`)** |

---

## 4. Controlled Resolution Sweep (`n = 16`, `enable_thinking=False`)

| Model | `low_200k` (180 tok) | `baseline` (254.5 tok) | `high_800k` (254.5 tok) |
| --- | ---: | ---: | ---: |
| **0.8B** | `1.000` (`271.5 ms`) | `1.000` (`273.3 ms`) | `1.000` (`270.1 ms`) |
| **2B** | `1.000` (`293.0 ms`) | `1.000` (`296.6 ms`) | `1.000` (`296.9 ms`) |
| **4B** | `1.000` (`373.7 ms`) | `1.000` (`380.2 ms`) | `1.000` (`379.0 ms`) |
| **9B** | `1.000` (`443.6 ms`) | `1.000` (`472.3 ms`) | *Skipped (VRAM conservative)* |

---

## 5. Key Scientific Conclusions

1. **Input preprocessing is identical across all four sizes** (`mean_vis_tok = 314.9` on all 100 O-variant images).
2. **Resolution is NOT the bottleneck on synthetic P2.3 `answer_only_vqa`** (`1.000` accuracy even at `180` visual tokens across all 4 models).
3. **Evidence dependence is strong under value replacement (`38–40/40`), but diverges sharply under target occlusion:** **`9B` (`36/40`, `90.0%`)** reliably shifts its answer when the target box is masked, whereas **`4B` (`17/40`, `42.5%`)**, `0.8B` (`23/40`), and `2B` (`26/40`) frequently retain the original answer.
4. **Grounded VQA localization remains the primary open failure** (`mIoU_corr = 0.0000–0.0201` even after `0–1000 → px` correction and schema adapters in P2.7).
5. **Remaining work (optional GPU):** Causal activation patching (Experiment G) and full-scale Vision Encoder/Merger linear probes (Experiments B/C) if desired before releasing `l4-p28`.
