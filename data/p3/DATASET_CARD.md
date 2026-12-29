# ViEn-DocFaith P3 dataset card (DRAFT)

Status: **not released, not frozen, not cleared for inference.**

## Purpose
Diagnostic evaluation of existing vision-language models on Vietnamese and English document images (OCR, key information extraction, visual QA, grounding). Not intended for training.

## Sources

| Source | Images | Language | Licence status |
|---|---:|---|---|
| ChartQA | 20,882 | en | needs review (GPL-3.0 per card) |
| VietFinTab | 10,383 | vi | non-commercial research |
| TAT-DQA | 2,758 | en | permitted research |
| VietnameseTableVQA | 1,309 | vi | needs review |
| CORD | 1,000 | other | permitted research |
| SROIE | 987 | en | needs review |
| MMDocBench | 598 | en | share-alike research |
| VnPDFFinancial | 401 | vi | permitted research |

These statuses are engineering screening labels, not legal advice. Raw data is not redistributed.

## Composition and limits
38,318 images are standardized (37,710 unique). 13,711 have the candidate role; none is human-verified or cleared. A candidate pilot (not frozen) holds 482 images, 577 publisher-native QA pairs, 10,113 OCR regions and 400 KIE fields: 382 English, 100 Vietnamese, 46% charts and infographics. Vietnamese data supports OCR only: there is no Vietnamese native VQA or KIE, there are no form documents, and privacy has not been reviewed. See the [P3.2 report](../../docs/p3/p3_2_report.md).

## Annotation provenance
Native, newly authored and machine-generated annotations are kept separate. Machine-generated QA is unverified and must not be used as ground truth.

## Splits
Group-aware and deterministic. A group takes the most restrictive role of any member. Official training splits are `development`. No split is frozen.

## Known risks
Overlap with model pretraining data is unknown. Isolation from several sibling projects is unverified. Some publisher splits share document families. Hash-based detection misses many crops and cannot separate same-template pages; the pilot's geometric screen found well under its pairwise recall in a retrieval-scale control.
