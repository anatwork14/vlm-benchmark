"""Call an explicitly supplied local Python adapter on pixels and prompts only."""

import json
from pathlib import Path
from time import perf_counter

from PIL import Image

from .evaluate import load, require, validate


def preflight(requests):
    """The current release supports verified synthetic controls only."""
    root = Path(requests).resolve().parent
    manifest = root / "manifest.jsonl"
    require(not (root / "manifest_candidates.jsonl").exists(),
            "candidate pool is isolated")
    require(manifest.is_file(), "missing companion manifest")
    rows = load(manifest)
    require(all(r.get("origin") == "synthetic" and r.get("split") != "p1_candidate"
                for r in rows.values()), "real or candidate records are isolated")
    validate(manifest)
    records = load(requests)
    require(rows.keys() == records.keys(), "request inventory mismatch")
    fields = ("id", "image", "task", "prompt", "language")
    for key, req in records.items():
        require(req == {k: rows[key][k] for k in fields}, "request mismatch")
    return records


def run(requests, output, predict):
    root = Path(requests).resolve().parent
    records = preflight(requests)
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
