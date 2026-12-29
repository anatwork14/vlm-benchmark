# P3.3 annotation quality

`python -m scripts.p3.annotation_qa <build>`, over source-native annotations of candidate-role records.

**These are structural checks. Verified annotations: 0.** No person has checked any transcript, field, answer or box, and no model was used.

## Contracts
| Task | Required (hard) | Flagged (soft) | Not checked |
|---|---|---|---|
| OCR | non-empty text, no encoding damage or control characters; boxes inside the image; declared pixel frame | non-NFC original, outer whitespace | transcript accuracy, reading order, diacritic correctness, numeric transcription |
| KIE | field named, value non-empty, evidence box valid if present | value not found in the page's OCR | field semantics, entity boundaries, missing fields |
| Answer-only VQA | question and answer non-empty, answerable | outer whitespace | correctness, ambiguity, units, alternatives |
| Grounded VQA | the above, plus boxes inside the image and pixel and normalized boxes agreeing within 2 px | region count | that the box is the evidence; granularity (text span, cell, row, field) is not recorded by the sources |

Coordinate convention: `[x0, y0, x1, y1]` in original-image pixels, with a normalized copy. Boxes must not be read as `[x, y, w, h]`.

## Results
| Source and type | Items | Hard failures | Findings |
|---|---:|---:|---|
| CORD kie_field | 782 | 0 | multi_value_name 214, soft:outer_whitespace 1, value_checked_against_ocr 782, with_evidence_box 782 |
| CORD ocr | 79 | 0 | - |
| ChartQA vqa | 1,970 | 5 | hard:encoding_damage 5 |
| MMDocBench vqa | 551 | 0 | soft:outer_whitespace 51 |
| SROIE kie_field | 744 | 0 | value_checked_against_ocr 744, value_not_found_in_ocr 180 |
| SROIE ocr | 186 | 0 (but unusable, see below) | - |
| TAT-DQA ocr | 2 | 0 | - |
| TAT-DQA vqa | 12 | 0 | multi_region 8 |
| VietFinTab ocr | 992 | 0 | - |

Same question with conflicting answers on one image: 0.

## SROIE OCR is unusable
The mirror `jsdnrs/ICDAR2019-SROIE` cuts OCR lines at the first comma: none of the 987 SROIE documents has a comma in any OCR string, while address fields do. The structural checks above cannot see this. `annotation_qa.UNUSABLE` now keeps SROIE OCR out of the pilot; SROIE KIE stays. The canonical build still holds the truncated text. Re-acquire from the owner release before any OCR use. The defect was reported by the P3.5 image audit (a model's review) and confirmed here by counting characters.

## Items needing a person
- **SROIE: 180 of 744 field values do not occur literally in that page's OCR text** (punctuation and case ignored). This can be a label normalization or a transcription difference. The truncated OCR above may explain many of these; that was not checked. Each needs a look before use as KIE ground truth. SROIE fields have no evidence boxes.
- MMDocBench and TAT-DQA provide the only grounded QA; median evidence region is about 0.1% of the page.
- The 5 ChartQA questions with damaged encoding are excluded from the pilot.

## Findings from the separate P3.4 label review that affect this pilot
Another workstream reviewed VietFinTab images ([P3.4 label review](p3_4_label_review.md)). Its reviewer was a model, not a person, and these points were not re-checked here:
- VietFinTab's own OCR text is wrong in some cells (often a spurious or substituted leading `0` or `1`); it reports that this text is **not ground truth**.
- Some VietFinTab pages tagged `vi` are English-language tables (9 of 152 reviewed).

The pilot's whole `vi:ocr` cell (150 instances) comes from that OCR text. It must be treated as unverified until a person checks it, and the language of each page confirmed.

P3.4 also records human decisions on its own derived Vietnamese candidates (140 accepted, later found to need re-review). Those candidates are not source-native and are **not** part of this pilot, so the pilot's verified count stays 0.
