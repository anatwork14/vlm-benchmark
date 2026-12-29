# P3.3 handoff to P3.7

P3.3 is closed at `1a5b392`: `P3_3_ENGINEERING_COMPLETE_QUALIFICATION_BLOCKED` ([report](p3_3_report.md), [matrix](p3_3_qualification_matrix.md)).
The benchmark is not frozen. `INFERENCE_AUTHORIZED=false`. P3.3 writes nothing further.

## 1. Full pipeline receipt
`private/p3/reports/p3_all_receipt.tsv` (SHA-256 `d7de1403793dcf73ff3920f5dc9556d8e949502ad03f158b8b5b427cdfbc81bf`), commit `37b305b`,
2026-12-29 19:53:10 to 21:19:34 (+07:00), exit 0, one invocation.
- Exit 0: prepare, validate, screen, validate-overlay, report, pilot, dupval, determinism.
- Exit 2, expected HOLD (owner inventories missing): isolation, isolation-screened.
- The screen step reused results computed earlier with the same detector and reference set.
- A pass is not release authorization (`NOT_AUTHORIZED`; cross-project isolation `NOT_ESTABLISHED`).

## 2. Regression tests
`python -m pytest -q`: **170 passed**, 1 warning, run 2026-12-30 on the working tree at that time, which included P3.7's
then-uncommitted files. It does not cover later P3.7 edits. The run inside the pipeline passed 152.

## 3. Determinism
`private/p3/reports/determinism_p3-b8b76404f1.json`: canonical tree of **38,325 files identical**, 0 differing
(tree digest `435a0d7ab7f74c7...`). Re-run samples of screen (120), isolation (6 files) and pilot (10 files): no differences.

## 4. Detector failure: heavy crops
`overlap-v2.1`, held-out: severe-crop recall **81.7%** [77.3, 85.3] against a 90% target. By crop: 70% of each side 119/120;
50% centre 90/120; 50% corner 85/120. Other categories pass. The held-out set is used up: a changed detector needs a new one.
[Detector report](p3_3_overlap_detector_report.md).

## 5. Open overlap cases
**83 cases, build `p3-b8b76404f1`, isolation output of 2026-12-29 20:24. None has a human decision.**

| file | SHA-256 |
|---|---|
| `private/p3/review/l2_queue_p3-b8b76404f1.jsonl` | `2754544a9266cdccba037749d2400639bf1b2bf889645ccff68c2c13b6f47139` |
| `private/p3/review/packets/p3-b8b76404f1/proposals.jsonl` | `b30d803c6926a9479d29d479df1df44d02e2f94c0525ca03660bac24a9b1f4c2` |
| `private/p3/isolation/p3-b8b76404f1/lineage_overlay.json` | `edae224085ae4e6c6eb69b9d29620b384f271a398d3b14ba6be1af3a9b70d37b` |

Digest of the sorted case ids, newline-joined: `8bdec00988bfedca3996869f20269aa214012ce03acfa4453556bace4e96a716`.
Proposals (not decisions): 70 probably distinct, 12 need judgement, 1 overlap.

### Reconciliation with newer work
| population | relation to the 83 |
|---|---|
| P3.2 queue (71 cases) | contained; the screen added 12 ambiguous (7 CORD, 4 VietFinTab, 1 ChartQA) |
| P3.6 input overlay (`private/p3/p3_6/inputs`, taken 15:31) | has 73 L2; **10 of the 83 are newer** (7 CORD, 3 VietFinTab) |
| P3.5 archived candidate (600 documents) | contains none of the 83 and none of the 18 `insufficient_evidence` |
| P3.6 proposed subset (301 documents) | contains none of them |
| `adjudications.json` (P3.5), `audit_adjudications.json` (P3.6) | annotation decisions, not overlap; they resolve none of the 83 |
| P3.7 new English screen | a different population, still running at handoff; not reconciled |

**Effect of P3.6's older overlay: none found on family holds.** P3.6 also holds a family for any `ambiguous` result, and its
screen snapshot (19:54) was complete; no proposed instance is in a family with one of the 10 newer holds. Use the current
overlay for any new selection.

## 6. For P3.7 to decide
- 18 VietFinTab records are `insufficient_evidence`. They are not quarantined and P3.6's rule does not hold their families.
  None is in the proposed subset, but 5 proposed documents share a document family with one (12 share a dependency group).
- 4 proposed documents share a dependency group with one of the 10 newer holds. No current rule excludes them.
- SROIE OCR is truncated at commas; `annotation_qa.UNUSABLE` excludes it from the P3.3 pilot selector.
- `private/p3/pilot/v0.1-p3-b8b76404f1/` is the P3.3 pilot (752 instances). It is superseded by newer populations; do not
  treat it as the current candidate. Running `scripts/p3_all.sh` again rewrites it.
