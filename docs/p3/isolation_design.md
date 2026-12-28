# P3 cross-project isolation design

Extends `scripts/isolation.py` (which screens only the 498 P1 images with dHash<=6) without modifying it.

## Signals
S1 file SHA-256 · S2 decoded-pixel SHA-256 · S3 source/upstream id lineage · S4 PDF/page identity (via upstream ids) · S5 aHash+dHash+pHash (a pair needs at least two of three within 6/6/8 bits) · S6 half-size crop windows (3x3 grid, dHash<=4) · S7 OCR MinHash/Jaccard (internal and opaque reference text) · S8 normalized question+answer hash · S9 family/template relations. A single dHash hit alone is only `similar_layout`.

## Relations
`exact_duplicate`, `derived_duplicate` (hash agreement plus text similarity>=0.9), `same_source_document`, `same_page_different_questions`, `same_template_different_content`, `similar_layout`, `false_positive`, `unresolved_relationship`. Human adjudication overrides the automatic label.

## Propagation
Two union-find groupings: *confirmed* (family plus exact/derived/same-source edges) and *conservative* (also unresolved edges). Splits use the conservative groups; a group takes the most restrictive role of any member, so a hold on one member holds the group.

## References
`data/p3/reference_inventories.json` lists the only directories fingerprinted (STARLIGHT 8 dirs, BIND/SCOPE data dirs, P1 pool). Sealed sets (`starlight-tritask-confirm`, `bind_v14_pilot_eval_sealed`, `BIND-Natural-v1/raw_private`) are never opened: paths containing `sealed|raw_private|confirm|holdout` are skipped by the walker. STARLIGHT-TEMPO and STARLIGHT-Bench have no authorized local inventory and stay `MISSING`. Owner-provided opaque IDs (`file_sha256, pixel_sha256, source_id, upstream_id, question_hash, text_minhash`) can be supplied per project to cover sealed sets without opening them.

## Output
`isolation_report.json` (axes, relation counts, hold lists), `lineage_overlay.json` (per-document lineage, role, groups), `overlap_matrix.json` (coverage denominators, confirmed, suspected, unresolved, missing references), `internal_pairs.json`. The command always exits 2: clearance is a separate, human-gated step that P3 does not implement. Reference fingerprints are cached by (path, size, mtime) so reruns are incremental.

Limits: crops at arbitrary offsets, PDFs inside archives, and text-only overlap with sealed sets are not detected. An exact-copy rate of zero against a partial inventory is not evidence of independence.
