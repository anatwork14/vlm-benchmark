# Duplicate-detector validation

Images from build `p3-b8b76404f1`. Thresholds fixed beforehand, nothing tuned on the held-out half: `{'ahash': 6, 'dhash': 6, 'phash': 8, 'pixel_block': 28, 'window_dhash': 4}`; the geometric matcher's constants (`scripts/p3/geomatch.py`) were also set before validation. Reproduce: `python -m scripts.p3.dupval <build>` (aggregates only).

Positives are transformations of real images. Negatives are synthetic same-template pages with changed values, and the nearest real look-alike from a different source record (assumed distinct, not inspected). Families are split into disjoint calibration and held-out halves.

Operating points: **flag** = L1 or higher, **hold** = L2 or higher, **internal link** = the internal grouping rule, **geometric** = ORB alignment plus pixel check (P3.2, used only to screen the pilot), **hold or geometric** = either. Geometric matching is not an input to isolation holds.

## Held-out: 3546 pairs, 3333 positive, 150 document families

Point estimates with 95% Wilson intervals (pair level, too narrow), then 95% intervals from 1,000 bootstrap draws over document families.

| Point | TP | FN | FP | TN | Precision | Recall | False-positive rate | Family: precision | Family: recall | Family: FPR |
|---|---:|---:|---:|---:|---|---|---|---|---|---|
| flag | 2311 | 1022 | 152 | 61 | 93.8% [92.8, 94.7] | 69.3% [67.8, 70.9] | 71.4% [65.0, 77.0] | [92.3, 95.1] | [68.0, 70.9] | [64.4, 77.9] |
| hold | 1976 | 1357 | 132 | 81 | 93.7% [92.6, 94.7] | 59.3% [57.6, 60.9] | 62.0% [55.3, 68.2] | [92.0, 95.2] | [57.8, 60.8] | [53.8, 69.6] |
| internal link | 1154 | 2179 | 99 | 114 | 92.1% [90.5, 93.5] | 34.6% [33.0, 36.3] | 46.5% [39.9, 53.2] | [89.2, 94.5] | [33.8, 35.6] | [36.7, 55.2] |
| geometric | 3075 | 258 | 73 | 140 | 97.7% [97.1, 98.2] | 92.3% [91.3, 93.1] | 34.3% [28.2, 40.9] | [96.8, 98.4] | [90.8, 93.6] | [26.9, 41.2] |
| hold or geometric | 3201 | 132 | 133 | 80 | 96.0% [95.3, 96.6] | 96.0% [95.3, 96.7] | 62.4% [55.8, 68.7] | [94.8, 97.0] | [95.0, 96.9] | [54.4, 70.0] |

## Calibration: 4175 pairs, 3894 positive, 189 document families

Point estimates with 95% Wilson intervals (pair level, too narrow), then 95% intervals from 1,000 bootstrap draws over document families.

| Point | TP | FN | FP | TN | Precision | Recall | False-positive rate | Family: precision | Family: recall | Family: FPR |
|---|---:|---:|---:|---:|---|---|---|---|---|---|
| flag | 2659 | 1235 | 203 | 78 | 92.9% [91.9, 93.8] | 68.3% [66.8, 69.7] | 72.2% [66.7, 77.1] | [91.2, 94.2] | [66.8, 69.8] | [66.4, 78.3] |
| hold | 2263 | 1631 | 172 | 109 | 92.9% [91.8, 93.9] | 58.1% [56.6, 59.7] | 61.2% [55.4, 66.7] | [91.0, 94.4] | [56.8, 59.5] | [54.2, 68.4] |
| internal link | 1319 | 2575 | 138 | 143 | 90.5% [88.9, 91.9] | 33.9% [32.4, 35.4] | 49.1% [43.3, 54.9] | [87.7, 92.8] | [33.3, 34.6] | [41.5, 56.4] |
| geometric | 3584 | 310 | 91 | 190 | 97.5% [97.0, 98.0] | 92.0% [91.1, 92.8] | 32.4% [27.2, 38.1] | [96.7, 98.1] | [89.6, 93.8] | [27.2, 37.6] |
| hold or geometric | 3741 | 153 | 174 | 107 | 95.6% [94.9, 96.2] | 96.1% [95.4, 96.6] | 61.9% [56.1, 67.4] | [94.2, 96.5] | [94.8, 97.1] | [54.9, 69.1] |

## Recall by transformation (held-out)

