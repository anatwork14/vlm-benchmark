# P1 FINAL — Cross-Project Isolation & Release Review

Aggregate cross-project leakage screening and release candidate population
report on branch `feat/p1-2-qualification` (integrating `775a0eb` from
`audit/cross-project-isolation`). No datasets, model weights, or sealed
holdouts were downloaded or opened. No inference or training was run.

## 1. Integration & verification

- Integrated commit: `775a0ebd19ccd590ba5632504a6d292c0f5d9437` (fast-forward, no force-push).
- Tests: **`49/49` PASS** (`0.541s`).
- `scripts.isolation` CLI verified returning intentional **`exit code 2`** (`BLOCKED_PENDING_LINEAGE_REVIEW`).

## 2. External inventories located & coverage

| Project | Status | Authorized Images Scanned | Unreadable | Notes |
|---|---|---:|---:|---|
| **STARLIGHT** | `PARTIAL` | 1,659 | 0 | 8 non-confirm dirs under `trustworthy-vlm/runs/`; `starlight-tritask-confirm` NOT opened |
| **SCOPE / BIND** | `PARTIAL` | 14,173 | 0 | 10 non-sealed dirs under `data/`; `bind_v14_pilot_eval_sealed` and `BIND-Natural-v1/raw_private` NOT opened |
| **STARLIGHT-TEMPO** | `MISSING` | 0 | — | No authorized local image directory found |
| **STARLIGHT-Bench** | `MISSING` | 0 | — | No authorized local image directory found |

Missing inventories and sealed holdouts are **NOT** treated as evidence of zero leakage.

## 3. Exact & suspected overlap matrix (against 498 canonical P1 images)

| External Project | Exact (`pixel_sha256`) | Suspected (`dHash ≤ 6`) | Breakdown by P1 Source / Sub-task |
|---|---:|---:|---|
| **STARLIGHT** | **0** | **6** | `DocVQA: 1`, `sroie_ocr: 5` (`starlight-december`: 4 hits, `starlight-m1-route-value`: 5 hits) |
| **SCOPE / BIND** | **0** | **26** | `DocVQA: 1`, `TAT-DQA: 5`, `WTQ: 14`, `vietfin_ocr: 6` (`BIND-Dataset-Package-v1`: 317 hits) |
| **STARLIGHT-TEMPO** | `UNKNOWN (MISSING)` | `UNKNOWN (MISSING)` | Inventory absent on host |
| **STARLIGHT-Bench** | `UNKNOWN (MISSING)` | `UNKNOWN (MISSING)` | Inventory absent on host |

## 4. Release candidate populations (original data preserved)

Flags propagated to `split_group_id`. DocVQA (100 images / 262 QA rows) is
permanently reserved from independent confirmatory evaluation.

| Population | Canonical Images | Document / QA Rows | By Source / Sub-task (images) |
|---|---:|---:|---|
| **Development (reserved DocVQA)** | **100** | **262** | `DocVQA: 100` |
| **Quarantined (exact external match)** | **0** | **0** | — *(subject to missing/sealed inventories)* |
| **Unresolved (`dHash ≤ 6`, group-propagated)** | **60** | **96** | `vietfin_ocr: 31`, `WTQ: 14`, `sroie_ocr: 10`, `TAT-DQA: 5` |
| **Independent eval candidates (pending review)** | **338** | **669** | `TAT-DQA: 93`, `sroie_ocr: 90`, `WTQ: 86`, `vietfin_ocr: 69` |
| **Total** | **498** | **1,027** | — |

## 5. Readiness status

- **`ENGINEERING_READY`: `true`** (`49/49` tests pass, deterministic pipeline, path-traversal & pre-adapter guards active)
- **`INFERENCE_AUTHORIZED`: `false`** (`cleared_for_transfer_or_confirmation: 0`, `STATE: BLOCKED_PENDING_LINEAGE_REVIEW`)

## 6. Remaining gates before confirmatory release

1. Supply authorized exclusion IDs / inventories for **STARLIGHT-TEMPO**, **STARLIGHT-Bench**, and the 3 sealed dirs (`starlight-tritask-confirm`, `bind_v14_pilot_eval_sealed`, `BIND-Natural-v1/raw_private`).
2. Manually adjudicate the **60 unresolved canonical images** (`96` doc/QA rows) flagged by `dHash ≤ 6` against STARLIGHT/BIND.
3. Complete human PII, license/API-sending, and language review via `private/p1/p1-4-v1/review_ui/index.html` (especially SROIE `99/100` regex flags, `3` MMDocBench TSV rows, `1` VietFinTab doc).
4. Freeze an immutable allowlist and split manifest before authorizing baseline inference.
