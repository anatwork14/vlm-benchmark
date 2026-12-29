# P3.1 report: qualification repair and independence validation

Build `p3-b8b76404f1` (previous `p3-c03d6d36df`, preserved). Counts only. `INFERENCE_AUTHORIZED = false`.

**The benchmark is still not ready for evaluation: nothing is verified, cleared or frozen.** The candidate pool is much larger than in P3.0, mostly because P1 overlap no longer quarantines.

Detail: [accounting](accounting.md), [duplicate validation](duplicate_validation.md), [aggregate report](aggregate_report.md), [isolation design](isolation_design.md), [exclusion export](exclusion_export.md).

## 1. Identifiers
Branch `feat/p3-dataset-foundation`, on top of `34c84d6`. Build `p3-b8b76404f1`, tree SHA-256 `435a0d7ab7f74c74008d413e38463cf97997027df6e2014bc696f4d705b5c391`.

## 2. Previous and repaired counts
| | P3.0 | P3.1 |
|---|---:|---:|
| Image records | 38,318 | 38,318 |
| Unique images (by pixels) | 37,710 | 37,710 |
| Candidate role (P3.1 excludes duplicates) | 1,720 | 11,448 |
| Candidates with source-native annotation | not reported | 2,365 |
| Vietnamese candidates (role / annotation-ready) | 1 / - | 8,354 / 777 |
| Quarantine or pending | 24,339 | 2,765 |
| Development | 12,259 | 24,015 |
| Native QA / machine QA | 27,526 / 29,330 | 27,513 / 29,326 |
| Verified, cleared, frozen | 0 | 0 |

Development grew because records released from quarantine are mostly publisher `train` splits, which stay development.

Deficits are computed per stage in [accounting](accounting.md). At the annotation-ready candidate stage: 3,635 VI+EN images, 2,223 VI, 1,412 EN, 27,463 native QA. The aggregate report's smaller image gap counts every candidate-role image, annotated or not.

## 3. P1 overlap (decision A)
- **498 versus 598:** the P1 reference lists two folders of 300 and 298 images. The same 100 MMDocBench images are in both. The union is 498.
- **Usage history:** P1 was used for acquisition, qualification and annotation preparation. Every record in the P2 runs found under `vlm-benchmark/runs` is synthetic, and no P1 human review decisions exist. DocVQA stays development-only. Usage outside this repository was not audited.
- **P1's own flags:** P3 finds 501 records (498 distinct images) identical to P1. P1's rule (dHash <= 6 against STARLIGHT or BIND) fires on 32 of them, matching P1's scan (6 + 26). These are held, and by group propagation the hold covers 1,866 images.
- P1 is now provenance only. P3 keeps one canonical record per pixel content (`duplicate_of`).

## 4. Weak similarity (decision B)
All 11,497 previously weak-only records were re-evaluated against every matching reference. Ledger: `private/p3/reports/accounting_p3-b8b76404f1/weak_similarity_ledger.jsonl`.

| Outcome | Images |
|---|---:|
| Released, candidate (L0 745, L1 flagged 821) | 1,566 |
| Released from hold, but development | 9,918 |
| Still held: own evidence L2 | 3 |
| Still held: another group member's evidence | 10 |

The full before/after matrix is in [accounting](accounting.md). L1 is not clearance.

Across all images: L0 29,681; L1 8,355; L2 149; L4 133. L3 is assigned only by identifiers or human adjudication, so there is none yet.

## 5. Vietnamese attrition
| Source | Decoded | Publisher-eligible | Annotation-ready | Deduplicated | After isolation |
|---|---:|---:|---:|---:|---:|
| VietFinTab | 10,383 | 10,383 | 1,000 | 987 | 774 |
| VietnameseTableVQA | 1,309 | 3 | 3 | 3 | 3 |
| VnPDFFinancial | 401 | 401 | 0 | 0 | 0 |

- **Why only one survived in P3.0:** VietFinTab was quarantined through P1 copies and weak matches. VietnameseTableVQA is almost all `train` or split-conflicted. VnPDFFinancial was held.
- **Now:** the main limit is annotation (9,383 VietFinTab tables and all VnPDFFinancial pages have none). No VietFinTab table has a QA pair.
- **VietFinTab:** 13 issuers, 161 reports, 13 reporting periods, 10,383 tables, 1,000 with OCR, 160 identity groups, 49 split groups. Page counts are unknown.
- **Independence is thin:** the 8,354 Vietnamese candidates come from 135 families and 55 split groups.
- **Holds:** only 13 VietFinTab tables have their own L2+ evidence, but 2,348 are held, in 6 groups. If holds propagated only by report, 9,828 tables would be free; by issuer, 8,052; by table, 10,376. The policy is unchanged.

## 6. QA conservation (MMDocBench and other sources)
MMDocBench: 827 document, 253 chart and 281 infographic rows, all 1,361 retained. No loss in P3. Agent C's earlier "298 from 827" was one row per image in the older staging.

| Source | Raw QA | Kept | Quarantined | Identical repeats | Unaccounted |
|---|---:|---:|---:|---:|---:|
| ChartQA | 32,719 | 32,392 | 149 | 178 | 0 |
| MMDocBench | 1,361 | 1,361 | 0 | 0 | 0 |
| TAT-DQA | 16,558 | 16,545 | 10 | 3 | 0 |
| VietnameseTableVQA | 6,545 | 6,541 | 1 | 3 | 0 |

