# P3.1 accounting — build `p3-b8b76404f1`

Counts only.

Image records 38318; unique images 37710.

## Stages

| Stage | Images | VI | EN | Other | Families | Split groups | Native QA | Machine QA | VI+EN deficit | VI deficit | EN deficit | Native QA deficit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| decoded | 38318 | 12093 | 25225 | 1000 | 24520 | 23202 | 27513 | 29326 | 0 | 0 | 0 | 2487 |
| eligible_publisher_split | 14008 | 10787 | 3032 | 189 | 3393 | 3170 | 2596 | 2111 | 0 | 0 | 0 | 27404 |
| annotation_ready | 2826 | 1003 | 1634 | 189 | 1982 | 1807 | 2596 | 286 | 3363 | 1997 | 1366 | 27404 |
| internal_dedup | 2808 | 990 | 1629 | 189 | 1977 | 1807 | 2592 | 286 | 3381 | 2010 | 1371 | 27408 |
| external_isolation | 2520 | 983 | 1451 | 86 | 1695 | 1535 | 2531 | 285 | 3566 | 2017 | 1549 | 27469 |
| language_in_scope | 2434 | 983 | 1451 | 0 | 1609 | 1451 | 2531 | 285 | 3566 | 2017 | 1549 | 27469 |
| candidate | 2434 | 983 | 1451 | 0 | 1609 | 1451 | 2531 | 285 | 3566 | 2017 | 1549 | 27469 |
| verified | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6000 | 3000 | 3000 | 30000 |
| cleared | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6000 | 3000 | 3000 | 30000 |
| frozen | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6000 | 3000 | 3000 | 30000 |

Human-authored and human-verified machine QA: 0 at every stage.

The `candidate` stage needs source-native annotation. Images with the candidate role, before that requirement (duplicates excluded), are listed by source below.

## Candidate-role images by source, domain, language

| Source / domain / language | Images |
|---|---:|
| CORD / receipts_invoices / other | 86 |
| ChartQA / charts_infographics / en | 2382 |
| MMDocBench / charts_infographics / en | 193 |
| MMDocBench / tables / en | 86 |
| SROIE / receipts_invoices / en | 186 |
| TAT-DQA / financial_documents / en | 2 |
| VietFinTab / tables / vi | 10285 |
| VietnameseTableVQA / tables / vi | 3 |
| VnPDFFinancial / financial_documents / vi | 401 |

## Vietnamese attrition

| Source | decoded | eligible_publisher_split | annotation_ready | internal_dedup | external_isolation | language_in_scope | candidate | verified | cleared | frozen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| VietFinTab | 10383 | 10383 | 1000 | 987 | 980 | 980 | 980 | 0 | 0 | 0 |
| VietnameseTableVQA | 1309 | 3 | 3 | 3 | 3 | 3 | 3 | 0 | 0 | 0 |
| VnPDFFinancial | 401 | 401 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Primary exclusion (mutually exclusive)

| Source | Reason | Images |
|---|---|---:|
| VietFinTab | external_pending_adjudication | 7 |
| VietFinTab | language_or_lineage_not_verified | 980 |
| VietFinTab | no_source_native_annotation | 9383 |
| VietFinTab | pixel_duplicate_of_another_record | 13 |
| VietnameseTableVQA | language_or_lineage_not_verified | 3 |
| VietnameseTableVQA | publisher_train_split_conflict_or_reserved | 1306 |
| VnPDFFinancial | no_source_native_annotation | 401 |

### Overlapping flags

| Source | Reason | Images |
|---|---|---:|
| VietFinTab | external_pending_adjudication | 13 |
| VietFinTab | no_source_native_annotation | 9383 |
| VietFinTab | pixel_duplicate_of_another_record | 85 |
| VietnameseTableVQA | external_pending_adjudication | 8 |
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

11363 images show some signal against the P1 pool; only the L4 rows are identical copies (L1 and L2 are look-alikes). 0 of them sit in a group held by P1's prior rule.

