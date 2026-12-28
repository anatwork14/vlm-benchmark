"""Dataset property distributions (descriptive only; never uses model predictions)."""
from __future__ import annotations

import re
import statistics
from collections import Counter, defaultdict

DIGIT = re.compile(r"\d")


def quantiles(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return {"n": 0}
    def q(p):
        i = min(len(xs) - 1, max(0, round(p * (len(xs) - 1))))
        return xs[i]
    return {"n": len(xs), "min": xs[0], "p10": q(.1), "p25": q(.25), "median": q(.5),
            "p75": q(.75), "p90": q(.9), "max": xs[-1], "mean": round(statistics.fmean(xs), 4)}


def doc_features(doc: dict, ocr: dict | None, kie: dict | None, qas: list[dict]) -> dict:
    w, h = doc["image_width"], doc["image_height"]
    f = {"megapixels": round(w * h / 1e6, 4), "min_side": min(w, h)}
    if ocr and ocr.get("regions"):
        regs = ocr["regions"]
        texts = [r["text_nfc"] for r in regs]
        chars = sum(map(len, texts))
        hs = []
        for r in regs:
            b = r.get("bbox")
            if b:
                hs.append(b[3] - b[1])
        f.update({"n_regions": len(regs), "n_chars": chars,
                  "text_density_chars_per_mpx": round(chars / max(1e-9, w * h / 1e6), 2),
                  "median_region_height_px": statistics.median(hs) if hs else None,
                  "numeric_density": round(sum(len(DIGIT.findall(t)) for t in texts) / max(1, chars), 4)})
        cnt = Counter(t for t in texts if len(t) >= 3)
        f["repeated_value_fraction"] = round(sum(c for c in cnt.values() if c > 1) / max(1, len(texts)), 4)
    if kie and kie.get("fields"):
        f["n_entities"] = len(kie["fields"])
    if qas:
        f["n_questions"] = len(qas)
        f["answer_len_chars_median"] = statistics.median(len(a[0]) if a else 0 for a in (q["answers_original"] for q in qas))
        ev = [len(q["evidence"]["regions"]) for q in qas
              if q.get("evidence") and q["evidence"].get("status") == "available"]
        f["multi_region_evidence_fraction"] = round(sum(e >= 2 for e in ev) / max(1, len(ev)), 4) if ev else None
        areas = []
        for q in qas:
            e = q.get("evidence") or {}
            if e.get("status") == "available":
                for rg in e["regions"]:
                    nb = rg["bbox_norm"]
                    areas.append((nb[2] - nb[0]) * (nb[3] - nb[1]))
        f["evidence_area_fraction_median"] = round(statistics.median(areas), 6) if areas else None
    comp = [bool(ocr and ocr.get("regions")), bool(kie and kie.get("fields")), bool(qas)]
    f["annotation_completeness"] = round(sum(comp) / 3, 3)
    return f


def summarize(features: list[dict], docs: list[dict]) -> dict:
    keys = sorted({k for f in features for k in f})
    out = {"n_documents": len(docs), "distributions": {k: quantiles([f.get(k) for f in features]) for k in keys}}
    by = defaultdict(Counter)
    for d in docs:
        by["language"][d["language"]] += 1
        by["domain"][d["domain"]] += 1
        by["source"][d["source_dataset"]] += 1
        by["role"][d.get("role", "evaluation_candidate")] += 1
    out["composition"] = {k: dict(sorted(v.items())) for k, v in by.items()}
    return out
