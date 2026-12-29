# Exclusion inventory export (for project owners)

Each owner runs this on their own machine against their own data, including sealed sets. The benchmark team never opens them.
The output holds hashes only: file and pixel SHA-256, perceptual fingerprints, and hashed source and family identifiers.
It contains no paths, names, text or pixels. Perceptual fingerprints can reveal that an image resembles a known one, so share the file privately and do not commit it.

From a checkout of this branch, with the P3 environment (`bash scripts/p3_validate.sh` creates it):

```bash
E=".venv-p3/bin/python -m scripts.p3.exclusions export"
$E --project STARLIGHT       --images <starlight-confirm-images>      --out STARLIGHT.jsonl
$E --project STARLIGHT-TEMPO --images <tempo-images>                  --out STARLIGHT-TEMPO.jsonl
$E --project STARLIGHT-Bench --images <bench-images>                  --out STARLIGHT-Bench.jsonl
$E --project BIND            --images <bind_v14_pilot_eval_sealed>    --out BIND.jsonl
$E --project BIND-Natural    --images <BIND-Natural-v1/raw_private>   --out BIND-Natural.jsonl
$E --project SCOPE           --images <scope-images>                  --out SCOPE.jsonl
```

Optional: `--source-ids ids.txt` and `--family-ids families.txt` (one identifier per line), using the same identifier form as the P3 records
(`original_source_id`, `upstream_source_id`, `document_family_id`).

Put the files in `private/p3/isolation/exclusions/<Project>.jsonl` and run `bash scripts/p3_isolation.sh`. The importer rejects anything that is not opaque.
A project with only opaque data is reported `PARTIAL`, never complete. Identifiers in a different form simply do not match, so image exports matter most.
Exact hashes and hashed identifiers quarantine a match; perceptual matches cannot be pixel-checked without the image and are held (two or more hashes) or flagged (one).
