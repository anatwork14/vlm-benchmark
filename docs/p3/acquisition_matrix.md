# P3.2 acquisition matrix (targeted discovery)

Scope: public web research and read-only metadata. No data files were downloaded, no terms were accepted, no gated access was requested. Registry decisions were read from `data/p3/source_registry.json` first, and rejected or blocked sources are not re-decided here without new evidence.

Evidence labels:
- **verified (P3)**: counts or licence from Agent B's build or registry.
- **verified (metadata)**: read from a Hugging Face API or card, or an arXiv abstract, in this session.
- **search claim**: from a web-search snippet only; not checked at source.
- **UNKNOWN**: not found. Nothing is guessed.

## 1. Already in the registry (not re-decided)

| Source | Status | Relevance | Note |
|---|---|---|---|
| VietFinTab | ACCEPT_CANDIDATE (verified P3) | VI financial tables; 10,383 images; 13 issuers; 1,000 with labels | Native OCR regions; 9,383 images have no annotation |
| VnPDFFinancial | ACCEPT_CANDIDATE (verified P3) | VI bank reports; 401 pages | Transcripts only; no native QA |
| VietnameseTableVQA | ACCEPT_CANDIDATE, machine QA | VI tables; 6,545 rows | Gemini-generated QA; see machine-QA study |
| ViInfographicVQA (vi_infographicvqa) | BLOCKED_LICENSE | VI infographics; 6,747 images; 20,409 human-verified QA (registry) | Highest-value VI doc VQA. Blocked on licence. PI decision needed |
| viinfographicsvqa_news | QUARANTINE | VI, 139k QA with explanation/type fields | Provenance unverified |
| MC-OCR 2021 receipts | BLOCKED_LICENSE | VI receipts (mobile capture) | Exact target domain. Licence blocks |
| vietnamese_invoices | BLOCKED_ACCESS | VI invoices, 1,159 images | Gated; acceptance is the PI's decision |
| vitextvqa | BLOCKED_ACCESS | VI scene text (not documents) | Gated |
| vdoc_trannhiem | BLOCKED_LICENSE | VI/EN documents | Licence "other"; machine-synthesised answers |
| FUNSD | BLOCKED_LICENSE | EN forms | No licence on mirror |
| SROIE, CORD, TAT-DQA, ChartQA, MMDocBench, CharXiv, DocLayNet | ACCEPT_CANDIDATE / in build | EN receipts, financial, charts, layout | Already in P3 build |
| DocVQA, InfographicVQA | DEVELOPMENT_ONLY | DocVQA family | Project policy |

## 2. New candidates found in this session

| Candidate | Official URL / ID | Revision | Licence | Images | QA / OCR / KIE | Annotation origin | Access gate | Overlap risk | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| ReceiptVQA (LiGT paper, arXiv 2502.19202) | arxiv.org/abs/2502.19202 (verified metadata); release location UNKNOWN | UNKNOWN | UNKNOWN (an earlier version reportedly research-only: search claim, not checked) | 9,000+ receipts (abstract) | 60,000+ QA (abstract) | human-annotated per abstract (verified metadata) | UNKNOWN | UNKNOWN; receipts may overlap MC-OCR (unchecked) | **PENDING**: find the official release and licence. Potentially the largest VI receipt VQA |
| Viet-Receipt-VQA (5CD-AI) | huggingface.co/datasets/5CD-AI/Viet-Receipt-VQA | UNKNOWN | UNKNOWN | ~2,034 receipts (search claim, from MC-OCR) | ~2K QA (search claim) | UNKNOWN | **Authentication error** from the Hub API (verified metadata). Treated as gated or private; not authenticated | **HIGH**: derived from MC-OCR 2021, which is registry-blocked | **BLOCKED_ACCESS / lineage**. Do not pursue |
| ChartTableViVQA (AACL 2026) | aclanthology.org/2026.aacl-long.5 (search claim) | UNKNOWN | UNKNOWN | UNKNOWN | image-question-answer; instruction text (search claim) | UNKNOWN | UNKNOWN | UNKNOWN | **PENDING**: charts (priority E), VI. Check the paper's data link |
| ViFoodLabel | data.mendeley.com/datasets/v97x4ys84h/1 (search claim) | UNKNOWN | code MIT; dataset licence not seen | ~550 smartphone photos (search claim) | KIE (search claim) | UNKNOWN | UNKNOWN | UNKNOWN | **LOW**: food-product labels, not forms or receipts |
| VNProductKIE | SOICT 2025 paper (search claim) | UNKNOWN | UNKNOWN | UNKNOWN | KIE (search claim) | UNKNOWN | UNKNOWN | UNKNOWN | **LOW**: product packaging |
| UIT-DODV | UNKNOWN (search claim cited arXiv 2410.13305; that ID is an unrelated paper on historical OCR correction, verified metadata) | UNKNOWN | UNKNOWN | UNKNOWN | bounding boxes for layout objects only (search claim) | UNKNOWN | UNKNOWN | UNKNOWN | **UNKNOWN**: no QA; layout only. Deprioritised |
| VN-DoC | UNKNOWN (survey claim only) | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | **UNKNOWN**: public availability unverified |
| SDL synthetic VI documents | arXiv 2106.15117 (search claim) | — | — | ~320k synthetic | layout | synthetic | — | — | **REJECT**: synthetic renders |
| Form-NLU | HF mirror `ydin0771/formnlu` (verified metadata) | UNKNOWN | mirror card says afl-3.0 (verified metadata; original release unverified) | UNKNOWN: mirror has README only, no data files | key-value (search claim) | UNKNOWN | open (mirror) | UNKNOWN | **PENDING**: the mirror holds no data. Find the original release |
| FUNSD+ | UNKNOWN (search claim) | UNKNOWN | UNKNOWN | 1,113 docs (search claim) | key-value (search claim) | relabelled FUNSD (search claim) | UNKNOWN | **HIGH**: same images as FUNSD, which is registry-blocked | **BLOCKED_LICENSE / lineage**. Do not pursue |
| Payment-Invoice | UNKNOWN (search claim) | UNKNOWN | UNKNOWN | 535 digital-born forms (search claim) | key-value (search claim) | UNKNOWN | UNKNOWN | UNKNOWN | **REJECT for scanned-form target**: digital-born |
| BoundingDocs | huggingface.co/datasets/letxbe/BoundingDocs, sha `5a94726373f4ca31c03296ff94835f5cb8dbf1e2` | verified | cc-by-4.0 (verified metadata) | 48,151 docs; 237,437 pages (card) | 249,016 QA (card), reformulated from IE labels (card) | programmatic reformulation of 11 public datasets (card) | open | **HIGH**: consolidates 11 upstream datasets; lineage not per-image | **REJECT for now**: 190 GB download; English-dominant with no Vietnamese in the language list; lineage. Revisit only for a grounded-VQA probe on a lineage-audited subset |
| BBox-DocVQA (arXiv 2511.15090) | arxiv.org/abs/2511.15090 (search claim) | UNKNOWN | UNKNOWN (no Hub dataset found by search) | 3.6K docs (search claim) | 32K QA with region boxes, automated then human-verified (search claim) | mixed | UNKNOWN | **UNKNOWN**: upstream likely DocVQA-family; not checked | **PENDING**: check source documents and lineage before any download |
| TRIG-Bench | paper only (search claim) | UNKNOWN | UNKNOWN | UNKNOWN | 800 QA, human-collected from DocVQA, ChartQA, InfographicsVQA, TRINS (search claim) | human, with boxes (search claim) | UNKNOWN | **HIGH**: upstream includes DocVQA family and ChartQA | **REJECT for new acquisition**: small; overlap with existing families |

