# P3.6: dataset diversity and final qualification

**Status: `P3_6_QUALIFICATION_BLOCKED_WITH_EXACT_DEFICITS`** (2026-12-29)

`INFERENCE_AUTHORIZED = false`. CPU only. Nothing frozen. No record is human-verified.

- Externally qualified instances: **0** (no owner exclusion result for any of the six required inventories).
- Locally compliant proposed population: **792 instances** (773 from the P3.5 candidate, 19 from a new source), against a target of 1,500.

## 1. Archived candidate

`private/p3/archive/p3_5-8189f87eb7fc/` holds the P3.5 candidate, its 600 images, English gold, receipts and the lineage overlay,
read-only, with `ARCHIVE_MANIFEST.json`. The qualification script re-hashes every file before it reads any.

| item | value |
|---|---|
| population SHA-256 | `8189f87eb7fc6dae94db710b405afc8b4680aef1fc73082eb1c7a30955317961` |
| archive manifest SHA-256 | `dcb21fde2684d970d51063ff160a156663c5899f693eaffc4ae170c8864c2ba4` |
| instances / EN / VI | 1,500 / 750 / 750 |
| VQA pairs / images / families | 900 / 600 / 496 |
| Vietnamese AI-reviewed / AI-corrected | 503 / 247 |
| human-verified | 0 |

The 193 human decisions and earlier candidate versions stay in place; their digests are recorded in the manifest.

## 2. Findings that change earlier results

1. **SROIE OCR gold is truncated.** The mirror cuts every line at its first comma: 0 of 53,012 words contain a comma, while the address entity does. The P3.5 candidate carries 148 such OCR records; the image audit marked 141 SROIE OCR pages wrong. Re-acquire from the owner release before any SROIE OCR use.
2. **Privacy.** 101 of the 600 candidate images show information about identifiable people (68 SROIE, 20 MMDocBench, 13 ChartQA).
3. **English annotations are not clean by default** (section 7).

## 3. Proposed population

Caps are unchanged: dependency group 4, document family 2, issuer 15 (VietFinTab), 4 QA per image. An image with personal
information, an unresolved licence, a non-distinct overlap result, a held family or any audit item other than OK is excluded.

| task | EN | VI | target each |
|---|---|---|---|
| OCR | 2 | 88 (81 + 7 new) | 150 |
| KIE | 0 | 102 (90 + 12 new) | 150 |
| VQA answer-only | 218 | 184 | 300 |
| VQA grounded | 108 | 90 | 150 |
| total | 328 | 464 | 750 |

| measure | candidate | proposed |
|---|---|---|
| instances | 1,500 | 792 |
| images | 600 | 320 |
| document families | 496 | 287 |
| dependency groups | 418 | 247 |
| largest dependency group | 17 | 4 |
| VQA pairs | 900 | 600 |

Records: the full candidate (archive), `private/p3/p3_6/qualified/proposed_subset.jsonl` plus `new_source_additions.jsonl`,
and `excluded.jsonl` (727 instances with every reason).

| exclusion reason (candidate instances) | any | only reason |
|---|---|---|
| licence unresolved (SROIE) | 298 | 80 |
| personal information | 224 | 79 |
| group / family / issuer cap | 214 | 214 |
| annotation audit: wrong / ambiguous / unverifiable | 172 / 18 / 5 | 16 / 10 / 5 |
| family held for overlap | 91 | 91 |
| more than 4 QA on one image | 4 | 4 |

The 91 overlap holds are VietFinTab pages whose 12 annual reports each contain another page with a lineage flag or an
ambiguous screen result.

### Variants for PI decision (none adopted)

| variant | EN OCR / KIE / AO / G | VI OCR / KIE / AO / G |
|---|---|---|
| adopted rules (archive subset only) | 2 / 0 / 218 / 108 | 81 / 90 / 184 / 90 |
| accept the SROIE mirror's CC BY 4.0 claim | 7 / 75 / 218 / 112 | 81 / 90 / 184 / 90 |
| keep personal-information images for internal use | 2 / 0 / 272 / 137 | 81 / 90 / 184 / 90 |
| also exclude organisation identifiers (stricter) | 2 / 0 / 136 / 105 | 78 / 85 / 174 / 85 |

## 4. New Vietnamese sources

Acquired into `private/p3/p3_6/acq/` with `acquisition_receipt.json`. Publisher hashes were checked for ViFoodLabel; the other
two are pinned to a Hub revision.

| | ViFoodLabel | Historical newspaper OCR | Official scans (nrl-ai `real`) |
|---|---|---|---|
| acquired images | 550 | 50 | 9 |
| document families | 545 | 50 | 9 |
| dependency groups | 487 (manufacturer) | 2 (title) | 6 (issuer) |
| task / provenance | OCR, KIE / publisher human | OCR transcript / one human | OCR transcript / publisher says human-verified |
| licence | CC BY-NC 4.0 | CC BY-NC 4.0 + RIGHTS.md | public domain claimed, not checked |
| overlap screen | 550 distinct | 50 distinct | 9 distinct |
| images audited | 120 | 8 | 9 |
| privacy (audited) | 17 none, 103 organisation | 8 personal | 5 organisation, 4 personal |
| audit pass | OCR 7/120, KIE 12/120 | OCR 1/8 | OCR 0/9 |
| eligible instances | 19 | 0 | 0 |

The unaudited 430 ViFoodLabel images and 42 newspaper pages have unknown eligibility; none is counted. At the observed pass
rates, auditing all of ViFoodLabel would not close the OCR or KIE deficit on its own. Its rejections are real defects: scrambled
word order and missing items in list fields, and visible text blocks absent from the word lists. An AI-corrected track could
recover many, under `ai_corrected` provenance with a second pass; that was not done.

