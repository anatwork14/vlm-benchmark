# P3.7: source recovery, diversity and external qualification

**Superseded in part by the [closeout](p3_7_closeout.md)** (ORBIT inventory, PI decisions, provenance strata). The 924
column below is not AI-independent.

**Status: `P3_7_EXTERNAL_QUALIFICATION_BLOCKED`.** Nothing is frozen. `INFERENCE_AUTHORIZED=false`. CPU only.
No record is human-verified. Externally qualified instances: **0**.

## 1. Acceptance matrix

| language · task | P3.6 | **P3.7 local** | added | publisher or earlier annotations only¹ | images redistributable² | balanced | target | short |
|---|---|---|---|---|---|---|---|---|
| EN OCR | 2 | **76** | 74 | 76 | 76 | 76 | 150 | 74 |
| EN KIE | 0 | **125** | 125 | 3 | 0 | 76 | 150 | 25 |
| EN VQA answer-only | 218 | **237** | 19 | 218 | 183 | 76 | 300 | 63 |
| EN VQA grounded | 108 | **114** | 6 | 108 | 60 | 76 | 150 | 36 |
| VI OCR | 88 | **139** | 51 | 115 | 139 | 76 | 150 | 11 |
| VI KIE | 102 | **158** | 56 | 130 | 158 | 76 | 150 | 0 |
| VI VQA answer-only | 184 | **313** | 129 | 184 | 313 | 76 | 300 | 0 |
| VI VQA grounded | 90 | **205** | 115 | 90 | 205 | 76 | 150 | 0 |
| **Total** | **792** | **1,367** | 575 | 924 | 1,134 | **608** | 1,500 | |

¹ Drops every P3.7 addition that AI corrected, derived or redacted (the P3.6 rows keep their earlier provenance).
² Drops images with no recorded right to redistribute them. This is not a release clearance.

**All eight cells now hold at least 76 instances.** 444 of the 575 additions depend on AI correction, AI-written
questions or AI redaction. Whether those may count in a released benchmark is a PI decision.

| requirement | state |
|---|---|
| acquired sources | VRDU ad-buy (641 PDFs, 240 pages used), HierText validation (518 candidate pages). No new Vietnamese source |
| new independent document families | 400: VRDU 125 (113 station groups), ViFoodLabel 188 (173 manufacturers), HierText 74, redacted charts and tables 13 |
| recovered SROIE annotations | **0** (licence unresolved) |
| alternative English OCR / KIE | 74 / 125 |
| licence status | non-commercial 940, share-alike 292, needs review 126 (ChartQA), permitted 9 |
| privacy | no image with personal information known to a reviewer; AI reviewers only (§5) |
| external inventories | **0 of 6 received** |
| human audit | **`HUMAN_REVIEW_PENDING`** |
| dependency-group cap 4 | met (largest 4; 617 groups, 717 images) |
| repository pipeline | finished, exit 0, expected HOLDs (§2) |
| determinism | pipeline: 38,325 files identical; P3.7 build: two runs byte-identical |
| freeze eligibility | **not eligible** |

The 13 redacted chart and table images are derivatives of excluded originals, not new content.

**Balanced option.** 608 instances, 76 in each of the eight cells, bounded by EN OCR. Use it if equal weight per cell
matters more than size. Limits: EN OCR is almost all HierText scene-like printed matter, not business documents; the
Vietnamese cells rest on two sources (VietFinTab, ViFoodLabel).

## 2. Repository pipeline (run by P3.3, not repeated)
Commit `37b305b`, 2026-12-29 19:53:10 to 21:19:34 (+07:00), one invocation, **exit 0**. Receipt
`private/p3/reports/p3_all_receipt.tsv`, SHA-256 `d7de1403793dcf73ff3920f5dc9556d8e949502ad03f158b8b5b427cdfbc81bf`.

| step | exit | peak KB | seconds |
|---|---|---|---|
| prepare | 0 | 110,600 | 34 |
| validate | 0 | 599,884 | 607 |
| isolation | 2 (HOLD) | 1,254,500 | 581 |
| screen (reused saved rows) | 0 | 1,122,284 | 89 |
| isolation-screened | 2 (HOLD) | 1,245,112 | 577 |
| validate-overlay | 0 | 806,760 | 566 |
| report | 0 | 917,408 | 21 |
| pilot | 0 | 785,864 | 4 |
| dupval | 0 | 1,146,132 | 504 |
| determinism | 0 | **2,034,164** | 2,199 |

No technical failure. The two exit-2 steps are the expected qualification HOLD (owner inventories missing). Determinism
tree digest `435a0d7ab7f74c74008d413e38463cf97997027df6e2014bc696f4d705b5c391`, identical on rerun. The pipeline does not
cover P3.7 code. Full test suite on the final tree: **177 passed**.
P3.3 details, including 83 open overlap cases and a failed heavy-crop recall target (81.7% against 90%):
[handoff](p3_3_handoff_to_p3_7.md).

## 3. SROIE
- **Cause of the truncation: dataset conversion in the third-party copy.** Its `to_jsonl.py` splits each annotation line
  on every comma and keeps only field 9. Comparing three receipts with original-format copies (146 lines): all 9 lines
  containing commas were cut at the first one; no other difference. Our ingestion did not cause it.
- Parser and regression tests: `scripts/p3/p37_sroie.py`, `tests/p3/test_p37.py` (commas, quotes, punctuation, multiline,
  Unicode, empty fields).
- **Licence unresolved.** No authoritative source with documented permissions was reached; the competition site failed
  TLS and was not bypassed. The 75 KIE and 5 OCR records stay out. No population rebuild, no image QA of SROIE.

