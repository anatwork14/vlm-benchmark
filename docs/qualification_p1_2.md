# P1.2 — Dataset Qualification & Standardization

Aggregate report for the local qualification run over the P1 staged review set
(`300` images) and full cached MMDocBench TSV (`827` QA rows). No data was
re-downloaded, no original P1 review files were modified, and no model
inference or training was executed.

## Reproduce locally

```bash
bash scripts/qualify.sh
bash scripts/qualify.sh --check-deterministic
.venv-data/bin/python -m unittest discover -s tests -v
```

Outputs are written to `private/p1/qualified-v1/` (git-ignored). Original P1
files in `private/p1/review-v1/` remain untouched.

## Overall state

- State: `QUALIFIED_REVIEW_REQUIRED`
- `approved_for_inference`: `0`
- Determinism: verified byte-identical across two independent runs (`status.json` SHA-256 inventory matches).
- Tests: `37` passed (`29` existing + `8` new in `tests/test_qualify.py`).

## 1. Staged 300-document audit

| Source | Docs | Integrity OK | Annotation Complete | Format / Mode | Width (min/med/max) | Height (min/med/max) | Language (heuristic, unverified) | Non-NFC Docs | Boxes | Invalid Boxes | Overlap Pairs (IoU > 0.5) | Clusters / Templates | PII Flagged Docs |
|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **VietFinTab** | 100 | 100 | 100 | JPEG / RGB (100) | 825 / 1243 / 2161 | 114 / 503 / 1748 | `vi: 96`, `en: 4` | 0 | 4,860 | 0 | 0 | 13 / 75 | 1 (`long_digit_seq: 1`) |
| **SROIE** | 100 | 100 | 100 | JPEG / RGB (98), L (2) | 522 / 766 / 4961 | 968 / 1695 / 7016 | `en: 100` | 0 | 5,392 | 0 | 3 | 74 / 74 | 99 (`long_digit_seq: 96`, `tax_or_reg_id: 65`, `phone: 28`, `url: 11`, `email: 2`) |
| **MMDocBench** | 100 | 100 | 100 | JPEG / RGB (100) | 444 / 1231 / 2934 | 248 / 1268 / 4184 | `en: 98`, `vi: 2` | 0 | 100 | 0 | 0 | 100 / 100 | 0 |

All three sources carry `usage_restriction: non_commercial_research_review_required`.
No control characters or zero-width characters were found in any staged document.

### Exact and near duplicates (across all 300 staged images)

- Exact duplicate groups (`pixel_sha256`): `0`
- Near-duplicate pairs (`dHash` Hamming distance ≤ 6): `125`
  - `sroie-sroie`: `100` (receipts sharing very similar layout/header templates; collapsed to 74 distinct clusters)
  - `vietfin-vietfin`: `24` (financial tables sharing visual structure)
  - `mmdoc-vietfin`: `1` (cross-source visual similarity flag for human check)

## 2. VietFinTab analysis

- `100` documents across `13` issuers (`EVF`, `FPT`, `HAG`, `HPG`, `MB`, `PVD`, `PVS`, `SSI`, `TPB`: 8 each; `VIN`, `VJC`, `VNM`, `VTB`: 7 each) and `13` reporting periods (`CN_2023`–`Q3_2025`).
- `4,860` OCR regions (`0` invalid boxes, `0` non-NFC strings).
- `2,662` numeric regions identified (`54.8%` of regions).
- `46` documents contain repeated numeric values (`222` repeated value types, `498` region instances) — strong candidates for future P2 distractor / selective-accuracy design after human review.
- Eligibility: `100` OCR candidates (pending human review); `0` KIE (no semantic schema labels fabricated); `0` VQA (no Q/A fabricated).

## 3. SROIE entity-to-OCR evidence matching

Strict matching without coercing fuzzy matches into verified ground truth
(`verified_ground_truth: 0`):

