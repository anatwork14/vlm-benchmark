# P2.5 — CPU Audit Report & FLA 0.6.2 L4 Scaling Preparation

Branch: `feat/p2-runtime` (not merged). All historical P2.3 and P2.4 artifacts
remain untouched.

## 1. Grounded VQA audit (`n = 800`: 400 × `0.8B` + 400 × `9B`)

| Metric | `Qwen3.5-0.8B` (`n=400`) | `Qwen3.5-9B` (`n=400`) |
|---|---:|---:|
| Markdown-fenced | 159 | **400** |
| Truncated (`finish_reason=length`) | 22 | **0** |
| JSON parsed (after unfencing) | 239 | **400** |
| Alternative schema (`bbox_2d` list) | 159 | **11** |
| Exact `{"answer","bbox"}` dict | 78 | **389** |
| Missing bbox / bad ordering | 4 / 5 | 0 / 4 |
| Out-of-bounds vs original image pixels | 160 | **335** |
| `coord_max` min / med / p95 / max | `1 / 780 / 983 / 64,707` | **`200 / 810 / 880 / 930`** |
| Global `pixel` `mean_iou` / `iou>=0.5` / `joint` | `0.0005` / `0/230` / `0/400` | `0.0000` / `0/396` / `0/400` |
| Global **`norm_1000`** `mean_iou` / `iou>=0.5` / `joint` | `0.0135` / `0/230` / `0/400` | `0.0131` / **`3/396`** / **`3/400`** |
| Global `norm_01` `mean_iou` / `iou>=0.5` / `joint` | `0.0000` / `0/230` / `0/400` | `0.0000` / `0/396` / `0/400` |

**Diagnosis:**
- `9B` reliably produces valid JSON (`400/400`) and exact `{"answer","bbox"}` (`389/400`), but fails strict Joint accuracy due to **markdown fencing (`400/400`) + `0–1000` coordinate convention mismatch (`coord_max` 200–930) + localization offset relative to tight `draw.textbbox`**.
- `0.8B` additionally suffers `161/400` JSON parse failures, `159/400` `bbox_2d` schema mismatches, and `22/400` truncations.

## 2. KIE Vietnamese `0/660` vs `660/660` audit (`n = 200` docs, `660` items)

**Root cause confirmed — NOT a visual binding failure:**
- `0.8B` wrapped every Vietnamese KIE output in a **1-element list**:
  `[{"title": "BẢNG GIÁ DỊCH VỤ", "line_items": [{"sku": "M1", "price": "75"}, ...]}]`.
- The P2.4 `_sku_price_pairs()` helper did not descend into `obj[0]["line_items"]`, artificially reporting `0/660`.
- **Corrected true `0.8B` Vietnamese SKU-price associations:** **`660 / 660` (`100.0%`, `0` wrong prices, `0` missing SKUs)** — identical to `9B` (`660 / 660`).
- Fixed in `docfaith/eval_p2_4.py` with regression test `tests/test_p2_5.py`.

## 3. OCR failure transitions (`0.8B → 9B`, `n = 400`)

- **Repaired (`0.8B wrong → 9B correct`): `123`** across all 10 templates (`tmpl_07: 20`, `tmpl_10: 19`, `tmpl_01: 18`, `tmpl_03: 16`, `tmpl_02: 10`, `tmpl_06: 9`, `tmpl_09: 9`, `tmpl_04: 8`, `tmpl_08: 8`, `tmpl_05: 6`).
- **Regressions (`0.8B correct → 9B wrong`): `2`** — both `tmpl_02_wide_statement__vi__00` (`O` and `T`, font `20px`, `char_h = 15px`; `T` numeric error).
- **Persistent (`both wrong`): `7`** — `tmpl_02_wide_statement__vi__04` (`O/S/T/R`: `0.8B` tone/vowel → `9B` numeric), `tmpl_03_dense_ledger__vi__04` (`S/R`: tone/vowel on both, font `17px`, `char_h = 12px`), `tmpl_09_decimal_quote__vi__04` (`R`: tone/vowel on both, font `21px`, `char_h = 17px`).

## 4. Frozen primary comparison environment (matches `Qwen3.5-9B` full)

- **GPU:** `NVIDIA L4` (`22,563.1 MiB` total, `bf16: true`, CUDA `13.0`)
- **Stack:** Python `3.13.18`, `torch 2.14.1+cu130`, `transformers 5.24.1`, `sdpa`, **`flash-linear-attention==0.6.2`**, **no `causal_conv1d`**, no quantization, no CPU offloading.
- **Frozen dataset:** `manifest_sha256: 5f75bf7d127b1499ac93d96c749c1b35b6b7c1f6287d5b5deac8da2a760cfd06`, `400` PNGs (`images_sha256: 35de3feb...`), `1,600` requests.
- **9B pinned revision:** `c202236235762e1c871ad0ccb60c8ee5ba337b9a`.

## 5. Remaining L4 execution plan & estimated budget

Colab notebook updated for `INSTALL_FLA = True` (`flash-linear-attention==0.6.2`) with kernel-isolated output dirs (`run_<model>_bf16_fla062_<mode>_clean`):
- https://colab.research.google.com/github/anatwork14/vlm-benchmark/blob/feat/p2-runtime/notebooks/colab_l4_benchmark.ipynb

| Run (all `bf16`, `sdpa`, `fla==0.6.2`, `1,600` reqs) | Estimated L4 Time | Estimated CU (`2.73/hr`) |
|---|---:|---:|
| `qwen3.5-0.8b` (`fla062`, parity check vs fallback) | ~0.7–1.0 h | ~2.0–2.7 CU |
| `qwen3.5-2b` (`fla062`) | ~1.0–1.2 h | ~2.7–3.3 CU |
| `qwen3.5-4b` (`fla062`) | ~1.3–1.6 h | ~3.5–4.4 CU |
| **Total remaining** | **~3.0–3.8 h** | **~8.2–10.4 CU** |
