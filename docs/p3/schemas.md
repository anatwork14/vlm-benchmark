# P3 canonical schemas

Implemented in `scripts/p3/schema.py` (`SCHEMA_VERSION = "p3-canonical-1"`) and enforced by `scripts/p3/validate.py`.

## Canonical document (one row per page image, `documents.jsonl`)

Required: `canonical_document_id`, `document_family_id`, `page_id`, `source_dataset`, `source_revision`, `original_source_id`, `upstream_source_id`, `original_split`, `domain`, `language`, `language_verification`, `image_path`, `image_width`, `image_height`, `file_sha256`, `pixel_sha256`, `perceptual_hashes` (`ahash`, `dhash`, `phash`), `annotation_types`, `annotation_provenance`, `license_status`, `privacy_status`, `lineage_status`, `split_group_id`, `review_status`, `inference_authorization` (`authorized` must be `false`).

Added by the builder: `role` (`engineering_fixture|development|evaluation_candidate|frozen_evaluation|quarantine`), `confirmed_group_id`, `diversity_key`, `pii_regex_flags` (screening only), `origin`.

Enumerations: domains `receipts_invoices, financial_documents, tables, forms_structured, charts_infographics, general_documents`; languages `vi, en, other, unknown` with verification `unverified|source_stated|heuristic_script|human_verified`; licence `UNKNOWN|permitted_research|non_commercial_research|share_alike_research|needs_review|blocked`.

`pixel_sha256 = sha256(str((w,h)) + RGB bytes)` is identical to the P1 definition, so P1 and P3 inventories compare directly. Annotation state is `available|unavailable|unverified` per type (`ocr_regions`, `ocr_transcript`, `kie`, `vqa`, `grounded_evidence`).

## Annotation files (`annotations/*.jsonl`)

* **OCR** — regions with `text_original`, `text_nfc` (must equal NFC of the original), `bbox` in original-image pixels or `polygon`, `region_type`, `language`, `numeric_spans`, `vi_diacritic_count`. Transcript-only pages use `status: transcript_only` with `transcript` and `transcript_nfc`.
* **KIE** — `source_native_schema`, fields with `field_name`, `value_original`, `field_type`, `entity_id`, `evidence_status` (`none|source_native|matched_unverified|human_verified`), optional `evidence_bbox`, `canonical_value` only with a justification.
* **VQA** — `question_original`, `answers_original`, `answer_type`, `question_language`, `category`, `answerability`, `provenance` (`source_native|newly_authored_human|machine_candidate_unverified|machine_candidate_human_verified`), `evidence`. A grounded evidence region stores `bbox_px`, `bbox_norm`, `source_coordinate_space` and `conversion_provenance`; the validator re-checks px/normalized round trip (tolerance 1 px).

## Eligibility

Seven independent task flags (`ocr`, `region_ocr`, `document_ocr`, `standard_kie`, `grounded_kie`, `answer_only_vqa`, `grounded_vqa`). Each reports `annotation_ready` (source-native or verified annotation exists) and `eligible` (additionally requires licence, privacy and lineage gates to be open). A document may be eligible for one task and not another. No flag authorizes inference.

## Validation error codes

`E_DUP_CANON_ID, E_DUP_QUESTION_ID, E_MISSING_IMAGE, E_CORRUPT_IMAGE, E_DIM_MISMATCH, E_HASH_MISMATCH, E_SCHEMA, E_ANNOTATION, E_UTF8, E_NFC, E_BBOX, E_COORD_CONVERSION, E_PROVENANCE, E_DUP_ALIAS, E_FAMILY_LEAK, E_GROUP_LEAK, E_CROSS_PROJECT_EXACT, E_CROSS_PROJECT_DERIVED, E_NO_ISOLATION, E_LICENSE, E_UNAUTHORIZED_INFERENCE, E_REQUEST_LEAK, E_ORPHAN_ANNOTATION, E_PATH_ESCAPE`.

## Compatibility with P1/P2

`scripts/p3/requests.py` emits label-free requests with exactly the `docfaith` request keys (`id,image,task,prompt,language`). Real records remain rejected by `docfaith.evaluate.validate` and `docfaith.inference.preflight` unless `allow_unverified=True` for structural checks; P3 does not relax either guard.
