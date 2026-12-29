# Quarantine propagation, adjudication and isolation coverage

Build `p3-b8b76404f1`. Counts only. Nothing here grants evaluation clearance.

## Role transitions (P3.1 to P3.2)
| before | after | images |
|---|---|---|
| development | development | 24,001 |
| development | quarantine | 14 |
| evaluation_candidate | evaluation_candidate | 11,375 |
| evaluation_candidate | quarantine | 163 |
| quarantine | development | 164 |
| quarantine | evaluation_candidate | 2,336 |
| quarantine | quarantine | 265 |

## Role and evidence-level transitions
| before | after | images |
|---|---|---|
| development / L0 | development / L0 | 17,880 |
| development / L0 | quarantine / L0 | 1 |
| development / L0 | quarantine / L3 | 9 |
| development / L1 | development / L1 | 6,121 |
| development / L1 | quarantine / L3 | 4 |
| evaluation_candidate / L0 | evaluation_candidate / L0 | 9,613 |
| evaluation_candidate / L0 | quarantine / L0 | 2 |
| evaluation_candidate / L0 | quarantine / L3 | 126 |
| evaluation_candidate / L1 | evaluation_candidate / L1 | 1,762 |
| evaluation_candidate / L1 | quarantine / L3 | 35 |
| quarantine / L0 | development / L0 | 49 |
| quarantine / L0 | evaluation_candidate / L0 | 2,000 |
| quarantine / L0 | quarantine / L3 | 1 |
| quarantine / L1 | development / L1 | 96 |
| quarantine / L1 | evaluation_candidate / L1 | 335 |
| quarantine / L1 | quarantine / L3 | 2 |
| quarantine / L2 | development / L1 | 19 |
| quarantine / L2 | evaluation_candidate / L1 | 1 |
| quarantine / L2 | quarantine / L2 | 71 |
| quarantine / L2 | quarantine / L3 | 58 |
| quarantine / L4 | quarantine / L4 | 133 |

## Records held by P1's earlier rule
The rule flags 32 P1 copies directly. P3.1 held 1,866 images in their conservative groups. Their P3.2 roles (other evidence, such as a listed identifier, also applies):

| P3.2 role | images |
|---|---|
| development | 98 |
| evaluation_candidate | 1,730 |
| quarantine | 38 |

The directly flagged copies:

| P3.2 evidence level | role | images |
|---|---|---|
| L2 | quarantine | 30 |
| L3 | quarantine | 2 |

## The 149 P3.1 L2 records
119 had their own image evidence against STARLIGHT or BIND; these were the console's external suspects. The other 30 were L2 only through P1's earlier rule, so they had no suspect image attached and did not appear in that queue. Both kinds are in the queue now.

| source | P3.2 level | role | images |
|---|---|---|---|
| CORD | L1 | development | 19 |
| CORD | L1 | evaluation_candidate | 1 |
| CORD | L2 | quarantine | 3 |
| CORD | L3 | quarantine | 53 |
| ChartQA | L2 | quarantine | 3 |
| MMDocBench | L2 | quarantine | 21 |
| SROIE | L2 | quarantine | 21 |
| SROIE | L3 | quarantine | 5 |
| TAT-DQA | L2 | quarantine | 2 |
| VietFinTab | L2 | quarantine | 13 |
| VietnameseTableVQA | L2 | quarantine | 8 |

## Adjudication ledger (per image and reference)
| origin | automatic verdict | basis | final | entries |
|---|---|---|---|---|
| P1_prior_rule | unresolved | suspect_without_authoritative_identity | L2 | 28 |
| own_evidence | distinct | all_suspects_tied_to_other_documents | L1 | 20 |
| own_evidence | unresolved | suspect_without_authoritative_identity | L2 | 43 |
| source_lineage | same_source | identifier_listed_in_reference | L3 | 235 |

## Unresolved human decisions: 71 images
Private queue `private/p3/review/l2_queue_<build>.jsonl`, Vietnamese and non-development records first. Verdicts go through the console export into `external_adjudications.jsonl`.

| source | images |
|---|---|
| CORD | 3 |
| ChartQA | 3 |
| MMDocBench | 21 |
| SROIE | 21 |
| TAT-DQA | 2 |
| VietFinTab | 13 |
| VietnameseTableVQA | 8 |

## External isolation coverage
| reference | state | images | opaque rows | inventory completeness | detection | revision (content hash) | identifiers listed |
|---|---|---|---|---|---|---|---|
| STARLIGHT | PARTIAL | 1,659 | 0 | unknown: authorized directories only | exact, identifier, perceptual, pixel-checked | 477669d7e72a | 367 |
| STARLIGHT-TEMPO | MISSING | 0 | 0 | none | none | - | 0 |
| STARLIGHT-Bench | MISSING | 0 | 0 | none | none | - | 0 |
| BIND | PARTIAL | 14,177 | 0 | unknown: authorized directories only | exact, identifier, perceptual, pixel-checked | e9c3dc20f02b | 1 |
| BIND-Natural | MISSING | 0 | 0 | none | none | - | 0 |
| SCOPE | MISSING | 0 | 0 | none | none | - | 0 |
| P1 | PARTIAL | 598 | 0 | own prior pool | exact, identifier, perceptual, pixel-checked | a3cf545f6480 | 0 |

Included directories:

- STARLIGHT: `trustworthy-vlm/runs/binding-dev48-50381`, `trustworthy-vlm/runs/binding-rtx3060-smoke`, `trustworthy-vlm/runs/cord-unitprice-screen`, `trustworthy-vlm/runs/starlight-corpus-recovery`, `trustworthy-vlm/runs/starlight-december`, `trustworthy-vlm/runs/starlight-m1-route-value`, `trustworthy-vlm/runs/starlight-m2-assets`, `trustworthy-vlm/runs/starlight-tritask-dev`
- STARLIGHT-TEMPO: none
- STARLIGHT-Bench: none
- BIND: `data/BIND-Dataset-Package-v1`, `data/BIND-Natural-v1/engineering_first10`, `data/bind_p0b_synth96`, `data/bind_p0b_synth96_v2`, `data/bind_p0b_synth96_v3`, `data/bind_p0c_synth96_v4`, `data/bind_v13_diag_hard`, `data/bind_v13_pilot_dev`, `data/bind_v13_pilot_train`, `data/bind_v2_exploration_diag64`, `data/bind_m4_0_previews`
- BIND-Natural: none
- SCOPE: none
- P1: `vlm-benchmark/private/p1/review-v1`, `vlm-benchmark/private/p1/p1-3-v1/mmdoc_images`

Excluded and never opened: `trustworthy-vlm/runs/starlight-tritask-confirm`, `data/bind_v14_pilot_eval_sealed`, `data/BIND-Natural-v1/raw_private`, and any path named sealed, confirm, holdout or raw_private.

Residual uncertainty: the sealed and missing populations, edits that defeat image matching, references that name a record in a form not recognised (only CORD, SROIE and ChartQA identifiers are), and model pretraining data.

Isolation state: **BLOCKED_PENDING_LINEAGE_REVIEW**.
