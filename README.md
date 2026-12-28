# ViEn-DocFaith · VLM Benchmark

**How well can a model read Vietnamese and English documents, extract the right fields, and answer from the right evidence?**

[Quick start](#quick-start) · [Tiếng Việt](docs/README.vi.md) · [Dataset card](data/README.md) · [Evaluation](docs/evaluation.md) · [Research protocol](docs/protocol.vi.md) · [Contributing](CONTRIBUTING.md)

**v0.2 · CPU evaluation available · Pilot data pending review**

ViEn-DocFaith evaluates OCR, key information extraction (KIE) and visual question answering (VQA) on shared documents. It separates answer accuracy, responses to controlled image changes, and inference cost. The repository ships a small synthetic test set generator. No trained model, third-party image collection or model ranking is included.

## A question with two plausible sources

Suppose A and B both cost 75. Returning 75 for A leaves the source ambiguous. Ask the same question on four independently rendered inputs.

| Variant | Price A | Price B | Expected answer | Purpose |
|---|---:|---:|---:|---|
| O · original | 75 | 75 | 75 | Establish correctness |
| S · same-value redraw | 75 | 75 | 75 | Check stability |
| T · target edit | 82 | 75 | 82 | Follow the requested field |
| R · rival edit | 75 | 93 | 75 | Ignore a distractor |

Selective accuracy requires four correct answers. A constant answer of 75 gets three of four questions right and fails this test. This is behavioral evidence. Component attribution requires additional interventions.

## Prepare real data for local review

Run `bash scripts/prepare.sh` from a checkout with Python 3.11+, curl and Bash. The [one-command guide](docs/prepare.md) explains the 300 candidate images, pinned source versions and verification limits. This is separate from the synthetic smoke test.

## Quick start

Run from a checkout with Python 3.11+ and DejaVu Sans. On Linux the font package is often named `fonts-dejavu-core`. Pass `--font /path/to/font.ttf` to use another Vietnamese-capable font.

```bash
git clone https://github.com/anatwork14/vlm-benchmark.git
cd vlm-benchmark
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
docfaith demo runs/demo
docfaith validate runs/demo/manifest.jsonl
docfaith score runs/demo/manifest.jsonl runs/demo/oracle.jsonl runs/oracle.json --model oracle
docfaith score runs/demo/manifest.jsonl runs/demo/constant.jsonl runs/constant.json --model constant
```

The generator creates 8 PNGs, 24 task records, model requests without labels, and two fixture prediction files. Expect SelectiveAcc 1.0 for the oracle and 0.0 for the constant baseline in both languages. Neither is a VLM result. Use a fresh directory for each run. Outputs are never overwritten.

## Evaluate a model

Use a local adapter or bring predictions from another inference framework. A local Python function receives a PIL RGB image and a prompt. Return text or a prediction dictionary. Initialize the model once at module load. Run from the directory containing your trusted adapter.

```bash
python -m docfaith infer runs/demo/requests.jsonl runs/predictions.jsonl --adapter my_adapter:predict
docfaith score runs/demo/manifest.jsonl runs/predictions.jsonl runs/report.json --model my-model-revision
```

See the [input contract, examples and comparison commands](docs/evaluation.md). The scorer runs offline and requires one result per ID, including explicit failures.

| Task | Implemented in the evaluator |
|---|---|
| OCR | NFC CER, whitespace WER, BCER, Vietnamese tone, vowel quality and đ/d errors with coverage |
| KIE | Exact entity micro-F1, row F1, document EM, strict schema validity, false fills, value collisions |
| VQA | Strict EM, ANLS, single-box joint accuracy, O/S/T/R selective accuracy |
| Systems | Adapter wall time and optional supplied latency, memory and stage measurements |
| Comparison | Paired cluster bootstrap of task metrics within one reporting group |

## Research status

| Stage | Scope | Status |
|---|---|---|
| P0 | Scorer fixtures and synthetic integration tests | Runnable for the subset above |
| P1 | 200 source documents, 5,200 planned requests across four models including prompt checks | Data review pending |
| P2 | Controlled interventions, arithmetic conflict, grid shifts and internal probes | Protocol only |
| P3 | Independent, powered comparisons | Sample size depends on P1 |

The [39 metric groups](docs/protocol.vi.md) define the research scope. Table parsing, multi-box evaluation, hardware hooks and architecture experiments remain future work. This dataset has no public leaderboard yet.

## Design references

We use separate model, task and scoring interfaces inspired by [lmms-eval](https://github.com/EvolvingLMMs-Lab/lmms-eval/blob/main/skills/lmms-eval-guide/references/tasks.md), stable sample identifiers and dataset-specific prompts as in [VLMEvalKit](https://github.com/open-compass/VLMEvalKit/blob/main/docs/en/Development.md), explicit evaluation settings as in [OmniDocBench](https://github.com/opendatalab/OmniDocBench), and file-based tests as in [olmOCR-Bench](https://github.com/allenai/olmocr/blob/main/olmocr/bench/benchmark.py). The local interchange format is UTF-8 JSONL. Native compatibility with those frameworks has not been tested.

## Data and attribution

See the [source register](data/sources.csv) for candidate references. Each source retains its own terms. No blanket license is asserted for third-party data. When reporting results, identify the repository URL, commit SHA, dataset revision, split and scorer configuration.
