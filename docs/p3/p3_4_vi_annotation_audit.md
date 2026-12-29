# P3.4 — Native Vietnamese Annotation Audit & Candidate Batch

> **Status:** `P3_4_ANNOTATION_CANDIDATES_READY_PENDING_HUMAN_REVIEW`  
> **Branch:** `feat/p3-dataset-foundation` (CPU-only, `INFERENCE_AUTHORIZED = false`, not frozen)

## 1. Existing Canonical Vietnamese Inventory (`p3-b8b76404f1`)

| Source | Canonical Docs | License Status | Existing Annotations | Provenance |
| --- | ---: | --- | --- | --- |
| **`VietFinTab`** | `10,383` | `non_commercial_research` | `1,000` `ocr_regions` (`987` eligible >= 4 regions, `pixel_original_image`) | Publisher-provided |
| **`VietnameseTableVQA`** | `1,309` | `needs_review` | `1,309` `vqa` | `machine_candidate_unverified` (Gemini — **excluded** from verified target) |
| **`VnPDFFinancial`** | `401` | `permitted_research` | None (`ocr`/`kie`/`vqa` unavailable) | Unannotated |

## 2. Lane B — Deterministic Candidate Batch (`private/p3/annotations/vi_candidates_p3_4/`, git-ignored)

Built deterministically via `scripts/p3/vi_candidate_batch.py` from `987` eligible `VietFinTab` OCR documents across **`157` unique document families** (max 3 docs/family):

| Task | Pilot Target | Candidates Generated | Human Verified | Provenance |
| --- | ---: | ---: | ---: | --- |
| **VI OCR** | `150` | **`150`** | `0` | `deterministic_candidate_from_ocr` |
| **VI KIE** | `150` | **`150`** | `0` | `deterministic_candidate_from_ocr` |
| **VI Answer-only VQA** | `300` | **`300`** | `0` | `deterministic_candidate_from_ocr` |
| **VI Grounded VQA** | `150` | **`150`** | `0` | `deterministic_candidate_from_ocr` (`pixel_xyxy`) |

## 3. Human Review Results (`193` Decisions Exported)

| Task | Accept (Human-Verified) | Edit | Ambiguous | Reject | Total Reviewed |
| --- | ---: | ---: | ---: | ---: | ---: |
| **VI KIE** | **`107`** | `29` | `8` | `7` | `151` |
| **VI Grounded VQA** | **`31`** | `0` | `9` | `0` | `40` |
| **VI Answer-only VQA** | **`2`** | `0` | `0` | `0` | `2` |
| **Total** | **`140`** | `29` | `17` | `7` | **`193`** |

- Accepted records saved to `private/p3/annotations/vi_candidates_p3_4/verified_vi_human_accepted_v1.jsonl` (git-ignored).
- **Root-cause finding from human review:** The deterministic heuristic failed to parse **2-tier hierarchical column headers** (parent date/unit spanning sub-columns) and **2-tier row groups** (e.g., `"Các khoản phải thu"` vs `"Các khoản phải trả"`). Human review is **paused** until a proper hierarchical table-structure parser is in place.

> **Update:** full-batch re-review and the two-tier parser are in `p3_4_label_review.md`. The 140 accepted records need re-review before use.

## 4. Remaining External Blockers Before Freeze

1. **Human review of the v3 batch** (`vi_candidates_p3_5`), including a digit-by-digit check of values.
2. **Human adjudication** of the `71` private L2 overlap packets (`1` proposed overlap).
3. **Signed cross-project exclusion inventories** from `BIND-Natural`, `BIND-v14-eval`, `SCOPE`, `STARLIGHT-Bench`, `STARLIGHT-TEMPO`, and `STARLIGHT-confirm`.
4. **License resolution** for `VietFinTab` (`non_commercial_research`) and `VietnameseTableVQA` (`needs_review`).
