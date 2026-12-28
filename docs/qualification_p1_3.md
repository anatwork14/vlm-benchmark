# P1.3 — Dataset Repair & Benchmark Finalization

Aggregate report for P1.3 repairs executed on top of P1.2 (`facd303`). Original
`private/p1/review-v1/` and `private/p1/qualified-v1/` directories were kept
read-only and untouched; all P1.3 outputs were written to versioned directory
`private/p1/p1-3-v1/` (git-ignored). No model weights were downloaded, no GPU
inference or training was run, and no external dataset was re-downloaded.

## Reproduce locally

```bash
bash scripts/finalize_p1_3.sh
bash scripts/finalize_p1_3.sh --check-deterministic
.venv-data/bin/python -m unittest discover -s tests -v
```

Private local HTML review UI: `private/p1/p1-3-v1/review_ui/index.html` (300 items,
SVG bounding-box overlay, PII/evidence filters, separate JSON decision export).

## Before / after summary

| Issue identified in P1.2 | P1.2 (Before) | P1.3 (After) |
|---|---:|---:|
| MMDocBench distinct `doc_id` / `cluster_id` | 376 | **298** |
| MMDocBench fragmented identical images | 78 images / 244 QA rows | **0** |
| MMDocBench QA rows linked to staged 100 images | 100 (row-index lookup) | **266** (`pixel_sha256` lookup) |
| Materialized local MMDocBench images | 100 | **298** (100 copied + 198 from TSV cache) |
| Broken local image refs in MMDocBench manifests | 727 unmaterialized | **0** |
| SROIE Standard KIE scorer support | Blocked (SKU-only) | **`header_only` profile implemented** (`100` eligible) |
| SROIE Grounded KIE vs Standard KIE separation | Conflated (`0` eligible) | **`100` standard / `2` grounded** |
| Cross-source `dHash` pair (`vietfin/mmdoc`) | Merged candidate | **Classified `dhash_false_positive_cross_source`** (`ocr_jacc=0.00`, `ah=24`) |

## Global near-duplicate & split-group audit (125 `dHash ≤ 6` pairs)

| Classification | Count | Merged for Split Group? |
|---|---:|---|
| `confirmed_near_duplicate` | 3 | Yes |
| `same_issuer_template_similar` (VietFinTab) | 5 | Yes (same issuer) |
| `sroie_same_merchant_or_template` | 26 | Yes |
| `similar_template_different_issuer` (VietFinTab) | 19 | No (documented for human review) |
| `sroie_similar_receipt_layout` | 71 | No |
| `dhash_false_positive_cross_source` (`vietfin/mmdoc`) | 1 | No |

Each record preserves separate fields: `canonical_image_id`, `source_document_id`,
`issuer_id`, `template_id`, `duplicate_group_id`, and `split_group_id`.
Result: **200 distinct split groups** across the 300 staged images and **298**
distinct split groups across all 298 canonical MMDocBench images.

## SROIE evidence & address diagnosis

| Field | `exact_single` | `exact_multi` | `normalized_multi` | `date_normalized` | `currency_normalized` | `ambiguous` | `unmatched` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `company` | 65 | 3 | 31 | — | — | 0 | 1 |
| `address` | 2 | 3 | 0 | — | — | 0 | 95 |
| `date` | 15 | 0 | 0 | 55 | — | 22 | 8 |
| `total` | 38 | 0 | 0 | — | 2 | 59 | 1 |

Address root-cause buckets across 100 SROIE receipts:
- `exact_present_in_joined_ocr`: `5`
- `minor_ocr_or_order_difference` (token recall ≥ 0.8): `14`
- `partial_ocr_missing_content` (0.4 ≤ recall < 0.8): `67`
- `severe_ocr_missing_or_mismatch` (recall < 0.4): `14`

`61` receipts contain repeated `total` amount candidates and are tagged for
future counterfactual BIND experiments (`sroie_bind_candidates.json`).

## Task-specific datasets (`private/p1/p1-3-v1/datasets/`)

| Dataset | Total | Task Eligible | Annotation Verified | Privacy Cleared | Inference Authorized | Notes |
|---|---:|---:|---:|---:|---:|---|
| `vietfin_ocr` | 100 | 100 | 0 | 0 | 0 | `region_transcription` (no invented reading order) |
| `sroie_ocr` | 100 | 100 | 0 | 0 | 0 | `region_transcription` |
| `sroie_kie_standard` | 100 | 100 | 0 | 0 | 0 | `kie_profile: header_only` |
| `sroie_kie_grounded` | 100 | 2 | 0 | 0 | 0 | Requires 4 non-ambiguous matched boxes |
| `mmdoc_vqa` | 827 | 827 | 0 | 0 | 0 | 298 canonical images |
| `mmdoc_gvqa` | 827 | 827 | 0 | 0 | 0 | Both `bbox_1000` and `bbox_px` preserved |

## Validation

- **Tests:** `42/42` passed (`29` original + `8` P1.2 + `5` P1.3 regression tests in `tests/test_p1_3.py`).
- **Determinism:** verified byte-identical across two full runs (`--check-deterministic`).
- **Readiness:** `P1_3_REPAIRED_REVIEW_REQUIRED` (`approved_for_inference: 0`). Technical dataset repair is complete; human review (PII, license, language, split freeze) remains the sole gate before baseline inference.
