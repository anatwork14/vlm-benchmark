# P3.3 qualification matrix

**Status: `P3_3_ENGINEERING_COMPLETE_QUALIFICATION_BLOCKED`.** Nothing is frozen, cleared or authorized; `INFERENCE_AUTHORIZED=false`.
Assessed by the agent that did the work; this is not an independent review.

## Acceptance criteria (mission section 12)
| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Overlap detector meets held-out criteria | **NOT MET** | severe crops 81.7% (target 90%); exact 100%, aggregate 97.9%, other categories >=96.7% ([detector report](p3_3_overlap_detector_report.md)) |
| 2 | Candidates re-screened | MET, local references only | 13,711 screened against 11,990 reference images; every current candidate has a result |
| 3 | Required inventories received | **NOT MET** | 0 of 4 missing inventories (STARLIGHT-TEMPO, STARLIGHT-Bench, BIND-Natural, SCOPE) |
| 4 | Unresolved overlaps excluded | MET for the pilot | 83 L2 cases quarantined; pilot takes only `distinct`; 18 `insufficient_evidence` images are excluded from the pilot but not quarantined |
| 5 | Licences verified for all included sources | **NOT MET** | 225 of 529 pilot images `needs_review` ([matrix](p3_3_license_access_matrix.md)) |
| 6 | Annotation checks pass | **NOT MET** | structural hard failures are excluded; 0 human-verified; known errors in VietFinTab OCR; SROIE field values unchecked |
| 7 | Pilot size and composition | **NOT MET** | 752 of 1,500 instances; 4 of 8 cells short ([composition](p3_3_pilot_composition.md)) |
| 8 | Full pipeline in one uninterrupted invocation | MET | exit 0, 10 of 10 steps; the screen step reused saved rows |
| 9 | Determinism and isolation pass | **PARTLY**: determinism passes, isolation does not | 38,325 files identical; isolation is HOLD, independence NOT_ESTABLISHED |
| 10 | No VLM inference or model-based selection | MET | selection reads metadata, annotations and hashes only |
| 11 | Conclusions supported by execution evidence | MET | receipt, metrics and reports listed in the [report](p3_3_report.md) |

## Blockers
| Blocker | Who | Next action |
|---|---|---|
| Severe-crop recall | engineering; PI if the target is to change | improve retrieval for quarter-page crops and validate on a **new** held-out set (the present one is used up), or the PI accepts the limit in writing |
| 4 owner inventories, 2 sealed sets | project owners; PI to send requests | send [handoffs](handoffs/); run `owner-screen-v2`; ingest and re-screen |
| 83 L2 cases | PI or delegated reviewer | adjudicate in the review packets (about 2.8 h at an assumed 2 min per case) |
| Licences (ChartQA images, SROIE owner terms, others) | PI / legal | decide per source; optionally ask owners |
| SROIE OCR truncated (en:ocr 2 of 150) | PI to approve access; engineering | get the owner release, or find another verified English OCR source |
| vi:kie, vi:vqa_answer_only, vi:vqa_grounded (0) | PI; dataset authors; engineering | download ReceiptVQA images in a browser and decide on its MC-OCR content (answer-only only); find licensed KIE and grounded sources |
| 0 human-verified annotations | PI to assign people | verify the pilot's annotations, including OCR text and page language; 529 images are in the review queue |
| Privacy | PI | review 154 images flagged for potential personal information and 375 pending |
