# P3 source discovery and selection

Facts were collected by Agent C (read-only HF/GitHub API, cards, papers); every status is a lead (Agent B) decision. `UNKNOWN` means not verifiable in this run. Full registry: [data/p3/source_registry.json](../../data/p3/source_registry.json).

## Status summary

| Status | Candidates |
|---|---:|
| ACCEPT_CANDIDATE | 10 |
| DEVELOPMENT_ONLY | 9 |
| QUARANTINE | 2 |
| REJECT | 27 |
| BLOCKED_LICENSE | 17 |
| BLOCKED_ACCESS | 11 |
| BLOCKED_LINEAGE | 3 |
| UNDECIDED | 0 |

## Source comparison matrix

| Candidate | Status | Lang (stated) | Licence (as stated) | Images | QA | Size | Access | Acquired in P3 |
|---|---|---|---|---:|---:|---:|---|---|
| chartqa | ACCEPT_CANDIDATE | UNKNOWN | GPL-3.0 (HF cards ahmed-masry/ | UNKNOWN | UNKNOWN | 1.8 GB | public_direct | yes |
| charxiv_princeton | ACCEPT_CANDIDATE | ["en"] | cc-by-sa-4.0 | 2323 | UNKNOWN | 0.4 GB | public_direct | no |
| cord | ACCEPT_CANDIDATE | UNKNOWN | cc-by-4.0 | UNKNOWN | UNKNOWN | 2.3 GB | public_direct | yes |
| doclaynet | ACCEPT_CANDIDATE | UNKNOWN | CDLA-Permissive-1.0 (GitHub LI | 80863 | UNKNOWN | 31.8 GB | public_direct | no |
| mmdocbench | ACCEPT_CANDIDATE | ["en"] | cc-by-sa-4.0 (HF card and GitH | 2400 | 4338 | 2.4 GB | public_direct | yes |
| sroie_icdar2019 | ACCEPT_CANDIDATE | ["en"] | cc-by-4.0 | 987 | UNKNOWN | 0.5 GB | public_direct | yes |
| tat_dqa | ACCEPT_CANDIDATE | ["en"] | CC BY 4.0 (GitHub README and H | 3067 | 16558 | 1.5 GB | public_direct | yes |
| vietfintab | ACCEPT_CANDIDATE | ["vi", "en"] | cc-by-nc-4.0 | 10383 | UNKNOWN | UNKNOWN | public_direct | yes |
| vietnamese_table_vqa | ACCEPT_CANDIDATE | ["vi"] | cc-by-4.0 | UNKNOWN | UNKNOWN | 6.3 GB | public_direct | yes |
| vnpdf_financial_reports_kiethuynhanh | ACCEPT_CANDIDATE | ["vi"] | mit | 401 | UNKNOWN | 0.0 GB | public_direct | yes |
| chartqapro_ahmed_masry | DEVELOPMENT_ONLY | UNKNOWN | mit | UNKNOWN | 1948 | 0.2 GB | public_direct | no |
| docvqa | DEVELOPMENT_ONLY | UNKNOWN | apache-2.0 (lmms-lab/DocVQA ca | UNKNOWN | 50000 | 12.1 GB | auth_required | no |
| fatura2 | DEVELOPMENT_ONLY | ["en"] | cc-by-4.0 (HF card) | 20000 | UNKNOWN | 0.3 GB | public_direct | no |
| fintabnet_c_bsmock | DEVELOPMENT_ONLY | UNKNOWN | cdla-permissive-2.0 | UNKNOWN | UNKNOWN | 3.4 GB | public_direct | no |
| historical_vietnamese_newspaper_ocr | DEVELOPMENT_ONLY | ["vi"] | cc-by-nc-4.0 | 50 | 0 | 0.1 GB | public_direct | no |
| infographicvqa | DEVELOPMENT_ONLY | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 3.6 GB | auth_required | no |
| multichartqa_zifeng618 | DEVELOPMENT_ONLY | ["en"] | cc-by-nc-4.0 | 365 | UNKNOWN | 0.1 GB | public_direct | no |
| olmocr_bench_allenai | DEVELOPMENT_ONLY | ["en"] | odc-by | 0 | UNKNOWN | 0.2 GB | public_direct | no |
| synthdog_multilingual_100_wuenlp | DEVELOPMENT_ONLY | ["multilingual", "af", | apache-2.0 | UNKNOWN | UNKNOWN | 82.2 GB | public_direct | no |
| invoices_donut_katanaml | QUARANTINE | ["en"] | mit | UNKNOWN | UNKNOWN | 0.2 GB | public_direct | no |
| viinfographicsvqa_news | QUARANTINE | ["vi"] | apache-2.0 | UNKNOWN | 139197 | 37.6 GB | public_direct | no |
| arxivqa_mminstruction | REJECT | ["en"] | cc-by-sa-4.0 | UNKNOWN | UNKNOWN | 8.0 GB | public_direct | no |
| docbank_liminghao | REJECT | UNKNOWN | apache-2.0 | 500000 | UNKNOWN | 54.3 GB | public_direct | no |
| docmatix_huggingfacem4 | REJECT | ["en"] | mit | UNKNOWN | UNKNOWN | 504.7 GB | public_direct | no |
| dvqa | REJECT | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 4.3 GB | public_direct | no |
| exams_v | REJECT | ["English", "Arabic",  | UNKNOWN | UNKNOWN | 24856 | 7.7 GB | public_direct | no |
| finqa | REJECT | ["en"] | MIT (GitHub LICENSE file); The | UNKNOWN | UNKNOWN | 0.0 GB | public_direct | no |
| invoice_images_voxel51 | REJECT | ["en"] | odbl | 8181 | UNKNOWN | 0.2 GB | public_direct | no |
| m3exam_multimodal_floschne | REJECT | ["it", "th", "en", "jv | UNKNOWN | UNKNOWN | 2796 | 0.2 GB | public_direct | no |
| mtvqa | REJECT | ["multilingual", "ar", | cc-by-nc-4.0 | UNKNOWN | UNKNOWN | 4.2 GB | public_direct | no |
| ocr_synthetic_multilingual_v1_nvidia | REJECT | ["en", "ja", "ko", "ru | cc-by-4.0 | UNKNOWN | UNKNOWN | 4405.7 GB | public_direct | no |
| openvivqa | REJECT | ["vi"] | mit | 11000 | 37000 | 1.7 GB | public_direct | no |
| plotqa | REJECT | ["en"] | CC-BY-4.0 for datasets; MIT fo | UNKNOWN | UNKNOWN | 7.0 GB | public_direct | no |
| publaynet_creative_graphic_design | REJECT | ["en"] | cdla-permissive-1.0 | UNKNOWN | UNKNOWN | 107.6 GB | public_direct | no |
| pubtables_1m | REJECT | UNKNOWN | cdla-permissive-2.0 (bsmock ca | UNKNOWN | UNKNOWN | 117.0 GB | public_direct | no |
| pubtabnet | REJECT | UNKNOWN | annotations: CDLA-Permissive-1 | UNKNOWN | UNKNOWN | 12.8 GB | public_direct | no |
| rvl_cdip_chainyo | REJECT | UNKNOWN | other | 400000 | UNKNOWN | 45.7 GB | public_direct | no |
| scanned_receipts_voxel51 | REJECT | ["en"] | cc-by-4.0 | 712 | UNKNOWN | 0.4 GB | public_direct | no |
| synthdog_en_naver | REJECT | ["en"] | UNKNOWN | UNKNOWN | UNKNOWN | 41.2 GB | public_direct | no |
| uit_hwdb_vietnamese_ocr | REJECT | UNKNOWN | UNKNOWN | UNKNOWN | 0 | 0.0 GB | public_direct | no |
| vi_ocr_vqa_lr_ai | REJECT | ["vi"] | apache-2.0 | UNKNOWN | UNKNOWN | 0.0 GB | public_direct | no |
| vietnamese_handwriting_line_ocr | REJECT | UNKNOWN | UNKNOWN | 7229 | 0 | 0.9 GB | public_direct | no |
| vietnamese_legal_ocr_synthetic | REJECT | ["vi"] | mit | 9579 | 0 | 0.0 GB | public_direct | no |
| vintext | REJECT | ["vie"] | agpl-3.0 | 2000 | UNKNOWN | 0.0 GB | public_direct | no |
| viocrvqa | REJECT | ["vi"] | UNKNOWN | 28282 | 123781 | 6.5 GB | public_direct | no |
| vn_financial_report_page_classifier | REJECT | ["vi"] | other | 0 | 0 | 0.0 GB | public_direct | no |
| wikitablequestions | REJECT | ["en"] | CC-BY-SA-4.0 (GitHub LICENSE f | UNKNOWN | 22033 | 0.0 GB | public_direct | no |
| xfund | REJECT | ["Chinese", "Japanese" | CC BY-NC-SA 4.0 (GitHub README | UNKNOWN | UNKNOWN | 0.0 GB | public_direct | no |
| fintabnet_leon1207 | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 16.8 GB | public_direct | no |
| funsd | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | 199 | UNKNOWN | 0.0 GB | public_direct | no |
| invoices_receipts_ocr_mychen76 | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 0.3 GB | public_direct | no |
| kleister_charity | BLOCKED_LICENSE | ["english"] | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | no |
| mc_ocr_2021_receipts | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | public_direct | no |
| mmlongbench_doc_yubo2333 | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | UNKNOWN | 1091 | 0.7 GB | public_direct | no |
| omnidocbench_opendatalab | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | 995 | UNKNOWN | 1.1 GB | public_direct | no |
| table_extractor_vietnamese_beyoru | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | 143 | UNKNOWN | 0.4 GB | public_direct | no |
| vaipe_p | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | 1345 | UNKNOWN | 0.4 GB | public_direct | no |
| vdoc_trannhiem | BLOCKED_LICENSE | ["vi", "en"] | other | 64516 | UNKNOWN | 11.2 GB | public_direct | no |
| vi_infographicvqa | BLOCKED_LICENSE | ["vi", "en"] | UNKNOWN | 6747 | 20409 | UNKNOWN | public_direct | no |
| vietnamese_ocr_daominhwysi | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | UNKNOWN | 0 | 7.7 GB | public_direct | no |
| vietnamese_vqa_merged_tung213 | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 98.7 GB | public_direct | no |
| vietnamesevqa_thesis_data | BLOCKED_LICENSE | ["vi"] | other | UNKNOWN | UNKNOWN | UNKNOWN | public_direct | no |
| vietocr_dataset_sonchuate | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | UNKNOWN | 0 | 7.8 GB | public_direct | no |
| vqa_vietnamese_charts | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 0.2 GB | public_direct | no |
| wildreceipt_kaydee | BLOCKED_LICENSE | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 1.4 GB | public_direct | no |
| chart_qa_vietnamese_tuanio | BLOCKED_ACCESS | UNKNOWN | UNKNOWN | 0 | UNKNOWN | 0.0 GB | not_found | no |
| chartbench_sincerex | BLOCKED_ACCESS | ["en"] | mit | UNKNOWN | UNKNOWN | 10.4 GB | public_direct | no |
| docile | BLOCKED_ACCESS | UNKNOWN | MIT (GitHub repo: code license | UNKNOWN | UNKNOWN | UNKNOWN | auth_required | no |
| dude | BLOCKED_ACCESS | ["en"] | cc-by-4.0 (jordyvl/DUDE_loader | UNKNOWN | UNKNOWN | 21.4 GB | UNKNOWN | no |
| slidevqa | BLOCKED_ACCESS | ["en"] | UNKNOWN | UNKNOWN | 14484 | 10.9 GB | gated_auto | no |
| vi_opendocvqa | BLOCKED_ACCESS | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | no |
| viet_ocr_vqa_flash2 | BLOCKED_ACCESS | ["vi"] | UNKNOWN | UNKNOWN | UNKNOWN | 14.7 GB | gated_manual | no |
| vietnamese_invoices | BLOCKED_ACCESS | UNKNOWN | apache-2.0 | 1159 | 0 | 0.1 GB | gated_auto | no |
| vietnamese_math_exam_ocr | BLOCKED_ACCESS | ["vi"] | UNKNOWN | UNKNOWN | UNKNOWN | 0.1 GB | gated_manual | no |
| vitextvqa | BLOCKED_ACCESS | ["vi"] | cc-by-nc-3.0 | 16000 | 50000 | 5.6 GB | gated_auto | no |
| vivid_docmatix_multilingual | BLOCKED_ACCESS | ["ar", "bn", "de", "en | UNKNOWN | UNKNOWN | UNKNOWN | 440.9 GB | gated_manual | no |
| ocrbench_v1 | BLOCKED_LINEAGE | UNKNOWN | UNKNOWN | UNKNOWN | 1000 | 0.1 GB | public_direct | no |
| ocrbench_v2 | BLOCKED_LINEAGE | UNKNOWN | mit (HF card ling99/OCRBench_v | UNKNOWN | 10000 | 1.0 GB | public_direct | no |
| qwen_vl_vietnamese_ocr | BLOCKED_LINEAGE | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 0.0 GB | public_direct | no |

## Rationale per candidate

- **chartqa** `ACCEPT_CANDIDATE` — Real-world charts (Statista, Pew, OWID, OECD) with human- and machine-written QA. HF card and GitHub both say GPL-3.0: copyleft terms need PI review before any redistribution; local research use only. Part of ChartQA overlaps MMDocBench's ChartQA subset. Machine-generated question subset must be kept distinct from human subset.
- **charxiv_princeton** `ACCEPT_CANDIDATE` — Real arXiv chart images with 4 human-curated questions each, CC-BY-SA-4.0; also partly inside MMDocBench. Deferred acquisition until charts quota need is measured.
- **cord** `ACCEPT_CANDIDATE` — Real receipts with word quads and category-labelled lines (source-native grounded KIE). Receipts are Indonesian: language=other, not counted toward the VI/EN quotas; contributes receipts-domain diversity only. CC-BY-4.0 per card. (overlap risk: HIGH: STARLIGHT cord-unitprice-screen used CORD images)
- **doclaynet** `ACCEPT_CANDIDATE` — Real PDF-rendered general documents (80,863 pages; layout boxes + text cells), CDLA-Permissive-1.0 per GitHub (HF says other). Strongest scalable candidate for the general-documents domain but 31 GB and no QA. Deferred: not acquired in this run; kept as the first reserve-pool source.
- **mmdocbench** `ACCEPT_CANDIDATE` — Only source with native grounded QA (bbox) for charts/tables/financial/general documents; CC-BY-SA-4.0. QA tasks used: Document, Chart, Infographic QA (598 images, 1,361 QA). DocVQA and InfographicVQA subsets are development-only (DocVQA family). Subsets re-use WTQ, TAT-DQA, ChartQA, CharXiv images, so cross-source duplicates are expected and must be resolved. (overlap risk: HIGH: P1 used it; BIND hits on DocVQA/TAT-DQA/WTQ subsets)
- **sroie_icdar2019** `ACCEPT_CANDIDATE` — Real scanned Malaysian receipts, native line OCR + 4 header KIE fields, official train/test. Mirror card says CC-BY-4.0 but the official ICDAR terms could not be verified (TLS failure), so licence stays needs_review. Receipt text is English/Malay: language unverified. Upstream of MMDocBench SROIE subset and Voxel51 scanned_receipts. (overlap risk: HIGH: STARLIGHT sroie_ocr near-duplicates observed in P1 FINAL; isolation must run before use)
- **tat_dqa** `ACCEPT_CANDIDATE` — Real financial-report PDF pages, 2,758 docs / 16.5k native QA, CC-BY-4.0. Needs PDF rendering. Test gold is public in the repo (contamination risk for evaluation). Overlaps MMDocBench TAT-DQA subset. (overlap risk: MEDIUM: P1 FINAL found 5 TAT-DQA near-duplicates vs BIND)
- **vietfintab** `ACCEPT_CANDIDATE` — Only large real Vietnamese document-image source that is accessible: 10,383 table images from 13 issuers' financial reports (2023-2025), CC-BY-NC-4.0 (research use only). Native structure XML for all, text+bbox OCR for only 1,000 tables, no QA/KIE. Strong issuer clustering (13 issuers) limits independence: group counts, not image counts, must be reported. (overlap risk: MEDIUM: P1 FINAL: vietfin_ocr had 6 dHash<=6 hits vs BIND; 31 unresolved)
- **vietnamese_table_vqa** `ACCEPT_CANDIDATE` — See vietnamese_table_vqa_yuukiasuna decision (duplicate record). Real Vietnamese Wikipedia tables rendered as images; QA generated by Gemini-1.5-Flash and therefore machine_candidate_unverified until two humans verify. (overlap risk: LOW)
- **vnpdf_financial_reports_kiethuynhanh** `ACCEPT_CANDIDATE` — 401 pages of Vietnamese bank financial reports (MIT per card) with page-level extracted text of unspecified method, so transcript provenance is unverified. Only Vietnamese real-document financial pages found so far. (overlap risk: LOW)
- **chartqapro_ahmed_masry** `DEVELOPMENT_ONLY` — Test-only (1,948 items) MIT; ChartQA family adjacent to ChartQA. Kept for later development use.
- **docvqa** `DEVELOPMENT_ONLY` — DocVQA family is development-only by existing project policy. Not downloaded (12 GB). (overlap risk: HIGH: DocVQA lineage already shared with STARLIGHT (P1 FINAL))
- **fatura2** `DEVELOPMENT_ONLY` — Synthetic invoices from 50 templates (template families, no independent originals). Usable only as development data.
- **fintabnet_c_bsmock** `DEVELOPMENT_ONLY` — Table-structure archives for SEC financial tables; no QA or text targets. Development resource only.
- **historical_vietnamese_newspaper_ocr** `DEVELOPMENT_ONLY` — Only 50 historical scans (CC-BY-NC-4.0): too small to count toward quotas; usable for OCR development.
- **infographicvqa** `DEVELOPMENT_ONLY` — DocVQA family (same organisers) is development-only by project policy. Not downloaded.
- **multichartqa_zifeng618** `DEVELOPMENT_ONLY` — cc-by-nc-4.0 chart QA; multi-chart format needs separate runner.
- **olmocr_bench_allenai** `DEVELOPMENT_ONLY` — PDF unit-test benchmark; different protocol.
- **synthdog_multilingual_100_wuenlp** `DEVELOPMENT_ONLY` — Synthetic Wikipedia-text renders including Vietnamese: usable only as development data for OCR, never as an independent original.
- **invoices_donut_katanaml** `QUARANTINE` — 500 invoices, MIT, but provenance (Mendeley upstream) and template diversity unverified; hold until a lineage check can be done.
- **viinfographicsvqa_news** `QUARANTINE` — 139k QA with 'explanation' and 'type' fields and 37 GB of images; annotation provenance undocumented and likely LLM-generated. Held until provenance is established.
- **arxivqa_mminstruction** `REJECT` — QA generated by GPT-4V (machine labels) and card ties use to OpenAI policy.
- **docbank_liminghao** `REJECT` — Layout token labels, no QA/KIE; pretraining-scale resource.
- **docmatix_huggingfacem4** `REJECT` — QA is LLM-generated (not native-verified) and PDFA-derived pages overlap common pretraining corpora.
- **dvqa** `REJECT` — Synthetic bar charts with templated questions; official repository 404 and licence UNKNOWN.
- **exams_v** `REJECT` — Exam images, not documents; licence absent.
- **finqa** `REJECT` — Text/table JSON only; no document images.
- **invoice_images_voxel51** `REJECT` — Card says images are synthetic.
- **m3exam_multimodal_floschne** `REJECT` — Exam question images, not documents.
- **mtvqa** `REJECT` — Scene-text VQA (not documents), CC-BY-NC-4.0. It does contain Vietnamese but outside the six document domains.
- **ocr_synthetic_multilingual_v1_nvidia** `REJECT` — Synthetic; languages exclude Vietnamese.
- **openvivqa** `REJECT` — Natural-scene VQA, not documents.
- **plotqa** `REJECT` — Synthetic plots with templated QA; 7 GB; adds no independent real documents.
- **publaynet_creative_graphic_design** `REJECT` — Layout only, scientific papers; no QA/KIE.
- **pubtables_1m** `REJECT` — 117 GB of table-structure annotations; no QA/KIE/OCR text targets; out of scope for the foundation phase. Revisit only for a table-recognition track.
- **pubtabnet** `REJECT` — 12.7 GB of table-structure HTML; image rights follow PMC OA terms; not needed for current targets.
- **rvl_cdip_chainyo** `REJECT` — Classification-only; IIT-CDIP/LTDL terms.
- **scanned_receipts_voxel51** `REJECT` — Derivative of SROIE: would double-count the same receipts.
- **synthdog_en_naver** `REJECT` — Synthetic renders; no licence in card.
- **uit_hwdb_vietnamese_ocr** `REJECT` — Handwriting; licence unknown; off domain.
- **vi_ocr_vqa_lr_ai** `REJECT` — Book-cover OCR-VQA derivative; not documents.
- **vietnamese_handwriting_line_ocr** `REJECT` — Handwriting line crops, licence unknown; not document pages.
- **vietnamese_legal_ocr_synthetic** `REJECT` — Synthetic TRDG renders.
- **vintext** `REJECT` — Scene text, not documents; AGPL.
- **viocrvqa** `REJECT` — Book-cover OCR-VQA, not documents; licence UNKNOWN.
- **vn_financial_report_page_classifier** `REJECT` — No images.
- **wikitablequestions** `REJECT` — Text tables only (no images). It is the upstream of MMDocBench-WTQ and VietnameseTableVQA, which matters for lineage, but it cannot supply document images.
- **xfund** `REJECT` — Verified language list excludes Vietnamese and English (zh, ja, es, fr, it, de, pt); CC-BY-NC-SA. Offers no coverage of target languages.
- **fintabnet_leon1207** `BLOCKED_LICENSE` — No card or licence; 16.8 GB zip.
- **funsd** `BLOCKED_LICENSE` — Hugging Face mirror carries no licence and the official FUNSD site gave no retrievable licence text (licence page 404). Raw files (16 MB) were fetched before this decision and are retained unconverted; they are not built or used.
- **invoices_receipts_ocr_mychen76** `BLOCKED_LICENSE` — No licence in card.
- **kleister_charity** `BLOCKED_LICENSE` — No licence file found; data via git-annex script that was not tested.
- **mc_ocr_2021_receipts** `BLOCKED_LICENSE` — Real Vietnamese mobile-captured receipts (the exact target domain) but the HF copies declare 'license: unknown', the official portal was unreachable and no terms were retrievable. Highest-value licence follow-up: ask the organisers/PI. Not downloaded.
- **mmlongbench_doc_yubo2333** `BLOCKED_LICENSE` — No licence in card; multi-page runner needed.
- **omnidocbench_opendatalab** `BLOCKED_LICENSE` — No licence token; card page count unreconciled with files.
- **table_extractor_vietnamese_beyoru** `BLOCKED_LICENSE` — No licence or language in card; 143 rows.
- **vaipe_p** `BLOCKED_LICENSE` — Vietnamese prescription images (medical PII risk HIGH) with no licence; not downloaded.
- **vdoc_trannhiem** `BLOCKED_LICENSE` — Card licence 'other' and answers synthesized by Qwen3.5 (machine labels); 11 GB. Not downloaded.
- **vi_infographicvqa** `BLOCKED_LICENSE` — 6,747 real Vietnamese infographics with 20,409 human-verified QA (best Vietnamese charts/infographics candidate) but no licence in HF cards or GitHub (LICENSE 404). Not downloaded; PI should contact the authors. Not DocVQA-family data, but built on the InfographicVQA design.
- **vietnamese_ocr_daominhwysi** `BLOCKED_LICENSE` — Single zip with no card or licence.
- **vietnamese_vqa_merged_tung213** `BLOCKED_LICENSE` — No card; 98.7 GB.
- **vietnamesevqa_thesis_data** `BLOCKED_LICENSE` — Licence 'other' and undocumented.
- **vietocr_dataset_sonchuate** `BLOCKED_LICENSE` — No licence; likely line-crop OCR training data.
- **vqa_vietnamese_charts** `BLOCKED_LICENSE` — No readable card/licence.
- **wildreceipt_kaydee** `BLOCKED_LICENSE` — No licence in card.
- **chart_qa_vietnamese_tuanio** `BLOCKED_ACCESS` — Repository tree contains no data files.
- **chartbench_sincerex** `BLOCKED_ACCESS` — Card contains an extra gate prompt although API says ungated; acceptance would be on the PI's behalf.
- **docile** `BLOCKED_ACCESS` — Download requires a secret token from the organisers; not requested.
- **dude** `BLOCKED_ACCESS` — Primary data repository returned 401; only a loader repo is accessible. Also partly inside MMDocBench.
- **slidevqa** `BLOCKED_ACCESS` — HF gate (auto) must be accepted by the PI; terms not retrievable.
- **vi_opendocvqa** `BLOCKED_ACCESS` — GitHub README has no download link, counts or licence (author contact only). Title suggests Vietnamese open-domain structured-document VQA: worth contacting the authors.
- **viet_ocr_vqa_flash2** `BLOCKED_ACCESS` — Manual gate; not requested.
- **vietnamese_invoices** `BLOCKED_ACCESS` — Gated (auto): acceptance of terms is the PI's decision; 1,159 real-looking invoice images (could not be inspected). Priority access request.
- **vietnamese_math_exam_ocr** `BLOCKED_ACCESS` — Manual gate; math exams are off domain.
- **vitextvqa** `BLOCKED_ACCESS` — Auto gate requires acceptance of terms by the PI; also scene-text rather than documents.
- **vivid_docmatix_multilingual** `BLOCKED_ACCESS` — Gated (manual) and does not list Vietnamese.
- **ocrbench_v1** `BLOCKED_LINEAGE` — Aggregates images from many upstream datasets; per-image lineage not documented; licence UNKNOWN.
- **ocrbench_v2** `BLOCKED_LINEAGE` — Test-only aggregate benchmark; per-image upstream lineage not documented, so contamination/overlap cannot be assessed.
- **qwen_vl_vietnamese_ocr** `BLOCKED_LINEAGE` — Name and structure suggest model-generated labels; no licence.