## 3. Priority answers against the mission

1. **Vietnamese document VQA.** The only VI receipt VQA with annotation origin verified is ReceiptVQA, pending its licence and release location. Viet-Receipt-VQA is an MC-OCR derivative behind an access error. The verified highest-value VI doc VQA, ViInfographicVQA (20,409 human-verified QA), is blocked by licence in the registry.
2. **Vietnamese forms.** No verified candidate. The forms search found no VI key-value dataset with a stated open licence. Gap confirmed, not filled.
3. **Vietnamese receipts and invoices.** MC-OCR 2021 (blocked), Viet-Receipt-VQA (access error, MC-OCR lineage), vietnamese_invoices (gated). ReceiptVQA is the only candidate that could add new receipts, and it is pending.
4. **Vietnamese general documents.** UIT-DODV (layout only, no QA, licence unknown, arXiv citation wrong). No verified native-QA candidate.
5. **Vietnamese charts and infographics.** ChartTableViVQA is pending. ViInfographicVQA is licence-blocked.
6. **English forms.** Form-NLU's mirror has no data; FUNSD+ overlaps FUNSD, which is blocked. No new verified English forms source.
7. **Grounded document VQA.** BBox-DocVQA (pending lineage and licence), BoundingDocs (rejected for size and lineage), TRIG-Bench (overlap). No verified new grounded source.

## 4. Marginal coverage

Not computed. No new candidate is verified as accessible with a licence that permits research use. Any gain figure would be an estimate on unverified data, so none is given. Coverage gains are 0 until a candidate passes access and licence checks.

## 5. Blockers and decisions for the PI

- Licence decisions on ViInfographicVQA (20,409 human-verified VI QA) would add the most verified value. This is the single largest lever in the registry.
- ReceiptVQA: locate the official release and its licence.
- Gated sources (vietnamese_invoices, vitextvqa, Viet-Receipt-VQA) need a decision on terms. This session has not requested or accepted any gate.

## 6. Sources

- arXiv 2502.19202 (ReceiptVQA / LiGT), arXiv 2511.15090 (BBox-DocVQA), arXiv 2410.13305 (cited wrongly for UIT-DODV; unrelated).
- Hugging Face API metadata: `letxbe/BoundingDocs`, `ydin0771/formnlu`; `5CD-AI/Viet-Receipt-VQA` returned an authentication error.
- Search-result pages cited above are claims unless marked verified.

## Addendum (Agent B, web search only; pages not opened, nothing downloaded)
| Candidate | Why it matters | Status |
|---|---|---|
| ReceiptVQA | Paper abstract reports 9,000+ receipts and 60,000+ manual QA | **PENDING**: no download page or licence found. Ask the authors (IJDAR article 10.1007/s10032-025-00515-z) |
| BuDDIE (arXiv 2404.04003) | English business documents with key-entity extraction and VQA over 1,665 pages; the paper says non-commercial use | **PENDING**: download location and dataset licence not found |
| FinRAGBench-V (arXiv 2505.17471) | English financial QA on pages, model-generated with manual checks | **PENDING**: licence not found; not publisher-human annotation |
| Form-NLU | English-language filings, key/value | **PENDING**, as above |

Gap not filled: no verified, licensed source was found for Vietnamese forms, general documents or charts.
