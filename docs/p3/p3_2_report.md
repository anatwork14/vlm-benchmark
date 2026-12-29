# P3.2 — Dataset completion and real-pilot freeze preparation

Build `p3-b8b76404f1` (unchanged from P3.1). Branch `feat/p3-dataset-foundation`. CPU only. `INFERENCE_AUTHORIZED=false`. Nothing is frozen, cleared or released. No model ran.

## Summary
- A candidate pilot exists: **482 images and 577 publisher-native QA pairs**. The 1,500 QA target is not met.
- Vietnamese is **OCR only** in usable form: no native Vietnamese VQA or KIE.
- The pilot's image screen against external references is **weak** (see "Pilot"). Its 0 suspects does not show independence.
- Four external inventories are still missing, so cross-project isolation is **not established**.

## 1. Revised inventories
| Count | P3.1 | P3.2 |
|---|---:|---:|
| candidate role (images) | 11,538 | 13,711 |
| development role | 24,015 | 24,165 |
| quarantine role | 2,765 | 442 |
| candidate with source-native annotation | 2,365 | 2,434 (983 vi, 1,451 en) |
| human-verified / cleared / frozen | 0 | 0 |

Candidate-role images: 3,109 document families, 2,898 dependency groups. The rise comes mainly from no longer spreading unconfirmed suspicion through groups; it grants no clearance.

## 2. Quarantine propagation
Confirmed exclusions follow original-document lineage; unconfirmed L2 holds only the image and identical copies. Policy: [isolation design](isolation_design.md). Transition matrices and the 32 P1 flags (1,866 images: 98 development, 1,730 candidate, 38 quarantine now): [quarantine report](quarantine_p32.md).

