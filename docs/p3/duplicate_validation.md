# Duplicate-detector validation

Images from build `p3-c03d6d36df`. Thresholds fixed beforehand, nothing tuned: `{'ahash': 6, 'dhash': 6, 'phash': 8, 'pixel_block': 28, 'window_dhash': 4}`. Reproduce: `python -m scripts.p3.dupval <build>` (aggregates only).

Positives are transformations of real images. Negatives are synthetic same-template pages with changed values, and the nearest real look-alike from a different source record (assumed distinct, not inspected). Families are split into disjoint calibration and held-out halves. 95% Wilson intervals. Pairs are not independent (many transforms per image), so the intervals are narrower than the true uncertainty. Precision depends on the positive/negative mix.

Operating points: **flag** = L1 or higher, **hold** = L2 or higher (external references), **internal link** = the internal grouping rule.

## held-out: 3546 pairs, 3333 positive

| Point | TP | FN | FP | TN | Precision | Recall | False-positive rate | False-negative rate |
|---|---:|---:|---:|---:|---|---|---|---|
| flag | 2311 | 1022 | 152 | 61 | 93.8% [92.8, 94.7] | 69.3% [67.8, 70.9] | 71.4% [65.0, 77.0] | 30.7% [29.1, 32.2] |
| hold | 1976 | 1357 | 132 | 81 | 93.7% [92.6, 94.7] | 59.3% [57.6, 60.9] | 62.0% [55.3, 68.2] | 40.7% [39.1, 42.4] |
| internal_link | 1154 | 2179 | 99 | 114 | 92.1% [90.5, 93.5] | 34.6% [33.0, 36.3] | 46.5% [39.9, 53.2] | 65.4% [63.7, 67.0] |

## calibration: 4175 pairs, 3894 positive

| Point | TP | FN | FP | TN | Precision | Recall | False-positive rate | False-negative rate |
|---|---:|---:|---:|---:|---|---|---|---|
| flag | 2659 | 1235 | 203 | 78 | 92.9% [91.9, 93.8] | 68.3% [66.8, 69.7] | 72.2% [66.7, 77.1] | 31.7% [30.3, 33.2] |
| hold | 2263 | 1631 | 172 | 109 | 92.9% [91.8, 93.9] | 58.1% [56.6, 59.7] | 61.2% [55.4, 66.7] | 41.9% [40.3, 43.4] |
| internal_link | 1319 | 2575 | 138 | 143 | 90.5% [88.9, 91.9] | 33.9% [32.4, 35.4] | 49.1% [43.3, 54.9] | 66.1% [64.6, 67.6] |

Unresolved rate (lands in L2, needs adjudication), held-out: positives 52.6% [50.9, 54.3], negatives 62.0% [55.3, 68.2].

## Recall by transformation (held-out)

`_reversed` means the reference is the transformed copy.

| Category | n | Flag | Hold | Internal link |
|---|---:|---|---|---|
| combined | 101 | 100.0% [96.3, 100.0] | 86.1% [78.1, 91.6] | 3.0% [1.0, 8.4] |
| crop_center_25 | 101 | 100.0% [96.3, 100.0] | 98.0% [93.1, 99.5] | 0.0% [0.0, 3.7] |
| crop_center_25_reversed | 101 | 2.0% [0.5, 6.9] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] |
| crop_center_50 | 101 | 8.9% [4.8, 16.1] | 1.0% [0.2, 5.4] | 0.0% [0.0, 3.7] |
| crop_center_50_reversed | 101 | 7.9% [4.1, 14.9] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] |
| crop_center_75 | 101 | 42.6% [33.4, 52.3] | 9.9% [5.5, 17.3] | 1.0% [0.2, 5.4] |
| crop_center_75_reversed | 101 | 42.6% [33.4, 52.3] | 9.9% [5.5, 17.3] | 1.0% [0.2, 5.4] |
| crop_center_90 | 101 | 100.0% [96.3, 100.0] | 85.2% [76.9, 90.8] | 3.0% [1.0, 8.4] |
| crop_center_90_reversed | 101 | 100.0% [96.3, 100.0] | 85.2% [76.9, 90.8] | 3.0% [1.0, 8.4] |
| crop_center_95 | 101 | 100.0% [96.3, 100.0] | 99.0% [94.6, 99.8] | 14.8% [9.2, 23.1] |
| crop_center_95_reversed | 101 | 100.0% [96.3, 100.0] | 99.0% [94.6, 99.8] | 14.8% [9.2, 23.1] |
| crop_corner_25 | 101 | 100.0% [96.3, 100.0] | 97.0% [91.6, 99.0] | 0.0% [0.0, 3.7] |
| crop_corner_25_reversed | 101 | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] |
| crop_corner_50 | 101 | 2.0% [0.5, 6.9] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] |
| crop_corner_50_reversed | 101 | 1.0% [0.2, 5.4] | 0.0% [0.0, 3.7] | 0.0% [0.0, 3.7] |
| crop_corner_90 | 101 | 74.3% [65.0, 81.8] | 36.6% [27.9, 46.4] | 2.0% [0.5, 6.9] |
| crop_corner_90_reversed | 101 | 74.3% [65.0, 81.8] | 36.6% [27.9, 46.4] | 2.0% [0.5, 6.9] |
| exact_copy | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| grayscale | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| jpeg_q30 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| jpeg_q50 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| jpeg_q75 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| jpeg_q95 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| pad_15pct | 101 | 10.9% [6.2, 18.5] | 5.0% [2.1, 11.1] | 1.0% [0.2, 5.4] |
| pad_15pct_reversed | 101 | 10.9% [6.2, 18.5] | 5.0% [2.1, 11.1] | 1.0% [0.2, 5.4] |
| pad_5pct | 101 | 62.4% [52.6, 71.2] | 30.7% [22.5, 40.3] | 2.0% [0.5, 6.9] |
| pad_5pct_reversed | 101 | 62.4% [52.6, 71.2] | 30.7% [22.5, 40.3] | 2.0% [0.5, 6.9] |
| png_reencode | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| resize_0.25 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 92.1% [85.1, 95.9] |
| resize_0.5 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| resize_0.75 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| resize_1.5 | 101 | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] | 100.0% [96.3, 100.0] |
| screenshot_like | 101 | 86.1% [78.1, 91.6] | 41.6% [32.5, 51.3] | 0.0% [0.0, 3.7] |

