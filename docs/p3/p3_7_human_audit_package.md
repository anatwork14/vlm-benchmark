# P3.7 human-audit package (176 records)

**Status: `HUMAN_REVIEW_PENDING`.** No independent human reviewer is assigned. AI review does not count.

Sample file: `private/p3/archive/p3_6-local-785e223947b1/human_audit_sample.jsonl` (read-only), SHA-256 `c634966168f051449f9699eb75c463e0512fa13e5f2d0a0ac31e86eda5ad1326`.
It is the P3.6 sample, unchanged. It was drawn from the 792-instance population; records added in P3.7 are not in it
and would need their own sample before being called human-audited. Sampling rule, decision rule and procedure:
`p3_6_human_audit_protocol.md`.

P3.7 additions have a separate sample of 189 records drawn by the same rule:
`private/p3/p3_7/qualified/audit_sample_additions.jsonl`. Review them with the same verdicts, and also check every
redacted image for any remaining personal detail.

## Composition by source
| source_dataset | EN ocr | EN kie | EN vqa_answer_only | EN vqa_grounded | VI ocr | VI kie | VI vqa_answer_only | VI vqa_grounded | total |
|---|---|---|---|---|---|---|---|---|---|
| ChartQA | 0 | 0 | 12 | 0 | 0 | 0 | 0 | 0 | 12 |
| MMDocBench | 0 | 0 | 16 | 29 | 0 | 0 | 0 | 0 | 45 |
| TAT-DQA | 2 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 3 |
| ViFoodLabel | 0 | 0 | 0 | 0 | 3 | 5 | 0 | 0 | 8 |
| VietFinTab | 0 | 0 | 0 | 0 | 26 | 24 | 29 | 29 | 108 |

## Composition by annotation provenance
| annotation_provenance | EN ocr | EN kie | EN vqa_answer_only | EN vqa_grounded | VI ocr | VI kie | VI vqa_answer_only | VI vqa_grounded | total |
|---|---|---|---|---|---|---|---|---|---|
| ai_corrected | 0 | 0 | 0 | 0 | 18 | 10 | 5 | 6 | 39 |
| ai_reviewed | 0 | 0 | 0 | 0 | 8 | 14 | 24 | 23 | 69 |
| publisher_human | 0 | 0 | 0 | 0 | 3 | 5 | 0 | 0 | 8 |
| source_native | 2 | 0 | 29 | 29 | 0 | 0 | 0 | 0 | 60 |

## Review instructions
See the image and the gold only. Record one of:
- **ACCEPT**: every character, digit and box that the task scores is right, and the question has one defensible answer.
- **WRONG**: any content error or omission (say which).
- **AMBIGUOUS**: more than one defensible answer or reading.
- **UNVERIFIABLE**: the image does not allow a decision.
Also confirm or overturn the privacy level (`none`, `organisation_only`, `personal`).

## Acceptance and rejection
Per language x task cell, as in the protocol: 0 defects in 29 passes; 1 extends the cell to 59; 2 or more fails it.
Everything except ACCEPT is a defect. An image confirmed as `personal` leaves the population whatever its annotations.

## Disagreement policy
A second human reviews every non-ACCEPT record and a random 20 % of accepted ones. Where the two differ, a third person
decides; until then the record counts as a defect. Report raw agreement and both original verdicts. AI verdicts are
shown to nobody before the human verdicts are fixed.

## Document families in the sample (records per family)

**ChartQA** (12 families): `chartqa:10227.png` 1, `chartqa:12288811007535.png` 1, `chartqa:1366.png` 1, `chartqa:15143133009400.png` 1, `chartqa:16804.png` 1, `chartqa:21881727007008.png` 1, `chartqa:2246.png` 1, `chartqa:35422616009087.png` 1, `chartqa:4211.png` 1, `chartqa:67626600001661.png` 1, `chartqa:OECD_MAGNETIC_RESONANCE_IMAGING_(MRI)_EXAMS_AUT_CAN_GRC_ITA_000003.png` 1, `chartqa:OECD_SCHOOL_PRINCIPALS_ITA_SGP_000000.png` 1