| Field | `exact_single` | `exact_multi` | `normalized_multi` | `date_normalized` | `currency_normalized` | `ambiguous` | `unmatched` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `company` | 65 | 3 | 31 | — | — | 0 | 1 |
| `address` | 2 | 3 | 0 | — | — | 0 | 95 |
| `date` | 15 | 0 | 0 | 55 | — | 22 | 8 |
| `total` | 38 | 0 | 0 | — | 2 | 59 | 1 |

- Only `2/100` receipts have all four fields matched non-ambiguously.
- `73/100` receipts have at least one ambiguous field (predominantly repeated `total` amounts such as subtotal = total or cash tendered, and repeated `date` strings).
- `95/100` receipts have at least one unmatched field, driven almost entirely by `address` where OCR word-level tokens often differ from or omit parts of the entity string (only `6/100` reach 100% token-set coverage; `10/100` ≥ 90%; `19/100` ≥ 80%).
- All SROIE rows remain `eligible: false` for the current SKU-based `docfaith` KIE scorer (`header_only_schema_not_supported_by_sku_scorer`).

## 4. MMDocBench full TSV audit (all 827 records)

- `827` QA rows, `827` single-box answers across `298` unique decoded images.
- `237` images have multiple questions (histogram: `1: 61, 2: 89, 3: 75, 4: 33, 5: 24, 6: 6, 7: 6, 8: 3, 9: 1`, max `9`).
- Sub-tasks: `WTQ: 351`, `DocVQA: 262`, `TAT-DQA: 214` (all capability `Visual Perception`).
- Coordinate conversion (`0–1000` → original pixels):
  - `invalid_bbox_1000`: `0`
  - `invalid_bbox_px`: `0`
  - `clamped_bbox_count`: `0`
  - `max_rounding_delta_px`: `0.5`
  - `max_roundtrip_err_1000`: `2`
- Both `bbox_1000` and `bbox_px` are preserved in all standardized records.
- Heuristic language: `en: 821`, `vi: 6` (unverified).
- PII regex flags on full TSV: `3` rows (`phone: 2`, `url: 1`), `0` in the 100 staged review rows.
- `non_nfc_rows`: `0`.

## 5. Candidate manifests (`private/p1/qualified-v1/manifests/`)

| Manifest | Total Rows | Eligible Candidates | Eligible in Staged 100 | Ready for Inference |
|---|---:|---:|---:|---:|
| `ocr_candidates.jsonl` | 200 | 200 (`vietfin: 100`, `sroie: 100`) | 200 | **0** |
| `kie_candidates.jsonl` | 200 | 0 | 0 | **0** |
| `vqa_candidates.jsonl` | 827 | 827 (`mmdoc: 827`) | 100 | **0** |
| `grounded_vqa_candidates.jsonl` | 827 | 827 (`mmdoc: 827`) | 100 | **0** |

## 6. Readiness & remaining human-review requirements

Baseline inference readiness is **NOT YET APPROVED (`0` inference-ready records)**.
Before promoting any subset to an evaluation manifest:

1. **Human PII review** — especially SROIE (`99/100` regex-flagged for tax/reg IDs, long digit sequences, phone numbers, URLs, or emails) and the 3 flagged MMDocBench TSV rows + 1 flagged VietFinTab doc.
2. **License / usage rights verification** — confirm permitted non-commercial research/API-sending rights for each source.
3. **Language verification** — confirm actual VI/EN labels on the 4 VietFinTab docs heuristically tagged `en` and the 6 MMDocBench rows heuristically tagged `vi`.
4. **SROIE evidence & schema resolution** — decide whether to add a header-only KIE scorer profile and manually adjudicate unmatched `address` and ambiguous `total`/`date` evidence.
5. **Near-duplicate & cluster-based split freeze** — split by issuer (VietFinTab), template/near-dup cluster (SROIE), and image hash (MMDocBench) so no related pages cross dev/test boundaries.
