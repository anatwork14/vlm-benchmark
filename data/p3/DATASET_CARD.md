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
38,318 images are standardized (37,710 unique). 11,448 have the candidate role (8,354 vi, 2,986 en, 108 other), 2,365 of them with source-native annotation; none is verified or cleared. Vietnamese candidates come from only 55 split groups, there are no form documents, and privacy has not been reviewed. See the [P3.1 report](../../docs/p3/p3_1_report.md).

## Annotation provenance
Native, newly authored and machine-generated annotations are kept separate. Machine-generated QA is unverified and must not be used as ground truth.

## Splits
Group-aware and deterministic. A group takes the most restrictive role of any member. Official training splits are `development`. No split is frozen.

## Known risks
Overlap with model pretraining data is unknown. Isolation from several sibling projects is unverified. Some publisher splits share document families. The duplicate detector misses many crops and cannot separate same-template pages.
