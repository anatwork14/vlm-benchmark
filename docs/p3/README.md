# P3 — Full-scale dataset foundation

Branch `feat/p3-dataset-foundation` (base: P2 head `296cd6507ff4e6ec6211dabb1a94d90331b4b717`, which contains P1 final `28a0b08` and the cross-project isolation audit `775a0eb`). CPU-only. `INFERENCE_AUTHORIZED = false` is hard-coded in `scripts/p3/common.py` and is never changed by any P3 command.

## Commands

```bash
bash scripts/p3_prepare.sh     # pinned acquisition (resumable, checksum-verified) + standardization
bash scripts/p3_validate.sh    # structural validation of the latest build + full unit test suite
bash scripts/p3_isolation.sh   # multi-signal cross-project audit (exit 2 = HOLD, the expected state)
bash scripts/p3_report.sh      # aggregate reports + private review console
bash scripts/p3_all.sh         # all of the above plus pilot, duplicate validation, determinism; safe to rerun
```

Requirements: Linux/WSL, Python 3.11+, network access to huggingface.co, about 25 GB free for raw plus canonical data and at least 2 GB of free memory (pilot and determinism peak near 1.7 GB). Everything private lives under `private/p3/` (git-ignored, mode 700). Nothing there is committed.

```
private/p3/{cache,raw,inventory,canonical,annotations,quarantine,isolation,review,manifests,reports}
```

| Stage | Module | Output |
|---|---|---|
| Discovery facts | Agent C files in `inventory/discovery/` | read-only API facts, `UNKNOWN` when unverifiable |
| Decisions | `data/p3/source_decisions.json` (lead) | statuses and rationale |
| Registry / report | `scripts/p3/source_report.py` | `data/p3/source_registry.json`, [source report](source_selection_report.md) |
| Acquisition | `scripts/p3/acquire.py`, `data/p3/acquisition_sources.json` | `raw/<repo>/<commit>/`, plans and acquired manifests |
| Standardization | `scripts/p3/adapters/*`, `scripts/p3/build.py` | `canonical/<build-id>/` (immutable) |
| Validation | `scripts/p3/validate.py` | coded errors (`E_*`) |
| Isolation | `scripts/p3/isolation.py`, `run_isolation.py`, `data/p3/reference_inventories.json` | `isolation/<build-id>/` |
| Reports / UI | `scripts/p3/report.py`, `review_ui.py` | `reports/`, `review/<build-id>/index.html` |
| Pilot candidate | `scripts/p3/pilot.py`, `geomatch.py` | `pilot/v0.1-<build-id>/` (not frozen) |
| Annotation | `scripts/p3/annotate.py` | task files, merged adjudicated QA |

## Principles

1. **Counts are never conflated.** Original documents, document families, canonical pages, derived images, OCR regions, KIE fields, native QA, newly authored QA, unverified machine candidates, grounded QA, evaluation requests and cleared samples are separate numbers. A QA pair is counted once regardless of VQA profile.
2. **No fabrication.** Missing annotations are recorded as `unavailable`. Machine-generated candidates keep provenance `machine_candidate_unverified`; ChartQA's augmented questions and VietnameseTableVQA's Gemini-generated QA are in this class.
3. **Status axes are separate.** Internal independence, cross-project independence, upstream overlap, pretraining contamination and annotation independence are reported independently. Missing inventories give `UNKNOWN`, never `PASS`. Pretraining contamination is always `UNKNOWN`.
4. **Annotation readiness is not eligibility, and eligibility is not authorization.** See [schemas](schemas.md).
5. **Selection never reads model outputs.** Pool selection uses metadata and SHA-256 order only.
6. **Raw data stays private.** Public files here are code, synthetic tests and aggregate reports.

Further reading: [source selection](source_selection_report.md), [schemas](schemas.md), [isolation design](isolation_design.md), [annotation protocol](annotation_protocol.md), [final readiness report](final_readiness_report.md), [dataset card draft](../../data/p3/DATASET_CARD.md), [aggregate report](aggregate_report.md), [P3.1 report](p3_1_report.md), [accounting](accounting.md), [duplicate validation](duplicate_validation.md), [exclusion export](exclusion_export.md), [P3.2 report](p3_2_report.md), [quarantine report](quarantine_p32.md), [acquisition matrix](acquisition_matrix.md), [machine-QA study](machine_qa_study.md), [P3.3 report](p3_3_report.md), [P3.3 qualification matrix](p3_3_qualification_matrix.md).
