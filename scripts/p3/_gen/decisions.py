"""Lead (Agent B) decisions for C1/C3 candidates. Generates data/p3/source_decisions.json (merged with C2 decisions)."""
A, D, Q, R, BL, BA, BG = ("ACCEPT_CANDIDATE", "DEVELOPMENT_ONLY", "QUARANTINE", "REJECT", "BLOCKED_LICENSE", "BLOCKED_ACCESS", "BLOCKED_LINEAGE")
def d(status, rationale, risk="UNKNOWN", **inc):
    return {"status": status, "rationale": rationale, "starlight_bind_overlap_risk": risk, "inclusion": inc}
DECISIONS = {
 # ---- C1 ----
 "sroie_icdar2019": d(A, "Real scanned Malaysian receipts, native line OCR + 4 header KIE fields, official train/test. Mirror card says CC-BY-4.0 but the official ICDAR terms could not be verified (TLS failure), so licence stays needs_review. Receipt text is English/Malay: language unverified. Upstream of MMDocBench SROIE subset and Voxel51 scanned_receipts.", "HIGH: STARLIGHT sroie_ocr near-duplicates observed in P1 FINAL; isolation must run before use", acquire=True, tasks=["region_ocr","standard_kie"]),
 "cord": d(A, "Real receipts with word quads and category-labelled lines (source-native grounded KIE). Receipts are Indonesian: language=other, not counted toward the VI/EN quotas; contributes receipts-domain diversity only. CC-BY-4.0 per card.", "HIGH: STARLIGHT cord-unitprice-screen used CORD images", acquire=True, tasks=["region_ocr","standard_kie","grounded_kie"]),
 "funsd": d(BL, "Hugging Face mirror carries no licence and the official FUNSD site gave no retrievable licence text (licence page 404). Raw files (16 MB) were fetched before this decision and are retained unconverted; they are not built or used.", acquire=False),
 "xfund": d(R, "Verified language list excludes Vietnamese and English (zh, ja, es, fr, it, de, pt); CC-BY-NC-SA. Offers no coverage of target languages.", acquire=False),
 "docvqa": d(D, "DocVQA family is development-only by existing project policy. Not downloaded (12 GB).", "HIGH: DocVQA lineage already shared with STARLIGHT (P1 FINAL)", acquire=False),
 "infographicvqa": d(D, "DocVQA family (same organisers) is development-only by project policy. Not downloaded.", "UNKNOWN", acquire=False),
 "chartqa": d(A, "Real-world charts (Statista, Pew, OWID, OECD) with human- and machine-written QA. HF card and GitHub both say GPL-3.0: copyleft terms need PI review before any redistribution; local research use only. Part of ChartQA overlaps MMDocBench's ChartQA subset. Machine-generated question subset must be kept distinct from human subset.", "UNKNOWN", acquire=True, tasks=["answer_only_vqa"]),
 "plotqa": d(R, "Synthetic plots with templated QA; 7 GB; adds no independent real documents.", acquire=False),
 "dvqa": d(R, "Synthetic bar charts with templated questions; official repository 404 and licence UNKNOWN.", acquire=False),
 "wikitablequestions": d(R, "Text tables only (no images). It is the upstream of MMDocBench-WTQ and VietnameseTableVQA, which matters for lineage, but it cannot supply document images.", "UNKNOWN", acquire=False),
 "tat_dqa": d(A, "Real financial-report PDF pages, 2,758 docs / 16.5k native QA, CC-BY-4.0. Needs PDF rendering. Test gold is public in the repo (contamination risk for evaluation). Overlaps MMDocBench TAT-DQA subset.", "MEDIUM: P1 FINAL found 5 TAT-DQA near-duplicates vs BIND", acquire=True, tasks=["answer_only_vqa"]),
 "finqa": d(R, "Text/table JSON only; no document images.", acquire=False),
 "pubtables_1m": d(R, "117 GB of table-structure annotations; no QA/KIE/OCR text targets; out of scope for the foundation phase. Revisit only for a table-recognition track.", acquire=False),
 "pubtabnet": d(R, "12.7 GB of table-structure HTML; image rights follow PMC OA terms; not needed for current targets.", acquire=False),
 "doclaynet": d(A, "Real PDF-rendered general documents (80,863 pages; layout boxes + text cells), CDLA-Permissive-1.0 per GitHub (HF says other). Strongest scalable candidate for the general-documents domain but 31 GB and no QA. Deferred: not acquired in this run; kept as the first reserve-pool source.", "UNKNOWN", acquire=False, deferred_reason="storage and annotation type; no QA"),
 "ocrbench_v1": d(BG, "Aggregates images from many upstream datasets; per-image lineage not documented; licence UNKNOWN.", acquire=False),
 "ocrbench_v2": d(BG, "Test-only aggregate benchmark; per-image upstream lineage not documented, so contamination/overlap cannot be assessed.", acquire=False),
 "mmdocbench": d(A, "Only source with native grounded QA (bbox) for charts/tables/financial/general documents; CC-BY-SA-4.0. QA tasks used: Document, Chart, Infographic QA (598 images, 1,361 QA). DocVQA and InfographicVQA subsets are development-only (DocVQA family). Subsets re-use WTQ, TAT-DQA, ChartQA, CharXiv images, so cross-source duplicates are expected and must be resolved.", "HIGH: P1 used it; BIND hits on DocVQA/TAT-DQA/WTQ subsets", acquire=True, tasks=["answer_only_vqa","grounded_vqa"]),
 "docile": d(BA, "Download requires a secret token from the organisers; not requested.", acquire=False),
 "kleister_charity": d(BL, "No licence file found; data via git-annex script that was not tested.", acquire=False),
 "fatura2": d(D, "Synthetic invoices from 50 templates (template families, no independent originals). Usable only as development data.", acquire=False),
 "slidevqa": d(BA, "HF gate (auto) must be accepted by the PI; terms not retrievable.", acquire=False),
 "dude": d(BA, "Primary data repository returned 401; only a loader repo is accessible. Also partly inside MMDocBench.", acquire=False),
 # ---- C3 ----
 "arxivqa_mminstruction": d(R, "QA generated by GPT-4V (machine labels) and card ties use to OpenAI policy.", acquire=False),
 "chart_qa_vietnamese_tuanio": d(BA, "Repository tree contains no data files.", acquire=False),
 "chartbench_sincerex": d(BA, "Card contains an extra gate prompt although API says ungated; acceptance would be on the PI's behalf.", acquire=False),
 "chartqapro_ahmed_masry": d(D, "Test-only (1,948 items) MIT; ChartQA family adjacent to ChartQA. Kept for later development use.", acquire=False),
 "charxiv_princeton": d(A, "Real arXiv chart images with 4 human-curated questions each, CC-BY-SA-4.0; also partly inside MMDocBench. Deferred acquisition until charts quota need is measured.", acquire=False, deferred_reason="not required until MMDocBench/ChartQA coverage is known"),
 "docbank_liminghao": d(R, "Layout token labels, no QA/KIE; pretraining-scale resource.", acquire=False),
 "docmatix_huggingfacem4": d(R, "QA is LLM-generated (not native-verified) and PDFA-derived pages overlap common pretraining corpora.", acquire=False),
 "exams_v": d(R, "Exam images, not documents; licence absent.", acquire=False),
 "fintabnet_c_bsmock": d(D, "Table-structure archives for SEC financial tables; no QA or text targets. Development resource only.", acquire=False),
 "fintabnet_leon1207": d(BL, "No card or licence; 16.8 GB zip.", acquire=False),
 "invoice_images_voxel51": d(R, "Card says images are synthetic.", acquire=False),
 "invoices_donut_katanaml": d(Q, "500 invoices, MIT, but provenance (Mendeley upstream) and template diversity unverified; hold until a lineage check can be done.", acquire=False),
 "invoices_receipts_ocr_mychen76": d(BL, "No licence in card.", acquire=False),
 "m3exam_multimodal_floschne": d(R, "Exam question images, not documents.", acquire=False),
 "mmlongbench_doc_yubo2333": d(BL, "No licence in card; multi-page runner needed.", acquire=False),
 "mtvqa": d(R, "Scene-text VQA (not documents), CC-BY-NC-4.0. It does contain Vietnamese but outside the six document domains.", acquire=False),
 "multichartqa_zifeng618": d(D, "cc-by-nc-4.0 chart QA; multi-chart format needs separate runner.", acquire=False),
 "ocr_synthetic_multilingual_v1_nvidia": d(R, "Synthetic; languages exclude Vietnamese.", acquire=False),
 "olmocr_bench_allenai": d(D, "PDF unit-test benchmark; different protocol.", acquire=False),
 "omnidocbench_opendatalab": d(BL, "No licence token; card page count unreconciled with files.", acquire=False),
 "publaynet_creative_graphic_design": d(R, "Layout only, scientific papers; no QA/KIE.", acquire=False),
 "rvl_cdip_chainyo": d(R, "Classification-only; IIT-CDIP/LTDL terms.", acquire=False),
 "scanned_receipts_voxel51": d(R, "Derivative of SROIE: would double-count the same receipts.", acquire=False),
 "synthdog_en_naver": d(R, "Synthetic renders; no licence in card.", acquire=False),
 "synthdog_multilingual_100_wuenlp": d(D, "Synthetic Wikipedia-text renders including Vietnamese: usable only as development data for OCR, never as an independent original.", acquire=False),
 "table_extractor_vietnamese_beyoru": d(BL, "No licence or language in card; 143 rows.", acquire=False),
 "v_doc_vietnamese_document_reasoning_trannhiem": d(BL, "Card licence is 'other' (terms unverified), 11 GB; must be reviewed by PI before download.", acquire=False),
 "vietnamese_financial_report_page_classifier_zenng2812": d(R, "JSONL only, no images.", acquire=False),
 "vietnamese_invoices_n9h1ax": d(BA, "HF gate (auto) requires acceptance by the PI; README returned 401.", acquire=False),
 "vietnamese_table_vqa_yuukiasuna": d(A, "Real Vietnamese Wikipedia tables as images with CSV/HTML text. QA is generated by Gemini-1.5-Flash (card), so every QA is machine_candidate_unverified until a human protocol verifies it. Questions derive from a WTQ-style design: lineage to English WTQ/MMDocBench-WTQ not excluded. Card says CC-BY-4.0 whereas Wikipedia text is CC-BY-SA: conflict flagged. Images are renders, not scans.", "LOW", acquire=True, tasks=["answer_only_vqa"], qa_provenance="machine_candidate_unverified"),
 "vietnamese_vqa_merged_tung213": d(BL, "No card; 98.7 GB.", acquire=False),
 "vnpdf_financial_reports_kiethuynhanh": d(A, "401 pages of Vietnamese bank financial reports (MIT per card) with page-level extracted text of unspecified method, so transcript provenance is unverified. Only Vietnamese real-document financial pages found so far.", "LOW", acquire=True, tasks=["document_ocr"]),
 "vqa_vietnamese_charts_zenng2812": d(BL, "Card missing (404) and language/licence unknown.", acquire=False),
 "vivid_docmatix_multilingual": d(BA, "Gated (manual) and does not list Vietnamese.", acquire=False),
 "wildreceipt_kaydee": d(BL, "No licence in card.", acquire=False),
}

