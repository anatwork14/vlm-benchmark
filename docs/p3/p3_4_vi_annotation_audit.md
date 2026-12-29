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

## 3. Remaining External Blockers Before Freeze

1. **Human review & adjudication** of the `750` Vietnamese candidate instances (`pending_human_review`).
2. **Human adjudication** of the `71` private L2 overlap packets (`1` proposed overlap).
3. **Signed cross-project exclusion inventories** from `BIND-Natural`, `BIND-v14-eval`, `SCOPE`, `STARLIGHT-Bench`, `STARLIGHT-TEMPO`, and `STARLIGHT-confirm`.
4. **License resolution** for `VietFinTab` (`non_commercial_research`) and `VietnameseTableVQA` (`needs_review`).
