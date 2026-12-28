# P2.2 — Measurement Validation & First Diagnostic Report

Branch: `feat/p2-runtime` (not merged). Scope: measurement correctness, failure
decomposition, Grounded VQA integration fix, alternating timing validation on
`Qwen/Qwen3.5-0.8B` (`2fc06364715b967f1860aea9cf38778875588b17`, native BF16).

> **Scope warning:** A single-template synthetic benchmark (`docfaith demo`,
> 8 PNGs / 24 requests) cannot support general conclusions about model
> capability.

## 1. Error decomposition across all 24 raw P2.1 predictions

- **OCR (8/8):** `whitespace_only_difference: 8`
  - `en-{O,S,T,R}-ocr`: exact GT + 1 trailing `\n` (`strict_cer = 0.0333`, `ws_cer = 0.0`, `WER = 0.0`).
  - `vi-{O,S,T,R}-ocr`: exact GT + 1 extra blank line, 3 tabs instead of spaces, 1 trailing `\n` (`strict_cer = 0.1471`, `ws_cer = 0.0`, `WER = 0.0`, `DER_all = 0.0`).
  - **0** character recognition errors, **0** numeric errors, **0** Vietnamese diacritic errors, **0** reading-order errors.
- **VQA (8/8):** `whitespace_only_difference: 8`
  - All 8 predictions are `'75\n'` or `'82\n'` (`strict_em = 0.0`, `ANLS = 0.6667`, `diagnostic_semantic_correct = true` on `8/8`, matching `O/S/T/R = 75/75/82/75` in both VI and EN).
- **KIE (8/8):** `markdown_fencing: 7`, `incorrect_schema_list_instead_of_object: 1`
  - `vi-R-kie`: valid raw JSON **list** `[{"header_title": "BẢNG GIÁ", "line_items": [...]}]` (`parse_rate = 1.0`, `schema_rate = 0.0`, all GT values present).
  - `en-O-kie`, `en-S-kie`: fenced JSON list with exact SKU/price pairs (`A=75, B=75`).
  - `en-T-kie`, `en-R-kie`: fenced JSON list using `"title": "SKU"` instead of `"sku": "A"/"B"`, correct prices.
  - `vi-O-kie`, `vi-S-kie`, `vi-T-kie`: fenced JSON list placing `"BẢNG GIÁ"` inside `"sku"`, correct prices.
- Token IDs for historical P2.1 rows were not persisted and are recorded as `UNAVAILABLE` (not reconstructed).

## 2. Failure attribution table

| Task | Observed failure | Measured evidence | Possible causes | Ruled-out causes | Remaining uncertainty | Attribution confidence |
|---|---|---|---|---|---|---|
| OCR (EN/VI) | Strict `CER > 0` (`0.0333` / `0.1471`) | `WER = 0.0`, `ws_cer = 0.0`, `DER_all = 0.0`; raw outputs contain only trailing `\n`, blank line, and `\t` | Formatting / output-whitespace convention | Vision character error, numeric misread, Vietnamese diacritic error | Whether prompt phrasing changes whitespace emission | `OBSERVED` |
| VQA (EN/VI) | Strict `EM = 0.0`, `ANLS = 0.6667` | Raw outputs are `'75\n'` / `'82\n'` on `8/8` requests (`O/S/T/R = 75/75/82/75`) | Trailing newline emission | Wrong numeric value, source confusion on this template | Generalization beyond 1 synthetic template | `OBSERVED` |
| KIE (EN/VI) | `schema_rate = 0.0` (`7/8` parse fail, `1/8` list wrapper) | `7/8` wrapped in ```` ```json ````; `1/8` raw JSON list; `vi-{O,S,T}` copied table title to `"sku"`; `en-{T,R}` emitted `"title": "SKU"` | Markdown chat formatting + schema mismatch + possible Vietnamese table-header role confusion | Missing numeric values (all prices extracted correctly), truncation (`finish_reason = stop`) | Controlled prompt/schema intervention needed to separate formatting from semantic role confusion | `SUPPORTED` (formatting) / `UNRESOLVED` (role confusion) |
| Grounded VQA | Smoke test returned `invalid_grounded_json` | Raw output emitted fenced `bbox_2d` array and truncated at `max_new_tokens=128` | Native coordinate/format prior + token cap | Evaluator integration bug (fixed and verified by 8 regression tests) | Behavior with longer token budget & native `bbox_2d` convention | `OBSERVED` |

## 3. Grounded VQA integration fix

- `docfaith/evaluate.py` now parses `grounded_vqa` predictions strictly via `parse_grounded_vqa_output(text, r["_size"])` while preserving raw predictions untouched.
- Answer-only VQA (`task_profile="answer_only_vqa"`) never scores grounding (`joint=None`).
- All 8 regression cases verified in `tests/test_p2_2.py`.

## 4. Alternating clean vs profile timing (5 repeats per ID × mode)

Investigating P2.1's apparent `-9.56%` profile speedup revealed it was
**execution-order bias** (`clean` always ran first). Under alternating order
(`clean, profile` on even reps; `profile, clean` on odd reps):

| ID | Mode | Gen Tok | `e2e` mean / med / sd (ms) | `ttft` mean (ms) | `tpot` mean (ms) | Decode tok/s | E2E tok/s |
|---|---|---:|---|---:|---:|---:|---:|
| `en-O-kie` | CLEAN | 57 | `2964.0 / 2756.5 / 547.0` | `126.4` | `50.7` | `20.22` | `19.70` |
| `en-O-kie` | PROFILE | 57 | `3174.8 / 2885.5 / 849.6` | `130.7` | `54.4` | `19.34` | `18.89` |
| `en-O-ocr` | CLEAN | 18 | `970.1 / 909.9 / 162.8` | `128.0` | `49.5` | `20.50` | `18.91` |
| `en-O-ocr` | PROFILE | 18 | `1138.4 / 1051.5 / 301.3` | `151.9` | `58.0` | `18.32` | `16.71` |
| `en-O-vqa` | CLEAN | 5 | `315.6 / 317.1 / 42.5` | `129.6` | `46.4` | `21.82` | `16.06` |
| `en-O-vqa` | PROFILE | 5 | `326.2 / 300.8 / 65.4` | `131.0` | `48.7` | `20.89` | `15.82` |
| `vi-O-ocr` | CLEAN | 22 | `1234.6 / 1156.3 / 238.5` | `124.1` | `52.8` | `19.47` | `18.30` |
| `vi-O-ocr` | PROFILE | 22 | `1246.0 / 1045.3 / 321.2` | `136.6` | `52.8` | `19.88` | `18.56` |
| `vi-O-vqa` | CLEAN | 5 | `343.7 / 357.6 / 68.5` | `122.7` | `55.2` | `19.22` | `15.03` |
| `vi-O-vqa` | PROFILE | 5 | `332.5 / 317.3 / 69.7` | `127.3` | `51.2` | `20.19` | `15.57` |

**Overall alternating `e2e_ms`:** `clean = 1,165.6 ms` vs `profile = 1,243.6 ms`
(**`+6.69%` profiling overhead**, confirming the P2.1 speedup was run-order bias).

## 5. Reproduce end-to-end

```bash
.venv-data/bin/python -m unittest discover -s tests -v
bash scripts/run_p2_synthetic.sh runs/p2_2_repro
```