## False-positive rate by negative type (held-out)



| Category | n | Flag | Hold | Internal link |
|---|---:|---|---|---|
| CORD:nearest_lookalike | 14 | 21.4% [7.6, 47.6] | 7.1% [1.3, 31.5] | 7.1% [1.3, 31.5] |
| ChartQA:nearest_lookalike | 13 | 84.6% [57.8, 95.7] | 69.2% [42.4, 87.3] | 7.7% [1.4, 33.3] |
| MMDocBench:nearest_lookalike | 14 | 14.3% [4.0, 39.9] | 7.1% [1.3, 31.5] | 0.0% [0.0, 21.5] |
| SROIE:nearest_lookalike | 14 | 71.4% [45.4, 88.3] | 50.0% [26.8, 73.2] | 0.0% [0.0, 21.5] |
| TAT-DQA:nearest_lookalike | 3 | 33.3% [6.2, 79.2] | 0.0% [0.0, 56.1] | 0.0% [0.0, 56.1] |
| TAT-DQA:same_document_other_page | 13 | 30.8% [12.7, 57.6] | 7.7% [1.4, 33.3] | 0.0% [0.0, 22.8] |
| VietFinTab:nearest_lookalike | 13 | 100.0% [77.2, 100.0] | 76.9% [49.7, 91.8] | 0.0% [0.0, 22.8] |
| VietFinTab:same_document_other_page | 13 | 46.2% [23.2, 70.9] | 38.5% [17.7, 64.5] | 0.0% [0.0, 22.8] |
| VietnameseTableVQA:nearest_lookalike | 10 | 10.0% [1.8, 40.4] | 0.0% [0.0, 27.8] | 0.0% [0.0, 27.8] |
| VietnameseTableVQA:same_document_other_page | 4 | 25.0% [4.6, 69.9] | 0.0% [0.0, 49.0] | 0.0% [0.0, 49.0] |
| VnPDFFinancial:nearest_lookalike | 2 | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] |
| VnPDFFinancial:same_document_other_page | 2 | 100.0% [34.2, 100.0] | 0.0% [0.0, 65.8] | 0.0% [0.0, 65.8] |
| synthetic:same_template_all_value | 49 | 100.0% [92.7, 100.0] | 100.0% [92.7, 100.0] | 98.0% [89.3, 99.6] |
| synthetic:same_template_one_value | 49 | 100.0% [92.7, 100.0] | 100.0% [92.7, 100.0] | 100.0% [92.7, 100.0] |

## What this means

- Exact copies, re-encoding, JPEG quality 30 to 95, resizing and grayscale were all caught in this sample. That is not proof of perfect detection.
- **Blind spots:** crops keeping about half the area, small crops when the reference is the cropped copy, padding, and screenshot-like copies (hold recall well below flag recall). Rotation, perspective, photographs of documents, re-typesetting and translation were not tested.
- **Templates are not separable.** Same layout with changed values is linked or held almost always, by the hashes and by the pixel check. So an L2 hold is a suspicion, not a duplicate, and internal split groups merge template families. That over-merges (safe for splits) and lowers the independent group count.
- Real negative categories have small samples (2 to 14); read their rates as indicative.
- The internal link rule is weak on crops and padding, so near-duplicates of that kind can sit in different split groups.
