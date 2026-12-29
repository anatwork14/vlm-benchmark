# P3.5 closeout — AI-reviewed bilingual pilot candidate

CPU only, `INFERENCE_AUTHORIZED = false`, nothing frozen. **All review is AI review. No record is human-verified**
(`human_verified: false` on all 1,500 instances).

## Result

| Cell | OCR | KIE | Answer-only VQA | Grounded VQA | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| English (`source_native`) | 150 | 150 | 300 | 150 | 750 |
| Vietnamese (`ai_reviewed`) | 62 | 94 | 231 | 116 | 503 |
| Vietnamese (`ai_corrected`) | 88 | 56 | 69 | 34 | 247 |
| **All** | **300** | **300** | **600** | **300** | **1,500** |

The English half is the P3.3 pilot candidate's selection, unchanged. Its annotations come from the source datasets and
were **not** reviewed against images in P3.4 or P3.5.

## Counts

| | English | Vietnamese | Total |
| --- | ---: | ---: | ---: |
| Instances | 750 | 750 | 1,500 |
| Unique documents = unique images | 379 | 221 | 600 |
| Document families | 378 | 118 | 496 |
| Dependency groups | 375 | 43 | 418 |
| QA pairs (unique question per image) | 450 | 450 | 900 |

No document is in both languages. Sources: VietFinTab 750 instances; SROIE 298, MMDocBench 288, ChartQA 150,
TAT-DQA 14.

| Licence status | Images | Instances |
| --- | ---: | ---: |
| `non_commercial_research` (all Vietnamese) | 221 | 750 |
| `needs_review` (English) | 225 | 448 |
| `share_alike_research` (English) | 152 | 288 |
| `permitted_research` (English) | 2 | 14 |

| Privacy screen | English images | Vietnamese images |
| --- | ---: | ---: |
| `pending_review` | 230 | 219 |
| `potential_pii_flagged` | 149 | 2 |

### Overlap

All 600 cohort images are `distinct` under `overlap-v2.1`, rescreened for this closeout against the 11,990 reference
images available locally. 623 images were screened (cohort, replacement candidates and the v3 documents); the one
`ambiguous` result is the excluded v3 document, which is not in the cohort. The detector misses about one in four copies
that keep only a quarter of a page, and says nothing about owner inventories that have not been received.

## What changed since e535782

### OCR records

| Disposition of the 150 v3 OCR records | Records |
| --- | ---: |
| Kept | 78 |
| `symbol_only_auxiliary` (printed `-` with no OCR line) | 69 |
| Unresolved, not admitted | 2 |
| Excluded: overlap screen says `ambiguous` | 1 |

72 replacement records bring the cell back to 150 (38 `ai_corrected`, 34 `ai_reviewed`).

`symbol_only_auxiliary` is 69, not the 62 in the mission:

- One of the 62 is the overlap-excluded document, leaving 61.
- **The first review missed 7 documents with unboxed dashes.** I had reported those records as usable. A pixel-based
  dash detector found them.
- The second pass found one more that the detector also missed.

These records are kept apart, not marked verified, and no dash is turned into a zero.

Not admitted:

- **The record that was unresolved at e535782:** its unit line is clipped at the top edge, and it also omits a dash.
- **One record with an ambiguous diacritic:** two AI readings disagree (`ể` or `ễ`).

Replacement candidates were screened for unboxed dashes first, then reviewed; 9 were rejected (6 missing text,
3 clipped). Choosing documents without nil cells biases the OCR cell toward fully filled tables.

### VQA questions were duplicated

The v3 builder used each document's first cell in both VQA tracks, so 450 Vietnamese VQA records held only 300
different questions. The pilot rule is one track per question. Answer-only VQA was rebuilt from other cells of the same
documents, already reviewed as KIE fields; 12 further documents fill the remainder. Each cell is now asked once.

As a result the Vietnamese OCR documents and table documents differ: 150 and 152, with 81 shared.

