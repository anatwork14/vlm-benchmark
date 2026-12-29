"""Calibration and held-out validation of the overlap detector at retrieval scale (P3.3 A3).

    python -m scripts.p3.validate_overlap <canonical-build> calibration   # queries, then fit thresholds
    python -m scripts.p3.validate_overlap <canonical-build> heldout       # frozen thresholds
Index = every reference image + distractor pages from P3. Positives are transformations of indexed images;
negatives are pages not in the index (other pages of the same sources) and synthetic same-template pages
with all values changed. Calibration and held-out source families are disjoint, and exclude the families of
the 40 development probes. Raw results (no content) are resumable under private/p3/reports/overlap/."""
from __future__ import annotations

import io
import itertools
import json
import random
import re
import sys
from collections import Counter, defaultdict
from multiprocessing import get_context
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

from . import dupval, overlap
from .common import canonical_json, read_json, read_jsonl, sha256_bytes, sub, write_json
from .pilot import reference_images

SEED = 33
WORKERS = 4
DISTRACTORS = {"VietFinTab": 500, "ChartQA": 400, "SROIE": 300, "CORD": 300, "MMDocBench": 200,
               "TAT-DQA": 200, "VietnameseTableVQA": 100, "VnPDFFinancial": 100}
N_POS = {"calibration": 60, "heldout": 120}
N_NEG = {"calibration": 160, "heldout": 320}
N_SYNTH = {"calibration": 30, "heldout": 60}


def _png(im):
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def _jpg(im, q):
    b = io.BytesIO(); im.save(b, "JPEG", quality=q); return b.getvalue()


def _resize(im, sx, sy=None):
    return im.resize((max(8, round(im.width * sx)), max(8, round(im.height * (sy or sx)))), Image.Resampling.BILINEAR)


