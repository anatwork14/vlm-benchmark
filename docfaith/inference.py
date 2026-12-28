"""Call an explicitly supplied local Python adapter on pixels and prompts only."""

import json
from pathlib import Path
from time import perf_counter

from PIL import Image

from .evaluate import load, require


def run(requests, output, predict):
    root = Path(requests).resolve().parent
    require(not (root / "manifest_candidates.jsonl").exists(),
            "candidate pool is isolated; use a separately reviewed release")
    records = load(requests)
    with open(output, "x", encoding="utf8") as f:
        for key, row in records.items():
            require(
                set(row) == {"id", "image", "task", "prompt", "language"},
                "expected label-free requests",
            )
            path = (root / row["image"]).resolve()
            require(path.is_relative_to(root), "invalid image path")
            start = perf_counter()
            with Image.open(path) as image:
                pixels = image.convert("RGB")
                pixels.info.clear()
            try:
                prediction = predict(pixels, row["prompt"])
            except TimeoutError:
                prediction = {"status": "timeout", "text": ""}
            elapsed_ms = 1000 * (perf_counter() - start)
            if isinstance(prediction, str):
                prediction = {"text": prediction}
            require(
                isinstance(prediction, dict)
                and isinstance(prediction.get("text"), str)
                and "id" not in prediction,
                "bad adapter response",
            )
            f.write(
                json.dumps(
                    dict(**prediction, id=key, wall_ms=elapsed_ms),
                    allow_nan=False,
                    ensure_ascii=False,
                )
                + "\n"
            )
            f.flush()
