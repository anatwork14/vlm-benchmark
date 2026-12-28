# P2.1 — Runtime Correctness & First Real VLM Synthetic Execution

Branch: `feat/p2-runtime`. Never touches PR #1, `.venv-data`, or real P1 data.

## Status tags

- `CPU_VERIFIED`: `58/58` unit & regression tests passing (`0.785s`).
- `MOCK_VERIFIED`: incompatible resume blocking, corrupt/duplicate/unknown checkpoint rejection, execution/format/correctness/failure separation, `preflight()` authorization enforcement.
- `GPU_VERIFIED`: `Qwen/Qwen3.5-0.8B` native unmodified BF16 on RTX 3060 across 3 warm-ups + 24 clean + 24 profiled synthetic requests + Grounded VQA smoke test (`0/24` output diffs between clean and profile runs).
- `UNAVAILABLE`: `prefill_ms` inside `generate()`, `causal_conv1d`, `flash-linear-attention` fast kernels (fell back to reference PyTorch), and weights for 2B/4B/9B (not downloaded).
- `UNRESOLVED`: Grounded VQA strict JSON format compliance (`invalid_grounded_json` on un-tuned native prompt) and KIE strict JSON schema compliance (`schema_rate = 0.0`).

## Exact environment & model pin

- Environment: `.venv-runtime` (`.venv-data` untouched)
- `torch==2.16.0+cu132`, `torchvision==0.29.2`, `transformers==5.27.1`, `accelerate==1.16.0`, `huggingface-hub==2.8.0`, `safetensors==0.8.0`, `pillow==13.0.0`, `numpy==2.5.5`, `scipy==1.18.1`, `rapidfuzz==4.0.1`
- Model: `Qwen/Qwen3.5-0.8B`
- Pinned revision: `2fc06364715b967f1860aea9cf38778875588b17`
- Weight snapshot size: `1,769,980,465` bytes (`1.648 GiB`)
- GPU: `NVIDIA GeForce RTX 3060` (`11,243.0 / 12,287.5 MiB` free at run time)
- Peak GPU memory: `1,819.69 MiB` allocated, `1,872.0 MiB` reserved

## Bugs fixed in P2.1

1. **Immutable experiment identity & strict resume**: `compute_experiment_identity()` hashes model ID, resolved revisions, manifest/image/request digests, prompt config, decoding config, precision, `profile_mode`, runtime version, and package versions. Incompatible resume, duplicate IDs, unknown IDs, and malformed checkpoints fail **before** `adapter.load()`.
2. **Execution vs correctness separation**: online inference sets `task_correctness="unscored"` and `failure_type="unresolved"` (ground truth never enters adapters). Offline `diagnose_prediction()` separates `execution_status`, `format_status`, `task_correctness`, and `failure_type`.
3. **Unified authorization**: replaced custom `_check_authorized()` with `docfaith.inference.preflight()`.
4. **Correct instrumentation**: separated `generate_total_ms` from `decode_ms` (post-first-token only); captured real `ttft_ms` via `StoppingCriteria`; `tpot_ms` excludes first token; distinguished `input_sequence_tokens`, `text_tokens`, `visual_placeholder_tokens`, `visual_tokens_pre_merge`, `visual_tokens_post_merge`, `generated_tokens`; unified evaluator `timing` schema output.

## Architecture & boundary tensor shapes (`520×300` RGB synthetic PNG)

- Model: `Qwen3_5ForConditionalGeneration` (`top`: `model`, `lm_head`)
- Processor: `Qwen3VLProcessor` / `Qwen2VLImageProcessor` (`merge_size=2`)
- `model.model.visual`: `patch_embed` (`Qwen3_5VisionPatchEmbed`), `pos_embed`, `rotary_emb`, `blocks` (`12`), `merger` (`Qwen3_5VisionPatchMerger`)
- `model.model.language_model`: `embed_tokens`, `layers` (`24`), `norm`, `rotary_emb`
- `lm_head`: `Linear`
- Input shapes: `input_ids=(1, 164)`, `pixel_values=(576, 1536)` `float32`, `image_grid_thw=(1, 3)`
- Boundary shapes: `patch_embed_out=(576, 768)`, `visual_last_block_out=(576, 768)`, `merger_out=(144, 1024)`, `lm_last_layer_out=(1, 164, 1024)`, `lm_head_out=(1, 164, 248320)`

## Synthetic smoke test results (24 requests: VI/EN × O/S/T/R × OCR/KIE/VQA)

| Metric (avg across 24 requests) | Clean (`profile=False`) | Profile (`profile=True`) |
|---|---:|---:|
| `image_load_ms` | 1.55 | 1.50 |
| `preprocess_ms` | 7.01 | 6.16 |
| `h2d_ms` | 3.01 | 3.04 |
| `vision_ms` | `null` | **35.17** |
| `merge_ms` | `null` | **0.65** |
| `prefill_ms` | `null` | `null` |
| `decode_ms` | 2,054.64 | 1,860.21 |
| `generate_total_ms` | 2,248.32 | 2,033.38 |
| `parse_ms` | 0.60 | 0.43 |
| `ttft_ms` | 205.25 | 183.87 |
| `tpot_ms` | 77.85 | 69.32 |
| `e2e_ms` | 2,262.41 | 2,046.21 |
| `peak_alloc_mib` | 1,819.55 | 1,819.55 |
| `throughput_tok_s` | 11.57 | 12.90 |
| `input_sequence_tokens` / `text` / `vis_ph` | 173.5 / 29.5 / 144.0 | 173.5 / 29.5 / 144.0 |
| `visual_tokens_pre_merge` / `post_merge` | 576.0 / 144.0 | 576.0 / 144.0 |

Output parity between clean and profile runs: **`0 / 24` differences**.

Task scores (clean run, native unmodified model):
- `en/ocr/{O,S,T,R}`: `CER = 0.033`, `WER = 0.0`
- `vi/ocr/{O,S,T,R}`: `CER = 0.147`, `WER = 0.0`, `DER_all = 0.0` (`v_coverage = 1.0`, `d_coverage = 1.0`)
- `en/vqa/{O,S,T,R}` & `vi/vqa/{O,S,T,R}`: `EM = 0.0`, `ANLS = 0.667`, `Joint = 0.0` (extra formatting/punctuation)
- `en/kie/{O,S,T,R}`: `parse_rate = 0.0`, `schema_rate = 0.0`; `vi/kie/R`: `parse_rate = 1.0`, `schema_rate = 0.0`
- Grounded VQA smoke: `invalid_grounded_json` (model emitted fenced `bbox_2d` array and truncated at `max_new_tokens=128`)

## Reproduce

```bash
.venv-data/bin/python -m unittest discover -s tests -v
.venv-runtime/bin/docfaith demo runs/p2_1_demo_repro
```