def _crop(im, side, corner=False):
    w, h = round(im.width * side), round(im.height * side)
    x, y = (0, 0) if corner else ((im.width - w) // 2, (im.height - h) // 2)
    return im.crop((x, y, x + w, y + h))


def _pad(im, f, fill):
    return ImageOps.expand(im, round(max(im.size) * f), fill=fill)


def _partial(im, other, keep=0.6):
    o = other.resize((im.width, max(8, round(other.height * im.width / other.width))))
    top = im.crop((0, 0, im.width, round(im.height * keep)))
    out = Image.new("RGB", (im.width, top.height + min(o.height, im.height - top.height)), "white")
    out.paste(top, (0, 0))
    out.paste(o.crop((0, 0, im.width, out.height - top.height)), (0, top.height))
    return out


def _trimmed(im):
    return overlap.trim(im.convert("L")).convert("RGB")


# name -> (category, function(image, unrelated image) -> bytes or None for the original file)
T = {"exact_copy": ("exact", None), "png_reencode": ("reencode", lambda i, o: _png(i)),
     **{f"jpeg_q{q}": ("jpeg", lambda i, o, q=q: _jpg(i, q)) for q in (95, 75, 50, 30)},
     **{f"down_{s}": ("downsample", lambda i, o, s=s: _png(_resize(i, s))) for s in (0.75, 0.5, 0.35)},
     **{f"up_{s}": ("upsample", lambda i, o, s=s: _png(_resize(i, s))) for s in (1.5, 2.0)},
     **{f"crop_{int(s*100)}": ("crop_mild", lambda i, o, s=s: _png(_crop(i, s))) for s in (0.9, 0.8)},
     "crop_corner_80": ("crop_mild", lambda i, o: _png(_crop(i, 0.8, True))),
     **{f"crop_{int(s*100)}": ("crop_severe", lambda i, o, s=s: _png(_crop(i, s))) for s in (0.7, 0.5)},
     "crop_corner_50": ("crop_severe", lambda i, o: _png(_crop(i, 0.5, True))),
     **{f"pad_{int(f*100)}": ("padding", lambda i, o, f=f: _png(_pad(i, f, "white"))) for f in (0.05, 0.15, 0.3)},
     "pad_15_black": ("padding", lambda i, o: _png(_pad(i, 0.15, "black"))),
     "border_removed": ("border_removal", lambda i, o: _png(_trimmed(i))),
     "aspect_wide": ("aspect", lambda i, o: _png(_resize(i, 1.25, 1.0))),
     "aspect_narrow": ("aspect", lambda i, o: _png(_resize(i, 0.8, 1.0))),
     **{f"rotate_{a}": ("rotation", lambda i, o, a=a: _png(i.rotate(a, expand=True, fillcolor="white",
                                                             resample=Image.Resampling.BILINEAR))) for a in (1, 3, 7)},
     "brighter": ("photometric", lambda i, o: _png(ImageEnhance.Brightness(i).enhance(1.15))),
     "darker": ("photometric", lambda i, o: _png(ImageEnhance.Brightness(i).enhance(0.8))),
     "low_contrast": ("photometric", lambda i, o: _png(ImageEnhance.Contrast(i).enhance(0.7))),
     "high_contrast": ("photometric", lambda i, o: _png(ImageEnhance.Contrast(i).enhance(1.3))),
     "screenshot_like": ("screenshot", lambda i, o: _png(dupval._screenshot(i))),
     "partial_60": ("partial_overlap", lambda i, o: _png(_partial(i, o)))}
EXACT = {"exact"}


def ref_family(path: str) -> str:
    m = re.search(r"PMC\d+", path)
    return m[0] if m else re.sub(r"(?:[_-]?(?:v\d+|sham|edit|orig|copy))+$", "", path.rsplit(".", 1)[0])


def population(build: Path) -> dict:
    """Index paths and the calibration / held-out query lists. Deterministic."""
    iso = read_json(sub("isolation") / build.name / "lineage_overlay.json")
    docs = [d for d in read_jsonl(build / "documents.jsonl")
            if iso[d["canonical_document_id"]]["evidence_level"] == "L0" and not d.get("duplicate_of")]
    docs.sort(key=lambda d: sha256_bytes(f"{SEED}:{d['canonical_document_id']}".encode()))
    by_source = defaultdict(list)
    for d in docs:
        by_source[d["source_dataset"]].append(d)
    p3 = lambda d: (str(build / d["image_path"]), f"p3:{d['document_family_id']}", d["source_dataset"])
    indexed, spare = [], []
    for k, n in DISTRACTORS.items():
        pool = by_source[k]
        chosen = pool[:n]
        fams = {d["document_family_id"] for d in chosen}
        indexed += [p3(d) for d in chosen]
        spare += [p3(d) for d in pool[n:] if d["document_family_id"] not in fams]
    refs, labels = reference_images()
    dev_rows = read_json(sub("reports") / "screen_diagnosis_p32.json")["rows"]
    dev = {ref_family(r["reference"]) for r in dev_rows}
    ref_items = [(p, f"ref:{ref_family(p)}", f"ref-{labels[p]}") for p in refs]
    rank = lambda items: sorted(items, key=lambda x: sha256_bytes(f"{SEED}:{x[1]}:{x[0]}".encode()))
    split_of = lambda fam: "calibration" if int(sha256_bytes(f"{SEED}:{fam}".encode())[:2], 16) % 3 == 0 else "heldout"
    out = {"index": sorted(set(refs) | {x[0] for x in indexed}), "queries": {}}
    for split in ("calibration", "heldout"):
        pos, seen = [], set()
        for group in (ref_items, indexed):  # half from reference images, half from P3 sources
            want, got = N_POS[split] // 2, 0
            for path, fam, src in rank(group):
                if got < want and split_of(fam) == split and fam not in seen and fam.split(":", 1)[1] not in dev:
                    pos.append((path, fam, src)); seen.add(fam); got += 1
        neg = []
        quota = N_NEG[split] // len(DISTRACTORS)
        for k in DISTRACTORS:
            neg += [x for x in rank(spare) if x[2] == k and split_of(x[1]) == split][:quota]
        out["queries"][split] = {"positives": pos, "negatives": neg}
    return out


_INDEX = None
_POOL: list = []


def _is_true(i: int, src: str, src_px: str) -> bool:
    return _INDEX.paths[i] == src or _INDEX.pixel_sha[i] == src_px


def _run(job) -> list[dict]:
    split, kind, path, family, source, names = job
    with Image.open(path) as f:
        im = f.convert("RGB")
    src_px = overlap.image_fingerprint(Path(path).read_bytes())["pixel_sha256"]
    with Image.open(_POOL[int(sha256_bytes(path.encode())[:8], 16) % len(_POOL)]) as f:
        other = f.convert("RGB")
    out = []
    for name in names:
        cat, fn = T[name] if kind == "positive" else ("negative", None)
        raw = Path(path).read_bytes() if fn is None else fn(im, other)
        fp = overlap.image_fingerprint(raw)
        res = _INDEX.screen(raw, file_sha=fp["file_sha256"], pixel_sha=fp["pixel_sha256"])
        out.append({"split": split, "kind": kind, "transform": name if kind == "positive" else kind,
                    "category": cat, "source": source, "family": family,
                    "key": f"{split}|{kind}|{sha256_bytes(path.encode())[:16]}|{name}",
                    "retrieved": kind == "positive" and any(_is_true(i, path, src_px) for i in res["candidates"]),
                    "descriptors": res["descriptors"],
                    "hits": [{"true": kind == "positive" and _is_true(h["index"], path, src_px),
                              "family": _INDEX.paths[h["index"]], "exact": h["exact"], "votes": h["votes"],
                              "metrics": h["metrics"]} for h in res["hits"]]})
    return out


def queries(build: Path, split: str) -> list[dict]:
    global _INDEX, _POOL
    pop = population(build)
    pos, neg = pop["queries"][split]["positives"], pop["queries"][split]["negatives"]
    synth_dir = sub("cache") / "synth"
    synth_dir.mkdir(exist_ok=True)
    base = 1000 if split == "calibration" else 5000
    synth_index, synth_queries = [], []
    for k in range(N_SYNTH[split]):
        for change, dst in (("none", synth_index), ("all", synth_queries)):
            p = synth_dir / f"{base + k}-{change}.png"
            if not p.exists():
                p.write_bytes(dupval.synth_template(base + k, k if change == "none" else k + 777, change))
            dst.append((str(p), f"synth:{base + k}", "synthetic_same_template"))
    paths = pop["index"] + [x[0] for x in synth_index]
    out_dir = sub("reports") / "overlap"
    out_dir.mkdir(exist_ok=True)
    results = out_dir / f"{split}_{overlap.VERSION}.jsonl"
    done = {json.loads(l)["key"] for l in results.open()} if results.exists() else set()
    _INDEX = overlap.Index(paths)
    _POOL = [x[0] for x in neg]
    jobs = []
    for kind, items, names in (("positive", pos, list(T)), ("negative", neg, ["negative"]),
                               ("negative_synthetic", synth_queries, ["negative"])):
        for path, fam, source in items:
            todo = [n for n in names if f"{split}|{kind}|{sha256_bytes(path.encode())[:16]}|{n}" not in done]
            for i in range(0, len(todo), 6):
                jobs.append((split, kind, path, fam, source, todo[i:i + 6]))
    write_json(out_dir / f"{split}_population.json",
               {"split": split, "seed": SEED, "indexed": len(_INDEX.paths), "unreadable": len(_INDEX.unreadable),
                "positive_sources": len(pos), "transforms": len(T), "negatives": len(neg),
                "synthetic_negatives": len(synth_queries),
                "positive_families": sorted(sha256_bytes(x[1].encode())[:12] for x in pos),
                "negative_families": sorted(sha256_bytes(x[1].encode())[:12] for x in neg),
                "positive_by_source": dict(Counter(x[2] for x in pos)),
                "negative_by_source": dict(Counter(x[2] for x in neg))})
    print("indexed", len(_INDEX.paths), "jobs", len(jobs), "already done", len(done), flush=True)
    with get_context("fork").Pool(WORKERS) as pool, results.open("a") as f:
        for n, rows in enumerate(pool.imap_unordered(_run, jobs), 1):
            for r in rows:
                f.write(json.dumps(r) + "\n")
            f.flush()
            if n % 100 == 0:
                print("jobs done", n, flush=True)
    return read_jsonl(results)


def flagged(row: dict, t: dict) -> tuple[bool, bool, str | None]:
    """(true source found, anything found, strongest class)."""
    classes = [(overlap.classify(h["metrics"], h["exact"], t), h["true"]) for h in row["hits"]]
    best = max((c for c, _ in classes if c), key=overlap.RANK.get, default=None)
    return any(c and true for c, true in classes), best is not None, best


def evaluate(rows: list[dict], t: dict) -> dict:
    cat = defaultdict(lambda: Counter())
    neg = defaultdict(lambda: Counter())
    for r in rows:
        true, any_, best = flagged(r, t)
        if r["kind"] == "positive":
            c = cat[r["category"]]
            c["n"] += 1; c["true_found"] += true; c["any_flag"] += any_; c["retrieved"] += r["retrieved"]
        else:
            c = neg[r["source"]]
            c["n"] += 1; c[best or "distinct"] += 1; c["flagged"] += any_
    near = Counter()
    for k, c in cat.items():
        if k not in EXACT:
            near.update(c)
    total_neg = sum((c for c in neg.values()), Counter())
    ci = lambda k, n: dupval.wilson(k, n)
    return {"by_category": {k: {**c, "recall": ci(c["true_found"], c["n"]), "retrieval_recall": ci(c["retrieved"], c["n"])}
                            for k, c in sorted(cat.items())},
            "near_duplicate": {**near, "recall": ci(near["true_found"], near["n"])},
            "negatives": {**total_neg, "flag_rate": ci(total_neg["flagged"], total_neg["n"])},
            "negatives_by_source": {k: {**c, "flag_rate": ci(c["flagged"], c["n"])} for k, c in sorted(neg.items())}}


def fit(rows: list[dict]) -> dict:
    """Calibration rule: keep settings with aggregate recall >= 0.96 and every category except severe crops >= 0.93
    (severe crops cannot reach a margin above the 0.90 target at any setting); of those within 0.03 of the best
    severe-crop recall, take the one flagging the fewest negatives."""
    base = {"min_blocks": 40, "confirmed_agree": 0.97, "confirmed_p98": 14, "confirmed_max": 0, "probable_agree": 0.85}
    grid = {"min_inliers": (12, 15, 20, 30), "min_agree": (0.3, 0.4, 0.5, 0.6, 0.7, 0.8), "min_agree_blocks": (8, 15, 30)}
    tried = []
    for values in itertools.product(*grid.values()):
        t = dict(base, **dict(zip(grid, values)))
        ev = evaluate(rows, t)
        cats = {k: v["recall"][0] for k, v in ev["by_category"].items()}
        ok = ev["near_duplicate"]["recall"][0] >= 0.96 and all(cats[k] == 1 for k in EXACT) \
            and min(v for k, v in cats.items() if k not in EXACT | {"crop_severe"}) >= 0.93
        tried.append((ok, cats["crop_severe"], ev["negatives"]["flagged"], -ev["near_duplicate"]["recall"][0], t))
    good = [x for x in tried if x[0]] or tried
    top = max(x[1] for x in good)
    t = min((x for x in good if x[1] >= top - 0.03), key=lambda x: (x[2], x[3], canonical_json(x[4])))[4]
    ev = evaluate(rows, t)
    met = ev["near_duplicate"]["recall"][0] >= 0.95 and min(
        v["recall"][0] for k, v in ev["by_category"].items() if k not in EXACT) >= 0.9
    for limit in (48, 36, 28, 20):  # largest per-block limit under which no calibration negative is "confirmed"
        u = dict(t, confirmed_max=limit)
        if not any(flagged(r, u)[2] == "confirmed" for r in rows if r["kind"] != "positive"):
            return {"thresholds": u, "targets_met_on_calibration": met}
    return {"thresholds": t, "targets_met_on_calibration": met}


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    build, split = Path(a[0]), a[1]
    rows = queries(build, split)
    if split == "calibration":
        fitted = fit(rows)
        write_json(overlap.THRESHOLDS, {"version": overlap.VERSION, "fitted_on": "calibration", "seed": SEED, **fitted})
        print(fitted)
    t = overlap.load_thresholds()
    ev = evaluate(rows, t)
    write_json(sub("reports") / "overlap" / f"{split}_metrics.json", {"thresholds": t, "version": overlap.VERSION, **ev})
    print(json.dumps({"near": ev["near_duplicate"], "neg": ev["negatives"],
                      "cat": {k: (v["recall"], v["retrieval_recall"][0]) for k, v in ev["by_category"].items()}}))


if __name__ == "__main__":
    main()