| Level / role / source | Images |
|---|---:|
| L1 / development / CORD | 107 |
| L1 / development / ChartQA | 4658 |
| L1 / development / MMDocBench | 8 |
| L1 / development / SROIE | 63 |
| L1 / development / TAT-DQA | 1165 |
| L1 / development / VietnameseTableVQA | 290 |
| L1 / evaluation_candidate / CORD | 18 |
| L1 / evaluation_candidate / ChartQA | 607 |
| L1 / evaluation_candidate / MMDocBench | 33 |
| L1 / evaluation_candidate / SROIE | 24 |
| L1 / evaluation_candidate / TAT-DQA | 1 |
| L1 / evaluation_candidate / VietFinTab | 2810 |
| L1 / evaluation_candidate / VnPDFFinancial | 102 |
| L1 / quarantine / CORD | 31 |
| L1 / quarantine / ChartQA | 4 |
| L1 / quarantine / SROIE | 16 |
| L1 / quarantine / TAT-DQA | 2 |
| L1 / quarantine / VietFinTab | 1 |
| L1 / quarantine / VietnameseTableVQA | 6 |
| L2 / development / ChartQA | 15 |
| L2 / development / SROIE | 143 |
| L2 / development / TAT-DQA | 160 |
| L2 / development / VietnameseTableVQA | 7 |
| L2 / evaluation_candidate / ChartQA | 5 |
| L2 / evaluation_candidate / SROIE | 25 |
| L2 / evaluation_candidate / VietFinTab | 522 |
| L2 / quarantine / SROIE | 39 |
| L4 / development / MMDocBench | 191 |
| L4 / development / SROIE | 5 |
| L4 / evaluation_candidate / MMDocBench | 86 |
| L4 / evaluation_candidate / SROIE | 51 |
| L4 / evaluation_candidate / VietFinTab | 96 |
| L4 / quarantine / MMDocBench | 21 |
| L4 / quarantine / SROIE | 45 |
| L4 / quarantine / VietFinTab | 6 |

## Weak-similarity-only records

11497 records re-evaluated.

| New level / disposition | Images |
|---|---:|
| L0 / group_member_evidence | 1 |
| L0 / released_but_not_candidate_development | 4502 |
| L0 / released_to_candidate | 735 |
| L1 / released_but_not_candidate_development | 5420 |
| L1 / released_to_candidate | 795 |
| L2 / own_evidence_L2plus | 3 |
| L3 / own_evidence_L2plus | 41 |

### All records, before to after

| Transition | Images |
|---|---:|
| cross_project_hold/quarantine -> L0/quarantined/quarantine | 1 |
| cross_project_hold/quarantine -> L0/unresolved/development | 4598 |
| cross_project_hold/quarantine -> L0/unresolved/evaluation_candidate | 1402 |
| cross_project_hold/quarantine -> L1/unresolved/development | 5551 |
| cross_project_hold/quarantine -> L1/unresolved/evaluation_candidate | 884 |
| cross_project_hold/quarantine -> L2/cross_project_hold/quarantine | 31 |
| cross_project_hold/quarantine -> L3/quarantined/quarantine | 110 |
| quarantined/quarantine -> L0/unresolved/development | 1074 |
| quarantined/quarantine -> L0/unresolved/evaluation_candidate | 8568 |
| quarantined/quarantine -> L1/unresolved/development | 685 |
| quarantined/quarantine -> L1/unresolved/evaluation_candidate | 1214 |
| quarantined/quarantine -> L2/cross_project_hold/quarantine | 40 |
| quarantined/quarantine -> L3/quarantined/quarantine | 48 |
| quarantined/quarantine -> L4/quarantined/quarantine | 133 |
| unresolved/development -> L0/unresolved/development | 12257 |
| unresolved/development -> L3/quarantined/quarantine | 2 |
| unresolved/evaluation_candidate -> L0/quarantined/quarantine | 2 |
| unresolved/evaluation_candidate -> L0/unresolved/evaluation_candidate | 1643 |
| unresolved/evaluation_candidate -> L3/quarantined/quarantine | 75 |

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
