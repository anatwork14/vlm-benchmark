"""Controlled validation of the duplicate detector with known ground truth.

    python -m scripts.p3.dupval private/p3/canonical/<build>

Positives are transformations of real corpus images. Hard negatives are (a) synthetic pages that share a
template but differ in values and (b) real look-alikes: the nearest perceptual-hash neighbour within the same
issuer/source that is a different source record. Families are split in two disjoint halves (calibration,
held_out). Thresholds are those fixed in isolation.py/evidence.py: nothing is tuned here.
Real negatives are ASSUMED distinct because their source records differ; hidden duplicates would count as
false positives. Images are read locally; only aggregate numbers are written.
"""
from __future__ import annotations

import io
import math
import random
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from . import evidence, geomatch, isolation as iso
from .common import hamming_hex, image_fingerprint, read_jsonl, sha256_bytes, sub, write_json


def _png(im):
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def _jpg(im, q):
    b = io.BytesIO(); im.convert("RGB").save(b, "JPEG", quality=q); return b.getvalue()


def _scale(im, s):
    return im.resize((max(8, round(im.width * s)), max(8, round(im.height * s))), Image.Resampling.BILINEAR)


def _crop(im, keep, corner=False):
    f = math.sqrt(keep)  # ``keep`` is the retained AREA
    w, h = round(im.width * f), round(im.height * f)
    x, y = (0, 0) if corner else ((im.width - w) // 2, (im.height - h) // 2)
    return im.crop((x, y, x + w, y + h))


def _pad(im, f):
    return ImageOps.expand(im, (round(im.width * f), round(im.height * f)), fill=(255, 255, 255))


def _screenshot(im):
    s = _scale(ImageEnhance.Brightness(im).enhance(0.96), 0.8)
    out = Image.new("RGB", (s.width + 16, s.height + 48), (236, 236, 236))
    ImageDraw.Draw(out).rectangle([0, 0, out.width, 32], fill=(60, 60, 70))
    out.paste(s, (8, 40))
    return out


TRANSFORMS = {
    "exact_copy": None,
    "png_reencode": lambda im: _png(im),
    **{f"jpeg_q{q}": (lambda q: lambda im: _jpg(im, q))(q) for q in (95, 75, 50, 30)},
    **{f"resize_{s}": (lambda s: lambda im: _png(_scale(im, s)))(s) for s in (0.25, 0.5, 0.75, 1.5)},
    **{f"crop_center_{int(k*100)}": (lambda k: lambda im: _png(_crop(im, k)))(k) for k in (0.95, 0.9, 0.75, 0.5, 0.25)},
    **{f"crop_corner_{int(k*100)}": (lambda k: lambda im: _png(_crop(im, k, True)))(k) for k in (0.9, 0.5, 0.25)},
    "pad_5pct": lambda im: _png(_pad(im, 0.05)),
    "pad_15pct": lambda im: _png(_pad(im, 0.15)),
    "grayscale": lambda im: _png(im.convert("L").convert("RGB")),
    "screenshot_like": lambda im: _png(_screenshot(im)),
    "combined": lambda im: _jpg(_scale(_crop(im.convert("L").convert("RGB"), 0.9), 0.6), 60),
}


@lru_cache(maxsize=8)
def _geo(raw: bytes) -> dict:
    return geomatch.features(raw)


@lru_cache(maxsize=4)  # a base image serves as reference for every transform
def entry(raw: bytes) -> dict:
    return dict(image_fingerprint(raw), windows=iso.window_dhashes(raw), name="ref")


def decide(cand_raw: bytes, ref_raw: bytes) -> dict:
    """Detector outcome for one (candidate, reference) pair, as production computes it."""
    fp = image_fingerprint(cand_raw)
    with Image.open(io.BytesIO(cand_raw)) as im:
        t = evidence.thumb(im)[None]
    ref = entry(ref_raw)
    with Image.open(io.BytesIO(ref_raw)) as im:
        rows = evidence.signals(evidence.Candidates([fp], t), ref, im)
        rt = evidence.thumb(im)
    level = max((r[1] for r in rows), default=0)
    s = iso.hash_signal(fp, ref)
    internal = fp["pixel_sha256"] == ref["pixel_sha256"] or (s["hits"] >= 2 and bool(evidence.block_diff(t, rt)[0] < iso.BLOCK_T))
    geo = geomatch.verify(_geo(cand_raw), _geo(ref_raw)) is not None
    return {"level": level, "flag": level >= 1, "hold": level >= 2, "internal_link": internal,
            "geometric": geo, "hold_or_geometric": level >= 2 or geo}


def wilson(k: int, n: int, z: float = 1.96):
    if not n:
        return None
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(p, 4), round(max(0, c - h), 4), round(min(1, c + h), 4)]


