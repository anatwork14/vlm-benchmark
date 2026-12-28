# Prepare the local review set

From a checkout on Linux, macOS or WSL, with Bash, curl, Python 3.11+ with venv and pip, and about 2 GB free, run

```bash
bash scripts/prepare.sh
```

Use `PYTHON=python3.12 bash scripts/prepare.sh` to select an interpreter. The command creates .venv-data, installs the package and PyArrow, checks 202 files by SHA-256, decodes images, checks native annotations and stages 100 distinct image candidates per source. No model, GPU, credentials or remote dataset code are needed. Use only for permitted non-commercial research under the source terms. Keep the output on a private machine. The command contacts PyPI and Hugging Face.

## Expected result

Read `private/p1/review-v1/status.json`. Success means exit 0 and REVIEW_REQUIRED. Each source directory holds images, review.jsonl and excluded.jsonl. Do not commit or upload those files. A fresh run used about 506 MiB for downloads plus review files combined, excluding the virtual environment. A rerun checks the cache, rebuilds the review set and compares every output. Changes to an existing review directory stop the run. Store reviewer decisions separately.

| Source and frozen scope | Input records | Distinct decoded images | Staged |
|---|---:|---:|---:|
| [VietFinTab](https://huggingface.co/datasets/VietFinTabGroup/VietFinTab) · 100 selected tables with OCR JSON | 100 | 100 | 100 |
| [SROIE mirror](https://huggingface.co/datasets/jsdnrs/ICDAR2019-SROIE) · test | 361 | 358 | 100 |
| [MMDocBench](https://huggingface.co/datasets/next-tat/MMDocBench) · Document Question Answering TSV | 827 | 298 | 100 |

VietFinTab uses only nested paths. We sorted per issuer by SHA-256 of the string docfaith-1 followed by issuer/stem, then interleaved 13 issuers in alphabetical order and froze the first 100 pairs. SROIE had three repeated images and one row with an invalid or empty region. MMDocBench has several questions per image. For review, keep the first eligible question per decoded image and sample by stable source ID hash. The other 529 question rows are not presumed wrong. Use the complete pinned cache for future QA evaluation. The pipeline checks exact pixel duplicates, not near duplicates.

## Boundaries

These are three source-specific candidate pools, not a matched VI/EN benchmark or a model-ready manifest. VietFinTab supplies OCR regions, SROIE supplies receipt entities without the scorer's SKU schema and MMDocBench supplies QA. Preserve native coordinates until the convention is verified. Check language, personal data, labels, usage rights, near-duplicate/template splits and any missing task annotations before preparing evaluation manifests. Never force these rows through the scorer by setting approval flags. Do not infer language effects from differences between sources.

The [register](../data/sources.csv) records the observed scope of each check. Three links were selected, 44 deferred, two gated and four failed access checks. Page access and Hub metadata do not establish redistribution rights. Report errors as observed rather than treating them as proof of deletion.