# ---- C2 (Vietnamese) ----
DECISIONS.update({
 "vietfintab": d(A, "Only large real Vietnamese document-image source that is accessible: 10,383 table images from 13 issuers' financial reports (2023-2025), CC-BY-NC-4.0 (research use only). Native structure XML for all, text+bbox OCR for only 1,000 tables, no QA/KIE. Strong issuer clustering (13 issuers) limits independence: group counts, not image counts, must be reported.", "MEDIUM: P1 FINAL: vietfin_ocr had 6 dHash<=6 hits vs BIND; 31 unresolved", acquire=True, tasks=["region_ocr","document_ocr"]),
 "vintext": d(R, "Scene text, not documents; AGPL.", acquire=False),
 "mc_ocr_2021_receipts": d(BL, "Real Vietnamese mobile-captured receipts (the exact target domain) but the HF copies declare 'license: unknown', the official portal was unreachable and no terms were retrievable. Highest-value licence follow-up: ask the organisers/PI. Not downloaded.", acquire=False),
 "vi_infographicvqa": d(BL, "6,747 real Vietnamese infographics with 20,409 human-verified QA (best Vietnamese charts/infographics candidate) but no licence in HF cards or GitHub (LICENSE 404). Not downloaded; PI should contact the authors. Not DocVQA-family data, but built on the InfographicVQA design.", acquire=False),
 "viinfographicsvqa_news": d(Q, "139k QA with 'explanation' and 'type' fields and 37 GB of images; annotation provenance undocumented and likely LLM-generated. Held until provenance is established.", acquire=False),
 "viocrvqa": d(R, "Book-cover OCR-VQA, not documents; licence UNKNOWN.", acquire=False),
 "vi_ocr_vqa_lr_ai": d(R, "Book-cover OCR-VQA derivative; not documents.", acquire=False),
 "viet_ocr_vqa_flash2": d(BA, "Manual gate; not requested.", acquire=False),
 "openvivqa": d(R, "Natural-scene VQA, not documents.", acquire=False),
 "vitextvqa": d(BA, "Auto gate requires acceptance of terms by the PI; also scene-text rather than documents.", acquire=False),
 "vaipe_p": d(BL, "Vietnamese prescription images (medical PII risk HIGH) with no licence; not downloaded.", acquire=False),
 "vietnamese_table_vqa": d(A, "See vietnamese_table_vqa_yuukiasuna decision (duplicate record). Real Vietnamese Wikipedia tables rendered as images; QA generated by Gemini-1.5-Flash and therefore machine_candidate_unverified until two humans verify.", "LOW", acquire=True, tasks=["answer_only_vqa"], qa_provenance="machine_candidate_unverified", duplicate_aliases=["vietnamese_table_vqa_yuukiasuna"]),
 "vdoc_trannhiem": d(BL, "Card licence 'other' and answers synthesized by Qwen3.5 (machine labels); 11 GB. Not downloaded.", acquire=False),
 "vqa_vietnamese_charts": d(BL, "No readable card/licence.", acquire=False),
 "vn_financial_report_page_classifier": d(R, "No images.", acquire=False),
 "vietnamese_invoices": d(BA, "Gated (auto): acceptance of terms is the PI's decision; 1,159 real-looking invoice images (could not be inspected). Priority access request.", acquire=False),
 "vietnamese_handwriting_line_ocr": d(R, "Handwriting line crops, licence unknown; not document pages.", acquire=False),
 "uit_hwdb_vietnamese_ocr": d(R, "Handwriting; licence unknown; off domain.", acquire=False),
 "historical_vietnamese_newspaper_ocr": d(D, "Only 50 historical scans (CC-BY-NC-4.0): too small to count toward quotas; usable for OCR development.", acquire=False),
 "qwen_vl_vietnamese_ocr": d(BG, "Name and structure suggest model-generated labels; no licence.", acquire=False),
 "vietnamese_math_exam_ocr": d(BA, "Manual gate; math exams are off domain.", acquire=False),
 "vietnamese_legal_ocr_synthetic": d(R, "Synthetic TRDG renders.", acquire=False),
 "vietnamese_ocr_daominhwysi": d(BL, "Single zip with no card or licence.", acquire=False),
 "vietocr_dataset_sonchuate": d(BL, "No licence; likely line-crop OCR training data.", acquire=False),
 "vietnamesevqa_thesis_data": d(BL, "Licence 'other' and undocumented.", acquire=False),
 "vi_opendocvqa": d(BA, "GitHub README has no download link, counts or licence (author contact only). Title suggests Vietnamese open-domain structured-document VQA: worth contacting the authors.", acquire=False),
})
# C3 records that duplicate a C2 record (same HF repo): keep one row, list aliases
DUPLICATE_OF = {
 "vietnamese_table_vqa_yuukiasuna": "vietnamese_table_vqa", "v_doc_vietnamese_document_reasoning_trannhiem": "vdoc_trannhiem",
 "vqa_vietnamese_charts_zenng2812": "vqa_vietnamese_charts", "vietnamese_financial_report_page_classifier_zenng2812": "vn_financial_report_page_classifier",
 "vietnamese_invoices_n9h1ax": "vietnamese_invoices", "vivid_docmatix_multilingual": None,
}
if __name__ == "__main__":
    import json
    out = {k: v for k, v in DECISIONS.items() if k not in DUPLICATE_OF or DUPLICATE_OF[k] is None}
    for k, v in DUPLICATE_OF.items():
        if v:
            out[k] = {"status": DECISIONS[v]["status"], "rationale": "duplicate record of " + v, "duplicate_of": v,
                      "starlight_bind_overlap_risk": "UNKNOWN", "inclusion": {}}
    json.dump(out, open("data/p3/source_decisions.json", "w"), indent=2, ensure_ascii=False, sort_keys=True)
    print(len(out))