## Independent verification

A second set of AI reviewers got blind packets: image, claimed text or cells, and nothing from the first review.

| Scope | Units |
| --- | ---: |
| The 207 `ai_corrected` records at e535782: 59 OCR records, and 101 cells behind 148 KIE/VQA records | 160 |
| Replacement OCR records | 72 |
| New table cells | 8 |

4,454 OCR lines and 109 cells were checked. Each unit has a receipt that binds the image hash, the hash of the verified
claim, the hash of the final content and the hash of the packet. The build fails if content changes after verification.

| Receipt result | Units |
| --- | ---: |
| `pass` | 220 |
| `disputed_claim_upheld` | 6 |
| `changed_after_adjudication` | 5 |
| `record_not_admitted` | 9 |

- **Controls:** 60 digits were altered in the packets only; verifiers caught all 60.
- **Source OCR errors the first review missed:** 7 lines (words wrapped onto the next line but included in this one,
  one capital, two spacing or tone-mark forms).
- **Changed content after adjudication** was confirmed by the orchestrating model on enlarged crops, not by a third
  independent reader.
- Only 50 of the 59 earlier `ai_corrected` OCR records are in the cohort; the other 9 are among the excluded ones.

## Limits

- **Not independent of model error.** First review, second pass and adjudication all use the same model family.
- **Single-pass records.** 435 `ai_reviewed` KIE/VQA instances and 28 kept OCR records had one AI review only. They
  were outside the mission's second-pass scope.
- **Nil dashes:** the detector missed at least one. The 28 single-pass OCR records could still omit a dash.
- English annotations have contract checks only.

## Qualification blockers

1. **Vietnamese documents are concentrated beyond the pilot selector's caps.**

   | Cap | Limit | Groups over | Largest | Documents over |
   | --- | ---: | ---: | ---: | ---: |
   | Family | 2 | 35 | 3 | 35 |
   | Dependency group | 4 | 16 | 17 | 99 |
   | VietFinTab issuer | 15 | 7 | 31 | 45 |

   The English half meets these caps. VietFinTab alone cannot meet them at this size: its eligible documents fall into
   49 dependency groups, so at most 193 fit under the group cap (the cohort uses 221), and 195 under the issuer cap.
   Either another Vietnamese source is needed, or a smaller or cap-relaxed Vietnamese half with clustered statistics.
2. **No human verification.**
3. **Licences:** 225 English images are `needs_review`.
4. **Privacy:** no image is cleared; 151 are flagged for possible PII.
5. **Overlap:** local references only. Owner inventories and sealed sets are not covered.
6. **Vietnamese pairs from one source document:** 8 pairs (English: 1, plus 3 unresolved relationships).

## Files

Private, under `private/p3/cohort_p3_5/` (not committed):

| File | Content |
| --- | --- |
| `bilingual_pilot.jsonl`, `requests.jsonl` | 1,500 instances and label-free requests |
| `vi_cohort.jsonl` | 750 Vietnamese annotations with provenance |
| `vi_symbol_only_auxiliary.jsonl`, `vi_excluded.jsonl` | set-aside records |
| `receipts.jsonl`, `adjudications.json`, `overrides.json` | verification receipts and decisions |
| `en_snapshot/` | copy of the P3.3 pilot files this build used |
| `summary.json` | all counts and the manifest hash |

Code: `scripts/p3/p35_closeout.py`. The batch files, v2 files and the 193 human decisions are unchanged.

## Status

All eight cells meet their target counts and the build reports no deficits. The candidate is not frozen, not cleared and
not authorized for inference. The blockers above, above all the Vietnamese concentration, remain for qualification.

Bilingual manifest SHA-256: `8189f87eb7fc6dae94db710b405afc8b4680aef1fc73082eb1c7a30955317961`

`P3_5_AI_REVIEWED_BILINGUAL_PILOT_READY_PENDING_QUALIFICATION`
