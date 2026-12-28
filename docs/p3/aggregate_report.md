# P3 aggregate report — build `p3-c03d6d36df`

Sanitized aggregate: counts only; no document content or ids.

## Counts (never conflated)

| Count | Value |
|---|---:|
| original_source_documents | 38318 |
| independent_document_families | 24520 |
| canonical_page_images | 38318 |
| derived_images | 0 |
| ocr_text_regions | 199190 |
| kie_fields | 17461 |
| native_qa_pairs | 27526 |
| newly_authored_qa_pairs | 0 |
| machine_candidate_unverified_qa_pairs | 29330 |
| machine_candidate_human_verified_qa_pairs | 0 |
| grounded_qa_pairs | 17160 |
| evaluation_requests | 0 |
| cleared_evaluation_samples | 0 |
| unique_qa_question_ids | 56856 |

Language (images): `{'en': 25225, 'other': 1000, 'vi': 12093}`  
Domain (images): `{'charts_infographics': 21182, 'receipts_invoices': 1987, 'financial_documents': 3257, 'general_documents': 100, 'tables': 11792}`  
Roles: `{'development': 12259, 'quarantine': 24339, 'evaluation_candidate': 1720}`  
Lineage: `{'unresolved': 13979, 'cross_project_hold': 12577, 'quarantined': 11762}`

## Per-task eligibility

`annotation_ready` = verified source-native annotation exists. `eligible_after_gates` additionally requires licence, privacy and lineage clearance. Neither authorizes inference.

| Task | annotation_ready | eligible_after_gates |
|---|---:|---:|
| ocr | 7029 | 0 |
| region_ocr | 5721 | 0 |
| document_ocr | 7029 | 0 |
| standard_kie | 1987 | 0 |
| grounded_kie | 1000 | 0 |
| answer_only_vqa | 25491 | 0 |
| grounded_vqa | 2944 | 0 |

Open gates on documents: `{'license_needs_review': 23178, 'lineage_unresolved': 13979, 'privacy_pending_review': 36210, 'lineage_cross_project_hold': 12577, 'privacy_potential_pii_flagged': 2108, 'lineage_quarantined': 11762}`

## Gap to target

`{'images_vs_6000': 0, 'qa_vs_30000': 2474, 'vi_images_vs_3000': 0, 'en_images_vs_3000': 0}` vs targets `{'images': 6000, 'qa': 30000, 'vi_images': 3000, 'en_images': 3000, 'per_domain': 1000, 'qa_per_image': 5}`

Candidate images with any annotation: 1718; independence of candidates: `{'images': 1720, 'independent_groups': 1660, 'document_families': 1720}`

Pool selection vs 500/cell quota: `{'selected': 653, 'reserve': 125, 'shortfall_by_cell_vs_500': {'en|financial_documents': 500, 'en|forms_structured': 500, 'en|general_documents': 500, 'en|receipts_invoices': 348, 'en|tables': 500, 'vi|charts_infographics': 500, 'vi|financial_documents': 500, 'vi|forms_structured': 500, 'vi|general_documents': 500, 'vi|receipts_invoices': 500, 'vi|tables': 499}}`

## QA

Provenance: `{'machine_candidate_unverified': 29330, 'source_native': 27526}`  
Category coverage: `{'unclassified': 19416, 'arithmetic_reasoning': 21932, 'multi_step_reasoning': 1969, 'numerical_comparison': 4716, 'spatial_reasoning': 678, 'direct_text_recognition': 107, 'single_region_lookup': 4202, 'entity_extraction': 851, 'repeated_value_disambiguation': 1741, 'multi_region_retrieval': 1175, 'key_value_association': 1, 'row_column_association': 68}`

## Isolation

`{'state': 'BLOCKED_PENDING_LINEAGE_REVIEW', 'status_axes': {'annotation_independence': 'UNKNOWN', 'cross_project_independence': 'FAIL_CONFIRMED_OVERLAP_PRESENT', 'internal_independence': 'FAIL_UNRESOLVED', 'missing_references': ['BIND-Natural', 'SCOPE', 'STARLIGHT-Bench', 'STARLIGHT-TEMPO'], 'model_pretraining_contamination': 'UNKNOWN', 'upstream_dataset_overlap': 'UNKNOWN'}, 'missing_references': ['BIND-Natural', 'SCOPE', 'STARLIGHT-Bench', 'STARLIGHT-TEMPO'], 'internal_pair_relations': {'exact_duplicate': 667, 'same_source_document': 13793, 'unresolved_relationship': 6003}, 'cleared_for_transfer_or_confirmation': 0, 'lineage_counts': {'cross_project_hold': 12577, 'quarantined': 11762, 'unresolved': 13979}, 'role_counts': {'development': 12259, 'evaluation_candidate': 1720, 'quarantine': 24339}}`

## PII regex flags (screening only, not a PII verdict)

`{'tax_or_reg_id': 739, 'long_digit_seq': 980, 'phone': 1276, 'url': 114, 'email': 41}`

## Property distributions

```
{'language': {'en': 25225, 'other': 1000, 'vi': 12093}, 'domain': {'charts_infographics': 21182, 'financial_documents': 3257, 'general_documents': 100, 'receipts_invoices': 1987, 'tables': 11792}, 'source': {'CORD': 1000, 'ChartQA': 20882, 'MMDocBench': 598, 'SROIE': 987, 'TAT-DQA': 2758, 'VietFinTab': 10383, 'VietnameseTableVQA': 1309, 'VnPDFFinancial': 401}, 'role': {'development': 12259, 'evaluation_candidate': 1720, 'quarantine': 24339}}
```

`INFERENCE_AUTHORIZED = false`
