# P3.2 machine-QA verification study

Status: engineering probe. Nothing here approves a QA record. Checker outcomes are not labels, and no class certifies the population. Counts are from the raw pinned data read-only (`private/p3/raw`), with no model calls.

## 1. Population

Machine-generated QA in the newest P3 build (`p3-b8b76404f1`: **29,326** rows; the P3.0 build held 29,330, before 1 empty-answer row was quarantined and 3 identical repeats collapsed), all `machine_candidate_unverified`, none human-verified.

| Source | Rows in P3.0 build | Generation (per dataset card / adapter) | Question language | Evidence boxes |
|---|---:|---|---|---|
| ChartQA `augmented` | 22,785 (of 23,111 raw augmented rows) | generated text, not human-written (ChartQA card; adapter) | en | none |
| VietnameseTableVQA | 6,545 | Gemini-1.5-Flash generated (card) | vi | none |

The build's `answerability` is `answerable` for every machine row. That is an assertion made by the adapter, not a check against the image. `category` is `unclassified` for 16,152 rows (no rule matched), and `arithmetic_reasoning` for 9,989.

Answer types (machine rows): number 19,557; extractive_text 6,453; free_text 3,316; boolean 3; date 1.

## 2. Deterministic verification of VietnameseTableVQA (probe)

Tool: `scripts/p3/qa_verify_probe.py` (tests: `tests/p3/test_qa_verify_probe.py`, 9 synthetic cases). The checker reads only the question, answer and the row's own `text_csv` table. It makes no model or API calls.

Rule classes:

| Class | Rule | Full-set count (6,545 raw rows) | Use |
|---|---|---:|---|
| EXTREMUM_MATCH | max/min keyword; one numeric header named in the question; the answer names the extremal row | 50 | consistency signal only |
| EXTREMUM_DISAGREE | as above, answer does not match | 103 | human adjudication |
| EXTREMUM_TIE | several rows share the extremal value | 120 | human-only: several answers can be correct |
| EXTREMUM_NO_COLUMN | keyword but no unique numeric header | 1,029 | human-only |
| LOOKUP_EXACT | answer equals exactly one table cell | 691 | answer exists in table; does not prove the answer responds to the question |
| LOOKUP_DUPLICATE | answer equals cells in several rows | 225 | human-only |
| NUMERIC_PRESENT | single numeric answer occurs in the table | 2 | weak |
| NOT_DETERMINISTIC | sentence answers, counts, multi-hop, both max and min | 4,324 | human-only |
| INVALID_EMPTY_ANSWER | empty answer | 1 | invalid |

Certified by the probe: **0**. The probe's output is a triage aid. Only about 50 rows (the EXTREMUM_MATCH class) carry a checkable semantic signal, and even those depend on keyword and column choice.

### Failure modes found while tuning (examples from the data)

- **Rank direction.** "vị trí cao nhất" means *peak position*, the smallest rank number. A naive max rule gets it backwards. Fixed by inverting for rank-like headers (`rank_inverted` is recorded).
- **Name variants.** The answer "Canada RPM Top Singles" does not equal the cell "Canada Top Singles (RPM)". Exact matching gives false disagreements. The checker also tests substring containment, but word-order variants still fail.
- **Sentence answers.** Many answers are full sentences ("Warashi là nhà phát triển ..."). Containment tests help only when the entity string is present verbatim.
- **Ties are real.** Several charts share rank 1, so any single named answer can be one of several correct ones. These must stay human-only.
- **Multi-answer questions.** "Nêu tên hai quốc gia ..." requires two cells; the checker has no multi-cell rule.
- **Mixed Đ/Ð characters** in the source (U+0110 vs U+00D0). Unified before comparison.
- **Footnote markers in headers** (e.g. `Tải trọng[Ghi chú 1]`).
- **Both max and min in one question** ("cao nhất thấp nhất"): forced to NOT_DETERMINISTIC, not a tie.
- **Count questions** ("bao nhiêu", "có bao nhiêu") need filter parsing; not attempted.

The probe ran on all 6,545 raw rows, not a sample. Its outcomes were checked against a small set of examples by reading them; that reading is characterization, not a certification sample. A human-reviewed random sample per class is required before any class is used as a verifier; a sample never certifies the rest.

## 3. ChartQA augmented: deterministic verification

Not possible with the pinned data. The ChartQA parquet holds image, query, label and type. No underlying data table is included, so no answer can be checked against structured source data. Checking the answer against the chart image needs OCR or a model, which this study does not run. **Verifiable deterministically: 0 of 22,785.** All are human-only if they are to be checked.

## 4. Human workload

Not measured. This session has no human annotator, so no timing study was run. The only timing figure in the project is Agent B's estimate of about 2 minutes per L2 image (`docs/p3/p3_1_report.md`). Any figure for the remaining machine rows would be a guess and is not given here.

Planning inputs, to be measured by a real timing study on a random sample:
- 6,544 VietnameseTableVQA rows and 22,785 ChartQA augmented rows need a per-row check or a per-class sample.
- Classes with ambiguity (TIE, DUPLICATE, NO_COLUMN, NOT_DETERMINISTIC, DISAGREE) are about 5,800 rows of the VietnameseTableVQA set alone.

## 5. Machine-QA verdicts

- VietnameseTableVQA: keep as `machine_candidate_unverified`. Tie, duplicate and sentence classes need human review. The lookup and argmax classes are consistency signals only.
- ChartQA augmented: keep as `machine_candidate_unverified`. No deterministic verification is available from the pinned data.
- Neither source may be counted as native, verified or eligible by this study.

## 6. Reproduce

```bash
python -m scripts.p3.qa_verify_probe --raw <raw_root> --out private/p3/qa_probe
python -m unittest tests.p3.test_qa_verify_probe
```

Outputs (private, not committed): `private/p3/qa_probe/probe_summary.json`, `probe_results.jsonl`, `probe_examples.json`.