def synth_template(kind: int, seed: int, change: str) -> bytes:
    """Same layout for equal ``kind``; values from ``seed``. change: none | one | all."""
    lay, val = random.Random(kind), random.Random(seed)
    w, h = lay.choice([(900, 1200), (1200, 900), (600, 1400)])
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    cols, n = lay.randint(3, 5), lay.randint(12, 24)
    d.rectangle([40, 30, w - 40, 100], fill=(lay.randint(0, 120),) * 3)
    base = random.Random(kind * 7 + 1)
    values = [[base.randint(1000, 9999999) for _ in range(cols)] for _ in range(n)]
    if change == "all":
        values = [[val.randint(1000, 9999999) for _ in range(cols)] for _ in range(n)]
    elif change == "one":
        values[val.randrange(n)][val.randrange(cols)] = val.randint(1000, 9999999)
    for r in range(n):
        y = 140 + r * (h - 200) // n
        d.line([40, y - 8, w - 40, y - 8], fill=(150, 150, 150))
        for c in range(cols):
            d.text((50 + c * (w - 100) // cols, y), f"{values[r][c]:,}", fill="black", font_size=22)
    return _png(im)


def half(family: str) -> str:
    return "calibration" if int(sha256_bytes(("p31|" + family).encode())[:4], 16) % 2 == 0 else "held_out"


def build_pairs(build: Path, per_source: int = 30, seed: int = 3):
    docs = read_jsonl(build / "documents.jsonl")
    by_src = defaultdict(list)
    for d in docs:
        by_src[d["source_dataset"]].append(d)
    rng = random.Random(seed)
    raw = lambda d: (build / d["image_path"]).read_bytes()
    for src, ds in sorted(by_src.items()):
        by_key = defaultdict(list)
        for d in ds:
            by_key[d.get("diversity_key")].append(d)
        fams = defaultdict(list)
        for d in ds:
            fams[d["document_family_id"]].append(d)
        chosen = [rng.choice(fams[f]) for f in rng.sample(sorted(fams), min(per_source, len(fams)))]
        for d in chosen:
            split = half(d["document_family_id"])
            base = raw(d)
            with Image.open(io.BytesIO(base)) as im:
                rgb = im.convert("RGB")
                for name, fn in TRANSFORMS.items():
                    derived = base if fn is None else fn(rgb)
                    yield split, True, name, derived, base, d["document_family_id"]
                    if name.startswith(("crop", "pad")):  # the reference may be the derived one
                        yield split, True, name + "_reversed", base, derived, d["document_family_id"]
            pool = by_key[d.get("diversity_key")] if len(by_key[d.get("diversity_key")]) > 1 else ds
            others = [o for o in pool if o["original_source_id"] != d["original_source_id"]
                      and o["pixel_sha256"] != d["pixel_sha256"] and half(o["document_family_id"]) == split]
            if not others:
                continue
            dist = lambda o: hamming_hex(o["perceptual_hashes"]["dhash"], d["perceptual_hashes"]["dhash"])
            same_family = [o for o in others if o["document_family_id"] == d["document_family_id"]]
            if same_family:
                yield split, False, f"{src}:same_document_other_page", raw(min(same_family, key=dist)), base, d["document_family_id"]
            other_family = [o for o in others if o["document_family_id"] != d["document_family_id"]]
            if other_family:
                yield split, False, f"{src}:nearest_lookalike", raw(min(other_family, key=dist)), base, d["document_family_id"]
    for kind in range(120):
        split = half(f"synth-{kind}")
        base = synth_template(kind, 0, "none")
        for change in ("one", "all"):
            yield split, False, f"synthetic:same_template_{change}_value", synth_template(kind, kind + 1000, change), base, f"synth-{kind}"


OPS = ("flag", "hold", "internal_link", "geometric", "hold_or_geometric")


def cluster_interval(rows: list[tuple], op: str, num, den, draws: int = 1000) -> list | None:
    """95% interval resampling whole document families (pairs from one family are not independent)."""
    agg: dict = defaultdict(lambda: [0, 0])
    for r in rows:
        k = (r[1], r[3][op])
        a = agg[r[4]]
        a[0] += num(*k)
        a[1] += den(*k)
    arr = np.array([agg[f] for f in sorted(agg)], dtype=float)
    if not len(arr) or not arr[:, 1].sum():
        return None
    idx = np.random.default_rng(0).integers(0, len(arr), (draws, len(arr)))
    t = arr[idx].sum(axis=1)
    vals = t[:, 0][t[:, 1] > 0] / t[t[:, 1] > 0, 1]
    return [round(float(np.quantile(vals, 0.025)), 4), round(float(np.quantile(vals, 0.975)), 4)]


def summarize(results: list[tuple]) -> dict:
    out = {}
    for split in ("calibration", "held_out"):
        rows = [r for r in results if r[0] == split]
        rep = {"pairs": len(rows), "positives": sum(r[1] for r in rows), "operating_points": {}}
        rep["families"] = len({r[4] for r in rows})
        for op in OPS:
            c = Counter((r[1], r[3][op]) for r in rows)
            tp, fn, fp, tn = c[(True, True)], c[(True, False)], c[(False, True)], c[(False, False)]
            rep["operating_points"][op] = {"confusion": {"tp": tp, "fn": fn, "fp": fp, "tn": tn},
                                           "precision": wilson(tp, tp + fp), "recall": wilson(tp, tp + fn),
                                           "false_positive_rate": wilson(fp, fp + tn), "false_negative_rate": wilson(fn, tp + fn),
                                           "family_cluster_95": {
                                               "precision": cluster_interval(rows, op, lambda y, h: y and h, lambda y, h: h),
                                               "recall": cluster_interval(rows, op, lambda y, h: y and h, lambda y, h: y),
                                               "false_positive_rate": cluster_interval(rows, op, lambda y, h: h and not y, lambda y, h: not y)}}
        cats = defaultdict(list)
        for r in rows:
            cats[(r[1], r[2])].append(r[3])
        rep["per_category"] = {name: {"positive": pos, "n": len(v),
                                      **{op: wilson(sum(x[op] for x in v), len(v)) for op in OPS}}
                               for (pos, name), v in sorted(cats.items())}
        rep["unresolved_rate_L2"] = {"positives": wilson(sum(r[3]["level"] == 2 for r in rows if r[1]), rep["positives"]),
                                     "negatives": wilson(sum(r[3]["level"] == 2 for r in rows if not r[1]), len(rows) - rep["positives"])}
        out[split] = rep
    return out


def _run(item):
    split, pos, name, cand, ref, family = item
    return split, pos, name, decide(cand, ref), family


def main(argv=None):
    from multiprocessing import get_context
    build = Path((argv or sys.argv[1:])[0])
    with get_context("fork").Pool(6) as pool:
        results = list(pool.imap(_run, build_pairs(build), chunksize=32))
    rep = {"build": build.name, "thresholds": {"dhash": iso.DHASH_T, "ahash": iso.AHASH_T, "phash": iso.PHASH_T,
           "window_dhash": evidence.WINDOW_T, "pixel_block": iso.BLOCK_T}, "splits": summarize(results)}
    write_json(sub("reports") / f"dupval_{build.name}.json", rep)
    h = rep["splits"]["held_out"]
    print("pairs", h["pairs"], "positives", h["positives"])
    for op, v in h["operating_points"].items():
        print(op, v)
    for k, v in h["per_category"].items():
        print(f"{k:48} n={v['n']:4} " + " ".join(f"{op}={v[op][0]:.2f}" for op in OPS))
    print("unresolved", h["unresolved_rate_L2"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
