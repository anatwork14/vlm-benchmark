# P3 aggregate report — build `p3-b8b76404f1`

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
| native_qa_pairs | 27513 |
| newly_authored_qa_pairs | 0 |
| machine_candidate_unverified_qa_pairs | 29326 |
| machine_candidate_human_verified_qa_pairs | 0 |
| grounded_qa_pairs | 17149 |
| evaluation_requests | 0 |
| cleared_evaluation_samples | 0 |
| unique_qa_question_ids | 56839 |

Language (images): `{'en': 25225, 'other': 1000, 'vi': 12093}`  
Domain (images): `{'charts_infographics': 21182, 'receipts_invoices': 1987, 'financial_documents': 3257, 'general_documents': 100, 'tables': 11792}`  
Roles: `{'development': 24015, 'evaluation_candidate': 11538, 'quarantine': 2765}`  
Lineage: `{'unresolved': 35553, 'cross_project_hold': 2625, 'quarantined': 140}`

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

Open gates on documents: `{'license_needs_review': 23178, 'lineage_unresolved': 35553, 'privacy_pending_review': 36210, 'lineage_cross_project_hold': 2625, 'privacy_potential_pii_flagged': 2108, 'lineage_quarantined': 140}`

## Gap to target

`{'images_vs_6000': 0, 'qa_vs_30000': 27463, 'vi_images_vs_3000': 0, 'en_images_vs_3000': 14}` vs targets `{'images': 6000, 'qa': 30000, 'vi_images': 3000, 'en_images': 3000, 'per_domain': 1000, 'qa_per_image': 5}`

Candidate images with any annotation: 3887; independence of candidates: `{'images': 11538, 'independent_groups': 3051, 'document_families': 3233}`

Pool selection vs 500/cell quota: `{'selected': 1812, 'reserve': 250, 'shortfall_by_cell_vs_500': {'en|financial_documents': 498, 'en|forms_structured': 500, 'en|general_documents': 500, 'en|receipts_invoices': 177, 'en|tables': 414, 'vi|charts_infographics': 500, 'vi|financial_documents': 99, 'vi|forms_structured': 500, 'vi|general_documents': 500, 'vi|receipts_invoices': 500}}`

## QA

Provenance: `{'machine_candidate_unverified': 29326, 'source_native': 27513}`  
Category coverage: `{'unclassified': 19415, 'arithmetic_reasoning': 21927, 'multi_step_reasoning': 1969, 'numerical_comparison': 4713, 'spatial_reasoning': 678, 'direct_text_recognition': 107, 'single_region_lookup': 4198, 'entity_extraction': 851, 'repeated_value_disambiguation': 1739, 'multi_region_retrieval': 1173, 'key_value_association': 1, 'row_column_association': 68}`

## Isolation

`{'state': 'BLOCKED_PENDING_LINEAGE_REVIEW', 'status_axes': {'annotation_independence': 'UNKNOWN', 'cross_project_independence': 'FAIL_CONFIRMED_OVERLAP_PRESENT', 'internal_independence': 'FAIL_UNRESOLVED', 'missing_references': ['BIND-Natural', 'SCOPE', 'STARLIGHT-Bench', 'STARLIGHT-TEMPO'], 'model_pretraining_contamination': 'UNKNOWN', 'upstream_dataset_overlap': 'UNKNOWN'}, 'missing_references': ['BIND-Natural', 'SCOPE', 'STARLIGHT-Bench', 'STARLIGHT-TEMPO'], 'internal_pair_relations': {'exact_duplicate': 667, 'same_source_document': 13793, 'unresolved_relationship': 6003}, 'cleared_for_transfer_or_confirmation': 0, 'lineage_counts': {'cross_project_hold': 2625, 'quarantined': 140, 'unresolved': 35553}, 'role_counts': {'development': 24015, 'evaluation_candidate': 11538, 'quarantine': 2765}}`

## PII regex flags (screening only, not a PII verdict)

`{'tax_or_reg_id': 739, 'long_digit_seq': 980, 'phone': 1276, 'url': 114, 'email': 41}`

## Property distributions

```
{'language': {'en': 25225, 'other': 1000, 'vi': 12093}, 'domain': {'charts_infographics': 21182, 'financial_documents': 3257, 'general_documents': 100, 'receipts_invoices': 1987, 'tables': 11792}, 'source': {'CORD': 1000, 'ChartQA': 20882, 'MMDocBench': 598, 'SROIE': 987, 'TAT-DQA': 2758, 'VietFinTab': 10383, 'VietnameseTableVQA': 1309, 'VnPDFFinancial': 401}, 'role': {'development': 24015, 'evaluation_candidate': 11538, 'quarantine': 2765}}
```

`INFERENCE_AUTHORIZED = false`