Raw counts come from Agent C's independent counter. The 10 TAT-DQA rows are a deliberate difference: they have distinct source IDs but the same question on the same page with different answers, which cannot be scored. The VietnameseTableVQA row has an empty answer.

## 7. Duplicate detector (held-out, thresholds not tuned)
| Operating point | Precision | Recall | False-positive rate |
|---|---:|---:|---:|
| Flag (L1+) | 93.8% | 69.3% | 71.4% |
| Hold (L2+) | 93.7% | 59.3% | 62.0% |
| Internal link | 92.1% | 34.6% | 46.5% |

The negatives are deliberately hard and the mix is 94% positive, so these are not field rates. Exact, JPEG, resize and grayscale copies were all caught. Half-area crops, padding and screenshot-like copies are often missed. Same-template pages with different values cannot be told apart. **Internal duplicate and split groups therefore contain look-alikes, and may miss cropped copies.**

## 8. Splits
- 148 families span publisher splits (source-origin conflict). All original split labels are kept; none of these families can be a candidate.
- Benchmark split integrity: PASS (no family or group straddles roles).
- Validation outcomes: source integrity PASS; upstream conflicts PRESENT; cross-project isolation NOT_ESTABLISHED; release NOT_AUTHORIZED. No validation errors.

## 9 to 11. Candidates, groups and language
| Source | Images | Families | Split groups |
|---|---:|---:|---:|
| VietFinTab (vi) | 7,950 | 123 | 43 |
| ChartQA (en) | 2,385 | 2,385 | 2,383 |
| VnPDFFinancial (vi) | 401 | 9 | 9 |
| SROIE (en) | 320 | 320 | 320 |
| MMDocBench (en) | 279 | 279 | 279 |
| CORD (other) | 108 | 108 | 106 |
| VietnameseTableVQA (vi) | 3 | 3 | 3 |
| TAT-DQA (en) | 2 | 1 | 1 |
| **Total** | **11,448** | **3,228** | **3,051** |

By domain: vi tables 7,953; en charts 2,578; vi financial 401; en receipts 320; other receipts 108; en tables 86; en financial 2. Forms and general documents: 0. VI 8,354, EN 2,986, other 108 (excluded from VI/EN quotas). Language is source-stated or heuristic; human-verified: 0.

## 12. Verified QA
Human-verified native or machine-assisted QA: **0**. On candidates there are 2,537 source-native pairs (561 with evidence boxes) and 2,111 unverified machine pairs.

## 13. External isolation gaps
STARLIGHT (1,659 images) and BIND (14,177) are PARTIAL. STARLIGHT-TEMPO, STARLIGHT-Bench, BIND-Natural and SCOPE are MISSING, and sealed sets were not opened. Owners can now export opaque inventories. Pretraining contamination and upstream overlap are UNKNOWN.

## 14. Licence and privacy
Candidates by licence: non-commercial research 7,950; needs review 2,708; permitted research 511; share-alike 279. Evidence: `data/p3/license_evidence.json`. VietnameseTableVQA's card says CC-BY-4.0 although Wikipedia text is CC-BY-SA. Privacy: 11,100 candidates await review and 348 are regex-flagged. These statuses are not legal advice.

## 15. Review console
Tested in headless Chromium on this build: 38,318 documents, 100 per page, filters, seven queues, image and reference rendering, overlay toggle, decision export, clear and re-import, no page errors. Layout and readability were not checked by eye. Queues: external suspects 119; Vietnamese candidates 8,439; privacy 2,108; conflicting QA 80; invalid OCR 25; machine QA 18,393; missing evidence 22,547.

## 16. Acquisition and annotation still needed
**New sources:** forms, general documents, Vietnamese receipts and charts, English financial pages, and more independent Vietnamese issuers or documents.

**Workload (assumed rates, not measured; no annotation started):**
| Task | Assumption | Reviewer hours |
|---|---|---:|
| Adjudicate 149 L2 images | 2 min each | 5 |
| Verify 2,111 machine QA on candidates | 1 min, two reviewers | 70 |
| Author about 25,000 QA | 3 min, two annotators | 2,500 |
| Adjudicate disagreements | 15% at 2 min | 125 |
| Privacy review of 11,448 candidates | 20 s each | 64 |
| Language check of 11,448 candidates | 10 s each | 32 |

## 17. Tests and determinism
122 tests pass. Two independent builds are identical over 38,325 files (same tree SHA-256). This covers the canonical build, not the isolation audit or reports, which were run once.

## 18. Reproduce
```bash
bash scripts/p3_all.sh
```
It exits 1 while FUNSD is blocked. Its steps (prepare, validate, isolation, report, duplicate validation, determinism) were run separately for this report, not as one `p3_all.sh` invocation.

## 19 and 20. Readiness
- **Engineering:** ready for review.
- **Scientific:** not ready. No verified or cleared sample, incomplete isolation, weak detector on crops and templates, thin Vietnamese independence, and missing domains.

## Decisions for the PI
1. **Group propagation of holds.** Groups merge template look-alikes, so 32 P1-rule images hold 1,866. Keep conservative groups, or propagate holds by source document?
2. **Adjudicate the 149 L2 images.** This is small (about 5 hours) and can release whole groups.
3. **Sealed and missing inventories:** ask the owners to run the exporter.

## Contributions
Agent B: policy implementation, validation suite, accounting, console, report. Agent C: independent conservation counter (`3fcd4d5`, `96d1caa`), merged after review.
