# P3.5 — Image-based AI review of the v3 Vietnamese batch

Batch: `private/p3/annotations/vi_candidates_p3_5/` (750 records, 151 images, 446 distinct table cells).
CPU only, `INFERENCE_AUTHORIZED = false`, nothing frozen.

**This is AI review, not human verification.** Every record keeps `human_verified: false`.

## Result

| Task | Records | `ai_reviewed` | `ai_corrected` | `unresolved` | `rejected` |
| --- | ---: | ---: | ---: | ---: | ---: |
| OCR | 150 | 28 | 59 | 63 | 0 |
| KIE | 150 | 95 | 55 | 0 | 0 |
| Answer-only VQA | 300 | 240 | 60 | 0 | 0 |
| Grounded VQA | 150 | 117 | 33 | 0 | 0 |
| **All** | **750** | **480** | **207** | **63** | **0** |

Reviewer verdicts map as ACCEPT → `ai_reviewed`, CORRECT → `ai_corrected`, REJECT → `rejected`,
AMBIGUOUS / UNVERIFIABLE → `unresolved`.

- **Cells:** 345 of 446 accepted, 101 corrected. Most fixes are to paths or label text. Only 6 cell values changed:
  4 thousands separators and 2 spurious leading `1`s, all confirmed on enlarged crops.
- **KIE fields:** 344 of 445 accepted, 101 corrected.
- **OCR:** 62 of the 63 unresolved records are unresolved because the source has no line for printed nil dashes (`-`),
  so there is no box to add them to (13 of the 62 have no other error). The other one has a cut-off unit line.
  If nil dashes are out of OCR scope, those 62 can be re-classified without looking at the images again.
- **Language:** all 151 tables are Vietnamese (v2 had 9 English tables in 152 images).

## Source OCR errors

VietFinTab's own OCR text is wrong on these images. Numeric corrections claimed by the reviewers (246 lines, 78 documents):

| Type | Lines |
| --- | ---: |
| Spurious leading `0` | 101 |
| Spurious leading `1` (or `1…` prefix) | 72 |
| Spurious other leading digits | 1 |
| Other digit errors | 35 |
| Separator errors | 29 |
| Sign / parenthesis errors | 8 |

Text corrections: 124 wording and 57 diacritic. At least one error appears in 109 of the 150 OCR documents.

All 246 numeric claims were checked against line crops: 245 were right. The other was attached to the line next to the
wrong one, and was moved there. **Do not use VietFinTab `ocr_regions` as OCR ground truth without correction.**
The v3 builder takes values from it, so a new batch will repeat these errors.

## Defect rate: before and after

"v2" is the P3.4 batch with the flags from `p3_4_label_review.md`. "v3 as generated" counts records that did not get ACCEPT.

| Task | v2 flagged | v3 as generated | v3, label-text-only fixes not counted | v3 after AI correction: usable / unresolved |
| --- | ---: | ---: | ---: | ---: |
| KIE | 90 / 150 (60%) | 55 / 150 (37%) | 48 (32%) | 150 / 0 |
| Answer-only VQA | 132 / 300 (44%) | 60 / 300 (20%) | 47 (16%) | 300 / 0 |
| Grounded VQA | 62 / 150 (41%) | 33 / 150 (22%) | 27 (18%) | 150 / 0 |
| OCR | not comparable | 122 / 150 (81%) | 107 (71%) | 87 / 63 |

By defect type, KIE + both VQA tasks (600 records; one record can have several):

| Defect | v2 | v3 as generated |
| --- | ---: | ---: |
| Wrong value (digits or separator) | 33 | 12 |
| Column header or period | 120 | 64 |
| Row or row group | 120 | 58 |
| Label text (source OCR typos) | not tracked | 97 |
| English table | 36 | 0 |
| Code / number format / cell | 40 | 0 |

Read the comparison as indicative only:

- The two reviews used different methods. v2 was read from contact sheets and its counts are lower bounds; v3 was read per image.
- The v3 parser drops tables it cannot parse, so v3 covers easier cells.
- The last column of the first table counts usable records. It does **not** measure their remaining defect rate:
  the AI corrections were not reviewed a second time.

**The v3 parser is still not good enough to skip review:** about one cell in five (101 of 446) needed a fix, mainly
missing or wrong row groups (42) and column headers (24 column, 19 parent header), plus label typos (63).

## Method

- Eight reviewer agents (same model family as the author of the parser) each took about 19 images. They got the image,
  the proposed cells and the source OCR lines, and were told not to open the batch files, parser code or earlier reviews.
- For each table they recorded column hierarchy, row groups, unit, period and legibility, then judged each cell.
- **Altered-value control:** 36 cells had one digit changed in the reviewer packets only. In all 36 the reviewer reported
  something other than the altered value, so values were read from the image. One of them also exposed a real source error.
- **OCR miss check:** 96 randomly chosen numeric lines that were not flagged (of 3,323) were compared on crops; none was wrong.
  With this sample size the miss rate could still be up to about 3%.
- A sample of 32 text and diacritic corrections agreed with the crops.

## Limits

- Row and column paths that reviewers **accepted** were not checked a second time, and the altered-value control tests digits only.
- Missed diacritic or wording errors in OCR lines were not measured.
- Reviewers read most OCR lines at image resolution and enlarged only doubtful spots.
- Reviewers differed slightly in convention (for example whether a unit under a column header belongs in the path).
- Corrected OCR lines keep the source boxes; merged or spurious boxes were not redrawn.

## Private outputs (not committed)

All under `private/p3/annotations/vi_candidates_p3_5/review/`:

| File | Content |
| --- | --- |
| `review_ledger.jsonl` | 750 entries: verdict, provenance status, row and column paths, visible value, evidence, table unit and period |
| `corrected_annotations.jsonl` | 687 usable records with AI corrections applied |
| `verdicts/NNN.json` | raw reviewer output per image |
| `matrix.json`, `adjudications.json`, `canary_key.json` | matrix numbers, two manual adjudications, control key |
| `build_packets.py`, `merge.py` | rebuild packets; rebuild ledger, corrections and matrix |

The batch files, all v2 files and the 193 human decisions are unchanged (SHA-256 checked).