| Category | n | Flag | Hold | Internal link | Geometric | Hold or geometric |
|---|---:|---|---|---|---|---|
| combined | 101 | 100.0% [96.3, 100.0] | 86.1% [78.1, 91.6] | 3.0% [1.0, 8.4] | 99.0% [94.6, 99.8] | 100.0% [96.3, 100.0] |
| crop_center_25 | 101 | 100.0% [96.3, 100.0] | 98.0% [93.1, 99.5] | 0.0% [0.0, 3.7] | 53.5% [43.8, 62.9] | 99.0% [94.6, 99.8] |
| crop_center_25_reversed | 101 | 2.0% [0.5, 6.9] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] | 55.5% [45.7, 64.8] | 55.5% [45.7, 64.8] |
| crop_center_50 | 101 | 8.9% [4.8, 16.1] | 1.0% [0.2, 5.4] | 0.0% [0.0, 3.7] | 87.1% [79.2, 92.3] | 88.1% [80.4, 93.1] |
| crop_center_50_reversed | 101 | 7.9% [4.1, 14.9] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] | 89.1% [81.5, 93.8] | 89.1% [81.5, 93.8] |
| crop_center_75 | 101 | 42.6% [33.4, 52.3] | 9.9% [5.5, 17.3] | 1.0% [0.2, 5.4] | 98.0% [93.1, 99.5] | 98.0% [93.1, 99.5] |
| crop_center_75_reversed | 101 | 42.6% [33.4, 52.3] | 9.9% [5.5, 17.3] | 1.0% [0.2, 5.4] | 97.0% [91.6, 99.0] | 97.0% [91.6, 99.0] |
| crop_center_90 | 101 | 100.0% [96.3, 100.0] | 85.2% [76.9, 90.8] | 3.0% [1.0, 8.4] | 99.0% [94.6, 99.8] | 99.0% [94.6, 99.8] |
| crop_center_90_reversed | 101 | 100.0% [96.3, 100.0] | 85.2% [76.9, 90.8] | 3.0% [1.0, 8.4] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| crop_center_95 | 101 | 100.0% [96.3, 100.0] | 99.0% [94.6, 99.8] | 14.8% [9.2, 23.1] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| crop_center_95_reversed | 101 | 100.0% [96.3, 100.0] | 99.0% [94.6, 99.8] | 14.8% [9.2, 23.1] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| crop_corner_25 | 101 | 100.0% [96.3, 100.0] | 97.0% [91.6, 99.0] | 0.0% [0.0, 3.7] | 51.5% [41.9, 61.0] | 99.0% [94.6, 99.8] |
| crop_corner_25_reversed | 101 | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] | 67.3% [57.7, 75.7] | 67.3% [57.7, 75.7] |
| crop_corner_50 | 101 | 2.0% [0.5, 6.9] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] | 91.1% [83.9, 95.2] | 91.1% [83.9, 95.2] |
| crop_corner_50_reversed | 101 | 1.0% [0.2, 5.4] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] | 91.1% [83.9, 95.2] | 91.1% [83.9, 95.2] |
| crop_corner_90 | 101 | 74.3% [65.0, 81.8] | 36.6% [27.9, 46.4] | 2.0% [0.5, 6.9] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| crop_corner_90_reversed | 101 | 74.3% [65.0, 81.8] | 36.6% [27.9, 46.4] | 2.0% [0.5, 6.9] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| exact_copy | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| grayscale | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| jpeg_q30 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| jpeg_q50 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| jpeg_q75 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| jpeg_q95 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| pad_15pct | 101 | 10.9% [6.2, 18.5] | 5.0% [2.1, 11.1] | 1.0% [0.2, 5.4] | 98.0% [93.1, 99.5] | 98.0% [93.1, 99.5] |
| pad_15pct_reversed | 101 | 10.9% [6.2, 18.5] | 5.0% [2.1, 11.1] | 1.0% [0.2, 5.4] | 98.0% [93.1, 99.5] | 98.0% [93.1, 99.5] |
| pad_5pct | 101 | 62.4% [52.6, 71.2] | 30.7% [22.5, 40.3] | 2.0% [0.5, 6.9] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| pad_5pct_reversed | 101 | 62.4% [52.6, 71.2] | 30.7% [22.5, 40.3] | 2.0% [0.5, 6.9] | 99.0% [94.6, 99.8] | 100.0% [96.3, 100.0] |
| png_reencode | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| resize_0.25 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 92.1% [85.1, 95.9] | 73.3% [63.9, 80.9] | 100.0% [96.3, 100.0] |
| resize_0.5 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 98.0% [93.1, 99.5] | 100.0% [96.3, 100.0] |
| resize_0.75 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| resize_1.5 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| screenshot_like | 101 | 86.1% [78.1, 91.6] | 41.6% [32.5, 51.3] | 0.0% [0.0, 3.7] | 99.0% [94.6, 99.8] | 99.0% [94.6, 99.8] |