New-to-new near-duplicates were not screened image to image; selection takes one image per manufacturer and product.

Not usable now: ViInfographicVQA (no licence), ReceiptVQA (images not obtained; needs a manual download), VietnameseTableVQA
(only 3 records outside development splits; machine-generated QA), SEA-Vision (licence planned, not released),
ChartTableViVQA (research-only statement, GPT-generated QA). No new licensed, human-annotated Vietnamese receipts, invoices,
forms or financial tables were found. The search was not exhaustive.

## 5. English licensing (the 225 `needs_review` images)

Decisions per source and use are in `p3_6_licence_decisions.json`. This is a screening record, not legal advice.

| source (images) | internal research | derived annotations | manifests | redistribute annotations | redistribute images |
|---|---|---|---|---|---|
| SROIE (150) | unresolved | unresolved | permitted* | unresolved | unclear |
| ChartQA (75) | conditional | conditional | permitted* | conditional | unclear |

\* our judgement: ids and hashes copy no content.

- SROIE: the owner's terms were not reached (the competition site fails TLS verification, which was not bypassed). Only a mirror states CC BY 4.0.
- ChartQA: GPL-3.0 covers the repository, not the publishers' charts. Statista's terms restrict free material to unchanged, credited redistribution. **Including it for internal research needs PI sign-off.** The same applies to the ChartQA part of MMDocBench.
- Alternatives: there is no other eligible English KIE source. CORD is Indonesian; only 2 TAT-DQA documents are outside the train split. Unused screened pools exist for VQA (2,306 ChartQA, 127 MMDocBench documents) but were not added, because they need the same privacy and audit passes.

## 6. Privacy

Policy applied: `docs/protocol.vi.md` (personal information present or unknown stays in restricted review).

| level | images of 600 |
|---|---|
| none | 340 |
| organisation identifiers only | 159 |
| personal | 101 |

This is an AI image-level screen, not a privacy clearance. No image was redacted: redaction would change OCR and KIE gold and
needs a permitted, separately versioned derivative.

## 7. Annotation qualification

All 750 English instances were checked against their images by AI auditors, with 30 planted errors: 28 caught. The two misses
were receipt totals off by one digit; both originals were confirmed correct by viewing the crops.

| source, task (items) | OK | wrong | ambiguous or unverifiable |
|---|---|---|---|
| ChartQA QA (150) | 132 | 11 | 7 |
| MMDocBench QA (288) | 270 | 6 | 12 |
| SROIE KIE fields (600) | 587 | 11 | 2 |
| SROIE OCR pages (148) | 7 | 141 | 0 |
| TAT-DQA QA (12) | 7 | 3 | 2 |

New sources: 16 of 16 planted errors caught. A field that carried a planted error is excluded as unaudited.

Vietnamese VietFinTab annotations rest on the P3.5 two-pass review. Provenance in the proposed population: publisher
(`source_native` 328, `publisher_human` 19), `ai_reviewed` 299, `ai_corrected` 146, `human_verified` 0.

The independent human audit is specified in `p3_6_human_audit_protocol.md` (176 records). **No independent reviewer is
available, so it has not been run.** The population stays an AI-reviewed track.

## 8. Qualification matrix

| criterion | state |
|---|---|
| candidate / locally compliant / externally qualified | 1,500 / 792 / **0** |
| task-language distribution | section 3 |
| images / families / groups / largest group | 320 / 287 / 247 / 4 |
| sources | EN: MMDocBench 208, ChartQA 111, TAT-DQA 9. VI: VietFinTab 445, ViFoodLabel 19 |
| licensing | non-commercial terms throughout VI; Statista charts need sign-off; SROIE quarantined |
| privacy | AI screen only; personal-information images excluded |
| annotation provenance | section 7 |
| local overlap screen | every proposed image distinct against the authorised references |
| determinism | two runs of the selection from the same inputs give byte-identical outputs |
| freeze readiness | **not ready** |

### External exclusion inventories

| inventory | owner result | local coverage |
|---|---|---|
| STARLIGHT-confirm | not received | sealed, never opened |
| BIND-v14-eval | not received | sealed, never opened |
| BIND-Natural | not received | partial: engineering subset only |
| STARLIGHT-TEMPO | not received | none |
| STARLIGHT-Bench | not received | none |
| SCOPE | not received | no separate authorised directory |

Request files are in `docs/p3/handoffs/`; they have not been sent. No approval or receipt was fabricated.

## 9. Exact deficits to qualification

1. Six owner exclusion results: 0 of 6.
2. Cells short of target: EN OCR 148, KIE 150, AO 82, G 42; VI OCR 62, KIE 48, AO 116, G 60.
3. Vietnamese VQA has one source (VietFinTab) and no new candidate.
4. Human audit not run; no human privacy confirmation.
5. PI decisions: SROIE licence basis; Statista-derived charts; personal-information images for internal use.
6. No freeze.

## Reproduce

```
.venv-p3/bin/python -m scripts.p3.p36_qualify                 # reads the archive and private/p3/p3_6/inputs
.venv-p3/bin/python -m pytest -q tests/p3/test_p36.py
```

Steps that fed it: `p36_archive`, `p36_packets`, `p36_acquire`, `p36_newsources screen|packets`, then AI review passes whose
verdict files are inputs. Those passes are not reproducible by rerunning code; their digest is in `summary.json`.

## Pipeline result

The repository-wide P3.3 pipeline (`scripts/p3_all.sh`) is run by the parallel P3.3 session. It started at 19:55 on 2026-12-29 at commit `37b305b` and had not finished when this report was committed, so no pipeline
result is claimed here. External-isolation and licence gates are expected HOLDs; any failing step would be a technical failure.
