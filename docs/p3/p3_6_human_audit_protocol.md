# P3.6 independent human-audit protocol

Status: **prepared, not run**. No independent human reviewer has been assigned, so the benchmark remains an
AI-reviewed track (`human_verified: false` on every record). The PI is not asked to repeat the 750-record review.

## What it establishes
An upper bound on the share of defective gold records in each language × task cell of the proposed subset.

## Sample
`private/p3/p3_6/qualified/human_audit_sample.jsonl`, regenerated deterministically by
`python -m scripts.p3.p36_qualify`: up to 29 records per cell, on distinct images, spread over dependency
groups before any group repeats. Cells with fewer eligible records are taken in full.

## Decision rule (per cell, exact binomial, one-sided 95 %)
| result | upper bound on the defect rate | action |
|---|---|---|
| 0 defects in 29 | 9.8 % | cell passes |
| 1 defect in 29 | 15.3 % | extend the cell to 59 records; pass only if no further defect (≤ 7.8 %) |
| 2 or more | above 20 % | cell fails; review the cell in full or drop it |

The bound assumes independent records. Records from one template or report are not fully independent, so the
true uncertainty is somewhat wider. A cell smaller than 29 that is reviewed in full needs no bound.

## Procedure
1. The reviewer is a person who did not produce or review these annotations, reads Vietnamese for the
   Vietnamese cells, and has not seen the AI verdicts.
2. For each record the reviewer sees the image and the gold only, and records ACCEPT, WRONG, AMBIGUOUS or
   UNVERIFIABLE. Everything but ACCEPT counts as a defect.
3. About 10 % extra records with one altered character are mixed in, their key held by someone else. If the
   reviewer misses more than one in five, the audit is repeated with another reviewer.
4. The same reviewer confirms or overturns the AI privacy level on the sampled images.
5. Results are stored with reviewer identity, date and the sample digest. Only sampled, accepted records may
   then be labelled `human_reviewed`; the rest keep their current provenance.

## Why the AI evidence does not replace this
In the P3.6 English audit, AI auditors caught 28 of 30 planted errors. The two misses were receipt totals
that differed by one digit. The AI passes share model-level blind spots, which only an independent person can bound.
