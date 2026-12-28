#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x .venv-runtime/bin/python ]; then
  echo "Missing .venv-runtime. Create it and install torch/transformers first." >&2
  exit 1
fi

OUT="${1:-runs/p2_2_repro}"
REV="2fc06364715b967f1860aea9cf38778875588b17"
rm -rf "$OUT"
.venv-runtime/bin/docfaith demo "$OUT"

.venv-runtime/bin/python - "$OUT" "$REV" <<'EOF'
import json, sys, statistics
from pathlib import Path
from PIL import Image
from docfaith.runtime import ModelConfig, Qwen35Adapter, run_experiment
from docfaith.evaluate import evaluate

out = Path(sys.argv[1])
rev = sys.argv[2]
cfg = ModelConfig(
    model_key="qwen3.5-0.8b",
    revision=rev,
    processor_revision=rev,
    precision="bf16",
    device="cuda",
    attn_implementation="sdpa",
    thinking_mode=False,
    max_new_tokens=128,
    do_sample=False,
    seed=42,
    local_files_only=True,
)
adapter = Qwen35Adapter(cfg)
adapter.load()

# 3 warm-up iterations
img = Image.open(out / "en-O.png").convert("RGB")
for _ in range(3):
    adapter.predict(img, "What is A's price?", profile=False)

# Full clean run
clean_path = out / "preds_clean.jsonl"
run_experiment(out / "requests.jsonl", clean_path, adapter, profile=False, resume=False)
rep = evaluate(out / "manifest.jsonl", clean_path, f"Qwen3.5-0.8B@{rev[:8]}")
(out / "report_clean.json").write_text(json.dumps(rep, indent=2) + "\n")

# Alternating clean/profile timing benchmark (5 repeats per task)
reqs = {json.loads(l)["id"]: json.loads(l) for l in (out / "requests.jsonl").read_text().splitlines()}
selected = ["en-O-ocr", "vi-O-ocr", "en-O-vqa", "vi-O-vqa", "en-O-kie"]
timing_rows = []
for rep_i in range(5):
    order = (False, True) if rep_i % 2 == 0 else (True, False)
    for prof in order:
        for rid in selected:
            r = reqs[rid]
            im = Image.open(out / r["image"]).convert("RGB")
            res = adapter.predict(im, r["prompt"], profile=prof)
            d = res.instrumentation.finalize()
            timing_rows.append({"rep": rep_i, "profile": prof, "id": rid, "task": r["task"], **d})

(out / "alternating_timing.json").write_text(json.dumps(timing_rows, indent=2) + "\n")
print("Wrote", out / "report_clean.json", "and", out / "alternating_timing.json")
EOF
