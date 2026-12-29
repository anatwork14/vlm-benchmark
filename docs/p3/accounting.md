# P3.1 accounting — build `p3-b8b76404f1`

Counts only.

Image records 38318; unique images 37710.

## Stages

| Stage | Images | VI | EN | Other | Families | Split groups | Native QA | Machine QA | VI+EN deficit | VI deficit | EN deficit | Native QA deficit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| decoded | 38318 | 12093 | 25225 | 1000 | 24520 | 23202 | 27513 | 29326 | 0 | 0 | 0 | 2487 |
| eligible_publisher_split | 14000 | 10787 | 3029 | 184 | 3385 | 3159 | 2599 | 2111 | 0 | 0 | 0 | 27401 |
| annotation_ready | 2818 | 1003 | 1631 | 184 | 1974 | 1796 | 2599 | 286 | 3366 | 1997 | 1369 | 27401 |
| internal_dedup | 2800 | 990 | 1626 | 184 | 1969 | 1796 | 2595 | 286 | 3384 | 2010 | 1374 | 27405 |
| external_isolation | 2473 | 777 | 1588 | 108 | 1818 | 1688 | 2537 | 286 | 3635 | 2223 | 1412 | 27463 |
| language_in_scope | 2365 | 777 | 1588 | 0 | 1710 | 1582 | 2537 | 286 | 3635 | 2223 | 1412 | 27463 |
| candidate | 2365 | 777 | 1588 | 0 | 1710 | 1582 | 2537 | 286 | 3635 | 2223 | 1412 | 27463 |
| verified | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6000 | 3000 | 3000 | 30000 |
| cleared | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6000 | 3000 | 3000 | 30000 |
| frozen | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6000 | 3000 | 3000 | 30000 |

Human-authored and human-verified machine QA: 0 at every stage.

The `candidate` stage needs source-native annotation. Images with the candidate role, before that requirement (duplicates excluded), are listed by source below.

## Candidate-role images by source, domain, language

| Source / domain / language | Images |
|---|---:|
| CORD / receipts_invoices / other | 108 |
| ChartQA / charts_infographics / en | 2385 |
| MMDocBench / charts_infographics / en | 193 |
| MMDocBench / tables / en | 86 |
| SROIE / receipts_invoices / en | 320 |
| TAT-DQA / financial_documents / en | 2 |
| VietFinTab / tables / vi | 7950 |
| VietnameseTableVQA / tables / vi | 3 |
| VnPDFFinancial / financial_documents / vi | 401 |

## Vietnamese attrition

| Source | decoded | eligible_publisher_split | annotation_ready | internal_dedup | external_isolation | language_in_scope | candidate | verified | cleared | frozen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| VietFinTab | 10383 | 10383 | 1000 | 987 | 774 | 774 | 774 | 0 | 0 | 0 |
| VietnameseTableVQA | 1309 | 3 | 3 | 3 | 3 | 3 | 3 | 0 | 0 | 0 |
| VnPDFFinancial | 401 | 401 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Primary exclusion (mutually exclusive)

| Source | Reason | Images |
|---|---|---:|
| VietFinTab | external_pending_adjudication | 213 |
| VietFinTab | language_or_lineage_not_verified | 774 |
| VietFinTab | no_source_native_annotation | 9383 |
| VietFinTab | pixel_duplicate_of_another_record | 13 |
| VietnameseTableVQA | language_or_lineage_not_verified | 3 |
| VietnameseTableVQA | publisher_train_split_conflict_or_reserved | 1306 |
| VnPDFFinancial | no_source_native_annotation | 401 |

### Overlapping flags

| Source | Reason | Images |
|---|---|---:|
| VietFinTab | external_pending_adjudication | 2348 |
| VietFinTab | no_source_native_annotation | 9383 |
| VietFinTab | pixel_duplicate_of_another_record | 85 |
| VietnameseTableVQA | external_pending_adjudication | 28 |
| VietnameseTableVQA | no_source_native_annotation | 1 |
| VietnameseTableVQA | publisher_train_split_conflict_or_reserved | 1306 |
| VnPDFFinancial | no_source_native_annotation | 401 |

### VietFinTab structure

- issuers: 13
- reports: 161
- reporting_periods: 13
- original_documents: 161
- pages: UNKNOWN (source gives tables only)
- tables: 10383
- ocr_annotated_tables: 1000
- internal_identity_groups: 160
- split_groups: 49

Effect of hold granularity (information only; policy unchanged):

| Unit | Units | With external L2+ | Free units | Free images |
|---|---:|---:|---:|---:|
| table | 10383 | 7 | 10376 | 10376 |
| report | 161 | 7 | 154 | 9828 |
| issuer | 13 | 2 | 11 | 8052 |

## P1 overlap

11363 images show some signal against the P1 pool; only the L4 rows are identical copies (L1 and L2 are look-alikes). 670 of them sit in a group held by P1's prior rule.

