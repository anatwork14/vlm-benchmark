# P3.0 final readiness report

> Superseded by the [P3.1 report](p3_1_report.md). Kept as the record of build `p3-c03d6d36df`.

Build `p3-c03d6d36df`, 2026-12-29. Aggregate counts only. Full tables: [aggregate report](aggregate_report.md).

**The full-scale benchmark is not built.** The pipeline works and is reproducible, but no sample is cleared, usable candidates are far below target, and Vietnamese coverage among candidates is one image.

## Headline against target

| | Target | Built, all roles | Evaluation candidates | Cleared |
|---|---:|---:|---:|---:|
| Images | 6,000 | 38,318 | 1,720 | 0 |
| Vietnamese images | 3,000 | 12,093 | 1 | 0 |
| English images | 3,000 | 25,225 | 1,692 | 0 |
| Native QA pairs | 30,000 | 27,526 | 1,299 | 0 |

The `gap_to_target` field in the aggregate report compares all built images, so its image gap of 0 overstates progress. Against candidates the gap is 4,280 images and 28,701 native QA pairs.

Candidates by cell: en charts 1,540; en receipts 152; other-language receipts 27; vi tables 1. No candidates in financial documents, forms or general documents. Forms has no images at all (FUNSD is blocked).

## Decisions needed from the PI

1. **Does overlap with our own P1 pool quarantine an image?** Exact matches with P1 hold groups containing 9,658 VietFinTab, 1,539 TAT-DQA, 298 MMDocBench and 127 SROIE images.
2. **Should `similar_layout` alone hold a group?** This is a single-hash or crop-window match against a reference set. 11,497 of 24,339 held images rest only on it. The mission says not to classify near-duplicates from hash thresholds alone. A pixel check like the internal one could confirm these.
3. **VietFinTab needs both.** Every one of its 10,383 images is held. 1,201 are in groups with a stronger match outside P1.
4. **Licences:** ChartQA (GPL-3.0 per card), SROIE and VietnameseTableVQA are `needs_review`.
5. **Sealed and missing references:** opaque exclusion IDs are needed for the sealed sets, and inventories for STARLIGHT-TEMPO, STARLIGHT-Bench, BIND-Natural and SCOPE.

Neither 1 nor 2 has been changed. Official `train` splits would still be `development` after either change.

## Results by verification state

### VERIFIED
- **Code:** branch `feat/p3-dataset-foundation`, base `296cd6507ff4e6ec6211dabb1a94d90331b4b717`.
- **Acquired (8 sources, pinned and checksum-verified):** VietFinTab, SROIE, CORD, MMDocBench, TAT-DQA, ChartQA, VietnameseTableVQA, VnPDFFinancial.
- **Images:** 38,318 page images; 24,520 document families; 23,202 conservative split groups. 37,710 distinct pixel hashes. `original_source_documents` (38,318) counts page-level source IDs, not whole documents.
- **Annotations:** 199,190 OCR regions; 17,461 KIE fields; 27,526 native QA pairs; 17,160 QA pairs with evidence boxes.
- **Language (all images):** en 25,225; vi 12,093; other 1,000 (CORD). Source-stated or heuristic, not human verified.
- **Domain (all images):** charts 21,182; tables 11,792; financial 3,257; receipts 1,987; general 100; forms 0.
- **Determinism:** two independent builds identical over 38,324 files, tree SHA-256 `c90d1378504192c8279afed36fffce842c21f8de02caaa33db64e21d9c4dda3b`.
- **Tests:** 110 passed.

### PARTIAL
- **Task eligibility (annotation ready / cleared):** OCR 7,029 / 0; region OCR 5,721 / 0; document OCR 7,029 / 0; standard KIE 1,987 / 0; grounded KIE 1,000 / 0; answer-only VQA 25,491 / 0; grounded VQA 2,944 / 0.
- **Isolation coverage (all 38,318 checked against each scanned set):**

| Reference | State | Images scanned | Confirmed | Suspected or unresolved |
|---|---|---:|---:|---:|
| STARLIGHT | PARTIAL | 1,659 | 133 | 2,834 |
| BIND | PARTIAL | 14,177 | 0 | 6,860 |
| P1 | PARTIAL | 598 | 501 | 10,862 |
| STARLIGHT-TEMPO, STARLIGHT-Bench, BIND-Natural, SCOPE | MISSING | 0 | unknown | unknown |

- **Internal duplicates (links, not all pairs):** 667 exact, 13,793 same source, 6,003 unresolved. Identity and lineage groups are stored as chains. See [isolation design](isolation_design.md).
- **Validation:** one error type remains, 148 `E_FAMILY_LEAK`: a family spans the publisher's own splits (TAT-DQA and VietnameseTableVQA). 146 are quarantined and 2 are development, so none reaches a candidate. The check is unchanged, so `p3_validate.sh` and `p3_all.sh` exit 1.

### UNAVAILABLE
- **Missing annotations:** 9,383 VietFinTab images have none. VnPDFFinancial has only unverified transcripts. 56 ChartQA images lost their QA to quarantine or have none.
- **Newly authored or human-verified QA:** 0. Annotation tooling exists, but no annotation has been done.
- **Machine-generated QA:** 29,330 pairs, kept as `machine_candidate_unverified` and not counted as native.

### BLOCKED
- FUNSD: no licence on the mirror. 16 MB of raw files were fetched before that decision and are kept unconverted.
- Other candidates: see [source selection](source_selection_report.md): 17 licence, 11 access, 3 lineage.

### UNRESOLVED
- Privacy: 36,210 images pending review and 2,108 flagged by regex. No PII review has been done.
- Upstream overlap and pretraining contamination: `UNKNOWN`.
- 149 QA rows (conflicting answers for one question ID) and 25 OCR pages (broken characters) are in `annotations/quarantined.jsonl`.
- The review console was generated but not checked in a browser.

## Contributions
- **Agent B (lead):** source decisions, schema, adapters, acquisition, isolation and split design, validation, reports, and the duplicate-detection fix.
- **Agent C (workers):** source discovery facts, and a separate three-source inventory on `feat/p3-dataset-worker-c` (uncommitted). Its 72 tests pass and every image row it lists is also in this build. It is a cross-check and is not merged. Its 473 dHash candidates are not verdicts.

## Disk
`private/p3` is 32 GB, including the superseded build `p3-03824532cc` and the interrupted `p3-03824532cc.partial-1`, both kept.

## Readiness
- **Engineering:** ready for review, with the family-leak exit code above.
- **Scientific:** not ready.
- **Inference authorization:** `INFERENCE_AUTHORIZED = false`.

## Reproduce
```bash
bash scripts/p3_all.sh
PROJECTS_ROOT=/path/to/projects P3_ROOT=$PWD/private/p3 .venv-p3/bin/python -m scripts.p3.determinism --cleanup
```
Isolation results depend on the reference directories present under `PROJECTS_ROOT`.
