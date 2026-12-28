# Evaluation contract · v0.2.0

Run from the repository root. Every file uses UTF-8 JSON Lines. Each record has a unique nonempty string id. Do not include blank lines or duplicate JSON keys. The executable [validator](../docfaith/evaluate.py) and [demo generator](../docfaith/demo.py) define the supported subset.

## Manifest and requests

Example for a local image, with an illustrative annotation.

```json
{"id":"x1","image":"images/page.png","prompt":"What is A's price?","task":"vqa","language":"en","doc_id":"p1","cluster_id":"family7","template_id":"t1","parent_id":"original1","question_id":"q1","variant":"O","source":"example","revision":"r1","split":"dev","pii_status":"no_pii_verified","origin":"synthetic","source_access":"public","gt":"75","bbox":[300,156,338,178]}
```

Use one dataset revision and split per file. Images must resolve inside its directory. A request contains only id, image, prompt, task and language. Forward only image pixels and prompt to the model. Use opaque IDs for real submissions. Different questions on one parent must have distinct question_id values shared across edits. Group paired languages, variants and related templates by cluster_id. Use O for ordinary examples. VQA edits require a full quartet for the same question and cluster. Never mix arithmetic-conflict probes into these quartets.

| Field | Allowed values |
|---|---|
| language | vi, en |
| task | ocr, kie, vqa |
| origin | real, synthetic |
| source_access | public, internal, restricted |
| pii_status | no_pii_verified, redacted_verified |
| variant | O, S, T, R |

OCR gold is a string. VQA gold is a nonempty string and can have one evidence box in original image pixels, [left, top, right, bottom] with exclusive upper bounds. KIE gold is an object as below. The current profile requires one or more rows with unique nonempty SKU strings and consistent keys. Values are strings or null. Header-only datasets require another profile.

```json
{"header":{"title":"PRICE LIST"},"line_items":[{"sku":"A","price":"75"},{"sku":"B","price":"75"}]}
```

## Predictions

```jsonl
{"id":"x1","text":"75","bbox":[300,156,338,178],"timing":{"first_ms":100,"last_ms":120,"e2e_ms":125,"tokens":2,"peak_mib":5100}}
{"id":"x2","text":"","status":"timeout"}
{"id":"x3","text":"{\"header\":{\"title\":\"PRICE LIST\"},\"line_items\":[{\"sku\":\"A\",\"price\":\"75\"}]}"}
```

Supply one row per manifest ID. Use ok (default), timeout or error. KIE text is the exact generated string. Never strip Markdown, repair JSON or supply parsed objects. Failed requests count as empty output and lower completion. For a local adapter, return text or a dict with the same fields except id. The runner catches TimeoutError. Other adapter exceptions stop the run to expose bugs. Only import trusted local code. No model SDK is required for offline scoring.

Optional timing fields are in milliseconds relative to request start. Supply all four of first_ms, last_ms, e2e_ms, tokens. Optional keys are peak_mib, vision_ms, merge_ms, prefill_ms, decode_ms and visual_tokens. The local runner also records wall_ms including image loading. GPU synchronization, streaming timestamps and memory profiling are the adapter's responsibility. No token timestamps means no TTFT or TPOT estimate. visible_value is optional and only for an explicitly emitted intermediate field. Do not collect private reasoning.

## Reading results

- OCR sums Levenshtein edits before division. WER uses whitespace tokens. Vietnamese DER uses deterministic grapheme alignment and can be quadratic in page length. Use line-level fixtures for large diagnostic runs. CER can exceed one.
- KIE requires exact keys and string values or null. An invalid schema yields an empty prediction. Hungarian matching gives weight one to exact SKU and zero otherwise. Zero-weight matches are rejected. Unmatched rows contribute each present field. A value collision does not identify the source.
- VQA exact match preserves whitespace and case after NFC. ANLS lowercases and requires normalized distance strictly below 0.5. Joint requires exact answer and IoU at least 0.5. Missing predicted evidence counts as a miss. These are local metrics, not official scores for external benchmarks.
- Groups report counts and scores per language/task/variant. Quads use all four conditions. Conditional rates require a correct original. Null means undefined. Per-ID counts and timing summaries contain no answer text, but IDs must still be reviewed before sharing.

## Paired comparison

```bash
docfaith compare runs/a.json runs/b.json vi/ocr/O cer --reps 10000 --seed 42 --k 6
```

Use matching manifest, image bytes and scorer version. Pick a scalar key under scores. The percentile bootstrap samples whole clusters with replacement within a group, recalculates the metric and reports a Bonferroni interval for k planned comparisons. Positive differences favor A. The command refuses one cluster or any undefined resample. The smoke demo intentionally fails this requirement. Two clusters are a software minimum, not an adequate research sample. Preregister the practical margin and resampling strata. Use independent P3 data for ranking. Never use the pilot to tune prompts and confirm the same comparison.

For real runs, archive the git commit, environment lock, font and processor revisions, model and checkpoint revision, prompt, decoding configuration, device, dtype, batch, warm-up policy, run order and failure counts beside the report. Keep raw predictions private.
