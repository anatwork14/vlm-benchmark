# Exclusion screening request: STARLIGHT-TEMPO

**To:** owner of STARLIGHT-TEMPO. **From:** ViEn-DocFaith (P3) dataset team.

We need to know which of our candidate images overlap your data. You run the screen yourself; we never receive or open your images.

## Data scope
all STARLIGHT-TEMPO page and frame images, every split (development, evaluation and sealed images). If you leave anything out, name it with `--excluded`.

## Commands
From a checkout of `feat/p3-dataset-foundation` with its environment (`bash scripts/p3_validate.sh` creates `.venv-p3`), and with `private/p3/canonical/<build>` available (same machine, or a copy shared privately):

```bash
export P3_ROOT=$PWD/private/p3
B=private/p3/canonical/p3-b8b76404f1
# 1. full-strength screen: finds crops, padding, rescans (protocol owner-screen-v2, detector overlap-v2.0)
.venv-p3/bin/python -m scripts.p3.screen owner --project STARLIGHT-TEMPO --candidates $B \
    --ids private/p3/handoffs/candidate_ids.txt --images <image-dir> [--images <image-dir2>] \
    --revision <commit-or-release> --included "all STARLIGHT-TEMPO page and frame images, every split" --out STARLIGHT-TEMPO.screen.jsonl
# 2. identifiers and exact hashes (protocol v1)
.venv-p3/bin/python -m scripts.p3.exclusions export --project STARLIGHT-TEMPO --images <image-dir> \
    [--source-ids source_ids.txt] [--family-ids family_ids.txt] \
    --revision <commit-or-release> --included "all STARLIGHT-TEMPO page and frame images, every split" --out STARLIGHT-TEMPO.jsonl
```
Give source and document-family identifiers in the form your dataset publisher uses (one per line).

## What you send back
| File | Content |
|---|---|
| `STARLIGHT-TEMPO.screen.jsonl` | our candidate id, decision class, alignment numbers, SHA-256 of your matching file |
| `STARLIGHT-TEMPO.screen.manifest.json` | revision, populations, file counts, candidate-list digest, detector config digest, results SHA-256 |
| `STARLIGHT-TEMPO.jsonl`, `STARLIGHT-TEMPO.manifest.json` | hashes and hashed identifiers only |

No images, file names, text or labels. A SHA-256 of your file and a match to a public image do reveal that you hold that image: share privately, never commit.

## Submission and verification
Put the files in `private/p3/isolation/exclusions/` (or send them privately to the dataset team), then `bash scripts/p3_isolation.sh`.
We check `results_sha256` against the file, the candidate-list digest against our list, and the detector config digest against ours.

## Old v1-only exports
A v1 hash export finds exact copies, identifiers and whole-image look-alikes, **not** crops or padded copies. It is recorded as such and is not treated as equivalent to the v2 screen.
