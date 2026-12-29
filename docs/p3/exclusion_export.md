# Exclusion inventory export (for project owners)

Each owner runs this on their own machine against their own data, including sealed sets. The benchmark team never opens them.
The output holds hashes only: file and pixel SHA-256, perceptual fingerprints, and hashed source and family identifiers.
It contains no paths, names, text or pixels. Perceptual fingerprints can reveal that an image resembles a known one, so share the file privately and do not commit it.

From a checkout of this branch, with the P3 environment (`bash scripts/p3_validate.sh` creates it):

```bash
export_one() {  # project, revision, population description, image dir(s)...
  local p=$1 rev=$2 pop=$3; shift 3
  .venv-p3/bin/python -m scripts.p3.exclusions export --project "$p" --revision "$rev" --included "$pop" \
    $(printf -- '--images %s ' "$@") --out "$p.jsonl"
}
export_one STARLIGHT       <rev> "confirm set"              <starlight-tritask-confirm>
export_one STARLIGHT-TEMPO <rev> "all images"               <tempo-images>
export_one STARLIGHT-Bench <rev> "all images"               <bench-images>
export_one BIND            <rev> "v14 pilot eval (sealed)"  <bind_v14_pilot_eval_sealed>
export_one BIND-Natural    <rev> "raw_private"              <BIND-Natural-v1/raw_private>
export_one SCOPE           <rev> "all images"               <scope-images>
```

Add `--excluded "<population>"` for anything you left out; without it the manifest records your declaration that the export is complete.
Send back both `<Project>.jsonl` and `<Project>.manifest.json`.

Optional: `--source-ids ids.txt` and `--family-ids families.txt` (one identifier per line), using the same identifier form as the P3 records
(`original_source_id`, `upstream_source_id`, `document_family_id`).

Put both files in `private/p3/isolation/exclusions/` and run `bash scripts/p3_isolation.sh`. The importer rejects anything that is not opaque.
A project with only opaque data is reported `PARTIAL`, never complete. Identifiers in a different form simply do not match, so image exports matter most.
Exact hashes and hashed identifiers quarantine a match; perceptual matches cannot be pixel-checked without the image and are held (two or more hashes) or flagged (one).

## What an import can and cannot show
| Axis | With an opaque export |
|---|---|
| Inventory completeness | Only what the owner declares in the manifest; the benchmark side cannot verify it |
| Fingerprint detection | Exact file or pixel copies; hashed identifiers; perceptual hashes of whole images and nine half-size windows |
| Residual uncertainty | No pixel check and no geometric matching, so most crops, padded copies and screenshots stay undetected |