## 4. Charts (ChartQA, Statista)
126 chart images checked for publisher marks: Pew 38, Statista 37, OWID 36, OECD 12 (1 by mark, 11 by file name),
unidentified 3. Per image: `private/p3/p3_7/charts/evidence.jsonl`. The repository licence does not show a right to
redistribute publisher charts. The "images redistributable" column drops Statista and unidentified charts and keeps
Pew, OWID and OECD **conditionally**; publisher terms were not re-verified, and 42 charts credit third-party data.
Internal research use is not treated as permission to publish. No alternative chart source was prepared.

## 5. Privacy and derivatives
The policy is unchanged; no flagged original was restored.

| derivative set | built | passed | rejected |
|---|---|---|---|
| VRDU forms (black boxes; touched fields dropped; at least 5 fields left) | 189 | 122 | 67: personal detail still visible 56, field check 11 |
| charts and tables (33 excluded images assessed, 16 separable) | 16 images, 32 questions | 13 images, 27 questions | 3 images with a remaining detail (4 questions), 1 question |

Each derivative has its own id and digest, names its parent, and passed the overlap screen again. Of the 89 excluded
English VQA questions (mission figure: 83), 27 returned. The other images carry the persons as content.

**Residual risk.** A second reviewer found leftover details in 46 of 189 forms; a third found 10 more among the 132
survivors, mostly ad codes that may hold a candidate's initials, which the two reviewers judged unevenly. All 10 were
dropped. **A human should check the redacted images before any release.** Removing an author's name from a CC BY chart
means attribution must travel in the manifest.

## 6. Vietnamese sources: all 609 images

| source | acquired | audited | accepted | rejected | not audited |
|---|---|---|---|---|---|
| ViFoodLabel | 550 | 550 (120 P3.6 + 430 P3.7) | 204 | 346 | 0 |
| HistoricalNewspaperOCR | 50 | 8 | 0 | 8 (all personal) | 42 |
| VnOfficialScans | 9 | 9 | 0 | 9 | 0 |

"Accepted" means at least one instance is in the local population. Quarantined by overlap: 0. Inaccessible or
unreadable images: 0. Exact duplicate files: 3 pairs, counted once. 49 ViFoodLabel records have malformed publisher KIE
JSON (left unrepaired; no KIE). The 42 newspaper pages are **not assessed**: the source has 2 titles, so the cap allows at
most 8 instances, and every sampled page held personal names.

**ReceiptVQA:** not downloaded, nothing eligible. MC-OCR images cannot be told apart from the rest. Instructions and the
author request: [p3_7_receiptvqa_access.md](p3_7_receiptvqa_access.md) (not sent).

## 7. How additions were accepted
- Every new image passed the overlap screen (`overlap-v2.1`) against the authorised references; new images were also
  compared with each other. 20 linked pairs (3 ViFoodLabel, 17 VRDU forms sharing station templates); one document kept
  per linked set, which removed 18 instances. A human decision could release the template look-alikes.
- Planted errors caught: HierText 16/16, VRDU 24/24, second-pass Vietnamese 29/30. The planted records themselves are
  excluded, except where a second reviewer re-checked every value (Vietnamese KIE, VRDU derivatives).
- One HierText batch was judged mostly at display resolution, so small-text errors may remain.
- Licences added: [p3_7_licence_decisions.json](p3_7_licence_decisions.json). **VRDU rests on the publisher's blog
  statement; there is no LICENSE file.** Without VRDU: 1,242 instances and EN KIE 0.

## 8. Cross-project isolation
Six copy-ready owner requests with commands, schema and checks: [p3_7_owner_requests.md](p3_7_owner_requests.md). No
available Herdr agent owns these projects, so **none was sent and none received**. The package now lists 2,172
candidate images (all acquisitions and derivatives). The owner wrapper and verifier passed a dry run on our own images.
No protected population was opened.

## 9. Human audit
The 176-record sample is preserved: [p3_7_human_audit_package.md](p3_7_human_audit_package.md). It predates the P3.7
additions, which have their own sample of 189
(`private/p3/p3_7/qualified/audit_sample_additions.jsonl`). No reviewer is assigned.

## 10. Outstanding actions

| # | action | who |
|---|---|---|
| 1 | Forward the six exclusion requests; return the manifests | PI, then each project owner |
| 2 | Assign an independent human reviewer (176 + 189 records, and the redacted images) | PI |
| 3 | Decide whether AI-corrected, AI-derived and AI-redacted records may count | PI |
| 4 | Confirm VRDU licence; decide the ChartQA third-party charts | PI |
| 5 | Send the ReceiptVQA author request | PI |
| 6 | Obtain SROIE terms from the owner, or drop SROIE | PI |
| 7 | Close EN shortfalls (OCR 74, AO 63, grounded 36, KIE 25) and VI OCR 11 from further licensed sources | dataset team |
| 8 | Adjudicate the P3.3 overlap cases and the 20 linked pairs | PI or delegate |

## Reproduce
```
python -m scripts.p3.p37_qualify screen && python -m scripts.p3.p37_qualify screen-charts
python -m scripts.p3.p37_qualify dedup && python -m scripts.p3.p37_qualify build
```
The build reads stored review outputs (1,798 files, digest `dd876854…`); rerunning reviewers would not reproduce them.
`local_population.jsonl` SHA-256 `718a4f5d2f52422a0da012dddbcb682349c113e6cb719996cc4c9d3984270ad2`; summary body
`9f05de642a1900f49861244b27b7f4edb02ee748a46fe08ebd12bd2756bc42fc`.
