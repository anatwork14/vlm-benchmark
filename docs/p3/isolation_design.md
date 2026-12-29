# P3 cross-project isolation design

Extends `scripts/isolation.py` (which screens only the 498 P1 images with dHash<=6) without modifying it.

## Signals
S1 file SHA-256 · S2 decoded-pixel SHA-256 · S3 source/upstream id lineage · S4 PDF/page identity (via upstream ids) · S5 aHash+dHash+pHash (a pair needs at least two of three within 6/6/8 bits) · S6 half-size crop windows (3x3 grid, dHash<=4) · S7 OCR MinHash/Jaccard (internal and opaque reference text) · S8 normalized question+answer hash · S9 family/template relations. A single dHash hit alone is only `similar_layout`.

## Relations
`exact_duplicate`, `derived_duplicate` (hash agreement plus text similarity>=0.9), `same_source_document`, `same_page_different_questions`, `same_template_different_content`, `similar_layout`, `false_positive`, `unresolved_relationship`. Human adjudication overrides the automatic label.

## Internal audit: second signal and scale
Perceptual hashes alone are not enough at this size. On build `p3-03824532cc` (38,318 images), grouping on two-of-three hash agreement chains 16,307 images into one group, mostly charts sharing a layout. An internal perceptual pair is therefore linked only if it also passes a pixel check: the worst 8x8-block mean absolute grey difference between 128x128 thumbnails is below 28. With the check the largest such cluster is 235 images.

Calibration: 2,000 sampled images, each against a half-size, a JPEG-quality-50 and a 0.75-size copy of itself, scored 5.1 (median), 26.8 (99th percentile) and 48.6 (maximum). So about 1% of this kind of copy can be missed. No pairs were inspected by eye. The later [controlled validation](duplicate_validation.md) shows this check does not separate same-template pages with different values, and misses many crops. Hash matches that fail the check, and single-hash matches, are counted in `unlinked_hash_matches` and not stored. Identity and lineage groups are stored as chains, which gives the same connected components in linear size. Cross-project comparison uses the same pixel check, see the levels below.

## Evidence levels against reference sets (P3.1)
| Level | Meaning | Action |
|---|---|---|
| L0 | nothing detected | none |
| L1 | one weak signal (single hash or crop window) that fails the pixel check | flag only; no clearance |
| L2 | two or more hashes, or a weak signal that passes the pixel check | hold pending adjudication |
| L3 | shared source identifier, or derived/same-source established by a human | quarantine |
| L4 | exact file or pixel copy | quarantine |

Image similarity alone never produces L3. The internal P1 pool (`"internal": true` in the reference config) is recorded as provenance and holds nothing by itself. P1's earlier rule (dHash <= 6 against STARLIGHT or BIND) is still applied, as L2, to images identical to a P1 image. The geometric matcher (`geomatch.py`) screens the pilot only and is not an input to these levels. DocVQA-family reservation is unchanged.

Adjudication: export decisions from the review console, convert them with `review_ui.import_decisions` into `private/p3/review/decisions/external_adjudications.jsonl`, and rerun isolation. `distinct` lowers an L2 to L1; `derived` or `same_source` raises it to L3. Exact matches cannot be overridden.

Owner exports for sealed or missing sets: [exclusion export](exclusion_export.md).

## Propagation (P3.2, PI decision)
| Grouping | Members joined by | Used for |
|---|---|---|
| content identity | identical pixels or bytes, confirmed derivation | unconfirmed (L2) holds |
| original document lineage | content identity plus document family or upstream source id | confirmed (L3/L4) quarantine |
| statistical dependency (`conservative`) | lineage plus unresolved similarity edges, including templates | split assignment, uncertainty, pilot caps |

External quarantine follows the first two only. Issuer, template and weak perceptual similarity never propagate it. Split assignment still keeps a dependency group together: an official training member makes the whole group `development`. A dependency group can therefore hold both quarantined and candidate images; `validate.py` ignores the quarantine role when checking that split groups do not straddle roles.

Automatic adjudication of suspects uses source identifiers (`scripts/p3/lineage.py`): an identifier listed in a reference manifest gives L3; suspects tied only to other identified documents give `distinct`; everything else is `unresolved` and queued for a person. Every verdict is written to `adjudication_ledger.jsonl`. Counts and before/after matrices: [quarantine report](quarantine_p32.md).

## References
`data/p3/reference_inventories.json` lists the only directories fingerprinted (STARLIGHT 8 dirs, BIND/SCOPE data dirs, P1 pool). Sealed sets (`starlight-tritask-confirm`, `bind_v14_pilot_eval_sealed`, `BIND-Natural-v1/raw_private`) are never opened: paths containing `sealed|raw_private|confirm|holdout` are skipped by the walker. STARLIGHT-TEMPO and STARLIGHT-Bench have no authorized local inventory and stay `MISSING`. Owner-provided opaque IDs (`file_sha256, pixel_sha256, source_id, upstream_id, question_hash, text_minhash`) can be supplied per project to cover sealed sets without opening them.

## Output
`isolation_report.json` (axes, relation counts, hold lists), `lineage_overlay.json` (per-document lineage, role, evidence level, groups), `overlap_matrix.json` (coverage and counts by level), `evidence.jsonl` (per image and reference), `internal_pairs.json`. The command always exits 2: clearance is a separate, human-gated step that P3 does not implement. Reference fingerprints are cached by (path, size, mtime) so reruns are incremental.

Limits: crops at arbitrary offsets, PDFs inside archives, and text-only overlap with sealed sets are not detected. An exact-copy rate of zero against a partial inventory is not evidence of independence.
