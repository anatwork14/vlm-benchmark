"""Private review packets for unresolved overlap cases.

    python -m scripts.p3.l2_packets <canonical-build>
One HTML page per run under private/p3/review/packets/<build>/: candidate and suspect side by side with matched
points, scores, provenance and a PROPOSED decision. Nothing is resolved here: every case stays quarantined until
a person records a verdict in the review console. The page holds document images: never publish it."""
from __future__ import annotations

import base64
import html
import sys
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from . import overlap
from .common import hamming_hex, image_fingerprint, read_json, read_jsonl, sub, write_json, write_jsonl

MAX_SUSPECTS = 3
PROPOSAL = {"confirmed": ("overlap", "identical content after alignment"),
            "probable": ("overlap", "most aligned blocks carry the same content"),
            "ambiguous": ("needs judgement", "shared layout or partial content; template reuse is an alternative explanation"),
            None: ("probably distinct", "no aligned shared content found; hash similarity alone usually means shared layout. "
                   "The detector misses some severe crops, so this is not proof")}


def _jpg(a: np.ndarray, long_side: int = 1100) -> str:
    s = long_side / max(a.shape[:2])
    if s < 1:
        a = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 70])[1]).decode()


def matched_view(c: dict, r: dict) -> np.ndarray:
    """Candidate (left) and suspect (right) with geometrically consistent matches drawn."""
    orb = lambda g: cv2.ORB_create(nfeatures=1500, fastThreshold=10).detectAndCompute(g, None)
    (ka, da), (kb, db) = orb(c["gray"]), orb(r["gray"])
    good, mask = [], None
    if da is not None and db is not None and len(db) > 1:
        good = [p[0] for p in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2)
                if len(p) == 2 and p[0].distance < 0.85 * p[1].distance]
    if len(good) >= 3:
        cv2.setRNGSeed(0)
        _, inl = cv2.estimateAffine2D(np.float32([ka[g.queryIdx].pt for g in good]),
                                      np.float32([kb[g.trainIdx].pt for g in good]),
                                      method=cv2.RANSAC, ransacReprojThreshold=3.0)
        mask = None if inl is None else inl.ravel().tolist()
    shown = [g for g, m in zip(good, mask or []) if m][:60]
    return cv2.drawMatches(c["gray"], ka, r["gray"], kb, shown, None, flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS)


def main(argv=None):
    started = time.time()
    build = Path((argv or sys.argv[1:])[0])
    queue = read_jsonl(sub("review") / f"l2_queue_{build.name}.jsonl")
    docs = {d["canonical_document_id"]: d for d in read_jsonl(build / "documents.jsonl")}
    t = overlap.load_thresholds()
    cards, records = [], []
    for n, row in enumerate(queue, 1):
        d = docs[row["canonical_document_id"]]
        cpath = build / d["image_path"]
        c = overlap.features(cpath)
        cfp = image_fingerprint(cpath.read_bytes())
        body, classes, entries = [], [], []
        for ref in row["references"]:
            for path in ref["suspects"][:MAX_SUSPECTS]:
                if not Path(path).is_file():
                    continue
                r = overlap.features(path)
                m = overlap.best_of([overlap.verify(c, r), overlap.verify(overlap.features(cpath, "reduced"), r)])
                cls = overlap.classify(m, False, t)
                rfp = image_fingerprint(Path(path).read_bytes())
                scores = {k: hamming_hex(cfp[k], rfp[k]) for k in ("ahash", "dhash", "phash")}
                classes.append(cls)
                entries.append({"reference_label": ref["label"], "reference_sha256": rfp["file_sha256"], "origin": ref["origin"],
                                "hash_bits": scores, "alignment": m, "class": cls})
                body.append(f"<h4>{html.escape(ref['label'])}: {html.escape(Path(path).parent.name)}/{html.escape(Path(path).name)}"
                            f"</h4><p>hash distance bits {scores}<br>alignment {m or 'none'}</p>"
                            f"<img src='{_jpg(matched_view(c, r))}'>")
        best = max((x for x in classes if x), key=overlap.RANK.get, default=None)
        proposed, why = PROPOSAL[best] if entries else ("needs judgement", "held by an earlier rule with no suspect image attached")
        records.append({"canonical_document_id": d["canonical_document_id"], "source": d["source_dataset"],
                        "family": d["document_family_id"], "proposed": proposed, "rationale": why,
                        "status": "PENDING_HUMAN_REVIEW", "evidence": entries})
        cards.append(f"<section><h3>{n}. {html.escape(d['canonical_document_id'])} — proposed: {proposed}</h3><p>{why}<br>"
                     f"source {html.escape(d['source_dataset'])}, record {html.escape(str(d['original_source_id']))}, "
                     f"family {html.escape(d['document_family_id'])}</p><img src='{_jpg(cv2.cvtColor(c['gray'], cv2.COLOR_GRAY2BGR), 500)}'>"
                     + "".join(body) + "</section>")
    out = sub("review") / "packets" / build.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text("<!doctype html><meta charset=utf-8><title>Overlap review (private)</title>"
                                    "<style>body{font-family:sans-serif;margin:2em}img{max-width:100%}"
                                    "section{border-top:2px solid #444}</style>" + "".join(cards), encoding="utf8")
    (out / "index.html").chmod(0o600)
    write_jsonl(out / "proposals.jsonl", records)
    summary = {"cases": len(records), "proposed": dict(Counter(r["proposed"] for r in records)),
               "resolved_automatically": 0, "preparation_seconds": round(time.time() - started)}
    write_json(out / "summary.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
