# P3.7 closeout: decision matrix

2026-12-30. **`P3_7_EXTERNAL_QUALIFICATION_BLOCKED`. Freeze recommendation: DO NOT FREEZE.** `INFERENCE_AUTHORIZED=false`,
CPU only. No record is human-verified. Qualified instances: **0**. No data was regenerated after the PI decisions.

## 1. External inventories: 1 of 7

| project | request | inventory | result |
|---|---|---|---|
| ORBIT | dispatched to its Herdr agent, 07:21 | **received, verified** | 7,100 reference images, none excluded; 2,171 distinct, 1 ambiguous |
| BIND-Natural | not sent (no owner agent) | missing | |
| BIND-v14-eval | not sent | missing | |
| SCOPE | not sent | missing | |
| STARLIGHT-Bench | not sent | missing | |
| STARLIGHT-TEMPO | not sent | missing | |
| STARLIGHT-confirm | not sent | missing | |

Messages to forward: [p3_7_owner_requests.md](p3_7_owner_requests.md).

**ORBIT receipt.** Owner-side agent reply with digests, both matching the files: screen manifest
`3646209387dc3dec17b4bd633401f03bf967194c84e2696e8b9978617b479435`, identifier export
`a41d13904bc66de1d9e63426d49be8e0f2f4ca501ccfa36a2ee9cc360cc98a6b`. Verifier: `COMPLETE`. No cryptographic signature
scheme exists, so provenance rests on the agent's message and these digests. Cross-check from this side: ORBIT's private
image folders (4,020) plus the two BIND folders its code references (3,080) give the same 7,100; no exact file match with
any of the 2,172 candidates. BIND images that ORBIT used do not stand in for the BIND-Natural inventory.

The one hit is a redacted chart (`chartqa-22d3f45fe11fdfa9-r1`, 2 English answer-only questions), probably a look-alike
but held under the rule. Balanced subset unaffected.

## 2. Status by gate

| gate | state |
|---|---|
| licensing | [p3_7_rights_record.json](p3_7_rights_record.json). VRDU conditional internal research only. Charts classed by publisher; Statista and unidentified pending (36 questions). SROIE blocked. ReceiptVQA request ready, not sent |
| privacy | 145 redacted instances (after the ORBIT hold) **await independent human inspection**; AI checks only |
| annotation verification | AI only. Human review **`HUMAN_REVIEW_PENDING`** (no reviewer assigned) |
| heavy-crop overlap detector | **FAIL**: severe-crop recall 81.7% [77.3, 85.3] against 90%; held-out set used up. All screens, ORBIT's included, carry this gap |
| dependency-group cap 4 | met |
| repository pipeline, determinism | exit 0 with expected HOLDs; 38,325 files identical ([report](p3_7_report.md) §2) |

VRDU evidence in one line: the publisher's [announcement](https://research.google/blog/advances-in-document-understanding/)
links CC BY 4.0 for the dataset and code release; the [repository](https://github.com/google-research-datasets/vrdu) has no
licence file, and [issue 3](https://github.com/google-research-datasets/vrdu/issues/3) on PDF and annotation terms is open
and unanswered.

## 3. Counts per task

| cell | eligible | publisher | publisher, redacted image | AI-reviewed¹ | AI-corrected | AI-written question | human-verified | if inventories arrive clean² | balanced |
|---|---|---|---|---|---|---|---|---|---|
| EN OCR | 76 | 76 | 0 | 0 | 0 | 0 | 0 | 76 | 76 |
| EN KIE | 125 | 3 | 122 | 0 | 0 | 0 | 0 | **3** | 76 |
| EN VQA answer-only | 235 | 218 | 17 | 0 | 0 | 0 | 0 | 200 | 76 |
| EN VQA grounded | 114 | 108 | 6 | 0 | 0 | 0 | 0 | 90 | 76 |
| VI OCR | 139 | 33 | 0 | 32 | 74 | 0 | 0 | 139 | 76 |
| VI KIE | 158 | 40 | 0 | 55 | 63 | 0 | 0 | 158 | 76 |
| VI VQA answer-only | 313 | 0 | 0 | 142 | 42 | 129 | 0 | 313 | 76 |
| VI VQA grounded | 205 | 0 | 0 | 70 | 20 | 115 | 0 | 205 | 76 |
| **Total** | **1,365** | **478** | **145** | **299** | **199** | **244** | **0** | **1,184** | **608** |

¹ VietFinTab annotations built by a table parser and reviewed by AI against the image once.
² Also without the redacted and rights-pending records. It becomes larger as a human clears redacted images.

All Vietnamese VQA questions (518) are filled from AI-authored templates, including those in the AI-reviewed and
AI-corrected columns.

**Reconciling 924.** The 924 in the P3.7 report drops only the **P3.7** additions that AI corrected, derived or redacted. It
still holds 445 P3.6 VietFinTab records that AI reviewed or corrected, so it is not an AI-independent count. Publisher
annotations on unaltered images: **478** (`575 additions = 131 publisher + 444 AI-dependent`;
`1,367 = 478 publisher + 147 publisher-on-redacted + 299 AI-reviewed + 199 AI-corrected + 244 AI-written`). 924 also re-ran
the caps, so it is not an exact subset of the ledger (478 + 445 = 923).

## 4. Population eligibility

| population | size | eligible to qualify now | what it needs |
|---|---|---|---|
| A. full | 1,367 locally eligible; 1,365 after the ORBIT hold | **no** | six inventories; human review; redaction inspection; Statista rights |
| B. balanced, 76 per cell | 608 | **no** | the same. Without cleared redactions EN KIE has 3, so the eight-cell balance cannot be met |

Archive (read-only): `private/p3/archive/p3_7-local-718a4f5d2f52/`, manifest SHA-256
`2b908bdc8e544805b8132f84994af0b314dc135487326353075c9cdb8ce9c499`. ORBIT holds are applied to the counts, not written into
the archive. Balanced drew 21 rights-pending and 81 redacted records; redraw it from the full set once those are settled.

## 5. Actions still needed

| # | action | who |
|---|---|---|
| 1 | Forward the six owner messages; each owner returns two manifest digests | PI, then owners |
| 2 | Name an independent human reviewer. Queue: `private/p3/p3_7/human_review/queue.jsonl` (598 instances, 432 images: all redacted, all AI-corrected, adjudicated ones, the 176 and 189 samples) | PI |
| 3 | Start with the redacted images: they decide EN KIE | reviewer |
| 4 | Confirm Statista rights or leave those records unqualified | PI |
| 5 | Send the [ReceiptVQA request](p3_7_receiptvqa_access.md) | PI |
| 6 | Decide on the heavy-crop failure: accept the stated gap, or fund a new detector and a new held-out set | PI |
| 7 | Adjudicate open overlap cases, including the ORBIT hit | PI or delegate |

After an inventory arrives: `python -m scripts.p3.p37_owner verify`, then hold every non-distinct candidate and its family.
