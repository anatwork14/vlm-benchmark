# P3.4 — Label review and two-tier parser

CPU only, `INFERENCE_AUTHORIZED = false`, nothing frozen. The review was done by a model looking at the
images; it is **not** human verification. Per-record flags are private
(`private/p3/annotations/vi_candidates_p3_4/review/record_flags_750.jsonl`).

## Review of the v2 batch (750 records, 152 images)

| Task | Flagged with a column, row, value or cell defect |
| --- | ---: |
| KIE | 80 / 150 |
| Answer-only VQA | 111 / 300 |
| Grounded VQA | 48 / 150 |
| OCR | 18 / 150 (lower bound: only cells used by KIE/VQA were compared) |

- **Accepted set (140):** 38 have such a defect, 16 more only a minor one (code/note number as the value,
  English table, number separators), 86 have no flag. Do not use it as gold without re-review.
- **Source OCR errors:** VietFinTab's own OCR text is wrong in some cells, often a spurious or substituted
  leading `0`/`1`. Across its 1,000 OCR tables, 632 of 19,700 long amounts start with `0` (239 tables).
  Spurious leading `1` is not measurable by pattern. `ocr_regions` from this source is not ground truth.
- **Language:** 9 of the 152 images are English-language tables tagged `vi`.
- **Decisions file:** 188 decisions refer to v2 records; 5 refer to an earlier batch that is no longer on disk.

## Parser (`scripts/p3/table_parser.py`)

Columns are clustered from numeric cells; a header centred over several columns (or repeating leaf headers)
becomes their parent; value-less label lines become row groups. It drops a fact when the column or row name
is not unique, the table has several descriptive text columns, or a number is malformed or does not fit its
box width.

`vi_candidate_batch.py` now writes v3 to `vi_candidates_p3_5/` (150 OCR / 150 KIE / 300 answer-only /
150 grounded). v2 and the human decisions are untouched. Review console:
`python scripts/p3/build_review_html.py p3_5`.

## Spot check of v3 and known limits

Sample of 24 KIE records (about 71 facts): 1 wrong column parent, 1 column name with a section title
attached, 3 source-OCR typos in labels; the rest matched the image. This is a small sample.

- Wrapped multi-line headers can still be taken for a parent.
- A wrong digit that keeps a valid format and box width is not detected; values need human checking.
- The width check also drops some correct numbers.
- A period stated only as a section title is not always carried into the row name.
- The parser was tuned on the same 152 images used to review v2, so the v2 comparison is not a held-out test.
