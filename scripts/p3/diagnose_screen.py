"""Root cause of P3.2 positive-control misses: is the true reference not retrieved, or retrieved and rejected?

    python -m scripts.p3.diagnose_screen
Reproduces the P3.2 control exactly (same 40 probes, same index) and writes per-probe ranks and verdicts to
private/p3/reports/screen_diagnosis_p32.json. No candidate data is read."""
from __future__ import annotations

from collections import Counter

from PIL import Image, ImageOps

from . import geomatch
from .common import sub, write_json
from .pilot import reference_images

KS = (1, 5, 10, 20, 25, 50, 100, 500)


def alterations(im):
    w, h = im.size
    yield "crop_64pct", im.crop((int(w * .1), int(h * .1), int(w * .9), int(h * .9)))
    yield "padded_15pct", ImageOps.expand(im, int(max(w, h) * .15), fill="white")


def ranking(index, a) -> tuple[list[int], dict]:
    """Reference indices ordered as Index.query orders them, without the top-k cut."""
    votes: dict[int, int] = {}
    for pair in index.flann.knnMatch(a["des"], k=4):
        for i in {m.imgIdx for m in pair if m.distance <= 64}:
            votes[i] = votes.get(i, 0) + 1
    return sorted(votes, key=lambda i: (-votes[i], index.paths[i])), votes


def main():
    refs, labels = reference_images()
    index = geomatch.Index(refs)
    step = max(1, len(index.paths) // 40)
    rows = []
    for p in index.paths[::step][:40]:
        with Image.open(p) as f:
            im = f.convert("RGB")
        for name, alt in alterations(im):
            a = geomatch.features(alt)
            order, votes = ranking(index, a) if a["des"] is not None else ([], {})
            i = index.paths.index(p)
            rank = order.index(i) + 1 if i in order else None
            direct = geomatch.verify(a, geomatch.features(p))
            retrieved = rank is not None and rank <= 25 and votes[i] >= geomatch.MIN_INLIERS // 2
            found = any(x["reference"] == p for x in index.query(alt))
            cause = ("found" if found else
                     "retrieval_and_verification" if not retrieved and not direct else
                     "not_retrieved" if not retrieved else "rejected_by_verification")
            rows.append({"reference": p, "label": labels[p], "set": p.split("/projects/")[-1].split("/")[1:3],
                         "transform": name, "rank": rank, "votes": votes.get(i, 0),
                         "top_votes": votes[order[0]] if order else 0,
                         "query_descriptors": 0 if a["des"] is None else len(a["des"]),
                         "direct": direct, "found": found, "cause": cause})
    summary = {}
    for t in ("crop_64pct", "padded_15pct"):
        r = [x for x in rows if x["transform"] == t]
        summary[t] = {"n": len(r), "found": sum(x["found"] for x in r),
                      "direct_verification": sum(bool(x["direct"]) for x in r),
                      "recall_at_k": {k: sum(x["rank"] is not None and x["rank"] <= k for x in r) for k in KS},
                      "causes": dict(Counter(x["cause"] for x in r)),
                      "causes_by_label": dict(Counter(f"{x['label']}:{x['cause']}" for x in r))}
    write_json(sub("reports") / "screen_diagnosis_p32.json", {"references": len(index.paths), "summary": summary, "rows": rows})
    print(len(index.paths), summary)
    print(Counter("/".join(x["set"]) + ":" + x["cause"] for x in rows).most_common(30))


if __name__ == "__main__":
    main()