`_reversed` means the reference is the transformed copy.

## False-positive rate by negative type (held-out)

| Category | n | Flag | Hold | Internal link | Geometric | Hold or geometric |
|---|---:|---|---|---|---|---|
| CORD:nearest_lookalike | 14 | 21.4% [7.6, 47.6] | 7.1% [1.3, 31.5] | 7.1% [1.3, 31.5] | 7.1% [1.3, 31.5] | 7.1% [1.3, 31.5] |
| ChartQA:nearest_lookalike | 13 | 84.6% [57.8, 95.7] | 69.2% [42.4, 87.3] | 7.7% [1.4, 33.3] | 0.0% [0.0, 22.8] | 69.2% [42.4, 87.3] |
| MMDocBench:nearest_lookalike | 14 | 14.3% [4.0, 39.9] | 7.1% [1.3, 31.5] | 0.0% [0.0, 21.5] | 0.0% [0.0, 21.5] | 7.1% [1.3, 31.5] |
| SROIE:nearest_lookalike | 14 | 71.4% [45.4, 88.3] | 50.0% [26.8, 73.2] | 0.0% [0.0, 21.5] | 21.4% [7.6, 47.6] | 57.1% [32.6, 78.6] |
| TAT-DQA:nearest_lookalike | 3 | 33.3% [6.2, 79.2] | 0.0% [0.0, 56.1] | 0.0% [0.0, 56.1] | 0.0% [0.0, 56.1] | 0.0% [0.0, 56.1] |
| TAT-DQA:same_document_other_page | 13 | 30.8% [12.7, 57.6] | 7.7% [1.4, 33.3] | 0.0% [0.0, 22.8] | 0.0% [0.0, 22.8] | 7.7% [1.4, 33.3] |
| VietFinTab:nearest_lookalike | 13 | 100.0% [77.2, 100.0] | 76.9% [49.7, 91.8] | 0.0% [0.0, 22.8] | 7.7% [1.4, 33.3] | 76.9% [49.7, 91.8] |
| VietFinTab:same_document_other_page | 13 | 46.2% [23.2, 70.9] | 38.5% [17.7, 64.5] | 0.0% [0.0, 22.8] | 0.0% [0.0, 22.8] | 38.5% [17.7, 64.5] |
| VietnameseTableVQA:nearest_lookalike | 10 | 10.0% [1.8, 40.4] | 0.0% [0.0, 27.8] | 0.0% [0.0, 27.8] | 0.0% [0.0, 27.8] | 0.0% [0.0, 27.8] |
| VietnameseTableVQA:same_document_other_page | 4 | 25.0% [4.6, 69.9] | 0.0% [0.0, 49.0] | 0.0% [0.0, 49.0] | 0.0% [0.0, 49.0] | 0.0% [0.0, 49.0] |
| VnPDFFinancial:nearest_lookalike | 2 | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] |
| VnPDFFinancial:same_document_other_page | 2 | 100.0% [34.2, 100.0] | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] |
| synthetic:same_template_all_value | 49 | 100.0% [92.7, 100.0] | 100.0% [92.7, 100.0] | 98.0% [89.3, 99.6] | 38.8% [26.4, 52.8] | 100.0% [92.7, 100.0] |
| synthetic:same_template_one_value | 49 | 100.0% [92.7, 100.0] | 100.0% [92.7, 100.0] | 100.0% [92.7, 100.0] | 100.0% [92.7, 100.0] | 100.0% [92.7, 100.0] |

## What this means

- Exact copies, re-encoding, JPEG quality 30 to 95, resizing and grayscale were caught by hash holds in this sample. That is not proof of perfect detection.
- **Geometric matching closes much of the padding, screenshot and reversed-crop gap** when the true reference is compared directly. It stays weak on crops keeping a quarter of the area, and on very small resizes.
- **This is pairwise verification, not retrieval.** At screening scale the matcher must first find the reference among thousands; see the positive control in the [P3.2 report](p3_2_report.md), where recall was far lower.
- **Templates are not separable by hashes.** Same layout with changed values is held almost always, so an L2 hold is a suspicion, not a duplicate. Geometric matching also matches single-value changes, so it cannot clear them either.
- Real negative categories have 2 to 14 samples; read their rates as indicative only.
- Rotation, perspective, photographs of documents, re-typesetting and translation were not tested.
