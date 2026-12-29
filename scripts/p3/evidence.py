"""Evidence levels for relationships between a candidate image and a reference image.

L0 nothing detected            L1 one weak signal (single hash or crop window), pixel check fails
L2 multiple signals: >=2 hashes, or a weak signal that also passes the pixel check (needs adjudication)
L3 shared source document / derived duplicate, established by identifiers or human adjudication only
L4 exact copy (file or decoded pixels)

Image similarity alone never yields L3: a template with one changed value looks almost identical.
The same ``signals`` function is used in production (run_isolation) and by the validation suite (dupval).
"""
from __future__ import annotations

from multiprocessing import get_context
from pathlib import Path

import numpy as np
from PIL import Image

from .isolation import AHASH_T, BLOCK_T, DHASH_T, PHASH_T, THUMB_N

WINDOW_T = 4
LEVELS = ("L0", "L1", "L2", "L3", "L4")


def thumb(im: Image.Image) -> np.ndarray:
    return np.asarray(im.convert("L").resize((THUMB_N, THUMB_N), Image.Resampling.BOX), dtype=np.uint8)


def window_thumb(gray: Image.Image, k: int) -> np.ndarray:
    """Thumbnail of window k of the 3x3 half-size grid used by isolation.window_dhashes."""
    w, h = gray.size
    x0, y0 = int((k % 3) * w * 0.25), int((k // 3) * h * 0.25)
    return thumb(gray.crop((x0, y0, x0 + w // 2, y0 + h // 2)))


def block_diff(many: np.ndarray, one: np.ndarray) -> np.ndarray:
    """Worst 8x8-block mean absolute grey difference of each thumbnail in ``many`` to ``one``."""
    k = THUMB_N // 8
    d = np.abs(many.astype(np.int16) - one).reshape(-1, k, 8, k, 8).mean(axis=(2, 4))
    return d.reshape(len(many), -1).max(axis=1)


class Candidates:
    def __init__(self, fps: list[dict], thumbs: np.ndarray):
        u = lambda k: np.array([int(f[k], 16) for f in fps], dtype=np.uint64)
        self.d, self.a, self.p = u("dhash"), u("ahash"), u("phash")
        self.file = np.array([f["file_sha256"] for f in fps])
        self.pixel = np.array([f["pixel_sha256"] for f in fps])
        self.thumbs = thumbs


def signals(c: Candidates, ref: dict, image: Image.Image | None) -> list[tuple]:
    """[(candidate_index, level, signal, dhash_distance)] for one reference entry.
    ``image`` is None for fingerprint-only (opaque) references: no pixel or crop check is possible."""
    dist = lambda arr, k: np.bitwise_count(arr ^ np.uint64(int(ref[k], 16)))
    dd = dist(c.d, "dhash")
    hits = (dd <= DHASH_T).astype(np.int8) + (dist(c.a, "ahash") <= AHASH_T) + (dist(c.p, "phash") <= PHASH_T)
    exact = (c.file == ref.get("file_sha256")) | (c.pixel == ref.get("pixel_sha256"))
    out = [(int(i), 4, "exact", int(dd[i])) for i in np.nonzero(exact)[0]]
    hits[exact] = 0
    if ref.get("exact_only"):
        return out
    out += [(int(i), 2, "multi_hash", int(dd[i])) for i in np.nonzero(hits >= 2)[0]]
    single = np.nonzero(hits == 1)[0]
    gray = None
    if len(single):
        ok = np.zeros(len(single), bool)
        if image is not None:
            gray = image.convert("L")
            ok = block_diff(c.thumbs[single], thumb(gray)) < BLOCK_T
        out += [(int(i), 2 if o else 1, "single_hash+pixel" if o else "single_hash", int(dd[i])) for i, o in zip(single, ok)]
    seen = exact | (hits >= 2)
    for k, w in enumerate(ref.get("windows", [])):
        m = np.nonzero((np.bitwise_count(c.d ^ np.uint64(int(w, 16))) <= WINDOW_T) & ~seen)[0]
        if not len(m):
            continue
        ok = np.zeros(len(m), bool)
        if image is not None:
            gray = gray or image.convert("L")
            ok = block_diff(c.thumbs[m], window_thumb(gray, k)) < BLOCK_T
        out += [(int(i), 2 if o else 1, "crop_window+pixel" if o else "crop_window", int(dd[i])) for i, o in zip(m, ok)]
    return out


_C: Candidates | None = None


def _one(entry: dict):
    path = entry.get("key", "").rsplit("|", 2)[0]
    name = path or entry.get("name", "opaque")  # private ledgers keep the path so reviewers can compare
    if path and Path(path).is_file():
        with Image.open(path) as im:
            im.load()
            return name, signals(_C, entry, im)
    return name, signals(_C, entry, None)


def compare(cands: Candidates, entries: list[dict], *, workers: int = 6) -> dict:
    """{candidate_index: {"level", "signals": {signal: count}, "min_dhash", "examples"}}; L0 omitted."""
    global _C
    _C = cands
    out: dict[int, dict] = {}
    if not entries:
        return out
    if workers > 1 and len(entries) > 50:
        with get_context("fork").Pool(workers) as pool:
            _fold(out, pool.imap(_one, entries, chunksize=8))
    else:
        _fold(out, map(_one, entries))
    return out


def _fold(out: dict, results) -> None:
    for name, rows in results:
        for i, level, sig, dd in rows:
            r = out.setdefault(i, {"level": 0, "signals": {}, "min_dhash": 64, "examples": [], "suspects": []})
            if (level >= 2 or dd <= 6) and name not in r["suspects"]:  # every image an adjudicator must clear
                r["suspects"].append(name)
            r["signals"][sig] = r["signals"].get(sig, 0) + 1
            r["min_dhash"] = min(r["min_dhash"], dd)
            if level > r["level"]:
                r["level"], r["examples"] = level, []
            if level == r["level"] and len(r["examples"]) < 3:
                r["examples"].append({"reference": name, "signal": sig})