**MMDocBench** (45 families): `mmdoc:CharXiv_03f9632eded86109` 1, `mmdoc:CharXiv_09d645b9f593c5af` 1, `mmdoc:CharXiv_28ea93a8c889c324` 1, `mmdoc:CharXiv_2a9a6c4f3d66a5c0` 1, `mmdoc:CharXiv_37807f8b58300400` 1, `mmdoc:CharXiv_3e9a9c7143f7917b` 1, `mmdoc:CharXiv_41d69f90972b1108` 1, `mmdoc:CharXiv_44801ba6f20770bf` 1, `mmdoc:CharXiv_4684e5f6462ba298` 1, `mmdoc:CharXiv_718dce66c59c9811` 1, `mmdoc:CharXiv_7455aa8eab3a79a9` 1, `mmdoc:CharXiv_79c57fca601ccaa5` 1, `mmdoc:CharXiv_7dc6c0f334c5b4a0` 1, `mmdoc:CharXiv_80ebf390bd836e61` 1, `mmdoc:CharXiv_99abff7c6aea262b` 1, `mmdoc:CharXiv_a31d59c315d733b9` 1, `mmdoc:CharXiv_b532858cbd1942d2` 1, `mmdoc:CharXiv_e5e1165cbab014ad` 1, `mmdoc:CharXiv_fea753b065a7fb6f` 1, `mmdoc:ChartQA_11f4b6faff316480` 1, `mmdoc:ChartQA_39beb97107b3dab6` 1, `mmdoc:ChartQA_503ad4bfdcb6065d` 1, `mmdoc:ChartQA_6c85ca5c232012c9` 1, `mmdoc:ChartQA_b140a68c770e843c` 1, `mmdoc:ChartQA_de475f9bd80c1b9a` 1, `mmdoc:ChartQA_efec2b8a8e7a5366` 1, `mmdoc:WTQ_0c1a11a1dc23f31a` 1, `mmdoc:WTQ_12873ce0ae740764` 1, `mmdoc:WTQ_18b9f4761db63165` 1, `mmdoc:WTQ_1b669e7a50b6ef08` 1, `mmdoc:WTQ_273fd9f1c601ebaf` 1, `mmdoc:WTQ_37618b5a682867e5` 1, `mmdoc:WTQ_48b5db4f0227a173` 1, `mmdoc:WTQ_51908a0037cc8f97` 1, `mmdoc:WTQ_6325dfadb5fc649b` 1, `mmdoc:WTQ_6dae940dfe5588a7` 1, `mmdoc:WTQ_839d0023d8c06495` 1, `mmdoc:WTQ_9664c74c23d9c3be` 1, `mmdoc:WTQ_9ff82ae8aabb17e1` 1, `mmdoc:WTQ_b25e112142b26356` 1, `mmdoc:WTQ_b4120708d5352225` 1, `mmdoc:WTQ_b9d8092c203af4e9` 1, `mmdoc:WTQ_bb2255761cf9d0f0` 1, `mmdoc:WTQ_e1b9a5b56c13fe9d` 1, `mmdoc:WTQ_e8c73cdeb5a92025` 1

**TAT-DQA** (1 families): `tatdqa:quotient-technology-inc_2019` 3

**ViFoodLabel** (8 families): `vifood:0049` 1, `vifood:0278` 1, `vifood:0315` 1, `vifood:0473` 1, `vifood:0489` 1, `vifood:0540` 1, `vifood:công ty tnhh thương mại thoại an|tàu hũ cá phô mai` 1, `vifood:lượng tổng số béo đạm|dẻo king hải tặc kẹo hương hỗn hợp` 1

**VietFinTab** (61 families): `vietfintab:EVF_CN_2023` 2, `vietfintab:EVF_Q1_2025` 3, `vietfintab:EVF_Q2_2023` 1, `vietfintab:EVF_Q2_2025` 1, `vietfintab:FPT_CN_2024` 3, `vietfintab:FPT_Q1_2024` 1, `vietfintab:FPT_Q2_2024` 3, `vietfintab:FPT_Q3_2023` 2, `vietfintab:HAG_CN_2024` 2, `vietfintab:HAG_Q1_2024` 1, `vietfintab:HAG_Q2_2024` 1, `vietfintab:HAG_Q2_2025` 1, `vietfintab:HAG_Q3_2023` 2, `vietfintab:HPG_CN_2023` 2, `vietfintab:HPG_Q1_2024` 2, `vietfintab:HPG_Q2_2025` 2, `vietfintab:MB_CN_2023` 1, `vietfintab:MB_CN_2024` 3, `vietfintab:MB_Q1_2023` 1, `vietfintab:MB_Q1_2024` 1, `vietfintab:MB_Q2_2023` 2, `vietfintab:MB_Q2_2024` 1, `vietfintab:MB_Q3_2024` 1, `vietfintab:PVD_CN_2023` 1, `vietfintab:PVD_Q1_2025` 3, `vietfintab:PVD_Q2_2023` 1, `vietfintab:PVD_Q2_2024` 1, `vietfintab:PVD_Q2_2025` 1, `vietfintab:PVS_Q1_2023` 2, `vietfintab:PVS_Q2_2023` 1, `vietfintab:PVS_Q2_2025` 2, `vietfintab:PVS_Q3_2023` 1, `vietfintab:SSI_Q1_2023` 2, `vietfintab:SSI_Q2_2024` 3, `vietfintab:SSI_Q4_2023` 1, `vietfintab:TPB_CN_2023` 3, `vietfintab:TPB_CN_2024` 2, `vietfintab:TPB_Q1_2025` 2, `vietfintab:TPB_Q2_2023` 4, `vietfintab:TPB_Q2_2024` 1, `vietfintab:TPB_Q4_2024` 2, `vietfintab:VIN_Q1_2023` 1, `vietfintab:VIN_Q2_2023` 1, `vietfintab:VIN_Q2_2024` 1, `vietfintab:VIN_Q2_2025` 3, `vietfintab:VIN_Q4_2024` 2, `vietfintab:VJC_CN_2024` 3, `vietfintab:VJC_Q1_2024` 1, `vietfintab:VJC_Q2_2024` 3, `vietfintab:VJC_Q4_2024` 1, `vietfintab:VNM_Q1_2023` 1, `vietfintab:VNM_Q1_2025` 3, `vietfintab:VNM_Q2_2024` 3, `vietfintab:VNM_Q3_2024` 1, `vietfintab:VNM_Q4_2023` 2, `vietfintab:VNM_Q4_2024` 2, `vietfintab:VTB_Q1_2025` 2, `vietfintab:VTB_Q2_2023` 1, `vietfintab:VTB_Q2_2025` 1, `vietfintab:VTB_Q3_2023` 3, `vietfintab:VTB_Q4_2024` 1
