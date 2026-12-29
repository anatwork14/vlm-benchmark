# P3.3 overlap detector: diagnosis, repair, validation

Detector `overlap-v2.1` (`scripts/p3/overlap.py`). CPU only. **Result: three of four targets met; the severe-crop category fails.**

## 1. Why P3.2 missed planted copies (A1)
`python -m scripts.p3.diagnose_screen` reproduces the P3.2 control exactly (40 probes x 2, 11,974 references).

| Probe | Found | Accepted when compared directly | True source rank <=1 | <=5 | <=10 | <=20 | <=25 (cut) | <=50 | <=100 | <=500 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 64% crop | 24/40 | 40/40 | 13 | 17 | 21 | 26 | 27 | 28 | 34 | 37 |
| 15% padding | 16/40 | 36/40 | 9 | 14 | 16 | 18 | 18 | 19 | 23 | 30 |

Failure by cause: crop, 16 not retrieved; padding, 20 not retrieved and 4 neither retrieved nor verifiable. No indexing errors. **Retrieval was the main fault**, with three sources:
1. approximate (LSH) search dropped descriptor matches;
2. a uniform border changed the scale of the content;
3. near-identical reference images (BIND table variants) filled every neighbour slot, so a true source could get zero votes.

On the same 80 development probes, border trimming + exact (IVF) search + storing each distinct descriptor once gave 80/80 true sources in the top 50. These probes were used for development only and their families are excluded from validation.

## 2. Detector
| Stage | Method |
|---|---|
| Exact identity | file and decoded-pixel SHA-256 |
| Global | pHash + dHash on the border-trimmed image (no wavelet hash: not needed for any measured failure) |
| Retrieval | ORB (600 per reference; 1,500 per query) on trimmed images at up to three scales; distinct descriptors with posting lists; exact-Hamming IVF |
| Verification | affine alignment (rotation <=10 deg, aspect <=1.4), gain/offset fit, per-block correlation; a 3,000-feature second pass on the 15 most-voted when nothing passes |
| Decision | confirmed / probable / ambiguous / distinct / insufficient evidence |

OCR-text and layout signals were not added: references carry no verified transcripts.

Thresholds (fitted on calibration only, committed before held-out): `{"confirmed_agree": 0.97, "confirmed_max": 0, "confirmed_p98": 14, "min_agree": 0.6, "min_agree_blocks": 15, "min_blocks": 40, "min_inliers": 12, "probable_agree": 0.85}`. Fitting rule: in `validate_overlap.fit`. In practice **confirmed means exact copy only** (`confirmed_max` 0: no pixel limit separated calibration negatives), so aligned matches are probable or ambiguous and are held, not propagated.

## 3. Validation population (A3)
| | Calibration | Held-out |
|---|---:|---:|
| indexed images (all references + distractor pages) | 14,065 | 14,095 |
| positive source images (family-disjoint) | 60 | 120 |
| transformations each | 33 | 33 |
| real negatives (not in index) | 120 | 240 |
| synthetic same-template negatives | 30 | 60 |

Held-out source hashes and per-source counts: `private/p3/reports/overlap/heldout_population.json`; public manifest: [population](p3_3_detector_population.json). Held-out was run once, after the thresholds were committed; it was interrupted once by memory pressure and resumed from saved rows.

## 4. Results (retrieval scale, 95% Wilson intervals)
Aggregate near-duplicate recall: calibration 97.8%, **held-out 97.9% [97.4, 98.3]** over 3,840 queries (target >=95%).

| Category | n (held-out) | Calibration recall | Held-out recall | Held-out retrieval recall | Target met |
|---|---:|---:|---|---:|---|
| aspect | 240 | 95.8% | 99.2% [97.0, 99.8] | 99.2% | yes |
| border removal | 120 | 100.0% | 100.0% [96.9, 100.0] | 100.0% | yes |
| crop mild | 360 | 100.0% | 100.0% [98.9, 100.0] | 100.0% | yes |
| crop severe | 360 | 85.0% | 81.7% [77.3, 85.3] | 89.2% | **NO** |
| downsample | 360 | 98.3% | 98.3% [96.4, 99.2] | 99.4% | yes |
| exact | 120 | 100.0% | 100.0% [96.9, 100.0] | 100.0% | yes |
| jpeg | 480 | 100.0% | 99.8% [98.8, 100.0] | 99.8% | yes |
| padding | 480 | 100.0% | 100.0% [99.2, 100.0] | 100.0% | yes |
| partial overlap | 120 | 95.0% | 96.7% [91.7, 98.7] | 99.2% | yes |
| photometric | 480 | 99.6% | 100.0% [99.2, 100.0] | 100.0% | yes |
| reencode | 120 | 100.0% | 100.0% [96.9, 100.0] | 100.0% | yes |
| rotation | 360 | 100.0% | 100.0% [98.9, 100.0] | 100.0% | yes |
| screenshot | 120 | 95.0% | 99.2% [95.4, 99.9] | 99.2% | yes |
| upsample | 240 | 100.0% | 100.0% [98.4, 100.0] | 100.0% | yes |

Intervals treat queries as independent; 33 transformations share each source, so true uncertainty is wider.

## 5. Failure mode: severe crops
| Crop | Found (held-out) |
|---|---|
| 70% of each side (49% of the area) | 119/120 |
| 50% of each side, centre (25% of the area) | 90/120 |
| 50% of each side, corner | 85/120 |

Of the 65 half-side misses, 38 are not retrieved, 21 retrieved without usable geometry, 6 below threshold. A copy keeping only a quarter of a page can still pass the screen. Nothing was tuned after seeing held-out.

## 6. False positives (hard negatives)
| Negative source | n | Flagged | ambiguous | probable | confirmed |
|---|---:|---|---:|---:|---:|
| ChartQA | 40 | 67.5% [52.0, 79.9] | 9 | 18 | 0 |
| MMDocBench | 40 | 17.5% [8.8, 31.9] | 3 | 4 | 0 |
| SROIE | 40 | 37.5% [24.2, 53.0] | 8 | 7 | 0 |
| TAT-DQA | 40 | 2.5% [0.4, 12.9] | 0 | 1 | 0 |
| VietFinTab | 40 | 15.0% [7.1, 29.1] | 1 | 5 | 0 |
| VietnameseTableVQA | 40 | 2.5% [0.4, 12.9] | 1 | 0 | 0 |
| synthetic_same_template | 60 | 86.7% [75.8, 93.1] | 47 | 5 | 0 |
| **all** | 300 | 36.3% [31.1, 41.9] | 69 | 40 | 0 |

Negatives are chosen to be hard (same source, same template). Synthetic pages with every value changed are usually flagged: thin text in an identical grid still correlates. Flags cost review effort and candidate supply; they do not let a copy through.

## Not covered
Perspective and photographed pages, rotation beyond 7 deg, re-typeset or translated content, text-only overlap, and any reference population that was not provided.