| Level / role / source | Images |
|---|---:|
| L1 / development / CORD | 104 |
| L1 / development / ChartQA | 4658 |
| L1 / development / MMDocBench | 8 |
| L1 / development / SROIE | 66 |
| L1 / development / TAT-DQA | 1100 |
| L1 / development / VietnameseTableVQA | 284 |
| L1 / evaluation_candidate / CORD | 23 |
| L1 / evaluation_candidate / ChartQA | 608 |
| L1 / evaluation_candidate / MMDocBench | 33 |
| L1 / evaluation_candidate / SROIE | 36 |
| L1 / evaluation_candidate / TAT-DQA | 1 |
| L1 / evaluation_candidate / VietFinTab | 2222 |
| L1 / evaluation_candidate / VnPDFFinancial | 102 |
| L1 / quarantine / CORD | 29 |
| L1 / quarantine / ChartQA | 3 |
| L1 / quarantine / SROIE | 1 |
| L1 / quarantine / TAT-DQA | 67 |
| L1 / quarantine / VietFinTab | 589 |
| L1 / quarantine / VietnameseTableVQA | 12 |
| L2 / development / ChartQA | 15 |
| L2 / development / SROIE | 129 |
| L2 / development / TAT-DQA | 151 |
| L2 / development / VietnameseTableVQA | 7 |
| L2 / evaluation_candidate / ChartQA | 5 |
| L2 / evaluation_candidate / SROIE | 37 |
| L2 / evaluation_candidate / VietFinTab | 427 |
| L2 / quarantine / SROIE | 41 |
| L2 / quarantine / TAT-DQA | 9 |
| L2 / quarantine / VietFinTab | 95 |
| L4 / development / MMDocBench | 190 |
| L4 / development / SROIE | 6 |
| L4 / evaluation_candidate / MMDocBench | 86 |
| L4 / evaluation_candidate / SROIE | 89 |
| L4 / evaluation_candidate / VietFinTab | 81 |
| L4 / quarantine / MMDocBench | 22 |
| L4 / quarantine / SROIE | 6 |
| L4 / quarantine / VietFinTab | 21 |

## Weak-similarity-only records

11497 records re-evaluated.

| New level / disposition | Images |
|---|---:|
| L0 / group_member_evidence | 8 |
| L0 / released_but_not_candidate_development | 4497 |
| L0 / released_to_candidate | 745 |
| L1 / group_member_evidence | 2 |
| L1 / released_but_not_candidate_development | 5421 |
| L1 / released_to_candidate | 821 |
| L2 / own_evidence_L2plus | 3 |

### All records, before to after

| Transition | Images |
|---|---:|
| cross_project_hold/quarantine -> L0/cross_project_hold/quarantine | 17 |
| cross_project_hold/quarantine -> L0/unresolved/development | 4584 |
| cross_project_hold/quarantine -> L0/unresolved/evaluation_candidate | 1419 |
| cross_project_hold/quarantine -> L1/cross_project_hold/quarantine | 30 |
| cross_project_hold/quarantine -> L1/unresolved/development | 5512 |
| cross_project_hold/quarantine -> L1/unresolved/evaluation_candidate | 914 |
| cross_project_hold/quarantine -> L2/cross_project_hold/quarantine | 101 |
| quarantined/quarantine -> L0/cross_project_hold/quarantine | 2033 |
| quarantined/quarantine -> L0/unresolved/development | 1047 |
| quarantined/quarantine -> L0/unresolved/evaluation_candidate | 6602 |
| quarantined/quarantine -> L1/cross_project_hold/quarantine | 403 |
| quarantined/quarantine -> L1/unresolved/development | 613 |
| quarantined/quarantine -> L1/unresolved/evaluation_candidate | 883 |
| quarantined/quarantine -> L2/cross_project_hold/quarantine | 41 |
| quarantined/quarantine -> L2/quarantined/quarantine | 7 |
| quarantined/quarantine -> L4/quarantined/quarantine | 133 |
| unresolved/development -> L0/unresolved/development | 12259 |
| unresolved/evaluation_candidate -> L0/unresolved/evaluation_candidate | 1720 |

## QA conservation

| Source | Raw QA | Canonical | Quarantined | Collapsed | Unaccounted |
|---|---:|---:|---:|---:|---:|
| ChartQA | 32719 | 32392 | 149 | 178 | 0 |
| MMDocBench | 1361 | 1361 | 0 | 0 | 0 |
| TAT-DQA | 16558 | 16545 | 10 | 3 | 0 |
| VietnameseTableVQA | 6545 | 6541 | 1 | 3 | 0 |

| Source | Raw image records | Canonical | Balanced |
|---|---:|---:|---|
| CORD | 1000 | 1000 | True |
| MMDocBench | 598 | 598 | True |
| SROIE | 987 | 987 | True |
| VietFinTab | 10383 | 10383 | True |
| VnPDFFinancial | 401 | 401 | True |
