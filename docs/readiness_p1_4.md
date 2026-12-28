# P1.4 — Final End-to-End Benchmark Integration

Aggregate readiness report for P1.4. All private datasets, extracted OCR crops,
manifests, and review UI data live under git-ignored `private/p1/p1-4-v1/`.
No model weights were downloaded, no real model inference or training was run,
and no external datasets were re-downloaded.

## Status

- **`ENGINEERING_READY`: `true`**
- **`INFERENCE_AUTHORIZED`: `false`** (`approved_for_inference: 0`)

## Reproduce locally

```bash
bash scripts/benchmark_ready.sh
```

The single command verifies P1.3 canonical MMDocBench assets, builds all 6
evaluator-compatible datasets (including 10,252 region OCR crops), executes the
global 498-image duplicate audit, generates the expanded private review UI,
checks byte-identical determinism, and runs all 44 unit & end-to-end tests.

## Datasets & structural validation (`private/p1/p1-4-v1/datasets/`)

Every dataset uses a contained `images/` root so `Path.resolve().is_relative_to(root)`
holds strictly without relaxing path-traversal checks.

| Dataset | Rows | Excluded | Unique Images / Clusters | Structural Validation (`allow_unverified=True`) | Strict Auth Rejected (`allow_unverified=False`) | Broken/Escaped Paths |
|---|---:|---:|---:|---|---|---:|
| `vietfin_region_ocr` | 4,860 | 0 | 100 / 13 | PASS | YES | 0 |
| `sroie_region_ocr` | 5,392 | 0 | 100 / 87 | PASS | YES | 0 |
| `sroie_kie_standard` | 100 | 0 | 100 / 87 | PASS | YES | 0 |
| `sroie_kie_grounded` | 2 (`diagnostic_only`) | 0 | 2 / 2 | PASS | YES | 0 |
| `mmdoc_vqa` | 827 | 0 | 298 / 298 | PASS | YES | 0 |
| `mmdoc_gvqa` | 827 | 0 | 298 / 298 | PASS | YES | 0 |

## Global 498-image duplicate audit

Scanned all **498** canonical images (`100` VietFinTab + `100` SROIE + `298` MMDocBench).
Cross-source comparisons never substitute QA text for OCR transcripts.

| Source Pair | `dHash ≤ 6` Pairs |
|---|---:|
| `sroie/sroie` | 100 |
| `vietfin/vietfin` | 24 |
| `mmdoc/mmdoc` | 7 |
| `mmdoc/vietfin` | 1 |
| **Total** | **132** |

Classification breakdown:
- `confirmed_near_duplicate`: `3`
- `same_issuer_template_similar`: `5`
- `sroie_same_merchant_or_template`: `26`
- `mmdoc_similar_layout_unresolved`: `7`
- `similar_template_different_issuer_unresolved`: `19`
- `sroie_similar_receipt_layout_unresolved`: `71`
- `cross_source_dhash_false_positive`: `1`
- Distinct split groups across all 498 images: **`398`**

## End-to-end validation & `docfaith.compare`

- Added `invalid_json_rate` and `missing_field_rate` to lower-is-better metrics in `docfaith/compare.py`.
- Added `allow_unverified=False` opt-in structural mode to `docfaith/evaluate.py` (default remains strictly unauthorized-rejecting).
- `tests/test_p1_4_e2e.py` exercises the real pipeline (`validate` → `inference.run` → prediction JSONL → `evaluate` → `compare`) on cleared synthetic fixtures:
  - Oracle: OCR `CER = 0.0`, KIE `Micro-F1 = 1.0`, `Macro-F1 = 1.0`, `Doc-EM = 1.0`, `invalid_json_rate = 0.0`, `missing_field_rate = 0.0`, VQA `EM = 1.0`, `Joint = 1.0`.
  - Negative controls: Vietnamese diacritic error (`CER > 0`, `DER > 0`), timeout (`completion = 0`), invalid JSON & missing field (`invalid_json_rate = 0.5`, `missing_field_rate = 1.0`, `Doc-EM = 0.0`), right answer + wrong bbox (`EM = 0.5`, `Joint = 0.0`).
  - Paired comparison favors oracle with positive delta on both lower-is-better rates.
  - Missing predictions raise `ValueError`.
- Total tests passing: **`44/44`**.

## Private review console

`private/p1/p1-4-v1/review_ui/index.html` covers (with pagination & lazy loading, no truncation):
- All **498** canonical images
- All **10,252** OCR region crops
- All **827** MMDocBench QA pairs
- All **400** SROIE entity labels
- All **132** suspected duplicate pairs

Separate decision dimensions (privacy, language, annotation, evidence, task eligibility, duplicate adjudication) persist outside `p1-4-v1/` via JSON export/import to `private/p1/review_decisions/`.

## Remaining human-review gates before authorization

1. Privacy/PII sign-off (especially SROIE `99/100` regex flags, `3` MMDocBench TSV rows, `1` VietFinTab doc).
2. License / non-commercial API-sending confirmation per source.
3. Language confirmation on flagged mismatches.
4. Adjudication of the `7` MMDocBench and `19` cross-issuer VietFinTab unresolved similarity pairs.
5. Explicit split freeze before baseline model inference.
