#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x .venv-runtime/bin/python ]; then
  echo "Missing .venv-runtime. Create it and install torch/transformers first." >&2
  exit 1
fi

OUT="${1:-runs/p2_synth_$(date -u +%Y%m%dT%H%M%SZ)}"
REV="2fc06364715b967f1860aea9cf38778875588b17"
if [ ! -f "$OUT/manifest.jsonl" ]; then
  if [ -e "$OUT" ]; then
    echo "Refusing to overwrite existing directory without manifest.jsonl: $OUT" >&2
    exit 1
  fi
  .venv-runtime/bin/docfaith demo "$OUT"
fi

.venv-runtime/bin/python - "$OUT" "$REV" <<'EOF'
import json, sys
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

# Safe resumable clean run (never deletes existing outputs)
clean_path = out / "preds_clean.jsonl"
stats = run_experiment(out / "requests.jsonl", clean_path, adapter, profile=False, resume=True)
print("RUN_STATS:", stats)
rep = evaluate(out / "manifest.jsonl", clean_path, f"Qwen3.5-0.8B@{rev[:8]}")
(out / "report_clean.json").write_text(json.dumps(rep, indent=2) + "\n")
print("Wrote", out / "report_clean.json")
EOF
