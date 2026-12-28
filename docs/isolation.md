# Cross-project isolation

Treat the P1 candidate pool as private evaluation material. Keep it out of other projects' training, tuning, negative mining, retrieval stores, prompt examples, calibration and model selection. Never send images, labels or derived crops to another project to check overlap. Run the comparison locally within an authorized environment. Do not open sealed holdouts for this check.

After P1.3, run from the repo root with existing, authorized image directories:

```bash
.venv-data/bin/python -m scripts.isolation --starlight /path/to/authorized/starlight-images --bind /path/to/authorized/bind-images
```

The private result under private/p1/isolation is a screening report. Exit 2 means blocked, including when directories are missing. Missing references are not evidence of zero matches. No argument is needed for a source-only audit. The scanner checks decoded RGB identity and dHash distance at most six, propagates flags to split groups and reserves the DocVQA family. It skips symlinks and does not cover archives, PDFs, text-only datasets, crops, unmaterialized examples or all edited images. A candidate directory cannot be used directly by the local adapter. This check cannot prevent copying or enforce behavior in other repositories.

Before releasing any independent evaluation split:

1. Account for all reference revisions and train, dev, test, pilot, synthetic, retrieval and tuning inventories in both projects. Use owner-provided opaque exclusion IDs for sealed sets. Include their prior predictions and edits in the provenance review.
2. Compare canonical upstream document and question IDs, normalized questions with context, source PDFs, template families, rendering seeds and source-to-crop or edit ancestry. Review visual candidates. Unknown coverage means hold. Keep every conflicting family together and out of confirmatory analysis.
3. Keep a disjoint development pool. If benchmark feedback guides a change in either project, mark those examples and their descendants as development permanently. Freeze a fresh holdout and model/checkpoint identities before independent evaluation.
4. Export only an explicitly reviewed allowlist with immutable membership and clearance records. Recheck on every source, split or model-training inventory change. Never treat the complement of the flagged list as an allowlist.

This screen does not grant inference or transfer approval. The real-data release mechanism is intentionally separate.

## P1.4 integration

The benchmark_ready.sh command runs the screen last. Set STARLIGHT_IMAGES and BIND_IMAGES to authorized local image directories if available. Exit 2 at the screen is the expected hold. ENGINEERING_READY only describes the pipeline. The CLI checks local requests before importing adapters. Direct Python inference and strict scoring also reject real records in this pre-release build. Keep a companion manifest.jsonl next to requests.jsonl for synthetic tests. Structural validation with allow_unverified=True remains available for preparation only. Never relabel real images as synthetic. The guard assumes trusted manifests and cannot control separate project loaders.
