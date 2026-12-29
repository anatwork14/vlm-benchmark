# P3.3 cross-project isolation

**Verdict: cross-project independence is NOT established.** Isolation state `BLOCKED_PENDING_LINEAGE_REVIEW`; 0 records cleared.

## Coverage
| Reference | State | Images (identifier/hash audit) | Listed identifiers | Held or quarantined matches |
|---|---|---:|---:|---|
| STARLIGHT | PARTIAL (authorized directories only; sealed confirm set not covered) | 1,659 | 367 | L2 58, L3 234, L4 133 |
| BIND | PARTIAL (sealed v14 evaluation set not covered) | 14,177 | 1 | L2 17, L3 1 |
| STARLIGHT-TEMPO | MISSING | 0 | 0 | - |
| STARLIGHT-Bench | MISSING | 0 | 0 | - |
| BIND-Natural | MISSING (raw_private sealed) | 0 | 0 | - |
| SCOPE | MISSING | 0 | 0 | - |
| P1 (internal provenance, not a blocker) | - | 598 | 0 | L2 916, L4 501 |

Counts per reference overlap. Reference tree hashes and included directories: [quarantine report](p3_3_quarantine_report.md).

## Image screen (detector overlap-v2.1)
Reference set: 11,990 distinct image files from the local STARLIGHT (1,122) and BIND (10,868) directories.

| Population | Screened | Distinct | Ambiguous | Probable | Confirmed |
|---|---:|---:|---:|---:|---:|
| annotated candidates (pilot-eligible before the screen) | 2,431 | 2,429 | 2 | 0 | 0 |
| all images that were candidates when the screen started | 13,711 | 13,681 | 12 | 0 | 0 |

The remaining 18 of the 13,711 are `insufficient_evidence` (all VietFinTab): the detector could not decide. They are not held and keep the candidate role, but the pilot takes only `distinct` records. All 12 ambiguous records are held (L2) and are in the review queue (7 CORD, 4 VietFinTab, 1 ChartQA).

After the holds: 24,165 development, **13,699 evaluation candidates**, 454 quarantined. The reference images in BIND changed since P3.2's screen (11,974 then, 11,990 now), so another session's work is adding files there; a later screen must be redone against the then-current set.

**What "distinct" means:** no evidence of overlap with the images listed above, using a detector that misses about one in four copies keeping only a quarter of a page ([detector report](p3_3_overlap_detector_report.md)). It says nothing about missing or sealed populations.

## Outstanding L2 cases
P3.2 left 71 unresolved; the screen added 12: **83 pending**. Packets: `private/p3/review/packets/<build>/index.html` (side by side, matched points, hash distances, alignment). Proposed: 70 probably distinct, 12 need judgement, 1 overlap. **Resolved automatically: 0.** Proposals are not decisions; all 83 stay quarantined.

Packet preparation took 45 s. No reviewer time has been measured, so the workload estimate is still assumption-based: 83 cases x 2 min = 2.8 h.

## Owner handoffs (written, not sent)
[`handoffs/`](handoffs/): STARLIGHT-TEMPO, STARLIGHT-Bench, BIND-Natural, SCOPE, and the two sealed sets (STARLIGHT confirm, BIND v14 evaluation). New protocol `owner-screen-v2`: the owner runs the v2 detector on their own machine and returns only our candidate ids, decision classes, alignment numbers and file hashes. v1 hash exports remain accepted and are recorded as unable to detect crops or padding. No inventory has been received.
