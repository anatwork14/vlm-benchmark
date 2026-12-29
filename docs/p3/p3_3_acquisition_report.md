# P3.3 acquisition

**Result: 64,812 Vietnamese QA pairs located and downloaded as annotations; their images are not obtained. New eligible images: 0. New eligible or verified QA pairs: 0.** Rights detail: [licence and access matrix](p3_3_license_access_matrix.md).

## ReceiptVQA
| Item | Value |
|---|---|
| Source | github.com/phong-lt/LiGT_VQA, Google Drive folder linked from the README |
| Terms stated | CC BY-NC-SA 4.0, "exclusively for research purposes"; no form or gate |
| Newly downloaded | annotation archive (1.5 MB, sha256 recorded in `p3_3_source_provenance.json`) |
| Contents | 64,812 QA over 9,500 image names (train 51,886 / dev 6,426 / test 6,500); question, answer, file name; no boxes |
| Images | **not obtained**: Drive refused `raw_images.zip` (15.6 GB) to the download tool. Not retried or worked around |
| Verified eligible QA | 0 |
| Rejected / quarantined | none assessed; the whole set is held: no images, no overlap screen |
| Licence issue | the paper says part of the images come from MC-OCR, which the registry blocks; no per-image origin field. **PI decision** |
| Tasks if unblocked | Vietnamese answer-only VQA; not KIE or grounded |

Next: download `raw_images.zip` in a browser into `private/p3/raw/ReceiptVQA/drive-2026-12-29/`; then an adapter, overlap screen, checks, and the PI's decision. [Draft request to the authors](p3_3_outreach_drafts.md).

## ViInfographicVQA (stated highest priority)
Exists (6,747 images, 20,409 QA), ungated, but **no licence** on either Hugging Face card or the repository, and the images belong to the Vietnam News Agency. The QA are Gemini candidates reviewed by people, without boxes. **Not acquired.** Needs the authors' licence and a PI/legal view on VNA's rights.

## Other leads (not acquired)
| Candidate | Would fill | State |
|---|---|---|
| VRDU (Google) | English form KIE with boxes | licence stated on a blog, no LICENSE seen; confirm first |
| KVP10k (IBM) | English KIE | CDLA-Permissive card; PDFs fetched by URL; human annotation not confirmed |
| RealKIE | English KIE | CC BY-NC 4.0 labels; 49.4 GB |
| SciEGQA-Bench | English grounded QA | no dataset licence |
| UIT-MLReceipts | Vietnamese KIE | no official release page opened |

Still no verified, licensed Vietnamese KIE, form, or grounded-VQA source. English chart data was not expanded.

## Later workstreams
The separate [P3.6 report](p3_6_qualification_report.md) records a further source screen; its additions are not part of the P3.3 pilot.

## Sources in use
No new images or QA. SROIE OCR was found to be truncated and removed from the pilot ([annotation quality](p3_3_annotation_quality_report.md)). Changes found by the audit: VnPDFFinancial names no PDF sources (treat redistribution as needs_review); MMDocBench's CC BY-SA cannot be assumed to cover upstream images; VietnameseTableVQA's tag looks inconsistent with its Wikipedia upstream; FUNSD official terms exist (non-commercial), so using it is now a PI decision.
