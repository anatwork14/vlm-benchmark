# P3.7 exclusion requests

Status on 2026-12-30:

| project | how it was sent | inventory received |
|---|---|---|
| ORBIT (added by the PI) | dispatched to the ORBIT agent in Herdr (pane `w6:p1`), 07:21 | yes, 07:50, verified (see [closeout](p3_7_closeout.md)) |
| BIND-Natural, BIND-v14-eval, SCOPE, STARLIGHT-Bench, STARLIGHT-TEMPO, STARLIGHT-confirm | **not sent**: no running agent owns them; forward the message in each section below | no |

The dataset team does not open sealed populations; the owner runs the command.

## Common to all requests
- **Run from:** the `vlm-benchmark-p3` checkout on this machine (paths below are relative to it). `.venv-p3` must exist.
- **Candidate package:** `private/p3/p3_7/owner_package/`. Its size and digests are in `PACKAGE.json` there.
- **Scope:** every image of the named population, all splits. Images inside parquet, zip or tar files are **not** read:
  extract them first, or name them in `EXCLUDED`.
- **Output:** `private/p3/p3_7/owner_results/<PROJECT>.screen.jsonl`, `.screen.manifest.json`, `.jsonl`, `.manifest.json`.
  Never commit them.
- **Result row schema:** `canonical_document_id`, `status` (`distinct|ambiguous|probable|confirmed|insufficient_evidence`),
  `hits` (SHA-256 of the matching owner file and alignment numbers).
- **Manifest schema:** `protocol=owner-screen-v2`, `project`, `reference_revision`, `included_populations`,
  `excluded_populations`, `owner_declares_complete`, `reference_files`, `candidate_list_sha256`, `candidates_requested`,
  `results_sha256`, `detector`, `config`, `references_sha256`, `screened`, `references`, `unreadable_references`, `status`.
- **Integrity checks on receipt** (`python -m scripts.p3.p37_owner verify`): protocol, project, detector-config digest,
  results digest, candidate-list digest, each candidate exactly once, at least one reference image, no unreadable file,
  identifier export holds hashes only. Any failure means REJECTED.
- **Authorisation:** the owner runs the command and returns the two manifest digests the script prints, in their own
  message. **No cryptographic signature scheme exists**; do not treat a file that merely appeared in the folder as a receipt.
- **On receipt:** every candidate that is not `distinct` is held, with its document family.
- **What the files reveal:** a match shows that the owner holds that image. Share privately.

The wrapper refuses the three sealed folders unless `OWNER_AUTHORIZES_SEALED` is set. In the three commands that set it,
the owner fills it in; no agent may.

## STARLIGHT-confirm
- **Responsible owner:** PI (sole committer of `trustworthy-vlm` in git history).
- **Required scope:** the sealed tri-task confirmation set.

```
Please run the P3 overlap screen on STARLIGHT-confirm (the sealed tri-task confirmation set). We receive hashes and match decisions only.
cd /home/anbui/projects/vlm-benchmark-p3
OWNER_AUTHORIZES_SEALED="<your name, date>" bash scripts/p3/p37_owner_run.sh STARLIGHT-confirm "$(git -C ../trustworthy-vlm rev-parse --short HEAD)" "the sealed tri-task confirmation set" ../trustworthy-vlm/runs/starlight-tritask-confirm
Then send back the two SHA-256 lines it prints.
```

## STARLIGHT-TEMPO
- **Responsible owner:** PI, to confirm (no local image directory is on record).
- **Required scope:** all STARLIGHT-TEMPO page and frame images, every split.

```
Please run the P3 overlap screen on STARLIGHT-TEMPO (all STARLIGHT-TEMPO page and frame images, every split). We receive hashes and match decisions only.
cd /home/anbui/projects/vlm-benchmark-p3
bash scripts/p3/p37_owner_run.sh STARLIGHT-TEMPO "$(git -C ../trustworthy-vlm rev-parse --short HEAD)" "all STARLIGHT-TEMPO page and frame images, every split" <TEMPO image dir>
Then send back the two SHA-256 lines it prints.
```

## STARLIGHT-Bench
- **Responsible owner:** PI, to confirm (no local image directory is on record).
- **Required scope:** all STARLIGHT-Bench images, every split.

```
Please run the P3 overlap screen on STARLIGHT-Bench (all STARLIGHT-Bench images, every split). We receive hashes and match decisions only.
cd /home/anbui/projects/vlm-benchmark-p3
bash scripts/p3/p37_owner_run.sh STARLIGHT-Bench "$(git -C ../trustworthy-vlm rev-parse --short HEAD)" "all STARLIGHT-Bench images, every split" <Bench image dir>
Then send back the two SHA-256 lines it prints.
```

## BIND-v14-eval
- **Responsible owner:** PI, to confirm (the BIND data folders carry no git history).
- **Required scope:** the sealed v14 evaluation set.

```
Please run the P3 overlap screen on BIND-v14-eval (the sealed v14 evaluation set). We receive hashes and match decisions only.
cd /home/anbui/projects/vlm-benchmark-p3
OWNER_AUTHORIZES_SEALED="<your name, date>" bash scripts/p3/p37_owner_run.sh BIND-v14-eval "<release or date>" "the sealed v14 evaluation set" ../data/bind_v14_pilot_eval_sealed
Then send back the two SHA-256 lines it prints.
```

## BIND-Natural
- **Responsible owner:** PI, to confirm (the BIND data folders carry no git history).
- **Required scope:** all BIND-Natural images including raw_private.

```
Please run the P3 overlap screen on BIND-Natural (all BIND-Natural images including raw_private). We receive hashes and match decisions only.
cd /home/anbui/projects/vlm-benchmark-p3
OWNER_AUTHORIZES_SEALED="<your name, date>" bash scripts/p3/p37_owner_run.sh BIND-Natural "<release or date>" "all BIND-Natural images including raw_private" ../data/BIND-Natural-v1
Then send back the two SHA-256 lines it prints.
```

## SCOPE
- **Responsible owner:** PI (sole committer of `scope` in git history).
- **Required scope:** all SCOPE images, every split.

```
Please run the P3 overlap screen on SCOPE (all SCOPE images, every split). We receive hashes and match decisions only.
cd /home/anbui/projects/vlm-benchmark-p3
bash scripts/p3/p37_owner_run.sh SCOPE "$(git -C ../scope rev-parse --short HEAD)" "all SCOPE images, every split" <SCOPE image dir(s)>
Then send back the two SHA-256 lines it prints.
```

## ORBIT
- **Why:** completed inference and training experiments (PI decision, 2026-12-30).
- **Required scope:** every image used for training, inference, probing or development, all phases and splits.
- The message sent is the common command with `ORBIT`, `$(git -C ../orbit rev-parse --short HEAD)` and ORBIT's image
  directories, plus: change nothing in the ORBIT repository, CPU only, name anything left out.
