# P3.3: dataset acquisition, overlap repair and pilot qualification

**Status: `P3_3_ENGINEERING_COMPLETE_QUALIFICATION_BLOCKED`** (run of 2026-12-29). See the [qualification matrix](p3_3_qualification_matrix.md).
No record is cleared, frozen or human-verified. `INFERENCE_AUTHORIZED=false`. CPU only; no VLM inference.

## What changed
- **Overlap detector repaired** (`overlap-v2.1`). P3.2's misses were mainly retrieval faults. Held-out near-duplicate recall is 97.9%; severe crops (81.7%) still miss the target.
- **Full candidate screen run** for the first time: 12 ambiguous records newly held, none probable or confirmed.
- **One uninterrupted pipeline run** completed, closing the item left open by P3.2.
- **SROIE OCR gold found to be truncated** and removed from the pilot. This lowers the pilot from 900 to 752 instances.
- **No new eligible data.** ReceiptVQA annotations were obtained, but not its images.

## Counts (build `p3-b8b76404f1`)
| quantity | count |
|---|---:|
| images in the canonical build | 38,318 |
| unique pixel images | 37,710 |
| document families | 24,520 |
| evaluation candidates (images) | 13,699 |
| unique candidate images / lineage groups / families / dependency groups | 13,613 / 3,098 / 3,101 / 2,890 |
| quarantined images | 454 |
| source-native QA pairs in the build | 27,513 |
| human-verified annotations | 0 |
| pilot-eligible images | 2,429 |
| pilot instances / images / QA pairs | 752 / 529 / 450 |
| fully qualified records | 0 |

**What "1,500" counts.** The pilot reports instances (one image for OCR or KIE, one QA pair for VQA), images and QA pairs separately. The mission's working target of 1,500 *verified QA pairs* is not met in any reading: 450 QA pairs, none verified. The cell targets (750 English, 750 Vietnamese) give 752 of 1,500 instances. The image count, 529, is slightly above the earlier 300 to 500 range.

Pilot cells: en KIE 150, en answer-only 300, en grounded 150, vi OCR 150 (all met); en OCR 2 of 150; vi KIE, vi answer-only and vi grounded 0.

Known limits of the pilot: the 4-QA cap applies per VQA track, so 9 images carry 5 to 7 QA pairs; the whole vi:ocr cell rests on VietFinTab text that a model review found wrong in places, on pages some of which are English ([P3.4 review](p3_4_label_review.md)).

## End-to-end execution
`bash scripts/p3_all.sh`, commit `37b305b`, 19:53:10 to 21:19:34 (+07:00), exit **0**. Memory available at start 4,524 MB; disk free 814 GB.

| step | exit | peak RSS of largest process (MB) | seconds |
|---|---:|---:|---:|
| prepare | 0 | 108 | 34 |
| validate (includes tests, 152 passed) | 0 | 586 | 607 |
| isolation | 2 (HOLD, expected) | 1,225 | 581 |
| screen | 0 | 1,096 | 89 |
| isolation-screened | 2 (HOLD, expected) | 1,216 | 577 |
| validate-overlay | 0 | 788 | 566 |
| report | 0 | 896 | 21 |
| pilot | 0 | 767 | 4 |
| dupval | 0 | 1,119 | 504 |
| determinism | 0 | 1,986 | 2,199 |

The screen step **reused** results computed earlier in two resumed sessions with the same detector, code hash and reference set; it did not recompute 13,711 images. Another session added new files to the repository while the run was in progress; no file of this pipeline was changed.

**Determinism:** rebuilt canonical tree identical (38,325 files, 0 differing; tree digest `435a0d7ab7f74c74...`). Re-run samples of screen (120), isolation (6 files) and pilot (10 files): no differences.

**Isolation:** `BLOCKED_PENDING_LINEAGE_REVIEW`; cross-project independence `NOT_ESTABLISHED` ([report](p3_3_cross_project_isolation_report.md), [quarantine](p3_3_quarantine_report.md)).

## Digests (SHA-256, private files)
| file | digest |
|---|---|
| pilot `manifest.jsonl` | `8d4a6fe7379c29c18ad9ec65dc9b2f075860fdc3d0108273a139a951249cf273` |
| pilot `requests.jsonl` | `f5d285786d5097bc4dd956655e82b4dfafcc5320b873e54d894564d37b3b9d65` |
| canonical `documents.jsonl` | `5e9531f842c56efd173078ca33a9489d77de9cf8f5215739708d1288cc73e1c6` |
| `lineage_overlay.json` | `edae224085ae4e6c6eb69b9d29620b384f271a398d3b14ba6be1af3a9b70d37b` |
| screen `overlap-v2.1.jsonl` | `266c6a20a1b50bfacfa0d405441d6c1d4545142d970343ee02866dc2002149ce` |
| `p3_all_receipt.tsv` | `d7de1403793dcf73ff3920f5dc9556d8e949502ad03f158b8b5b427cdfbc81bf` |

## Deliverables
| deliverable | location |
|---|---|
| reports | `docs/p3/p3_3_*.md` |
| detector population and metrics | `p3_3_detector_population.json`, `p3_3_detector_metrics.json` |
| source provenance | `p3_3_source_provenance.json` |
| owner handoffs, outreach drafts (not sent) | [`handoffs/`](handoffs/), `p3_3_outreach_drafts.md` |
| candidate and quarantine ledgers (private) | `private/p3/reports/ledgers/` |
| review queues (private) | `private/p3/review/`, pilot `review_queue.jsonl` |
| pilot candidate (private) | `private/p3/pilot/v0.1-p3-b8b76404f1/` |
| receipt, determinism record (private) | `private/p3/reports/` |

## Reproduce
Needs the private raw data under `private/p3/raw` and about 3 GB of free memory.
```bash
export PROJECTS_ROOT=/home/anbui/projects
bash scripts/p3_all.sh
B=private/p3/canonical/p3-b8b76404f1
export P3_ROOT=$PWD/private/p3
for m in annotation_qa pilot_profile l2_packets; do .venv-p3/bin/python -m scripts.p3.$m $B; done
.venv-p3/bin/python -m scripts.p3.validate_overlap $B calibration   # detector validation; then: heldout
```
The screen refuses to resume if the detector code, thresholds or reference images have changed. Reference folders belong to other projects and have changed before.
