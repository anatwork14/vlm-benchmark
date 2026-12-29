# P3.3 pilot candidate: composition and statistical profile

State `CANDIDATE_FREEZE_NOT_AUTHORIZED`, build `p3-b8b76404f1`. Selected from metadata and hashes only; no model output used. **Human-verified annotations: 0.** Digest of the private manifest: `659065561ebf659e5dfae6333c7cab27b4a560b83cb88b124cde0763aa2ce7b0`.

## Cells (instances: OCR and KIE = one image; VQA = one QA pair, in one track only)
| cell | instances | target |
|---|---|---|
| en:kie | 150 | 150 |
| en:ocr | 150 | 150 |
| en:vqa_answer_only | 300 | 300 |
| en:vqa_grounded | 150 | 150 |
| vi:kie | 0 | 150 |
| vi:ocr | 150 | 150 |
| vi:vqa_answer_only | 0 | 300 |
| vi:vqa_grounded | 0 | 150 |

Total **900** instances on **529** images (130 reserve), 450 QA pairs, 15,303 OCR regions, 600 KIE fields. Infeasible: vi:kie, vi:vqa_answer_only, vi:vqa_grounded (no source-native annotation in any eligible Vietnamese source).

## Images by source, language, document type
| source | images | instances |
|---|---|---|
| MMDocBench | 152 | 288 |
| SROIE | 150 | 298 |
| VietFinTab | 150 | 150 |
| ChartQA | 75 | 150 |
| TAT-DQA | 2 | 14 |

| language | images |
|---|---|
| en | 379 |
| vi | 150 |

| document type | images |
|---|---|
| tables | 200 |
| charts_infographics | 177 |
| receipts_invoices | 150 |
| financial_documents | 2 |

Unique images 529; document families 475; dependency groups 424; families with more than one image 54. Largest source: MMDocBench (152 images). Largest issuer or template key: 51 images.

## Distributions
| measure | min | p25 | median | p75 | max |
|---|---|---|---|---|---|
| question length (characters) | 17 | 46 | 61 | 89 | 495 |
| answer length (characters) | 1 | 3 | 5 | 11 | 201 |
| image resolution (megapixels) | 0.07 | 0.45 | 0.7 | 1.31 | 34.81 |
| evidence region area (% of image) | 0.01 | 0.04 | 0.1 | 0.24 | 2.3 |

Numeric-typed answers 216 of 450 QA; evidence regions 161.

| QA per image | images |
|---|---|
| 0 | 300 |
| 1 | 85 |
| 2 | 107 |
| 3 | 11 |
| 4 | 17 |
| 5 | 5 |
| 6 | 3 |
| 7 | 1 |

## Eligibility, licence and privacy
| licence screen | images |
|---|---|
| needs_review | 225 |
| share_alike_research | 152 |
| non_commercial_research | 150 |
| permitted_research | 2 |

| privacy screen | images |
|---|---|
| pending_review | 375 |
| potential_pii_flagged | 154 |

| evidence level | images |
|---|---|
| L0 | 430 |
| L1 | 99 |

Overlap screen `overlap-v2.1`: every selected image is `distinct` against the local references only. Images with items dropped for failing annotation checks: 5.

## Annotation completeness
| source and type | items | hard failures |
|---|---|---|
| CORD:kie_field | 840 | 0 |
| CORD:ocr | 86 | 0 |
| ChartQA:vqa | 1970 | 5 |
| MMDocBench:vqa | 551 | 0 |
| SROIE:kie_field | 744 | 0 |
| SROIE:ocr | 186 | 0 |
| TAT-DQA:ocr | 2 | 0 |
| TAT-DQA:vqa | 12 | 0 |
| VietFinTab:ocr | 992 | 0 |
