"""P3.7: the human-review queue in the PI's priority order, one row per thing a person has to look at.

    python -m scripts.p3.p37_review_queue
Tiers: 1 redacted English KIE forms, 2 other redacted images, 3 annotation audit (both samples, then the other
AI corrections), 4 open overlap decisions that touch the population. A redacted image is listed once: the reviewer
checks it for personal detail and judges all its records in the same look. Verdicts start empty; only a person fills
them. Held records (owner inventories) are left out. Writes private/p3/p3_7/human_review/{queue_v2.jsonl,queue_v2.csv}.
"""
import collections
import csv
import json
from pathlib import Path

from . import p37_owner
from .common import canonical_json, sha256_bytes

WORK = Path("private/p3/p3_7")
OUT = WORK / "human_review"


def jl(p) -> list[dict]:
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def build(rows: list[dict], sample: set[str], held: set[str], pairs: list[dict], paths: dict) -> list[dict]:
    held_families = {r["document_family_id"] for r in rows
                     if r["canonical_document_id"] in held or f"{r.get('parent_id')}-r1" in held}
    live = [r for r in rows if r["document_family_id"] not in held_families]
    by_image = collections.defaultdict(list)
    for r in live:
        by_image[r["canonical_document_id"]].append(r)
    out, listed = [], set()

    def add(tier, check, docs, records, **extra):
        out.append({"tier": tier, "check": check, "documents": docs, "images": [str(paths[d]) for d in docs],
                    "instance_ids": sorted(r["instance_id"] for r in records), "human_verdict": None,
                    "reviewer": None, **extra})
        listed.update(r["instance_id"] for r in records)

    redacted = {d: x for d, x in by_image.items() if any("redacted" in r["annotation_provenance"] for r in x)}
    for d in sorted(redacted, key=lambda d: (not any(r["task"] == "kie" for r in redacted[d]), d)):
        add(1 if any(r["task"] == "kie" for r in redacted[d]) else 2, "privacy_and_records", [d], redacted[d])
    for r in sorted(live, key=lambda r: (r["instance_id"] not in sample, r["instance_id"])):
        if r["instance_id"] not in listed and (r["instance_id"] in sample
                                               or r["annotation_provenance"].startswith("ai_corrected")):
            add(3, "annotation_sample" if r["instance_id"] in sample else "ai_correction",
                [r["canonical_document_id"]], [r])
    for p in pairs:
        if p["a"] in paths and p["b"] in paths and (p["a"] in by_image or p["b"] in by_image):
            add(4, "same_document_or_lookalike", [p["a"], p["b"]], [], detector=p["decision"])
    for d in sorted(held):
        add(4, "owner_inventory_match", [d], [])
    for n, row in enumerate(out):
        row["item"] = n + 1
    return sorted(out, key=lambda r: (r["tier"], r["item"]))


def main():
    archive = next(Path("private/p3/archive").glob("p3_7-local-*"))
    rows = jl(archive / "local_population.jsonl")
    sample = {r["instance_id"] for p in (next(Path("private/p3/archive").glob("p3_6-local-*")) / "human_audit_sample.jsonl",
                                         archive / "audit_sample_additions.jsonl") for r in jl(p)}
    held = {r["canonical_document_id"] for f in p37_owner.RESULTS.glob("*.screen.jsonl") for r in jl(f)
            if r["status"] != "distinct"}
    q = build(rows, sample, held, jl(WORK / "internal_pairs.jsonl"), p37_owner.candidates())
    for n, r in enumerate(q, 1):
        r["item"] = n
    OUT.mkdir(parents=True, exist_ok=True)
    text = "".join(canonical_json(r) + "\n" for r in q)
    (OUT / "queue_v2.jsonl").write_text(text, encoding="utf-8")
    with (OUT / "queue_v2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item", "tier", "check", "images", "records", "human_verdict", "reviewer"])
        w.writerows([r["item"], r["tier"], r["check"], " ; ".join(r["images"]), len(r["instance_ids"]), "", ""] for r in q)
    print("items", len(q), "by tier/check", sorted(collections.Counter((r["tier"], r["check"]) for r in q).items()),
          "records", sum(len(r["instance_ids"]) for r in q), "sha256", sha256_bytes(text.encode()))


if __name__ == "__main__":
    main()