## 3. L2 adjudication
The 149 P3.1 L2 records were 119 with their own image evidence (the console's external suspects) plus 30 held only by P1's earlier rule, which had no suspect attached. Outcomes: 58 confirmed (L3, identifier listed in a reference), 20 distinct (L1), 71 unresolved. The 71 are in the private queue `private/p3/review/l2_queue_p3-b8b76404f1.jsonl` and need a person.

## 4. External isolation coverage
| Reference | State | Reference images | Listed identifiers |
|---|---|---:|---:|
| STARLIGHT | PARTIAL | 1,659 | 367 |
| BIND | PARTIAL | 14,177 | 1 |
| P1 (internal provenance) | — | 598 | — |
| STARLIGHT-TEMPO, STARLIGHT-Bench, BIND-Natural, SCOPE | MISSING | 0 | 0 |

Included directories and reference tree hashes are in `overlap_matrix.json`; sealed sets were not opened. Owners can cover the gaps with the exporter in [exclusion export](exclusion_export.md), which records revision and included and excluded populations. No owner inventory has been imported. Residual uncertainty stays for crops, padding, photographs, re-typesetting and translation.

## 5. Detector reliability
[Validation](duplicate_validation.md), held-out, family-bootstrap intervals:

| Point | Precision | Recall | False-positive rate |
|---|---|---|---|
| hash hold | 93.7% | 59.3% [57.8, 60.8] | 62.0% [53.8, 69.6] |
| geometric | 97.7% | 92.3% [90.8, 93.6] | 34.3% [26.9, 41.2] |
| hold or geometric | 96.0% | 96.0% [95.0, 96.9] | 62.4% [54.4, 70.0] |

Geometric matching is pairwise here and screens the pilot only; it does not change holds. Its false-positive rate is on deliberately hard negatives.

## 6. Task-specific populations
Eligibility is per task. "Verified annotations" is 0 everywhere. KIE, OCR and VQA rows overlap on images.

| Task | Lang | Source | Images | Families | Dependency groups | OCR regions | KIE fields | QA |
|---|---|---|---:|---:|---:|---:|---:|---:|
| ocr | vi | VietFinTab | 980 | 156 | 49 | 47,150 | | |
| ocr | en | SROIE | 186 | 186 | 186 | 10,025 | | |
| ocr | en | TAT-DQA | 2 | 1 | 1 | 61 | | |
| kie | en | SROIE | 186 | 186 | 186 | | 744 | |
| answer-only VQA | en | ChartQA | 984 | 984 | 983 | | | 1,968 |
| answer-only VQA | en | MMDocBench | 279 | 279 | 279 | | | 551 |
| answer-only VQA | en | TAT-DQA | 2 | 1 | 1 | | | 12 |
| grounded VQA | en | MMDocBench | 279 | 279 | 279 | | | 551 |
| grounded VQA | en | TAT-DQA | 2 | 1 | 1 | | | 10 |

## 7. Pilot v0.1 (candidate, not frozen)
| | |
|---|---|
| images / reserve | 482 / 120 |
| families / dependency groups | 461 / 422 |
| language | 382 en, 100 vi |
| source | MMDocBench 180, ChartQA 100, SROIE 100, VietFinTab 100, TAT-DQA 2 |
| domain | charts 220, tables 160, receipts 100, financial 2 |
| task images | OCR 202, KIE 100, answer-only VQA 282, grounded VQA 182 |
| annotations | 577 QA (375 grounded), 10,113 OCR regions, 400 KIE fields |
| evidence level | L0 380, L1 102 |
| licence | needs review 200, share-alike 180, non-commercial 100, permitted 2 |
| privacy | pending 382, potential PII 100 |
| label-free requests | 1,254, 0 request errors |

Files: `private/p3/pilot/v0.1-p3-b8b76404f1/` (manifest, requests, review queue, exclusions, summary). Selection used metadata and hashes only.

**Screen weakness.** 819 pool images were screened against 11,974 reference images with 0 geometric suspects. The positive control found only **24 of 40** 64% crops and **16 of 40** 15%-padded probes. A smaller smoke test (1,496 references) found 40 and 35, so the likely cause is candidate retrieval losing the true match as the index grows. That is an inference, not yet tested. Fix before relying on the screen: retrieve more candidates per query or index all descriptors, then repeat the control.

**Balance.** 46% of images are charts and MMDocBench is 37%. Native QA averages about 2 per VQA image, so 577 falls 923 short of 1,500. English supply exists for more (about 2,500 native pairs over about 1,265 images), but reaching the target means more than 500 images, mostly charts. It is a trade-off for the PI, not filled with authored QA.

## 8. Targeted human review
| Work | Items | Assumed effort | Hours |
|---|---:|---|---:|
| pilot image privacy, language and annotation spot check | 482 | 1.5 min | 12 |
| QA spot check | 577 | 45 s | 7 |
| weak-similarity glance | 102 | 30 s | 1 |
| L2 adjudication | 71 | 2 min | 2.4 |
| **total, one reviewer** | | | **about 22** |

Per-item times are assumptions, not measurements. Double review would roughly double the total. Separately, 200 pilot images (SROIE, ChartQA) wait on a licence decision per source. A spot check does not certify unverified annotations.

## 9. Acquisition
[Matrix](acquisition_matrix.md) and [machine-QA study](machine_qa_study.md). **Marginal gain in P3.2: 0 images, 0 verified QA.** No new candidate has both verified access and a usable licence. Deterministic checking of 6,545 VietnameseTableVQA rows certified 0, and no ChartQA augmented question was checkable. Largest lever: ViInfographicVQA (20,409 human-verified Vietnamese QA), blocked on licence. ReceiptVQA is pending: no release or licence found.

## 10. Reproduction and tests
```bash
bash scripts/p3_all.sh
```
**The one-command run did not finish in a single invocation.** Claude Code stopped it under critically low system memory during the last step. Every earlier step (prepare, validate, isolation, overlay validation, report, pilot, duplicate validation) had completed. The determinism step was then run alone on the same code and passed: canonical rebuild identical (38,325 files), isolation outputs identical (6 files), pilot outputs identical (10 files). `private/p3/reports/p3_all_summary.txt` was therefore not written by this run. To close this, run the command once with at least 2 GB free.

The blocked source (FUNSD, no licence) is reported and skipped, and the other steps continue.

Tests: 137 passed. Validation of the new overlay: exit 0, no error codes, source integrity PASS, benchmark split integrity PASS, upstream split conflicts present in 148 families, cross-project isolation NOT_ESTABLISHED, release NOT_AUTHORIZED. The review console was regenerated by the report step but not re-checked in a browser this round.

## Decisions needed from the PI
1. Licences: SROIE and ChartQA (200 pilot images), ViInfographicVQA.
2. Who reviews the 71 L2 cases and the pilot queue.
3. Ask owners to run the exporter for the missing and sealed inventories.
4. Pilot size against the 1,500 QA target.
5. Whether to contact the ReceiptVQA authors.
